"""The launcher starts the music service when its environment exists (roadmap section 5)."""
from __future__ import annotations

from pathlib import Path

from app.composition.launcher.runtime_control_app import build_runtime_service_specs
from app.composition.launcher.startup import FIXED_ENVIRONMENT


def test_the_music_service_is_optional_and_starts_only_with_its_environment(monkeypatch, tmp_path: Path) -> None:
    python = tmp_path / "python.exe"
    monkeypatch.setenv("OMNIX_MUSIC_PYTHON", str(python))
    monkeypatch.delenv("OMNIX_MUSIC_ENABLED", raising=False)
    monkeypatch.delenv("OMNIX_MUSIC_URL", raising=False)

    music = {spec.service_id: spec for spec in build_runtime_service_specs()}["music"]
    assert music.optional and not music.startup_critical and music.ports == (5601,)
    assert music.command == [str(python), "-m", "services.music.music_server"]
    assert music.enabled and not music.auto_start  # no environment yet
    assert music.env["OMNIX_MUSIC_URL"] == ""  # so that Omnix says it isn't set up, and offers no song

    python.write_text("")
    music = {spec.service_id: spec for spec in build_runtime_service_specs()}["music"]
    assert music.auto_start and music.env["OMNIX_MUSIC_URL"] == "http://127.0.0.1:5601"


def test_a_music_service_on_another_computer_is_kept_and_none_is_started_here(monkeypatch, tmp_path: Path) -> None:
    python = tmp_path / "python.exe"
    python.write_text("")
    monkeypatch.setenv("OMNIX_MUSIC_PYTHON", str(python))
    monkeypatch.delenv("OMNIX_MUSIC_ENABLED", raising=False)
    monkeypatch.setenv("OMNIX_MUSIC_URL", "http://music.example:5601")
    specs = {spec.service_id: spec for spec in build_runtime_service_specs()}
    assert specs["gateway"].env["OMNIX_MUSIC_URL"] == "http://music.example:5601"
    assert not specs["music"].auto_start
    assert "OMNIX_MUSIC_URL" not in dict(FIXED_ENVIRONMENT)


def test_the_music_service_can_be_switched_off(monkeypatch) -> None:
    monkeypatch.setenv("OMNIX_MUSIC_ENABLED", "0")
    specs = {spec.service_id: spec for spec in build_runtime_service_specs()}
    assert not specs["music"].enabled and not specs["music"].auto_start
    assert specs["gateway"].env["OMNIX_MUSIC_URL"] == ""
