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


def test_links_keep_the_spans_a_turn_holds_and_find_noted_quotes_only_when_it_holds_none() -> None:
    from app.apps.rpg.narration.lore_links import note, taken_quotes, with_links

    document = {"simulation_state": {"present_npc_state": {"present_npc_ids": ["npc:mira", "npc:oren"]}}}
    # The hero says the same words first: the span the writer's mark was placed at is the quote, never the hero's.
    text = 'You say "No." Mira frowns. "No."'
    held = {"speaker_id": "npc:mira", "start": 27, "end": 32}
    note('You say "No." Mira frowns. <<npc:mira|"No.">>')
    linked = with_links({"narration": text, "voices": {"narration": [held]}}, document)
    assert linked["voices"]["narration"] == [held] and taken_quotes() == ()
    # An older response holding no spans has its noted quote found by its words.
    note('Oren looks up. <<npc:oren|"Close the door.">>')
    linked = with_links({"narration": 'Oren looks up. "Close the door."'}, document)
    assert linked["voices"]["narration"] == [{"speaker_id": "npc:oren", "start": 15, "end": 32}]


def test_the_writers_quote_marks_are_kept_in_the_block_and_checked() -> None:
    from app.apps.rpg.narration.narrative_provider import _unmarked

    raw = {"blocks": [{"beat_id": "b1", "text": ' Oren looks up. <<npc:oren|"Close the [[door|thing:door]].">> ',
                       "claims": []}]}
    (block,) = _unmarked(raw)["blocks"]
    shown = block["text"].strip()
    (mark,) = block["quote_marks"]
    assert mark["speaker_id"] == "npc:oren" and shown[mark["start"]:mark["end"]] == '"Close the door."'


def test_a_mark_is_placed_by_its_own_position_never_by_the_same_words_said_earlier() -> None:
    from app.apps.rpg.narration.narrative_provider import _unmarked

    raw = {"blocks": [{"beat_id": "b1", "claims": [],
                       "text": 'You say, "No." [[Mira|npc:mira]] shakes her head. <<npc:mira|"No.">>'}]}
    (block,) = _unmarked(raw)["blocks"]
    (mark,) = block["quote_marks"]
    assert block["text"][mark["start"]:mark["end"]] == '"No."' and mark["start"] > block["text"].index('"No."')


def _writer_block(text: str, quotes: list[dict]) -> NarrativeBlock:
    return NarrativeBlock(block_id="block:told", beat_id="beat:told", sequence=0, kind=BeatKind.NARRATION,
                          purpose=BeatPurpose.SCENE_ESTABLISHMENT, text=text, metadata={"quotes": quotes})


def test_a_quote_marked_to_someone_not_here_is_read_by_the_narrator_and_the_turn_goes_on() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.narration.narrative_provider import _quotes_by_those_here

    text = 'You say "Hello." Oren nods. "Come in."'
    hero = {"speaker_id": "hero", "start": 8, "end": 16}
    oren = {"speaker_id": "npc:oren", "start": 28, "end": 37}
    stranger = {"speaker_id": "npc:nobody", "start": 28, "end": 37}
    request = SimpleNamespace(actor_ids=(), target_actor_id="", metadata={"quote_speakers": ["npc:oren"]})
    (kept,) = _quotes_by_those_here((_writer_block(text, [hero, oren]),), request, ())
    assert kept.metadata["quotes"] == [oren]
    (none,) = _quotes_by_those_here((_writer_block(text, [hero, stranger]),), request, ())
    assert "quotes" not in none.metadata


