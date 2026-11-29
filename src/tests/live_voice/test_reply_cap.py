"""A spoken reply ends after two sentences while the screen is shared (2026-11-28). Mocks only: no model is loaded."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from app.platform.live_voice.llm import metrics
from app.platform.live_voice.llm.reply_cap import (
    SCREEN_SHARED_MAX_TOKENS,
    SentenceCap,
    capped_provider_stream,
    screen_reply_cap,
)
from app.platform.live_voice.llm.stream import stream_low_latency_reply
from app.providers import ChatResponse

SCREEN = [{"source_id": "screen", "content": "A cockpit."}]
SPOKEN = {"speech_segment_id": "segment-1"}


def capped(*chunks: str, limit: int = 2) -> str:
    cap = SentenceCap(limit)
    return "".join(cap.take(chunk) for chunk in chunks)


def test_the_cap_keeps_the_first_two_sentences_however_the_text_is_split():
    assert capped("Nice shot! That ship is", " down.", " Now head left.") == "Nice shot! That ship is down."
    assert capped("Nice shot! That ship is down.", " Now head left.") == "Nice shot! That ship is down."
    assert capped("Nice shot!", " Go.") == "Nice shot! Go."  # the stream ends before a third
    assert capped('He said "move." Then', " it blew. Wow.") == 'He said "move." Then it blew.'


def test_a_hesitation_a_number_and_a_request_line_end_no_sentence():
    assert capped("Hmm... that's a big one. Watch out. Behind you.") == "Hmm... that's a big one. Watch out."
    assert capped("Only 3.5 seconds left. Go now. Seriously.") == "Only 3.5 seconds left. Go now."
    assert capped("Let me check. [[lookup: best. build. now]] Okay. Done.") == (
        "Let me check. [[lookup: best. build. now]] Okay."
    )
    assert capped("Two things:\n- shields\n- speed\n- ammo\n") == "Two things:\n- shields\n- speed\n"


def test_a_line_ending_in_a_colon_does_not_end_the_reply_on_it():
    # A real capped reply (2026-11-29) ended on its introduction and never said what it saw.
    assert capped("The screen shows Omnix. Here's what I can see:\n- a chat\n- a call panel\n") == (
        "The screen shows Omnix. Here's what I can see:\n- a chat\n"
    )


def test_a_long_first_sentence_is_the_whole_reply():
    # Owner's game replay (2026-11-28): two long sentences were 32 to 53 words, the second a caption of the screen.
    def worded(*chunks: str) -> str:
        cap = SentenceCap(2, words=20)
        return "".join(cap.take(chunk) for chunk in chunks)

    long = ("That's a killer classic truck, red with chrome details, looks like it's been through some wild rides "
            "but still keeps that vintage charm.")
    assert worded(long, " You're parked at a gas station at sunset.") == long
    assert worded("Nice car!", " Red with chrome, and that sunset behind it makes it look great.", " More.") == (
        "Nice car! Red with chrome, and that sunset behind it makes it look great."
    )
    # A request line's words are not spoken, so they do not count.
    assert worded("Let me check. [[lookup: a b c d e f g h i j k l m n o p q r s t]] Okay.", " Done.") == (
        "Let me check. [[lookup: a b c d e f g h i j k l m n o p q r s t]] Okay."
    )


def test_the_capped_stream_stops_the_provider_and_trims_the_last_chunk():
    consumed: list[str] = []
    closed: list[bool] = []

    def provider():
        try:
            for text in ["Got him.", " Good", " shot. And", " then more.", " And more."]:
                consumed.append(text)
                yield ChatResponse(content=text, model="m")
        finally:
            closed.append(True)

    chunks = list(capped_provider_stream(provider(), 2))

    assert [chunk.content for chunk in chunks] == ["Got him.", " Good", " shot."]
    assert chunks[-1].model == "m"
    assert consumed == ["Got him.", " Good", " shot. And"]
    assert closed == [True]
    assert [chunk.content for chunk in capped_provider_stream(iter([ChatResponse("A. B. C.", "m")]), None)] == [
        "A. B. C."
    ]


def test_only_a_spoken_turn_with_the_screen_shared_is_capped_unless_they_ask_to_have_it_explained():
    def message(content: str, metadata: dict[str, Any] = SPOKEN) -> SimpleNamespace:
        return SimpleNamespace(content=content, metadata=metadata)

    assert screen_reply_cap(message("Did you see that?"), SCREEN) == 2
    assert screen_reply_cap(message("Did you see that?"), []) is None
    assert screen_reply_cap(message("Did you see that?", {}), SCREEN) is None
    assert screen_reply_cap(message("Can you explain the shield gauge?"), SCREEN) is None
    assert screen_reply_cap(message("How do I dock this thing?"), SCREEN) is None
    assert screen_reply_cap(message("Walk me through the menu"), SCREEN) is None


def _store(user: str = "Did you see that?") -> SimpleNamespace:
    rendered = SimpleNamespace(messages=[SimpleNamespace(role="user", content=user, per_turn=False)])
    return SimpleNamespace(
        build_provider_prompt=lambda session, user_message, context_items: (SimpleNamespace(diagnostics={}), rendered),
        _active_memory_metadata=lambda assembly, current_rendered: {},
        _active_history_metadata=lambda assembly: {},
    )


def test_the_reply_heard_and_stored_is_the_capped_one():
    class FakeProvider:
        provider_name = "cerebras"

        def chat_completion(self, **kwargs: Any):
            assert "max_tokens" not in kwargs  # a provider without LM Studio's options keeps its own
            return iter([ChatResponse(content=text, model="m") for text in ["That was close. ", "Your shields ", "dropped. ", "Next time dodge left."]])

    events = list(stream_low_latency_reply(
        _store(), SimpleNamespace(id="chat:test"),
        SimpleNamespace(id="msg:user", content="Did you see that?", metadata=SPOKEN),
        provider_id="llm:cerebras", model_id=None, context_items=SCREEN, provider=FakeProvider(),
    ))

    spoken = "".join(event["text"] for event in events if event["type"] == "text_chunk")
    assert spoken.strip() == "That was close. Your shields dropped."
    assert events[-1]["type"] == "complete"
    assert events[-1]["content"] == "That was close. Your shields dropped."


def test_lmstudio_is_also_asked_for_fewer_tokens(monkeypatch):
    asked: list[dict[str, Any]] = []

    def chat_completion(provider, messages, *, model, stream, kwargs):
        asked.append(kwargs)
        return iter([ChatResponse(content="Got him. Nice. More.", model="m")])

    monkeypatch.setattr(metrics, "_chat_completion", chat_completion)
    user = SimpleNamespace(id="msg:user", content="Did you see that?", metadata=SPOKEN)
    events = list(metrics.stream_lmstudio_reply(
        _store(), SimpleNamespace(id="chat:test"), user, provider_id="lmstudio", model_id=None,
        context_items=SCREEN, provider=SimpleNamespace(),
    ))

    assert asked[0]["max_tokens"] == SCREEN_SHARED_MAX_TOKENS
    assert asked[0]["chat_template_kwargs"] == {"enable_thinking": False}
    assert [event for event in events if event["type"] == "complete"][0]["content"] == "Got him. Nice."

    asked.clear()
    list(metrics.stream_lmstudio_reply(
        _store(), SimpleNamespace(id="chat:test"), user, provider_id="lmstudio", model_id=None,
        context_items=[], provider=SimpleNamespace(),
    ))
    assert "max_tokens" not in asked[0]
