from __future__ import annotations

import pytest

from app.apps.rpg.narration.narrative_engine import (
    DeterministicBeatPlanner,
    DeterministicNarrativeWriter,
    PresentationProfile,
    StructuredNarrativeWriter,
    TurnPresentationRequest,
    writer_payload,
)
from app.apps.rpg.narration.narrative_engine.writer import evidence_handles, parse_structured_blocks
from tests.support.narrative_evidence_fixtures import bran_fixture_evidence


def _request() -> TurnPresentationRequest:
    return TurnPresentationRequest(
        request_id="request:writer",
        turn_id="turn:writer",
        campaign_id="campaign:writer",
        player_input="How is the road?",
        actor_ids=("npc:bran",),
        target_actor_id="npc:bran",
        presentation_profile=PresentationProfile.FAST,
        metadata={"response_mode": "dialogue"},
    )


def test_writer_payload_contains_only_approved_evidence() -> None:
    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    payload = writer_payload(request, plan, evidence)
    approved = {ref for beat in plan.beats for ref in beat.evidence_refs}
    ids = {handle: ref for ref, handle in evidence_handles(plan).items()}
    cited = {row["evidence_id"] for beat in payload["beats"] for row in beat["approved_evidence"]}
    assert cited and all(handle.startswith("E") for handle in cited)  # by handle, not by id (RQ-6.5)
    assert {ids[handle] for handle in cited}.issubset(approved)
    assert "evidence_by_beat" not in payload and "approved_evidence" not in payload  # once, in its beat (RQ-6.5)
    assert payload["player_input"] == request.player_input
    assert payload["beats"][0]["sequence"] == 1


def test_the_writer_is_told_who_the_hero_is_when_the_sheet_says() -> None:
    from dataclasses import replace

    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    assert "hero" not in writer_payload(request, plan, evidence)
    hero = {"name": "Wren", "pronouns": "she/her", "backstory": "A lighthouse keeper's daughter."}
    told = replace(request, metadata={**request.metadata, "hero": hero})
    assert writer_payload(told, plan, evidence)["hero"] == hero


def test_the_writer_is_told_the_stories_the_hero_knows_and_only_when_there_are_any() -> None:
    from dataclasses import replace

    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    plain = writer_payload(request, plan, evidence)
    assert "known_stories" not in plain and not any("known_stories" in rule for rule in plain["forbidden_rules"])
    lines = ['The hero\'s main story "The Long Tithe": Carts vanish on the north road.']
    told = writer_payload(replace(request, metadata={**request.metadata, "known_stories": lines}), plan, evidence)
    assert told["known_stories"] == lines
    assert any("known_stories" in rule and "never state it as a fact" in rule and "in a claim" in rule
               for rule in told["forbidden_rules"])
    assert not any("known_stories" in rule for rule in writer_payload(request, plan, evidence)["forbidden_rules"])
    # A speaker's line is never told the hero's stories: a person knows only their own knowledge.
    speaking = replace(request, metadata={**request.metadata, "known_stories": lines, "dialogue_quality_context": {
        "llm_prose_required": True, "mode": "dialogue", "speaker_id": "npc:bran"}})
    spoken = writer_payload(speaking, plan, evidence)
    assert "dialogue_contract" in spoken and "known_stories" not in spoken
    assert not any("known_stories" in rule for rule in spoken["forbidden_rules"])


def test_the_writer_is_told_the_scene_so_far_and_the_moment_but_a_speakers_line_is_not() -> None:
    """scene-prose.md, 1: continuity and ambient detail are presentation context, never a claim."""
    from dataclasses import replace

    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    plain = writer_payload(request, plan, evidence)
    assert "scene_so_far" not in plain and "moment" not in plain
    assert any("Ambient detail" in rule and "set dressing" in rule and "never handed to the hero" in rule
               and "is a claim" in rule for rule in plain["forbidden_rules"])  # Q-150: scenery, never an item
    assert any("creatures" in rule and "places" in rule and "exits" in rule for rule in plain["forbidden_rules"])
    context = {"scene_so_far": ["The lamps gutter.", "  "], "moment": {"part_of_day": "night", "indoors": True}}
    told = writer_payload(replace(request, metadata={**request.metadata, **context}), plan, evidence)
    assert told["scene_so_far"] == ["The lamps gutter."]
    assert told["moment"] == {"part_of_day": "night", "indoors": True}
    speaking = replace(request, metadata={**request.metadata, **context, "dialogue_quality_context": {
        "llm_prose_required": True, "mode": "dialogue", "speaker_id": "npc:bran"}})
    spoken = writer_payload(speaking, plan, evidence)
    # an answer the writer gives is told the hour and who is who, never what went before: that is the hero's
    assert "dialogue_contract" in spoken and "scene_so_far" not in spoken and spoken["moment"] == told["moment"]


