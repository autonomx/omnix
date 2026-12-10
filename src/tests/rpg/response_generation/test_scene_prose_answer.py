"""A person's answer as one scene, every quote theirs (docs/rpg/design/scene-prose.md, 2): the canonical block, its
three readers (the projection, the renderer, the voice), what the turn stores and what a reload shows."""
from __future__ import annotations

from app.apps.rpg.narration.narrative_engine import (
    BeatKind,
    BeatPurpose,
    CanonicalNarrativeRenderer,
    CanonicalNarrativeResponse,
    DeliveryMetadata,
    DeliveryMode,
    GenerationMetadata,
    NarrativeBlock,
    ValidationReport,
    legacy_response_projection,
    tts_projection,
)
from app.apps.rpg.narration.narrative_engine.projections import scene_metadata, scene_visible_response

SCENE = 'Static tilts the licence to the lamp. "Bad frame," he says, "see Pike." He waits.'
WORDS = "Bad frame, see Pike."


def _response(*blocks: NarrativeBlock) -> CanonicalNarrativeResponse:
    return CanonicalNarrativeResponse(
        response_id="response:scene", request_id="request:scene", turn_id="turn:scene", campaign_id="campaign:scene",
        revision=1, blocks=tuple(blocks), evidence_used=(), validation=ValidationReport(passed=True),
        generation=GenerationMetadata(source="fixture", beat_count=len(blocks)),
        delivery=DeliveryMetadata(mode=DeliveryMode.BLOCKING),
    ).with_content_hash()


def _answer(sequence: int = 0, text: str = SCENE) -> NarrativeBlock:
    return NarrativeBlock(block_id=f"block:answer:{sequence}", beat_id=f"beat:answer:{sequence}", sequence=sequence,
                          kind=BeatKind.DIALOGUE, purpose=BeatPurpose.DIRECT_ANSWER, speaker_id="npc:static",
                          text=text, metadata=scene_metadata(text, "npc:static", WORDS))


def _quoted(text: str, spans: list[dict]) -> list[tuple[str, str]]:
    return [(span["speaker_id"], text[span["start"]:span["end"]]) for span in spans]


def test_the_scene_is_the_narration_its_quotes_marked_and_its_words_a_message_inside_it() -> None:
    projected = legacy_response_projection(_response(_answer()))
    visible = projected["visible_response"]
    assert projected["narration"] == visible["narration"] == SCENE
    assert _quoted(SCENE, visible["voices"]["narration"]) == [("npc:static", '"Bad frame,"'),
                                                             ("npc:static", '"see Pike."')]
    (message,) = visible["messages"]
    assert message["kind"] == "npc_dialogue" and message["in_scene"] is True and message["text"] == WORDS
    assert projected["npc"] == {"speaker": "npc:static", "line": WORDS}
    # The journal and the recap read the scene as written, never wrapped in quotation marks as a whole.
    assert CanonicalNarrativeRenderer().render(_response(_answer())).text == SCENE


def test_spans_shift_with_the_narration_before_them() -> None:
    before = NarrativeBlock(block_id="block:look", beat_id="beat:look", sequence=0, kind=BeatKind.NARRATION,
                            purpose=BeatPurpose.SCENE_ESTABLISHMENT, text="  Rain on the tin roof.  ")
    padded = "  " + SCENE + " "
    visible = legacy_response_projection(_response(before, _answer(1, padded)))["visible_response"]
    assert visible["narration"] == "Rain on the tin roof.\n\n" + SCENE
    assert _quoted(visible["narration"], visible["voices"]["narration"]) == [("npc:static", '"Bad frame,"'),
                                                                            ("npc:static", '"see Pike."')]


def test_the_voice_reads_the_quotes_as_the_speaker_and_the_gestures_as_the_narrator() -> None:
    rows = [(row["speaker_id"], row["text"]) for row in tts_projection(_response(_answer()))]
    assert rows == [("narrator", "Static tilts the licence to the lamp."), ("npc:static", '"Bad frame,"'),
                    ("narrator", "he says,"), ("npc:static", '"see Pike."'), ("narrator", "He waits.")]


