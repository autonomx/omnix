"""Speech after the text: a take that runs on past its last word is generated again.

Qwen3-TTS sometimes speaks the whole passage and then keeps generating a few
seconds of faint noise, clicks or mumbling before it stops on its own, well
inside its token budget, so ``exhausted_speech_budget`` never sees it. In
Volume 23 of a real book 21 of 2,678 takes (0.8%) ran on 2.2 to 7.1 s past
their last transcribed word; normal takes ended within 0.64 s of it.

A take is checked by transcribing it with the STT service that is already
running (timed transcription, word end times). The check is advisory: when the
service cannot answer, or hears no words at all (laughter, a gasp), the take is
kept unchecked. Retrying rather than trimming keeps a misheard take intact.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable

_LOG = logging.getLogger(__name__)

# Audio allowed after the last transcribed word; normal takes measured at most 0.64 s.
TRAILING_LIMIT_SECONDS = 2.0
# Extra takes generated for a run-on take; the one with the shortest tail is kept.
RUN_ON_RETRIES = 2

# After the STT service gives no answer, takes go unchecked this long instead of each waiting on it.
UNAVAILABLE_BACKOFF_SECONDS = 300.0
# How long one take's transcription may take; the first one may load the timed engine.
CHECK_TIMEOUT_SECONDS = 30.0

# A take's seconds of audio after its last word, or None when it could not be checked.
TakeCheck = Callable[[bytes, float, str], "float | None"]

_unavailable_until = 0.0


def run_on(tail_seconds: float | None) -> bool:
    return tail_seconds is not None and tail_seconds > TRAILING_LIMIT_SECONDS


def speech_tail_seconds(audio: bytes, duration: float, language: str) -> float | None:
    """Seconds of ``audio`` (a WAV take of ``duration`` s) after its last transcribed word.

    None when the running STT service gives no timed transcript or hears no words.
    """
    global _unavailable_until
    from app.platform.voice.contracts import running_service_timed_transcript

    if time.monotonic() < _unavailable_until:
        return None
    document = running_service_timed_transcript(audio, "take.wav", language=language,
                                                timeout=CHECK_TIMEOUT_SECONDS)
    if document is None:
        _unavailable_until = time.monotonic() + UNAVAILABLE_BACKOFF_SECONDS
        _LOG.info("no timed transcript from the STT service; takes go unchecked for %.0f s",
                  UNAVAILABLE_BACKOFF_SECONDS)
        return None
    ends = [word.end for segment in document.segments for word in segment.words]
    ends += [segment.end for segment in document.segments if not segment.words and segment.text.strip()]
    if not ends:
        return None
    return round(max(0.0, duration - max(ends)), 3)
