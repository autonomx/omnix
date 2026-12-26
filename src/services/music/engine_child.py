"""The process that holds the engine: ``python -m services.music.engine_child <engine>``.

It reads one JSON command a line from its input and answers with JSON lines: ``load``, then ``make`` for each run. The
service ends it to stop a run or to give the memory back, so nothing here has to be able to stop.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, TextIO

from app.platform.music.contracts import EngineRun, RunResult

Progress = Callable[[str, float], None]


class ChildEngine(Protocol):
    """What an engine is inside the child."""

    def load(self, options: dict[str, Any]) -> dict[str, Any]: ...

    def make(self, run: EngineRun, source: Path | None, target: Path, progress: Progress) -> RunResult: ...


class RunFailed(RuntimeError):
    """A run that can't succeed. ``code`` tells the owner's page why."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class FakeChildEngine:
    """Tones, for tests of everything around an engine. The style may name what should go wrong."""

    def load(self, options: dict[str, Any]) -> dict[str, Any]:
        import time

        time.sleep(float(options.get("load_seconds", 0)))
        if options.get("fail_load"):
            raise RunFailed("load_failed", "The test engine was told not to load.")
        self.seconds = float(options.get("make_seconds", 0))
        return {"id": "fake"}

    def make(self, run: EngineRun, source: Path | None, target: Path, progress: Progress) -> RunResult:
        from app.platform.music.fake_engine import slow_make

        if "[test:memory]" in run.style:
            raise RunFailed("out_of_memory", "The song needs more memory than this computer has.")
        if "[test:crash]" in run.style:
            os._exit(3)
        return slow_make(run, source, target, progress, self.seconds)


def engine_named(name: str) -> ChildEngine:
    if name == "fake":
        return FakeChildEngine()
    from services.music.ace_step_engine import AceStepEngine

    return AceStepEngine(name)


def serve(engine: ChildEngine, commands: TextIO, answers: TextIO) -> None:
    def say(event: str, **values: Any) -> None:
        answers.write(json.dumps({"event": event, **values}) + "\n")
        answers.flush()

    for line in commands:
        command = json.loads(line)
        try:
            if command["do"] == "load":
                say("loaded", engine=engine.load(command.get("options") or {}))
            elif command["do"] == "make":
                run = EngineRun.model_validate(command["run"])
                source = Path(command["source"]) if command.get("source") else None
                result = engine.make(run, source, Path(command["target"]),
                                     lambda stage, share: say("progress", stage=stage, progress=share))
                say("done", result=result.model_dump(mode="json"))
        except RunFailed as exc:
            say("failed", code=exc.code, message=str(exc))
        except Exception as exc:  # noqa: BLE001 - the service decides what a failure means
            traceback.print_exc()
            say("failed", code="engine_failed", message=f"The music engine failed ({type(exc).__name__}).")


def main() -> None:
    # Libraries print to standard output; the answers keep a copy of it and everything else goes to the log.
    answers = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    commands = os.fdopen(os.dup(sys.stdin.fileno()), "r", encoding="utf-8")
    serve(engine_named(sys.argv[1]), commands, answers)


if __name__ == "__main__":
    # By its own name, so that an engine's ``RunFailed`` is the class ``serve`` looks for and not a second one.
    from services.music.engine_child import main as main_by_name

    main_by_name()
