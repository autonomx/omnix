"""The music service (docs/architecture/OMNIX_MUSIC_STUDIO_ROADMAP.md, section 5).

A small process with no model in it. During a turn on the graphics card it starts the engine as its child, and ends it
to give the memory back. Every route but ``/leave``, ``/engine`` and unloading answers at once; slow steps are read from
``/health``.

- ``GET /health``: the state, the turn's number, memory, the run being made, which lock file it uses.
- ``POST /model``: somebody loads the model or unloads it. No turn begins before it was loaded.
- ``POST /model/waits``: the swap controller says why it isn't loaded yet.
- ``POST /turn``: the voice module's swap controller takes the card for music, says it is still there, or gives it back.
- ``GET /engines``: the engines this service knows, whether each is installed, and what a song needs with it.
- ``POST /engine``: the swap controller says which one is wanted. It changes when nothing is being loaded or made.
- ``POST /room``: whether a song would fit, and what would have to go for it. Changes nothing.
- ``POST /load``: check memory, then load. Only inside a turn.
- ``POST /leave``: anybody who needs the card, ``now`` (answers when the memory is back) or ``after_take``.
- ``POST /generate``, ``POST /analyze``: one run, named by its key; 409 when no engine is loaded in that turn.
- ``POST /teach``: learn a style from the recordings that were sent as ``PUT /runs/{key}/songs/{number}``, in a turn that
  was loaded for it; ``GET /runs/{key}/style`` is what came out.
- ``PUT``, ``GET`` and ``DELETE /styles/{id}``: the styles a take can wear.
- ``PUT /runs/{key}/source`` (the song that is changed) and ``/reference`` (what it should sound like).
- ``POST /sing``: sing the vocal that was sent as the run's source in the voice of the one sent as its reference. It needs
  no turn and never loads the engine (``singers``).
- ``POST /singer``: somebody loads the singer for several songs, or unloads it.
- ``GET /runs/{key}``, ``GET /runs/{key}/audio``, ``DELETE /runs/{key}/audio`` (collected),
  ``DELETE /runs/{key}`` (cancel).

Answers that a caller acts on travel as ``{"ok": false, "code", "message"}``: the middleware replaces error bodies.
"""
from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncIterator
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from app.config.env import env_int
from app.gpu.lock import LeaveWhen
from app.platform.music.contracts import EngineRun, RunStatus, SingerShift, TeachingRun
from app.platform.music.engines import ENGINES, configured_engine
from app.runtime.net import bind_host
from app.runtime.paths import resources_data_root
from app.security.model_service import ModelServiceMiddleware

from .engine_files import PARTS, interpreter, load_options, what_is_missing
from .host import Engine, MusicHost, NotReady, runs_folder
from .needs import free_now, needs_of
from .runs import RunStore
from .singers import SingerDesk
from .styles import MOST_BYTES, NotAStyle

logger = logging.getLogger(__name__)

# Eight minutes of 48 kHz stereo 24-bit sound is 138 MB before compression.
MOST_SOURCE_BYTES = 300 * 1024 * 1024
# A style may be larger than a song, and is written to disk as it arrives.
MOST_BODY_BYTES = max(MOST_SOURCE_BYTES, MOST_BYTES)


class TurnInput(BaseModel):
    turn: int = Field(ge=1)
    take: bool
    # Whether the voice engine was unloaded for this turn: the lock is then kept for it when music leaves.
    voice_parked: bool | None = None


class ModelInput(BaseModel):
    loaded: bool
    # Why it is unloaded, when nobody asked for that.
    note: str = Field(default="", max_length=500)


class SingerInput(BaseModel):
    loaded: bool


class WaitsInput(BaseModel):
    note: str = Field(max_length=500)


class LoadInput(BaseModel):
    turn: int
    seconds: float = Field(gt=0, le=3600)
    teaching: bool = False


