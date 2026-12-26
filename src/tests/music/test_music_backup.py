"""What a backup file must be before Omnix believes it. No database: only the file's own checks."""
from __future__ import annotations

import hashlib
import json
import zipfile
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from app.platform.music import backup

SOUND = b"not really sound, but it has a checksum"
NAME = "audio/00001.flac"
NOW = datetime(2026, 12, 25, tzinfo=timezone.utc).isoformat()
RIGHTS = {"id": "r1", "confirmed_by": "owner", "confirmed_at": NOW, "wording": "It is mine", "covers": ["all"]}


def _manifest() -> dict[str, Any]:
    return {
        "format": "omnix-music-backup", "version": 1, "made_at": NOW, "project": "Demo", "rights": [],
        "files": [{"path": NAME, "byte_size": len(SOUND), "sha256": hashlib.sha256(SOUND).hexdigest()}],
        "songs": [{"title": "One", "current_version_id": "v2", "versions": [
            {"id": "v1", "number": 1, "kind": "create", "length_samples": 1000, "created_at": NOW},
            {"id": "v2", "parent_version_id": "v1", "number": 2, "kind": "trim", "length_samples": 900,
             "created_at": NOW, "audio": NAME},
        ]}],
    }


def _file(path: Path, manifest: dict[str, Any], entries: list[tuple[str, bytes]] | None = None) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(backup.MANIFEST, json.dumps(manifest))
        for name, content in [(NAME, SOUND)] if entries is None else entries:
            archive.writestr(name, content)
    return path


def test_a_good_backup_opens_and_unpacks(tmp_path: Path) -> None:
    with backup.Archive(_file(tmp_path / "b.zip", _manifest())) as archive:
        assert archive.backup.project == "Demo"
        archive.unpack(NAME, tmp_path / "out.flac")
    assert (tmp_path / "out.flac").read_bytes() == SOUND


@pytest.mark.parametrize("name", [
    "../evil.flac", "audio/../../evil.flac", "/evil.flac", "C:/evil.flac", "audio\\00002.flac", "audio/00002.exe",
    "Audio/00001.flac", "audio/", "notes.txt",
])
def test_a_file_that_does_not_belong_is_refused(tmp_path: Path, name: str) -> None:
    path = _file(tmp_path / "b.zip", _manifest(), [(NAME, SOUND), (name, b"x")])
    with pytest.raises(backup.BackupProblem):
        backup.Archive(path)
    assert [each.name for each in tmp_path.iterdir()] == ["b.zip"]


@pytest.mark.filterwarnings("ignore:Duplicate name")
def test_the_same_name_twice_is_refused(tmp_path: Path) -> None:
    with pytest.raises(backup.BackupProblem, match="twice"):
        backup.Archive(_file(tmp_path / "b.zip", _manifest(), [(NAME, SOUND), (NAME, SOUND)]))


def test_too_many_files_are_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(backup, "MOST_FILES", 2)
    entries = [(f"audio/{number:05d}.flac", SOUND) for number in range(1, 4)]
    with pytest.raises(backup.BackupProblem, match="too many"):
        backup.Archive(_file(tmp_path / "b.zip", _manifest(), entries))


def test_one_file_or_all_of_them_too_large(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _file(tmp_path / "b.zip", _manifest())
    monkeypatch.setattr(backup, "_MOST_AUDIO_BYTES", 10)
    with pytest.raises(backup.BackupProblem, match="too large"):
        backup.Archive(path)
    monkeypatch.undo()
    monkeypatch.setattr(backup, "MOST_BACKUP_BYTES", 50)
    with pytest.raises(backup.BackupProblem, match="when unpacked"):
        backup.Archive(path)


def test_a_file_larger_than_it_claims_is_given_up(tmp_path: Path) -> None:
    """The table of contents says 39 bytes; the packed content goes on much longer."""
    path = tmp_path / "b.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(backup.MANIFEST, json.dumps(_manifest()))
        archive.writestr(NAME, b"\0" * 5_000_000)
    content = path.read_bytes().replace((5_000_000).to_bytes(4, "little"), len(SOUND).to_bytes(4, "little"))
    path.write_bytes(content)
    with backup.Archive(path) as archive, pytest.raises(backup.BackupProblem):
        archive.unpack(NAME, tmp_path / "out.flac")
    assert (tmp_path / "out.flac").stat().st_size <= len(SOUND)


def test_a_wrong_checksum_is_refused(tmp_path: Path) -> None:
    manifest = _manifest()
    manifest["files"][0]["sha256"] = "0" * 64
    with backup.Archive(_file(tmp_path / "b.zip", manifest)) as archive, \
            pytest.raises(backup.BackupProblem, match="checksum"):
        archive.unpack(NAME, tmp_path / "out.flac")


def test_what_is_no_zip_or_has_no_list(tmp_path: Path) -> None:
    (tmp_path / "text.zip").write_text("hello")
    with pytest.raises(backup.BackupProblem, match="can't be opened"):
        backup.Archive(tmp_path / "text.zip")
    with zipfile.ZipFile(tmp_path / "b.zip", "w") as archive:
        archive.writestr(NAME, SOUND)
    with pytest.raises(backup.BackupProblem, match="missing"):
        backup.Archive(tmp_path / "b.zip")


def _version(index: int, **values: Any) -> Callable[[dict[str, Any]], None]:
    return lambda manifest: manifest["songs"][0]["versions"][index].update(values)


@pytest.mark.parametrize("change", [
    lambda manifest: manifest.update(version=2),
    lambda manifest: manifest.update(surprise=1),
    lambda manifest: manifest.update(files=[]),
    lambda manifest: manifest.update(project="a\0b"),
    lambda manifest: manifest["songs"][0].update(current_version_id="v1"),
    lambda manifest: manifest["songs"][0].update(current_version_id=None),
    _version(1, parent_version_id="v9"),
    _version(1, parent_version_id="v2"),
    _version(1, number=1),
    _version(1, id="v1"),
    _version(1, audio=None),
    _version(1, kind="upload"),
    _version(1, rights_id="r9"),
    _version(1, kind="nonsense"),
    _version(1, length_samples=10 ** 12),
    _version(1, lyrics=[{"id": "l1", "text": "a", "start_sample": 100, "end_sample": 5000}]),
    _version(1, regions=[{"id": "p1", "label": "a", "start_sample": 500, "end_sample": 100}]),
])
def test_songs_that_make_no_sense_are_refused(tmp_path: Path, change: Callable[[dict[str, Any]], None]) -> None:
    manifest = _manifest()
    change(manifest)
    with pytest.raises(backup.BackupProblem):
        backup.Archive(_file(tmp_path / "b.zip", manifest))


def test_a_song_made_from_an_upload_keeps_the_rights_record(tmp_path: Path) -> None:
    manifest = _manifest()
    manifest["rights"] = [RIGHTS]
    manifest["songs"][0]["versions"][0].update(kind="upload", rights_id="r1")
    with pytest.raises(backup.BackupProblem, match="rights"):
        backup.Archive(_file(tmp_path / "b.zip", manifest))
    manifest["songs"][0]["versions"][1]["rights_id"] = "r1"
    with backup.Archive(_file(tmp_path / "c.zip", manifest)) as archive:
        assert archive.backup.rights[0].wording == "It is mine"
