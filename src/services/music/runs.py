"""The runs of the music service on disk: each key once, its state, what it needs and what came out of it.

A worker that crashed asks again with the same key and finds its run. What nobody collected is dropped after a day; what
was learnt of a style, which takes long and goes on after a stop, after a week.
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

from app.platform.music.contracts import EngineRun, RunStatus, TeachingRun

logger = logging.getLogger(__name__)

KEEP_SECONDS = 24 * 3600
KEEP_LEARNING_SECONDS = 7 * KEEP_SECONDS
# How the folders begin that an engine works in, beside the run's own files.
SCRATCH = "scratch-"
RESTARTED = "The music service was restarted."


class RunStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self._mutex = threading.RLock()
        # How a run went whose record couldn't be written, so that nobody waits for it until the next restart.
        self._unwritten: dict[str, RunStatus] = {}
        self._end_unfinished()

    def _of(self, key: str) -> Path:
        return self.folder / hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]

    def source(self, key: str) -> Path:
        return self._of(key) / "source.flac"

    def reference(self, key: str) -> Path:
        """The recording a take should sound like."""
        return self._of(key) / "reference.flac"

    def sound(self, key: str) -> Path:
        return self._of(key) / "sound.flac"

    def songs(self, key: str) -> Path:
        """The recordings a style is learnt from, by number."""
        return self._of(key) / "songs"

    def learning(self, key: str) -> Path:
        """What was learnt so far."""
        return self._of(key) / "learning"

    def style(self, key: str) -> Path:
        return self._of(key) / "style.zip"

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
            part = folder / "status.part"
            try:
                folder.mkdir(parents=True, exist_ok=True)
                part.write_text(status.model_dump_json(), encoding="utf-8")
                os.replace(part, folder / "status.json")
            except OSError:
                logger.exception("The record of the run %s can't be written", status.key)
                self._unwritten[status.key] = status
            else:
                self._unwritten.pop(status.key, None)
            return status

    def status(self, key: str) -> RunStatus:
        with self._mutex:
            if key in self._unwritten:
                return self._unwritten[key]
            try:
                return RunStatus.model_validate_json((self._of(key) / "status.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return RunStatus(key=key, state="missing")

    def begin(self, run: EngineRun | TeachingRun) -> RunStatus:
        with self._mutex:
            status = self.open(run.key, "planning")
            (self._of(run.key) / "run.json").write_text(json.dumps(run.model_dump(mode="json")), encoding="utf-8")
            return status

    def open(self, key: str, stage: str) -> RunStatus:
        with self._mutex:
            self.sound(key).unlink(missing_ok=True)
            self.style(key).unlink(missing_ok=True)
            self._drop_scratch(key)
            return self.save(RunStatus(key=key, state="running", stage=stage))

    def put_source(self, key: str, content: bytes) -> None:
        self._put(key, self.source(key), content)

    def put_reference(self, key: str, content: bytes) -> None:
        self._put(key, self.reference(key), content)

    def _put(self, key: str, to: Path, content: bytes) -> None:
        with self._mutex:
            if self.status(key).state == "running":
                return
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes(content)

    def put_song(self, key: str, number: int, content: bytes) -> None:
        self._put(key, self.songs(key) / f"{number:04d}.flac", content)

    def collected(self, key: str) -> None:
        """What came out is stored, or isn't wanted: drop it and what it was made from, keep the record."""
        with self._mutex:
            if self.status(key).state != "running":
                self.sound(key).unlink(missing_ok=True)
                self.source(key).unlink(missing_ok=True)
                self.reference(key).unlink(missing_ok=True)
                self.style(key).unlink(missing_ok=True)
                shutil.rmtree(self.songs(key), ignore_errors=True)
                shutil.rmtree(self.learning(key), ignore_errors=True)
                self._drop_scratch(key)

    def _drop_scratch(self, key: str) -> None:
        """What an engine that was stopped had no time to clear away."""
        for left in self._of(key).glob(f"{SCRATCH}*"):
            shutil.rmtree(left, ignore_errors=True)

    def sweep(self, now: float | None = None) -> int:
        """Drop what is older than a day, or a week for a style, and isn't being made."""
        now, dropped = now or time.time(), 0
        with self._mutex:
            for folder in list(self.folder.iterdir()):
                try:
                    keep = KEEP_LEARNING_SECONDS if (folder / "songs").is_dir() else KEEP_SECONDS
                    if folder.stat().st_mtime > now - keep:
                        continue
                    record = folder / "status.json"
                    if record.exists() and json.loads(record.read_text(encoding="utf-8")).get("state") == "running":
                        continue
                    shutil.rmtree(folder)
                    dropped += 1
                except (OSError, ValueError):
                    logger.warning("An old run couldn't be dropped: %s", folder.name, exc_info=True)
        return dropped