class RoomInput(BaseModel):
    """What the others hold in GB: the voice engine that is loaded, and image and portrait models that are idle."""

    seconds: float = Field(gt=0, le=3600)
    teaching: bool = False
    voice: str = Field(default="", max_length=100)
    voice_gpu: float = Field(default=0.0, ge=0)
    voice_commit: float = Field(default=0.0, ge=0)
    idle_gpu: float = Field(default=0.0, ge=0)


class EngineInput(BaseModel):
    engine: str = Field(min_length=1, max_length=100)


class LeaveInput(BaseModel):
    when: LeaveWhen = "now"
    by: str = Field(default="", max_length=60)


class RunInput(BaseModel):
    """``engine``: the one the run was prepared for; another one refuses it."""

    turn: int
    engine: str = Field(default="", max_length=100)
    run: EngineRun


class TeachInput(BaseModel):
    turn: int
    engine: str = Field(default="", max_length=100)
    run: TeachingRun


class SingInput(BaseModel):
    key: str = Field(min_length=1, max_length=300)
    shift: SingerShift = "auto"


async def _sound(request: Request) -> bytes:
    """A recording's bytes, held in memory, so not more than a song's."""
    content = bytearray()
    async for piece in request.stream():
        content += piece
        if len(content) > MOST_SOURCE_BYTES:
            raise HTTPException(status_code=413)
    return bytes(content)


def engine_named(name: str) -> Engine | None:
    if name not in PARTS:
        return None
    return Engine(name, needs_of(name), load_options(name), what_is_missing(name), needs_of(name, teaching=True),
                  interpreter(name))


def default_host() -> MusicHost:
    """The service has no database, so it begins with the configured engine; the controller names the chosen one."""
    engine = engine_named(configured_engine())
    assert engine is not None
    return MusicHost(engine, RunStore(runs_folder(resources_data_root())), engines=engine_named)


def default_singers(music: MusicHost) -> SingerDesk:
    def leave() -> object:
        return music.leave("after_take", "singer")

    if configured_engine() == "fake":
        return SingerDesk(music.runs, leave, engine="fake", missing=lambda: "", options=lambda: load_options("fake"),
                          music_wanted=lambda: music.wanted)
    return SingerDesk(music.runs, leave, music_wanted=lambda: music.wanted)


