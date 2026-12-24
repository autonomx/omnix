from __future__ import annotations

from app.apps.rpg.narration.narrative_engine import (
    DeterministicBeatPlanner,
    NarrativeBlock,
    NarrativeValidator,
    PresentationProfile,
    TurnPresentationRequest,
    WriterResult,
    write_validate_repair,
)
from tests.support.narrative_evidence_fixtures import bran_fixture_evidence


def _setup():
    request = TurnPresentationRequest(
        request_id="request:validation",
        turn_id="turn:validation",
        campaign_id="campaign:validation",
        player_input="How is the road?",
        actor_ids=("npc:bran",),
        target_actor_id="npc:bran",
        presentation_profile=PresentationProfile.FAST,
        metadata={"response_mode": "dialogue"},
    )
    evidence = bran_fixture_evidence()
    plan = DeterministicBeatPlanner().plan(request, evidence)
    return request, evidence, plan


def _block_from_beat(beat, text: str) -> NarrativeBlock:
    return NarrativeBlock(
        block_id=f"block:{beat.beat_id}",
        beat_id=beat.beat_id,
        sequence=beat.sequence,
        kind=beat.kind,
        purpose=beat.purpose,
        text=text,
        speaker_id=beat.speaker_id,
        evidence_refs=beat.evidence_refs,
        claim_refs=beat.required_claim_refs,
    )


def test_validator_rejects_mixed_script_corruption() -> None:
    request, evidence, plan = _setup()
    blocks = tuple(
        _block_from_beat(beat, "Bran answers with broken text مرحبا." if index == 1 else "Bran pauses.")
        for index, beat in enumerate(plan.beats)
    )
    report = NarrativeValidator().validate(request, plan, evidence, blocks)
    assert report.passed is False
    assert "mixed_script_corruption" in {issue.code for issue in report.issues}


def test_validator_rejects_unplanned_evidence_and_speaker() -> None:
    request, evidence, plan = _setup()
    first, second = plan.beats[:2]
    blocks = (
        _block_from_beat(first, "Bran pauses."),
        NarrativeBlock(
            block_id="block:bad",
            beat_id=second.beat_id,
            sequence=second.sequence,
            kind=second.kind,
            purpose=second.purpose,
            text="The road is open.",
            speaker_id="npc:vexira",
            evidence_refs=("npc:vexira:gm_secret",),
        ),
    )
    report = NarrativeValidator().validate(request, plan, evidence, blocks)
    codes = {issue.code for issue in report.issues}
    assert "speaker_changed" in codes
    assert "invalid_speaker" in codes
    assert "unknown_evidence" in codes


def test_a_quote_marked_to_someone_not_in_the_scene_fails_validation() -> None:
    """scene-prose.md, 2: a writer's marked quote is said by someone the turn's evidence places here, never another."""
    from dataclasses import replace

    request, evidence, plan = _setup()
    here = sorted({ref for record in evidence for ref in record.entity_refs} | set(request.actor_ids))[0]

    def blocks(speaker: str) -> tuple[NarrativeBlock, ...]:
        told = [_block_from_beat(beat, "Bran pauses.") for beat in plan.beats]
        told[0] = replace(told[0], text='He says "Wait."',
                          metadata={"quotes": [{"speaker_id": speaker, "start": 8, "end": 15}]})
        return tuple(told)

    codes = {issue.code for issue in NarrativeValidator().validate(request, plan, evidence, blocks(here)).issues}
    assert "invalid_quote_speaker" not in codes
    codes = {issue.code for issue in NarrativeValidator().validate(request, plan, evidence, blocks("npc:nobody")).issues}
    assert "invalid_quote_speaker" in codes