def test_the_writer_is_told_its_limit_as_a_rule_and_to_leave_the_games_numbers_out() -> None:
    """A limit given only as a number was overrun, and the refusal cost the player a second wait."""
    from dataclasses import replace

    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    rules = writer_payload(request, plan, evidence)["forbidden_rules"]
    assert any(f"more than {plan.word_budget[1]} words" in rule for rule in rules)
    assert any("never mention experience" in rule and "damage" in rule and "health" in rule for rule in rules)
    speaking = replace(request, metadata={**request.metadata, "dialogue_quality_context": {
        "llm_prose_required": True, "mode": "dialogue", "speaker_id": "npc:bran"}})
    spoken = writer_payload(speaking, plan, evidence)["forbidden_rules"]
    assert not any("never mention experience" in rule for rule in spoken)  # a person may speak of experience


def test_the_writer_is_told_what_a_creature_is_but_a_speakers_line_is_not() -> None:
    from dataclasses import replace

    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    creatures = [{"name": "Grey Bloom", "what_it_is": "A grey frost of machines.", "kind": "construct"}]
    context = {**request.metadata, "creatures_here": creatures}
    told = writer_payload(replace(request, metadata=context), plan, evidence)
    assert told["creatures_here"] == creatures
    assert any("creatures_here" in rule and "name alone" in rule for rule in told["forbidden_rules"])
    assert "creatures_here" not in writer_payload(request, plan, evidence)
    speaking = {**context, "dialogue_quality_context": {
        "llm_prose_required": True, "mode": "dialogue", "speaker_id": "npc:bran"}}
    assert "creatures_here" not in writer_payload(replace(request, metadata=speaking), plan, evidence)


def test_the_writer_is_told_that_why_a_thing_came_about_is_the_heros_alone() -> None:
    """delayed-consequences.md, 8: no one in the scene says the cause the hero was told."""
    from dataclasses import replace

    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    told = writer_payload(replace(request, metadata={**request.metadata, "hero_knows_why": True}), plan, evidence)
    assert any("known to the hero alone" in rule for rule in told["forbidden_rules"])
    plain = writer_payload(request, plan, evidence)
    assert not any("known to the hero alone" in rule for rule in plain["forbidden_rules"])


def test_the_narrator_prompt_carries_the_craft_and_keeps_its_bounds() -> None:
    """Prompt v9 (scene-prose.md, 1): continuity, gestures that change nothing, the committed outcome as it is, an
    open moment from the scene, ambient detail that is never a claim, scene_so_far as material."""
    from app.apps.rpg.narration.narrative_provider import _PROMPT_1

    text = _PROMPT_1.text
    assert _PROMPT_1.version == "16"
    for phrase in ("scene_so_far", "never by naming it", "only when the evidence holds it",
                   "never softened into another", "already in the scene", "never on a sound, creature or stranger",
                   "neither is ever a claim", "ordinary set dressing", "never handed to the hero",
                   "Lore (names, history, what is said of a place) is never ambient",
                   "treat it the same way, and never as a fact of this turn", "never choose for the player"):
        assert phrase in text, phrase


def test_the_planner_ends_on_a_moment_from_the_scene_not_a_menu() -> None:
    from app.apps.rpg.narration.narrative_engine import BeatPurpose

    request = TurnPresentationRequest(
        request_id="request:hook", turn_id="turn:hook", campaign_id="campaign:hook",
        player_input="I look around.", presentation_profile=PresentationProfile.IMMERSIVE,
        authoritative_outcome={"response_mode": "action", "mechanic_resolved": True},
        metadata={"response_mode": "action"},
    )
    plan = DeterministicBeatPlanner().plan(request, bran_fixture_evidence())
    hooks = [beat for beat in plan.beats if beat.purpose is BeatPurpose.OFFERED_CHOICE]
    assert hooks and "open moment" in hooks[0].instructions and "never something new" in hooks[0].instructions
    assert "Offer a grounded next option" not in " ".join(beat.instructions for beat in plan.beats)


def test_a_claim_citing_a_handle_cites_its_evidence() -> None:
    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    beat = plan.beats[0]
    handle = evidence_handles(plan)[beat.evidence_refs[0]]
    row = {"beat_id": beat.beat_id, "sequence": beat.sequence, "kind": beat.kind.value, "purpose": beat.purpose.value,
           "speaker_id": beat.speaker_id, "text": "The road is open.",
           "claims": [{"claim_id": "claim:road", "text": "The road is open.", "authority": "objective_canon",
                       "evidence_refs": [handle]}]}
    rows = [row] + [{"beat_id": other.beat_id, "sequence": other.sequence, "kind": other.kind.value,
                     "purpose": other.purpose.value, "speaker_id": other.speaker_id, "text": f"Beat {other.sequence}.",
                     "claims": []} for other in plan.beats[1:]]
    blocks = parse_structured_blocks({"blocks": rows}, plan)
    assert blocks[0].claims[0].evidence_refs == (beat.evidence_refs[0],)


