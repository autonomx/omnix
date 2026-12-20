"""Speech nobody asked for is left out rather than load an engine (docs/rpg/design/npc-chatter.md, 7)."""
from __future__ import annotations

import pytest

from app.platform.voice.contracts import speech_ready

READY = {"ok": True, "provider": "faster-qwen3-tts", "swap": {"fence": None}, "model_loaded": True}


@pytest.mark.parametrize(("health", "ready"), [
    (READY, True),
    ({key: value for key, value in READY.items() if key != "model_loaded"}, True),  # a service that doesn't say
    ({**READY, "model_loaded": False}, False),
    ({**READY, "provider": "fish-s2-pro"}, False),  # another engine is loaded: speaking would swap it
    ({**READY, "swap": {"fence": 4}}, False),
    ({"ok": False, "reachable": False}, False),
])
def test_ready_only_when_nothing_has_to_be_loaded(monkeypatch, health, ready):
    monkeypatch.setattr("app.providers.service.selected_tts_provider_id", lambda: "faster-qwen3-tts")
    monkeypatch.setattr("app.providers.tts_http_client.tts_health", lambda timeout: health)
    assert speech_ready() is ready


def test_a_hosted_voice_has_nothing_to_load(monkeypatch):
    monkeypatch.setattr("app.providers.service.selected_tts_provider_id", lambda: "openrouter-tts")
    monkeypatch.setattr("app.providers.tts_http_client.tts_health", lambda timeout: pytest.fail("not asked"))
    assert speech_ready() is True
