"""The trained styles the music service holds: copies of what the gateway's asset store keeps.

A style is two files, a description and its numbers, and travels as one uncompressed zip. A copy nobody has worn for a
month is dropped; the next take that needs it brings it again.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import threading
import time
import uuid
import zipfile
from pathlib import Path

logger = logging.getLogger(__name__)

STYLE_FILES = ("adapter_config.json", "adapter_model.safetensors")
KEEP_SECONDS = 30 * 24 * 3600
MOST_BYTES = 600 * 1024 * 1024
_ID = re.compile(r"[A-Za-z0-9_-]{1,80}")


class NotAStyle(ValueError):
    """What came isn't a style's file."""


def pack(folder: Path, target: Path) -> None:
    part = target.with_suffix(".part")
    with zipfile.ZipFile(part, "w", zipfile.ZIP_STORED) as archive:
        for name in STYLE_FILES:
            archive.write(folder / name, name)
    os.replace(part, target)


def unpack(style: Path, folder: Path) -> None:
    """Only the two files, by their names, and never more than a style can be."""
    try:
        with zipfile.ZipFile(style) as archive:
            parts = {info.filename: info for info in archive.infolist()}
            if set(parts) != set(STYLE_FILES) or sum(info.file_size for info in parts.values()) > MOST_BYTES:
                raise NotAStyle("This isn't a style's file.")
            folder.mkdir(parents=True)
            for name, info in parts.items():
                with archive.open(info) as packed, (folder / name).open("wb") as out:
                    shutil.copyfileobj(packed, out, 1024 * 1024)
    except zipfile.BadZipFile as exc:
        raise NotAStyle("This isn't a style's file.") from exc


class StyleShelf:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self._mutex = threading.Lock()
        for left in folder.glob("*.new*"):
            shutil.rmtree(left, ignore_errors=True) if left.is_dir() else left.unlink(missing_ok=True)

    def _of(self, style_id: str) -> Path:
        if not _ID.fullmatch(style_id):
            raise NotAStyle("This isn't a style's name.")
        return self.folder / style_id

    def has(self, style_id: str) -> bool:
        return all((self._of(style_id) / name).is_file() for name in STYLE_FILES)

    def spool(self, style_id: str) -> Path:
        """Where a style that is arriving is written first."""
        return self._of(style_id).with_name(f"{style_id}.new-{uuid.uuid4().hex}.zip")

    def put(self, style_id: str, style: Path) -> None:
        folder = self._of(style_id)
        fresh = folder.with_name(f"{style_id}.new-{uuid.uuid4().hex}")
        try:
            unpack(style, fresh)
            with self._mutex:
                if not self.has(style_id):
                    shutil.rmtree(folder, ignore_errors=True)
                    os.replace(fresh, folder)
        finally:
            shutil.rmtree(fresh, ignore_errors=True)

    def worn(self, style_id: str) -> Path:
        """The style's folder for a take that wears it now."""
        folder = self._of(style_id)
        os.utime(folder)
        return folder

    def forget(self, style_id: str) -> None:
        with self._mutex:
            shutil.rmtree(self._of(style_id), ignore_errors=True)

    def sweep(self, now: float | None = None) -> int:
        limit, dropped = (now or time.time()) - KEEP_SECONDS, 0
        for path in list(self.folder.iterdir()):
            try:
                if path.stat().st_mtime > limit:
                    continue
                shutil.rmtree(path) if path.is_dir() else path.unlink()
                dropped += 1
            except OSError:
                logger.warning("An old style couldn't be dropped: %s", path.name, exc_info=True)
        return dropped


__all__ = ["MOST_BYTES", "NotAStyle", "STYLE_FILES", "StyleShelf", "pack", "unpack"]