def test_structured_writer_maps_exactly_one_block_per_beat() -> None:
    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)

    def generate(payload):
        return {
            "blocks": [
                {
                    "beat_id": beat["beat_id"],
                    "sequence": beat["sequence"],
                    "kind": beat["kind"],
                    "purpose": beat["purpose"],
                    "speaker_id": beat.get("speaker_id"),
                    "text": f"Rendered {beat['purpose']}.",
                }
                for beat in payload["beats"]
            ]
        }

    result = StructuredNarrativeWriter(generate, provider="fixture").write(request, plan, evidence)
    assert len(result.blocks) == len(plan.beats)
    assert [block.sequence for block in result.blocks] == list(range(1, len(result.blocks) + 1))
    assert result.source == "structured_provider"


def test_structured_writer_rejects_extra_or_changed_beats() -> None:
    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)

    def generate(_payload):
        return {
            "blocks": [
                {
                    "beat_id": plan.beats[0].beat_id,
                    "sequence": 99,
                    "kind": plan.beats[0].kind.value,
                    "purpose": plan.beats[0].purpose.value,
                    "speaker_id": plan.beats[0].speaker_id,
                    "text": "Changed order.",
                }
            ]
        }

    with pytest.raises(ValueError):
        StructuredNarrativeWriter(generate).write(request, plan, evidence)


def test_deterministic_writer_produces_canonical_blocks_without_legacy_payloads() -> None:
    request = _request()
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    result = DeterministicNarrativeWriter().write(request, plan, evidence)
    assert len(result.blocks) == len(plan.beats)
    assert result.blocks[0].text.startswith("Bran pauses")
    assert result.blocks[1].speaker_id == "npc:bran"
    assert result.source == "deterministic_writer"


def test_deterministic_writer_fits_long_evidence_into_the_word_budget() -> None:
    """A long lore page or dossier is cut at sentence ends: the fallback never overruns its budget."""
    from dataclasses import replace

    from app.apps.rpg.narration.narrative_engine.validation import NarrativeValidator

    request = _request()
    long_page = " ".join(f"Sentence {index} tells the road's long history in some detail." for index in range(80))
    evidence = tuple(replace(record, content=long_page) for record in bran_fixture_evidence())
    plan = DeterministicBeatPlanner().plan(request, evidence)
    result = DeterministicNarrativeWriter().write(request, plan, evidence)

    assert sum(len(block.text.split()) for block in result.blocks) <= plan.word_budget[1]
    assert all(block.text for block in result.blocks)
    report = NarrativeValidator().validate(request, plan, evidence, result.blocks)
    assert "word_budget_exceeded" not in {issue.code for issue in report.issues}


def test_deterministic_writer_never_has_a_character_recite_their_dossier() -> None:
    from app.apps.rpg.narration.narrative_engine import AuthorityClass, EvidenceRecord, VisibilityClass

    request = _request()
    evidence = (
        EvidenceRecord(
            evidence_id="runtime:npc:bran:profile",
            content="Bran. Keeps the Flagon since the war. Gruff but fair. Speaks in short sentences.",
            authority=AuthorityClass.OBJECTIVE_CANON,
            visibility=VisibilityClass.NARRATOR_ONLY,
            known_by=("npc:bran",),
            entity_refs=("npc:bran",),
        ),
        EvidenceRecord(
            evidence_id="canon:character:bran",
            content="Name: Bran\nRole: innkeeper of the Rusty Flagon",
            authority=AuthorityClass.OBJECTIVE_CANON,
            visibility=VisibilityClass.PUBLIC,
            entity_refs=("npc:bran",),
        ),
    )
    plan = DeterministicBeatPlanner().plan(request, evidence)
    result = DeterministicNarrativeWriter().write(request, plan, evidence)

    spoken = [block.text for block in result.blocks if block.speaker_id]
    assert spoken
    assert not any("Keeps the Flagon" in text or "Name:" in text for text in spoken)


def test_a_dialogue_no_one_here_speaks_is_planned_as_the_action_it_is() -> None:
    """The narration eval (Vesper-9, no model): "what if I punched the union leader?" asks no one present, and a
    dialogue beat with no speaker failed validation (invalid_speaker) instead of telling the turn."""
    from app.apps.rpg.narration.narrative_engine import BeatKind

    request = TurnPresentationRequest(
        request_id="request:nobody", turn_id="turn:nobody", campaign_id="campaign:writer",
        player_input="what if I punched the union leader?", presentation_profile=PresentationProfile.FAST,
        metadata={"response_mode": "dialogue"},
    )
    plan = DeterministicBeatPlanner().plan(request, bran_fixture_evidence())
    assert plan.beats and all(beat.kind is not BeatKind.DIALOGUE for beat in plan.beats)