def test_a_repair_finds_each_quote_again_in_the_repaired_text() -> None:
    from app.apps.rpg.narration.narrative_engine.validation import _reanchored

    text = 'Oren looks up.   "Close  the door."  The stove ticks. "Now."'
    block = _writer_block(text, [{"speaker_id": "npc:oren", "start": 17, "end": 35},
                                 {"speaker_id": "npc:oren", "start": 54, "end": 60}])
    assert text[17:35] == '"Close  the door."' and text[54:60] == '"Now."'
    repaired = 'Oren looks up. "Close the door." The stove ticks.'
    (quote,) = _reanchored(block, repaired)["quotes"]  # the second quote was cut by the repair
    assert repaired[quote["start"]:quote["end"]] == '"Close the door."'
    assert "quotes" not in _reanchored(block, "Oren looks up.")
    assert _reanchored(block, text) is block.metadata
    # The same words said earlier in the block are never taken for the quote.
    said = 'You say "No."   Mira frowns. "No."'
    repaired = 'You say "No." Mira frowns. "No."'
    (quote,) = _reanchored(_writer_block(said, [{"speaker_id": "npc:mira", "start": 29, "end": 34}]),
                           repaired)["quotes"]
    assert (quote["start"], quote["end"]) == (27, 32)


def test_a_committed_answer_is_adopted_as_the_event_stored_it() -> None:
    """The talk turn, as ``run.py`` stages it, through the bridge's adoption: the response's visible answer is the one
    the interaction event stored at the commit (same scene, quotes and words), and a reload's projection agrees."""
    from app.apps.rpg.narration.narrative_engine.projections import canonical_consumer_bundle
    from app.apps.rpg.narration.narrative_engine.serialization import canonical_response_from_dict
    from app.apps.rpg.narration.presentation.visible_response import build_visible_response
    from app.apps.rpg.session.interaction_timeline import _bounded_visible_response
    from app.apps.rpg.session.narrative_engine_bridge import canonicalize_direct_dialogue_result

    npc = {"speaker": "Brother Static", "speaker_id": "npc:static", "line": WORDS}
    aftermath = "Your quest moves on."
    result = {
        "ok": True, "interaction_id": "i7", "npc": dict(npc),
        "first_call_semantic_advisory": {
            "source": "compact_grounded_dialogue_v1", "target_id": "npc:static",
            "visible_response": {"scene": SCENE, "npc": dict(npc), "aftermath": aftermath},
            "first_call_grounding_diagnostics": {"provider_called": True},
        },
        "canonical_visible_response": scene_visible_response(SCENE, dict(npc), aftermath),
    }
    stored = _bounded_visible_response(build_visible_response(result))
    adopted = canonicalize_direct_dialogue_result(result, session_id="campaign:scene", player_input="Is it good?")
    visible = adopted["visible_response"]
    assert visible["narration"] == stored["narration"] == SCENE
    assert visible["voices"] == stored["voices"]
    assert visible["plain_text"] == stored["plain_text"] == SCENE + "\n\n" + aftermath
    assert [(message["kind"], message["text"], message.get("in_scene")) for message in visible["messages"]] == [
        (message["kind"], message["text"], message.get("in_scene")) for message in stored["messages"]]
    response = canonical_response_from_dict(adopted["canonical_narrative_response"])
    reloaded = canonical_consumer_bundle(response)
    assert _quoted(SCENE, reloaded["visible_response"]["voices"]["narration"]) == [
        ("npc:static", '"Bad frame,"'), ("npc:static", '"see Pike."')]


def test_a_quote_mark_with_no_words_is_noted_for_the_validator_to_refuse() -> None:
    from app.apps.rpg.narration.narrative_provider import _unmarked

    raw = {"blocks": [{"beat_id": "b1", "claims": [], "text": "In the booth, <<npc:nell|>> is not the one speaking."},
                      {"beat_id": "b2", "claims": [], "text": 'At the bench, <<npc:oren|"">> bends low.'},
                      {"beat_id": "b3", "claims": [], "text": 'Oren looks up. <<npc:oren|"Close the door.">>'}]}
    first, second, third = _unmarked(raw)["blocks"]
    assert first["empty_quote"] is True and second["empty_quote"] is True and "empty_quote" not in third
