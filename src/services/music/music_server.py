"""The music service (docs/architecture/OMNIX_MUSIC_STUDIO_ROADMAP.md, section 5).

A small process with no model in it. During a turn on the graphics card it starts the engine as its child, and ends it
to give the memory back. Every route but ``/leave`` answers at once; slow steps are read from ``/health``.

- ``GET /health``: the state, the turn's number, memory, the run being made, which lock file it uses.
- ``POST /turn``: the voice module's swap controller takes the card for music, says it is still there, or gives it back.
- ``POST /room``: whether a song would fit, and what would have to go for it. Changes nothing.
- ``POST /load``: check memory, then load. Only inside a turn.
- ``POST /leave``: anybody who needs the card, ``now`` (answers when the memory is back) or ``after_take``.
- ``POST /generate``, ``POST /analyze``: one run, named by its key; 409 when no engine is loaded in that turn.
- ``PUT /runs/{key}/source``, ``GET /runs/{key}``, ``GET /runs/{key}/audio``, ``DELETE /runs/{key}/audio`` (collected),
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
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config.env import env_int
from app.platform.music.contracts import EngineRun, RunStatus
from app.platform.music.engines import selected_engine
from app.runtime.gpu_lock import LeaveWhen
from app.runtime.net import bind_host
from app.runtime.paths import resources_data_root
from app.security.model_service import ModelServiceMiddleware

from .engine_files import load_options, what_is_missing
from .host import Engine, MusicHost, NotReady, runs_folder
from .needs import free_now, needs_of
from .runs import RunStore

logger = logging.getLogger(__name__)

# Eight minutes of 48 kHz stereo 24-bit sound is 138 MB before compression.
MOST_SOURCE_BYTES = 300 * 1024 * 1024


class TurnInput(BaseModel):
    turn: int = Field(ge=1)
    take: bool
    # Whether the voice engine was unloaded for this turn: the lock is then kept for it when music leaves.
    voice_parked: bool | None = None


class LoadInput(BaseModel):
    turn: int
    seconds: float = Field(gt=0, le=3600)


class RoomInput(BaseModel):
    """What the others hold in GB: the voice engine that is loaded, and image and portrait models that are idle."""

    seconds: float = Field(gt=0, le=3600)
    voice: str = Field(default="", max_length=100)
    voice_gpu: float = Field(default=0.0, ge=0)
    voice_commit: float = Field(default=0.0, ge=0)
    idle_gpu: float = Field(default=0.0, ge=0)


class LeaveInput(BaseModel):
    when: LeaveWhen = "now"
    by: str = Field(default="", max_length=60)


class RunInput(BaseModel):
    turn: int
    run: EngineRun


def default_host() -> MusicHost:
    name = selected_engine().id
    engine = Engine(name, needs_of(name), load_options(name), what_is_missing(name))
    return MusicHost(engine, RunStore(runs_folder(resources_data_root())))


def create_app(host: MusicHost | None = None) -> FastAPI:
    music = host or default_host()

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await run_in_threadpool(music.close)

    app = FastAPI(title="Omnix music", version="1.0.0", lifespan=lifespan)
    app.add_middleware(ModelServiceMiddleware, limit=MOST_SOURCE_BYTES)
    app.state.host = music

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "status": music.state, "memory": free_now().report(), **music.report()}

    @app.post("/turn")
    def turn(body: TurnInput) -> dict[str, Any]:
        return music.take(body.turn, body.voice_parked) if body.take else music.give_back(body.turn)

    @app.post("/room")
    def room(body: RoomInput) -> dict[str, Any]:
        return {"ok": True, **music.room(**body.model_dump())}

    @app.post("/load")
    def load(body: LoadInput) -> dict[str, Any]:
        return music.load(body.turn, body.seconds)

    @app.post("/leave")
    def leave(body: LeaveInput) -> dict[str, Any]:
        return {"ok": True, **music.leave(body.when, body.by)}

    def start(body: RunInput, *, analyze: bool) -> RunStatus:
        if (body.run.operation == "analyze") is not analyze:
            raise HTTPException(status_code=400)
        try:
            return music.start(body.turn, body.run)
        except NotReady as exc:
            raise HTTPException(status_code=409) from exc

    @app.post("/generate")
    def generate(body: RunInput) -> RunStatus:
        return start(body, analyze=False)

    @app.post("/analyze")
    def analyze(body: RunInput) -> RunStatus:
        return start(body, analyze=True)

    @app.put("/runs/{key:path}/source")
    async def put_source(key: str, request: Request) -> dict[str, Any]:
        content = await request.body()
        await run_in_threadpool(music.runs.put_source, key, content)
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
        music.cancel(key)
        return {"ok": True}

    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(create_app(), host=bind_host(), port=env_int("OMNIX_MUSIC_PORT", 5601, minimum=1, maximum=65_535),
                log_level="info")


if __name__ == "__main__":
    main()