def test_a_party_member_who_did_not_react_is_never_quoted() -> None:
    """party.md, 8: a member who did not react this turn is described, never quoted."""
    from dataclasses import replace

    request, evidence, plan = _setup()
    told = [_block_from_beat(beat, "Bran pauses.") for beat in plan.beats]
    told[0] = replace(told[0], text='She says "Wait."',
                      metadata={"quotes": [{"speaker_id": "npc:ines", "start": 9, "end": 16}]})
    member_here = replace(request, metadata={**request.metadata, "quote_speakers": ["npc:ines"]})
    codes = {issue.code for issue in NarrativeValidator().validate(member_here, plan, evidence, tuple(told)).issues}
    assert "quiet_member_quoted" not in codes and "invalid_quote_speaker" not in codes
    quiet = replace(member_here, metadata={**member_here.metadata, "quiet_members": ["npc:ines"]})
    codes = {issue.code for issue in NarrativeValidator().validate(quiet, plan, evidence, tuple(told)).issues}
    assert "quiet_member_quoted" in codes
    # The writer is told, outside a person's answer; and the quote filter keeps the mark for the validator to see.
    from app.apps.rpg.narration.narrative_engine.writer import writer_payload
    from app.apps.rpg.narration.narrative_provider import _quotes_by_those_here

    payload = writer_payload(replace(quiet, metadata={**quiet.metadata, "response_mode": "narration"}), plan, evidence)
    assert payload["quiet_members"] == ["npc:ines"]
    assert any("quiet_members" in rule for rule in payload["forbidden_rules"])
    reacting = replace(quiet, metadata={**quiet.metadata, "member_reaction": {"speaker_id": "npc:dace",
                                                                             "reaction": "objects"}})
    assert writer_payload(reacting, plan, evidence)["member_reaction"] == {"speaker_id": "npc:dace",
                                                                          "reaction": "objects"}
    speaking_up = replace(quiet, metadata={**quiet.metadata, "member_reaction": {
        "speaker_id": "npc:dace", "about": "arriving at North Gate, a place they know well"}})
    interjecting = writer_payload(speaking_up, plan, evidence)  # party.md, 8: an interjection, not a reaction
    assert interjecting["member_interjection"] == {"speaker_id": "npc:dace",
                                                   "about": "arriving at North Gate, a place they know well"}
    assert "member_reaction" not in interjecting
    unlisted = replace(quiet, metadata={"quiet_members": ["npc:ines"]})
    kept = _quotes_by_those_here(tuple(told), unlisted, evidence)
    assert kept[0].metadata["quotes"][0]["speaker_id"] == "npc:ines"


def test_mechanical_label_repair_can_be_revalidated() -> None:
    request, evidence, plan = _setup()

    class LabelWriter:
        def write(self, _request, _plan, _evidence):
            blocks = tuple(
                _block_from_beat(beat, f"NPC: grounded {beat.purpose.value} response.")
                for beat in plan.beats
            )
            return WriterResult(blocks=blocks, source="fixture")

    result = write_validate_repair(request, plan, evidence, LabelWriter())
    assert result.validation.passed is True
    assert result.fallback_used is False
    assert result.validation.repair_history
    assert all(not block.text.startswith("NPC:") for block in result.writer_result.blocks)


def test_invalid_provider_output_falls_back_to_deterministic_blocks() -> None:
    request, evidence, plan = _setup()

    class BrokenWriter:
        def write(self, _request, _plan, _evidence):
            raise ValueError("provider output was malformed")

    result = write_validate_repair(request, plan, evidence, BrokenWriter())
    assert result.fallback_used is True
    assert result.validation.passed is True
    assert result.writer_result.source == "deterministic_writer"
    assert len(result.writer_result.blocks) == len(plan.beats)


def test_somebody_who_takes_the_hero_for_another_never_says_their_name() -> None:
    """stealth-and-intrigue.md, 18: the narrator knows both names; a fooled person's words hold only the one."""
    from dataclasses import replace

    from app.apps.rpg.narration.narrative_engine.writer import writer_payload

    request, evidence, plan = _setup()
    guise = {"goes_as": "Tam Reeve, a porter", "hero": "Lonewarrior", "uneasy": [{"npc_id": "npc:ines", "name": "Ines"}],
             "taken_in": [{"npc_id": "npc:bran", "name": "Bran", "take_them_for": "Tam Reeve, a porter"}]}
    worn = replace(request, metadata={**request.metadata, "hero_guise": guise, "response_mode": "narration"})

    def codes(speaker: str, asked: TurnPresentationRequest = worn) -> set[str]:
        told = [_block_from_beat(beat, "Rain falls.") for beat in plan.beats]
        said = '"Lonewarrior!"'
        told[0] = replace(told[0], text=f"One says {said} and turns.",
                          metadata={"quotes": [{"speaker_id": speaker, "start": 9, "end": 9 + len(said)}]})
        return {issue.code for issue in NarrativeValidator().validate(asked, plan, evidence, tuple(told)).issues}

    assert "fooled_names_hero" in codes("npc:bran")
    assert "fooled_names_hero" not in codes("npc:ines")  # who knows may say it
    assert "fooled_names_hero" not in codes("npc:bran", request)
    payload = writer_payload(worn, plan, evidence)
    assert payload["hero_guise"] == {"goes_as": guise["goes_as"], "taken_in": guise["taken_in"]}
    assert payload["uneasy_about_the_hero"] == guise["uneasy"]
    plain = writer_payload(replace(request, metadata={**request.metadata, "response_mode": "narration"}), plan, evidence)
    assert "hero_guise" not in plain and not any("hero_guise" in rule for rule in plain["forbidden_rules"])
