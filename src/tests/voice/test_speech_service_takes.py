"""A sentence the engine rendered as near-silence is made again before it is heard, and never kept (the RPG's and
Storyteller's read-aloud; a campaign lost "That's no answer yet." to 3.6 s of kept silence, 2026-12-20)."""
from __future__ import annotations

import asyncio

from app.platform.voice import speech_service
from app.platform.voice.voice_casting import as_wav, pcm_of

RATE = 24_000
LINE = "That's no answer yet.\""
VOICE = b"\x00\x10" * (RATE // 4)  # a quarter second, loud enough to be speech
QUIET = b"\x10\x00" * (RATE // 4)


class _Cache(dict):
    def put(self, key: str, *, voice_id: str, audio: bytes) -> None:
        self[key] = audio


def _speak(monkeypatch, takes: list[list[bytes]], cache: _Cache, text: str = LINE):
    from app.providers import tts_service

    asked: list[str] = []

    def stream(spoken: str, *, speaker: str, generation: dict):
        asked.append(spoken)
        for piece in takes[min(len(asked), len(takes)) - 1]:
            yield piece, RATE

    monkeypatch.setattr(tts_service, "stream_audio_pcm16", stream)
    response = speech_service.speak_sentence(text, "brother-static", "key", cache, label="test")

    async def body() -> bytes:
        return b"".join([bytes(piece) async for piece in response.body_iterator])

    heard = response.body if hasattr(response, "body") else asyncio.run(body())
    return heard, asked, response.headers["X-Omnix-Speech-Cache"]


def test_a_silent_take_is_replaced_unheard_and_the_spoken_one_kept(monkeypatch) -> None:
    cache = _Cache()
    heard, asked, _ = _speak(monkeypatch, [[QUIET] * 14, [VOICE] * 5], cache)
    assert len(asked) == 2 and heard == VOICE * 5
    assert pcm_of(cache["key"]) == (VOICE * 5, RATE)
    assert _speak(monkeypatch, [[QUIET]], cache) == (VOICE * 5, [], "hit")


def test_silence_kept_before_takes_were_checked_is_made_again(monkeypatch) -> None:
    cache = _Cache(key=as_wav(QUIET * 14, sample_rate=RATE))
    heard, _, source = _speak(monkeypatch, [[VOICE] * 5], cache)
    assert (heard, source) == (VOICE * 5, "miss") and pcm_of(cache["key"])[0] == VOICE * 5


def test_a_line_no_take_speaks_is_not_kept(monkeypatch) -> None:
    cache = _Cache()
    heard, asked, _ = _speak(monkeypatch, [[QUIET] * 8], cache)
    assert len(asked) == 5 and set(heard) == set(QUIET) and not cache


def test_a_line_whose_words_are_lost_part_way_is_said_again_and_not_kept(monkeypatch) -> None:
    cache = _Cache()
    heard, asked, _ = _speak(monkeypatch, [[VOICE] + [QUIET] * 9, [VOICE] * 5], cache)
    assert len(asked) == 2 and heard.endswith(VOICE * 5) and not cache  # it holds the false start too


def test_a_line_with_no_words_is_taken_as_it_is(monkeypatch) -> None:
    cache = _Cache()
    heard, asked, _ = _speak(monkeypatch, [[QUIET]], cache, text="…")
    assert (heard, len(asked)) == (QUIET, 1) and "key" in cache
