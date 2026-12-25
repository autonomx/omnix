"""The runs of the music service on disk: each key once, its state, its source and its finished sound.

A worker that crashed asks again with the same key and finds its run. What nobody collected is dropped after a day.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import threading
import time
from pathlib import Path

from app.platform.music.contracts import EngineRun, RunStatus

logger = logging.getLogger(__name__)

KEEP_SECONDS = 24 * 3600
RESTARTED = "The music service was restarted."


class RunStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self._mutex = threading.RLock()
        self._end_unfinished()

    def _of(self, key: str) -> Path:
        return self.folder / hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]

    def source(self, key: str) -> Path:
        return self._of(key) / "source.flac"

    def sound(self, key: str) -> Path:
        return self._of(key) / "sound.flac"

    def _end_unfinished(self) -> None:
        for folder in self.folder.iterdir():
            try:
                status = RunStatus.model_validate_json((folder / "status.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if status.state == "running":
                self.save(status.model_copy(update={"state": "ended", "message": RESTARTED}))

    def save(self, status: RunStatus) -> RunStatus:
        with self._mutex:
            folder = self._of(status.key)
            folder.mkdir(parents=True, exist_ok=True)
            part = folder / "status.part"
            part.write_text(status.model_dump_json(), encoding="utf-8")
            os.replace(part, folder / "status.json")
            return status

    def status(self, key: str) -> RunStatus:
        with self._mutex:
            try:
                return RunStatus.model_validate_json((self._of(key) / "status.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return RunStatus(key=key, state="missing")

    def begin(self, run: EngineRun) -> RunStatus:
        with self._mutex:
            self.sound(run.key).unlink(missing_ok=True)
            status = self.save(RunStatus(key=run.key, state="running", stage="planning"))
            (self._of(run.key) / "run.json").write_text(json.dumps(run.model_dump(mode="json")), encoding="utf-8")
            return status

    def put_source(self, key: str, content: bytes) -> None:
        with self._mutex:
            if self.status(key).state == "running":
                return
            self._of(key).mkdir(parents=True, exist_ok=True)
            self.source(key).write_bytes(content)

    def collected(self, key: str) -> None:
        """The take is stored: drop the sound and the source, keep the record for the day."""
        with self._mutex:
            if self.status(key).state != "running":
                self.sound(key).unlink(missing_ok=True)
                self.source(key).unlink(missing_ok=True)

    def sweep(self, now: float | None = None) -> int:
        """Drop what is older than a day and isn't being made."""
        limit, dropped = (now or time.time()) - KEEP_SECONDS, 0
        with self._mutex:
            for folder in list(self.folder.iterdir()):
                try:
                    if folder.stat().st_mtime > limit:
                        continue
                    record = folder / "status.json"
                    if record.exists() and json.loads(record.read_text(encoding="utf-8")).get("state") == "running":
                        continue
                    shutil.rmtree(folder)
                    dropped += 1
                except (OSError, ValueError):
                    logger.warning("An old run couldn't be dropped: %s", folder.name, exc_info=True)
        return dropped
