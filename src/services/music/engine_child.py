"""The process that holds the engine: ``python -m services.music.engine_child <engine>``.

It reads one JSON command a line from its input and answers with JSON lines: ``load``, then ``make`` for each run; or
``teach`` alone, to learn a style; or ``sing``, to change a song's singer, with ``load`` before it when the singer is to
stay for the songs that follow. The service ends it to stop a run or to give the memory back, so nothing here has to be
able to stop.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, TextIO

from app.platform.music.contracts import EngineRun, RunResult, SingerShift, TeachingRun

from .styles import pack

Progress = Callable[[str, float], None]
# How the engines' libraries say that memory ran out.
NO_MEMORY = re.compile(r"out of memory|insufficient free vram|outofmemory|paging file is too small", re.IGNORECASE)


class ChildEngine(Protocol):
    """What an engine is inside the child."""

    def load(self, options: dict[str, Any]) -> dict[str, Any]: ...

    def make(self, run: EngineRun, source: Path | None, target: Path, progress: Progress,
             style: Path | None = None, reference: Path | None = None) -> RunResult:
        """Make one take. ``style`` is the folder of the trained style it wears, ``reference`` what it sounds like."""
        ...

    def teach(self, options: dict[str, Any], run: TeachingRun, songs: list[Path], work: Path, target: Path,
              progress: Progress) -> dict[str, Any]:
        """Learn a style from recordings and write its two files to ``target``. ``work`` is kept between starts."""
        ...


class RunFailed(RuntimeError):
    """A run that can't succeed. ``code`` tells the owner's page why."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def fresh_folder() -> Path:
    """A folder outside of Omnix's own for what an engine writes for itself, such as logs. The process is ended from
    outside and can't clear it away, so the next one does that, a day later."""
    prefix = "omnix-music-"
    for old in Path(tempfile.gettempdir()).glob(f"{prefix}*"):
        try:
            if old.is_dir() and old.stat().st_mtime < time.time() - 24 * 3600:
                shutil.rmtree(old, ignore_errors=True)
        except OSError:
            continue
    return Path(tempfile.mkdtemp(prefix=prefix))