def test_an_older_answer_and_a_narrators_marked_quote_keep_their_shapes() -> None:
    older = NarrativeBlock(block_id="block:line", beat_id="beat:line", sequence=0, kind=BeatKind.DIALOGUE,
                           purpose=BeatPurpose.DIRECT_ANSWER, speaker_id="npc:static", text="Bad frame.")
    projected = legacy_response_projection(_response(older))
    assert projected["narration"] == "" and "voices" not in projected["visible_response"]
    assert projected["visible_response"]["messages"][0]["kind"] == "npc" and "in_scene" not in (
        projected["visible_response"]["messages"][0])
    assert CanonicalNarrativeRenderer().render(_response(older)).text == "“Bad frame.”"
    # A narrator's block with a quote the writer marked: voiced, and kept for a reload, as its speaker's.
    text = 'Oren looks up. "Close the door." The stove ticks.'
    told = NarrativeBlock(block_id="block:told", beat_id="beat:told", sequence=0, kind=BeatKind.NARRATION,
                          purpose=BeatPurpose.SCENE_ESTABLISHMENT, text=text,
                          metadata={"quotes": [{"speaker_id": "npc:oren", "start": 15, "end": 32}]})
    visible = legacy_response_projection(_response(told))["visible_response"]
    assert _quoted(visible["narration"], visible["voices"]["narration"]) == [("npc:oren", '"Close the door."')]


def test_the_scenes_visible_response_and_what_the_event_stores() -> None:
    from app.apps.rpg.narration.presentation.visible_response import build_visible_response
    from app.apps.rpg.session.interaction_timeline import _bounded_visible_response

    shown = scene_visible_response(SCENE, {"speaker": "Brother Static", "speaker_id": "npc:static", "line": WORDS},
                                   "Your quest moves on.")
    built = build_visible_response({"ok": True, "canonical_visible_response": shown})
    assert built["narration"] == SCENE and built["voices"] == shown["voices"]
    # The words are shown inside the scene, never as a second line; what the exchange led to follows it.
    assert built["plain_text"] == SCENE + "\n\nYour quest moves on."
    assert [message.get("in_scene") for message in built["messages"]] == [True, None]
    stored = _bounded_visible_response(built)
    assert stored["voices"] == shown["voices"] and stored["messages"][0]["in_scene"] is True
    assert "in_scene" not in stored["messages"][1]
    # A span past the stored narration is not kept.
    assert _bounded_visible_response({"narration": "Hi.", "voices": {"narration": [
        {"speaker_id": "npc:static", "start": 0, "end": 40}]}}).get("voices") is None


def test_links_keep_the_spans_a_turn_holds_and_add_the_narrators() -> None:
    from app.apps.rpg.narration.lore_links import note, with_links

    held = {"speaker_id": "npc:static", "start": 37, "end": 49}
    note('<<npc:oren|"Close the door.">>')
    document = {"simulation_state": {"present_npc_state": {"present_npc_ids": ["npc:oren", "npc:static"]}}}
    linked = with_links({"narration": SCENE + ' "Close the door."', "voices": {"narration": [held]}}, document)
    spans = linked["voices"]["narration"]
    assert spans[0] == held and spans[-1]["speaker_id"] == "npc:oren"


def test_the_writers_quote_marks_are_kept_in_the_block_and_checked() -> None:
    from app.apps.rpg.narration.narrative_provider import _unmarked

    raw = {"blocks": [{"beat_id": "b1", "text": ' Oren looks up. <<npc:oren|"Close the [[door|thing:door]].">> ',
                       "claims": []}]}
    (block,) = _unmarked(raw)["blocks"]
    shown = block["text"].strip()
    (mark,) = block["quote_marks"]
    assert mark["speaker_id"] == "npc:oren" and shown[mark["start"]:mark["end"]] == '"Close the door."'