def create_app(host: MusicHost | None = None, singers: SingerDesk | None = None) -> FastAPI:
    music = host or default_host()
    singing = singers or default_singers(music)

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await run_in_threadpool(singing.close)
        await run_in_threadpool(music.close)

    app = FastAPI(title="Omnix music", version="1.0.0", lifespan=lifespan)
    app.add_middleware(ModelServiceMiddleware, limit=MOST_BODY_BYTES)
    app.state.host = music

    @app.exception_handler(NotAStyle)
    def not_a_style(_request: Request, _exc: NotAStyle) -> JSONResponse:
        return JSONResponse({"detail": "Bad Request"}, status_code=400)

    @app.get("/health")
    def health() -> dict[str, Any]:
        free = free_now()
        return {"ok": True, "status": music.state, "memory": free.report(),
                "singer": singing.report(free), **music.report()}

    @app.post("/model")
    def model(body: ModelInput) -> dict[str, Any]:
        answer = music.want(body.loaded, body.note)
        if body.loaded and answer["ok"]:
            singing.make_room()
        return answer

    @app.post("/model/waits")
    def waits(body: WaitsInput) -> dict[str, Any]:
        return music.waits(body.note)

    @app.post("/turn")
    def turn(body: TurnInput) -> dict[str, Any]:
        return music.take(body.turn, body.voice_parked) if body.take else music.give_back(body.turn)

    @app.get("/engines")
    def engines() -> dict[str, Any]:
        return {"ok": True, "engines": music.known(ENGINES)}

    @app.post("/engine")
    def use(body: EngineInput) -> dict[str, Any]:
        return music.use(body.engine)

    @app.post("/room")
    def room(body: RoomInput) -> dict[str, Any]:
        return {"ok": True, **music.room(**body.model_dump())}

    @app.post("/load")
    def load(body: LoadInput) -> dict[str, Any]:
        return music.load(body.turn, body.seconds, teaching=body.teaching)

    @app.post("/leave")
    def leave(body: LeaveInput) -> dict[str, Any]:
        return {"ok": True, **music.leave(body.when, body.by)}

    def start(body: RunInput, *, analyze: bool) -> RunStatus:
        if (body.run.operation == "analyze") is not analyze:
            raise HTTPException(status_code=400)
        try:
            return music.start(body.turn, body.run, engine=body.engine)
        except NotReady as exc:
            raise HTTPException(status_code=409) from exc

    @app.post("/generate")
    def generate(body: RunInput) -> RunStatus:
        return start(body, analyze=False)

    @app.post("/analyze")
    def analyze(body: RunInput) -> RunStatus:
        return start(body, analyze=True)

    @app.post("/teach")
    def teach(body: TeachInput) -> RunStatus:
        try:
            return music.teach(body.turn, body.run, engine=body.engine)
        except NotReady as exc:
            raise HTTPException(status_code=409) from exc

    @app.post("/sing")
    def sing(body: SingInput) -> dict[str, Any]:
        return singing.sing(body.key, body.shift)

    @app.post("/singer")
    def singer(body: SingerInput) -> dict[str, Any]:
        return singing.want(body.loaded)

    @app.put("/styles/{style_id}")
    async def put_style(style_id: str, request: Request) -> dict[str, Any]:
        spool = None
        try:
            spool = music.styles.spool(style_id)
            with spool.open("wb") as out:
                async for piece in request.stream():
                    await run_in_threadpool(out.write, piece)
            await run_in_threadpool(music.styles.put, style_id, spool)
        finally:
            if spool is not None:
                spool.unlink(missing_ok=True)
        return {"ok": True}

    @app.get("/styles/{style_id}")
    def has_style(style_id: str) -> dict[str, Any]:
        return {"ok": True, "here": music.styles.has(style_id)}

    @app.delete("/styles/{style_id}")
    def forget_style(style_id: str) -> dict[str, Any]:
        music.styles.forget(style_id)
        return {"ok": True}

    @app.put("/runs/{key:path}/songs/{number}")
    async def put_song(key: str, number: int, request: Request) -> dict[str, Any]:
        if not 1 <= number <= 100:
            raise HTTPException(status_code=400)
        await run_in_threadpool(music.runs.put_song, key, number, await _sound(request))
        return {"ok": True}

    @app.get("/runs/{key:path}/style")
    def learnt_style(key: str) -> FileResponse:
        if music.status(key).state != "done" or not music.runs.style(key).is_file():
            raise HTTPException(status_code=404)
        return FileResponse(music.runs.style(key), media_type="application/zip")

    @app.put("/runs/{key:path}/source")
    async def put_source(key: str, request: Request) -> dict[str, Any]:
        await run_in_threadpool(music.runs.put_source, key, await _sound(request))
        return {"ok": True}

    @app.put("/runs/{key:path}/reference")
    async def put_reference(key: str, request: Request) -> dict[str, Any]:
        await run_in_threadpool(music.runs.put_reference, key, await _sound(request))
        return {"ok": True}

    @app.get("/runs/{key:path}/audio")
    def audio(key: str) -> FileResponse:
        if music.status(key).state != "done" or not music.runs.sound(key).is_file():
            raise HTTPException(status_code=404)
        return FileResponse(music.runs.sound(key), media_type="audio/flac")

    @app.delete("/runs/{key:path}/audio")
    def collected(key: str) -> dict[str, Any]:
        music.runs.collected(key)
        return {"ok": True}

    @app.get("/runs/{key:path}")
    def run(key: str) -> RunStatus:
        return music.status(key)

    @app.delete("/runs/{key:path}")
    def cancel(key: str) -> dict[str, Any]:
        singing.cancel(key)
        music.cancel(key)
        return {"ok": True}

    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(create_app(), host=bind_host(), port=env_int("OMNIX_MUSIC_PORT", 5601, minimum=1, maximum=65_535),
                log_level="info")


if __name__ == "__main__":
    main()