class FakeChildEngine:
    """Tones, for tests of everything around an engine. The style may name what should go wrong."""

    def load(self, options: dict[str, Any]) -> dict[str, Any]:
        time.sleep(float(options.get("load_seconds", 0)))
        if options.get("fail_load"):
            raise RunFailed("load_failed", "The test engine was told not to load.")
        self.seconds = float(options.get("make_seconds", 0))
        return {"id": "fake"}

    def make(self, run: EngineRun, source: Path | None, target: Path, progress: Progress,
             style: Path | None = None, reference: Path | None = None) -> RunResult:
        from app.platform.music.fake_engine import slow_make

        if "[test:memory]" in run.style:
            raise RunFailed("out_of_memory", "The song needs more memory than this computer has.")
        if "[test:crash]" in run.style:
            os._exit(3)
        result = slow_make(run, source, target, progress, self.seconds)
        if style is not None:
            result.engine["wore"] = json.loads((style / "adapter_config.json").read_text(encoding="utf-8"))["rounds"]
        if reference is not None:
            result.engine["heard"] = reference.stat().st_size
        return result

    def teach(self, options: dict[str, Any], run: TeachingRun, songs: list[Path], work: Path, target: Path,
              progress: Progress) -> dict[str, Any]:
        if any("[test:memory]" in song.caption for song in run.songs):
            raise RunFailed("out_of_memory", "Learning the style needs more memory than this computer has.")
        reached = work / "round"
        done = int(reached.read_text(encoding="utf-8")) if reached.is_file() else 0
        for number in range(done + 1, run.rounds + 1):
            time.sleep(float(options.get("make_seconds", 0)) / run.rounds)
            work.mkdir(parents=True, exist_ok=True)
            reached.write_text(str(number), encoding="utf-8")
            progress("training", number / run.rounds)
        target.mkdir(parents=True, exist_ok=True)
        (target / "adapter_config.json").write_text(json.dumps({"rounds": run.rounds}), encoding="utf-8")
        (target / "adapter_model.safetensors").write_bytes(bytes(sum(path.stat().st_size > 0 for path in songs)))
        return {"id": "fake", "went_on_after": done}

    def sing(self, options: dict[str, Any], song: Path, singer: Path, shift: SingerShift, target: Path,
             progress: Progress) -> dict[str, Any]:
        """The song's own vocal, a little softer."""
        from app.platform.music import audio

        progress("singing", 0.5)
        time.sleep(float(options.get("make_seconds", 0)))
        if options.get("fail"):
            raise RunFailed("singer_too_short", str(options["fail"]))
        audio.write(target, audio.read(song) // 2)
        return {"singer_model": "fake", "semitones": 0 if shift == "auto" else 12, "heard": singer.stat().st_size}


class SingingEngine(Protocol):
    def load(self, options: dict[str, Any]) -> dict[str, Any]: ...

    def sing(self, options: dict[str, Any], song: Path, singer: Path, shift: SingerShift, target: Path,
             progress: Progress) -> dict[str, Any]:
        """Sing the vocal ``song`` in the voice of the vocal ``singer``. ``gain`` in the answer is by how much what was
        written has to be made louder, when it wouldn't have fitted."""
        ...


def engine_named(name: str) -> ChildEngine | SingingEngine:
    if name == "fake":
        return FakeChildEngine()
    if name == "singer":
        from services.music.singer import Singer

        return Singer()
    if name == "ace-music-v1-flash":
        from services.music.ace_music_engine import AceMusicEngine

        return AceMusicEngine(name)
    from services.music.ace_step_engine import AceStepEngine

    return AceStepEngine(name)


def serve(engine: Any, commands: TextIO, answers: TextIO) -> None:
    def say(event: str, **values: Any) -> None:
        answers.write(json.dumps({"event": event, **values}) + "\n")
        answers.flush()

    def tell(stage: str, share: float) -> None:
        say("progress", stage=stage, progress=share)

    for line in commands:
        command = json.loads(line)
        try:
            if command["do"] == "load":
                say("loaded", engine=engine.load(command.get("options") or {}))
            elif command["do"] == "make":
                run = EngineRun.model_validate(command["run"])
                source = Path(command["source"]) if command.get("source") else None
                style = Path(command["style"]) if command.get("style") else None
                reference = Path(command["reference"]) if command.get("reference") else None
                result = engine.make(run, source, Path(command["target"]), tell, style, reference)
                say("done", result=result.model_dump(mode="json"))
            elif command["do"] == "teach":
                work = Path(command["work"])
                made = engine.teach(command.get("options") or {}, TeachingRun.model_validate(command["run"]),
                                    [Path(song) for song in command["songs"]], work, work / "style", tell)
                pack(work / "style", Path(command["target"]))
                say("done", result=RunResult(engine=made).model_dump(mode="json"))
            elif command["do"] == "sing":
                sung = engine.sing(command["options"], Path(command["source"]), Path(command["reference"]),
                                   command["shift"], Path(command["target"]), tell)
                gain = sung.pop("gain", 1.0)
                say("done", result=RunResult(engine=sung, gain=gain).model_dump(mode="json"))
        except RunFailed as exc:
            say("failed", code=exc.code, message=str(exc))
        except Exception as exc:  # noqa: BLE001 - the service decides what a failure means
            traceback.print_exc()
            say("failed", code="engine_failed", message=f"The music engine failed ({type(exc).__name__}).")


def main(arguments: list[str] | None = None) -> None:
    # Libraries print to standard output; the answers keep a copy of it and everything else goes to the log.
    answers = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    commands = os.fdopen(os.dup(sys.stdin.fileno()), "r", encoding="utf-8")
    serve(engine_named((sys.argv[1:] if arguments is None else arguments)[0]), commands, answers)


if __name__ == "__main__":
    # By its own name, so that an engine's ``RunFailed`` is the class ``serve`` looks for and not a second one.
    from services.music.engine_child import main as main_by_name

    main_by_name()
