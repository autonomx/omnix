from __future__ import annotations

from app.apps.rpg.narration.narrative_engine import (
    AuthorityClass,
    BeatKind,
    BeatPurpose,
    CanonicalNarrativeResponse,
    ClaimAssertion,
    DeliveryMetadata,
    DeliveryMode,
    EvidenceRecord,
    GenerationMetadata,
    NarrativeBeat,
    NarrativeBlock,
    NarrativePlan,
    NarrativeValidator,
    PresentationProfile,
    TurnPresentationRequest,
    ValidationReport,
    VisibilityClass,
    canonical_response_from_dict,
)
from app.apps.rpg.narration.narrative_engine.validation import write_validate_repair
from app.apps.rpg.narration.narrative_engine.writer import WriterResult


class _Writer:
    def __init__(self, block: NarrativeBlock) -> None:
        self.block = block

    def write(self, request, plan, evidence) -> WriterResult:
        return WriterResult(
            blocks=(self.block,),
            source="structured_provider",
            provider="fixture",
            model="claim-test",
        )


def _request(
    *,
    claim_id: str | None = None,
    ledger: dict | None = None,
) -> TurnPresentationRequest:
    refs = (claim_id,) if claim_id else ()
    return TurnPresentationRequest(
        request_id="request:phase27",
        turn_id="turn:phase27",
        campaign_id="campaign:phase27",
        player_input="What is true here?",
        actor_ids=("npc:bran",),
        target_actor_id="npc:bran",
        authoritative_outcome={
            "allowed_claim_refs": list(refs),
            "claim_ledger": ledger or {},
        },
        metadata={"response_mode": "dialogue"},
    )


def _plan(claim_id: str | None = None) -> NarrativePlan:
    refs = (claim_id,) if claim_id else ()
    return NarrativePlan(
        request_id="request:phase27",
        mode="dialogue",
        profile=PresentationProfile.IMMERSIVE,
        word_budget=(1, 80),
        beats=(
            NarrativeBeat(
                beat_id="beat:answer",
                sequence=1,
                kind=BeatKind.DIALOGUE,
                purpose=BeatPurpose.DIRECT_ANSWER,
                speaker_id="npc:bran",
                evidence_refs=("evidence:road",),
                required_claim_refs=refs,
                metadata={"evidence_scope": "speaker"},
            ),
        ),
        must_answer="Answer directly.",
        metadata={},
    )


def _evidence(authority: AuthorityClass = AuthorityClass.OBJECTIVE_CANON) -> tuple[EvidenceRecord, ...]:
    return (
        EvidenceRecord(
            evidence_id="evidence:road",
            content="The east road is muddy but passable.",
            authority=authority,
            visibility=VisibilityClass.PUBLIC,
            entity_refs=("location:east_road", "npc:bran"),
        ),
    )


def _block(
    text: str,
    *,
    claim: ClaimAssertion | None = None,
    claim_ref: str | None = None,
) -> NarrativeBlock:
    return NarrativeBlock(
        block_id="block:answer",
        beat_id="beat:answer",
        sequence=1,
        kind=BeatKind.DIALOGUE,
        purpose=BeatPurpose.DIRECT_ANSWER,
        text=text,
        speaker_id="npc:bran",
        evidence_refs=("evidence:road",),
        claim_refs=(claim_ref,) if claim_ref else (),
        claims=(claim,) if claim else (),
        metadata={
            "writer_contract": "structured_v3",
            "claim_source": "provider" if claim else "pending_inference",
            "evidence_scope": "speaker",
        },
    )


def _validate(
    block: NarrativeBlock,
    *,
    request: TurnPresentationRequest | None = None,
    plan: NarrativePlan | None = None,
    evidence: tuple[EvidenceRecord, ...] | None = None,
):
    return NarrativeValidator().validate(
        request or _request(),
        plan or _plan(),
        evidence or _evidence(),
        (block,),
    )


def test_supported_explicit_claim_passes_semantic_grounding() -> None:
    claim = ClaimAssertion(
        claim_id="claim:road",
        text="The east road is muddy but passable.",
        authority=AuthorityClass.OBJECTIVE_CANON,
        evidence_refs=("evidence:road",),
        scope="speaker",
    )
    result = write_validate_repair(
        _request(),
        _plan(),
        _evidence(),
        _Writer(_block(claim.text, claim=claim)),
    )
    assert result.validation.passed is True, result.validation.as_dict()
    assert result.validation.metadata["semantic_grounding_passed"] is True
    assert result.validation.metadata["explicit_claim_count"] == 1


def test_unsupported_factual_claim_is_rejected_before_fallback() -> None:
    claim = ClaimAssertion(
        claim_id="claim:bridge",
        text="The stone bridge has collapsed into the river.",
        authority=AuthorityClass.OBJECTIVE_CANON,
        evidence_refs=("evidence:road",),
        scope="speaker",
    )
    report = _validate(_block(claim.text, claim=claim))
    assert report.passed is False
    assert any(
        issue.code == "unsupported_claim_text"
        for issue in report.issues
    )


def test_npc_belief_cannot_validate_as_objective_canon() -> None:
    claim = ClaimAssertion(
        claim_id="claim:belief",
        text="The east road is muddy but passable.",
        authority=AuthorityClass.OBJECTIVE_CANON,
        evidence_refs=("evidence:road",),
        scope="speaker",
    )
    report = _validate(
        _block(claim.text, claim=claim),
        evidence=_evidence(AuthorityClass.NPC_BELIEF),
    )
    assert report.passed is False
    assert any(
        issue.code == "claim_authority_unsupported"
        for issue in report.issues
    )


def test_authoritative_state_claim_must_match_ledger_value() -> None:
    claim_id = "currency.gold"
    ledger = {
        claim_id: {
            "text": "The player now has twelve gold.",
            "authority": "confirmed_turn",
            "scope": "speaker",
            "subject_id": "player",
            "predicate": "gold_balance",
            "value": 12,
        }
    }
    claim = ClaimAssertion(
        claim_id=claim_id,
        text="The east road is muddy but passable.",
        authority=AuthorityClass.CONFIRMED_TURN,
        evidence_refs=("evidence:road",),
        scope="speaker",
        subject_id="player",
        predicate="gold_balance",
        value=99,
    )
    request = _request(claim_id=claim_id, ledger=ledger)
    plan = _plan(claim_id)
    report = _validate(
        _block(claim.text, claim=claim, claim_ref=claim_id),
        request=request,
        plan=plan,
        evidence=_evidence(AuthorityClass.CONFIRMED_TURN),
    )
    assert report.passed is False
    assert any(
        issue.code == "authoritative_claim_mismatch"
        for issue in report.issues
    )


def test_inferred_claims_are_attached_to_compatibility_output() -> None:
    result = write_validate_repair(
        _request(),
        _plan(),
        _evidence(),
        _Writer(_block("The east road is muddy but passable.")),
    )
    assert result.validation.passed is True, result.validation.as_dict()
    assert len(result.writer_result.blocks[0].claims) == 1
    assert result.writer_result.blocks[0].metadata["claim_source"] == "inferred"


def test_claim_ledger_survives_serialization_and_semantic_hash_roundtrip() -> None:
    claim = ClaimAssertion(
        claim_id="claim:road",
        text="The east road is muddy but passable.",
        authority=AuthorityClass.OBJECTIVE_CANON,
        evidence_refs=("evidence:road",),
        scope="speaker",
        subject_id="location:east_road",
        predicate="condition",
        value="muddy_but_passable",
    )
    response = CanonicalNarrativeResponse(
        response_id="response:phase27",
        request_id="request:phase27",
        turn_id="turn:phase27",
        campaign_id="campaign:phase27",
        revision=1,
        blocks=(_block(claim.text, claim=claim),),
        evidence_used=("evidence:road",),
        validation=ValidationReport(passed=True),
        generation=GenerationMetadata(source="fixture"),
        delivery=DeliveryMetadata(mode=DeliveryMode.BLOCKING),
    ).with_content_hash()
    restored = canonical_response_from_dict(response.as_dict())
    assert restored.content_hash == response.content_hash
    assert restored.blocks[0].claims == (claim,)


class _FailingWriter:
    def write(self, request, plan, evidence) -> WriterResult:
        raise TimeoutError("provider timed out")


def test_required_provider_prose_that_fails_validation_publishes_marked_fallback() -> None:
    # A turn needing model prose no longer fails after its state is committed (owner, 2026-10-05).
    unsupported = ClaimAssertion(
        claim_id="claim:bridge",
        text="The stone bridge has collapsed into the river.",
        authority=AuthorityClass.OBJECTIVE_CANON,
        evidence_refs=("evidence:road",),
        scope="speaker",
    )
    for writer, reason in (
        (_Writer(_block(unsupported.text, claim=unsupported)), "provider_validation_failed_after_repair"),
        (_FailingWriter(), "writer_exception:TimeoutError"),
    ):
        result = write_validate_repair(_request(), _plan(), _evidence(), writer, allow_deterministic_fallback=False)

        assert result.validation.passed is True
        assert result.fallback_used is True
        metadata = result.writer_result.raw_metadata
        assert metadata["provider_fallback_reason"] == reason
        assert metadata["provider_required_fallback"] is True


def test_prose_that_fails_the_checks_is_revised_once_with_the_failed_checks() -> None:
    from app.apps.rpg.narration.narrative_engine.writer import writer_payload

    unsupported = ClaimAssertion(
        claim_id="claim:bridge",
        text="The stone bridge has collapsed into the river.",
        authority=AuthorityClass.OBJECTIVE_CANON,
        evidence_refs=("evidence:road",),
        scope="speaker",
    )
    supported = ClaimAssertion(
        claim_id="claim:road",
        text="The east road is muddy but passable.",
        authority=AuthorityClass.OBJECTIVE_CANON,
        evidence_refs=("evidence:road",),
        scope="speaker",
    )

    class _LearningWriter:
        payloads: list = []

        def write(self, request, plan, evidence) -> WriterResult:
            payload = writer_payload(request, plan, evidence)
            self.payloads.append(payload)
            block = _block(supported.text, claim=supported) if "revision_feedback" in payload else _block(
                unsupported.text, claim=unsupported)
            return _Writer(block).write(request, plan, evidence)

    writer = _LearningWriter()
    result = write_validate_repair(_request(), _plan(), _evidence(), writer, allow_deterministic_fallback=False)

    assert result.fallback_used is False and result.validation.passed is True
    assert result.validation.repair_history[0] == "provider_revision_with_feedback"
    assert len(writer.payloads) == 2 and "revision_feedback" not in writer.payloads[0]
    feedback = writer.payloads[1]["revision_feedback"]
    assert [check["code"] for check in feedback["failed_checks"]] == ["unsupported_claim_text"]
    assert "say only what that evidence holds, in your own words" in feedback["instructions"][0]
    assert result.writer_result.raw_metadata["provider_revision_feedback"] == ["unsupported_claim_text"]


def test_a_claim_is_in_its_beats_scope_whatever_the_writer_labels_it() -> None:
    from app.apps.rpg.narration.narrative_engine.writer import parse_structured_blocks

    payload = {"blocks": [{
        "beat_id": "beat:answer", "block_id": "block:answer", "sequence": 1, "kind": "dialogue",
        "purpose": "direct_answer", "speaker_id": "npc:bran", "text": "The east road is muddy but passable.",
        "claims": [{"claim_id": "claim:road", "text": "The east road is muddy but passable.",
                    "authority": "objective_canon", "evidence_refs": ["evidence:road"], "scope": "turn:28"}],
    }]}
    (block,) = parse_structured_blocks(payload, _plan())
    assert [claim.scope for claim in block.claims] == ["speaker"]
    assert _validate(block).passed is True


def test_a_required_claims_subject_predicate_and_value_are_the_ledgers() -> None:
    from app.apps.rpg.narration.narrative_engine.writer import parse_structured_blocks

    claim_id = "currency.gold"
    ledger = {claim_id: {"text": "The player now has twelve gold.", "authority": "confirmed_turn",
                         "subject_id": "player", "predicate": "gold_balance", "value": 12}}
    payload = {"blocks": [{
        "beat_id": "beat:answer", "sequence": 1, "kind": "dialogue", "purpose": "direct_answer",
        "speaker_id": "npc:bran", "text": "The east road is muddy but passable.",
        "claims": [{"claim_id": claim_id, "text": "The east road is muddy but passable.",
                    "authority": "confirmed_turn", "evidence_refs": ["evidence:road"]}],
    }]}
    (block,) = parse_structured_blocks(payload, _plan(claim_id), ledger)
    (claim,) = block.claims
    assert (claim.subject_id, claim.predicate, claim.value) == ("player", "gold_balance", 12)
    report = _validate(block, request=_request(claim_id=claim_id, ledger=ledger), plan=_plan(claim_id),
                       evidence=_evidence(AuthorityClass.CONFIRMED_TURN))
    assert not [issue for issue in report.issues if issue.code == "authoritative_claim_mismatch"]


def test_a_claim_is_matched_by_its_subject_not_its_wording() -> None:
    """Owner decision 2026-12-05 (storytelling.md, 3): the narrator may tell what the evidence holds in any words; a
    claim is held to what its evidence is about."""
    from app.apps.rpg.narration.narrative_engine.claims import _semantic_support

    club = EvidenceRecord(evidence_id="runtime:scene:current", authority=AuthorityClass.SCENE_OBSERVATION,
                          visibility=VisibilityClass.PUBLIC, entity_refs=("location:the_undertone",),
                          content="The Undertone. A nightclub and neutral exchange built around a retired "
                                  "desalination pump's resonant chamber, beneath the Sumps.")
    keeper = EvidenceRecord(evidence_id="npc:static", authority=AuthorityClass.SCENE_OBSERVATION,
                            visibility=VisibilityClass.PUBLIC, entity_refs=("ent:actors:brother-static",),
                            content="Brother Static keeps the bar.")

    def supported(text: str) -> bool:
        claim = ClaimAssertion(claim_id="c1", text=text, authority=AuthorityClass.SCENE_OBSERVATION,
                               evidence_refs=("runtime:scene:current",), scope="narrator")
        return _semantic_support(claim, (club,), (club, keeper))

    assert supported("Bass rolls up through the floor of the Undertone, an old pump hall turned club.")
    assert supported("Music hums through the concrete around you.")  # its one subject: the scene it tells
    assert supported("Below lie the Sumps.")  # a name its evidence mentions
    assert not supported("Brother Static pours you a drink.")  # someone the cited evidence is not about


def test_the_sheets_bookkeeping_is_no_part_of_the_scene() -> None:
    """A skill's full bar was told as the price of what the hero remembered (the Hollowmere playtest)."""
    from app.apps.rpg.narration.narrative_engine.shadow import outcome_to_tell, runtime_evidence

    lines = ["What you know of it comes back to you.", "Your Bindlore practice is full: a point now buys rank 1.",
             "You gain 40 experience."]
    outcome = {"outcome_lines": lines, "summary": " ".join(lines), "outcome": "success"}
    assert outcome_to_tell(outcome) == {"outcome_lines": lines[:1], "summary": lines[0], "outcome": "success"}
    turn = next(row for row in runtime_evidence({"resolved_result": outcome}) if row.evidence_id == "runtime:turn:outcome")
    assert turn.content == lines[0]
    alone = {"outcome_lines": lines[1:2], "summary": lines[1]}  # a turn that is nothing else is still told
    assert outcome_to_tell(alone) == alone


def test_a_step_done_is_told_without_what_it_asked_for() -> None:
    """The narrator took a done step's words for how things still stood: with the sheet in the hero's hand, its keeper
    asked for his price again (the Hollowmere playtest)."""
    from app.apps.rpg.narration.narrative_engine.shadow import outcome_to_tell

    lines = ["Tibb hands the sheet over.", "The Sheet, step done: Tibb will give it over only for a price. Next: Read it at "
             "the ring."]
    told = outcome_to_tell({"outcome_lines": lines, "summary": " ".join(lines)})
    assert told["outcome_lines"] == [lines[0], "The Sheet, a step is done and behind the hero. Next: Read it at the ring."]
    assert "price" not in told["summary"]


def test_what_a_free_act_may_not_come_to_is_a_limit_and_no_part_of_the_tale() -> None:
    """A tale told at the fire ended "your hands are no fuller, and those who listen keep the opinions they came with"
    (the Hollowmere playtest)."""
    from app.apps.rpg.narration.narrative_engine.shadow import outcome_to_tell
    from app.apps.rpg.session.turn.unplayed import FREE_ACTION_TOLD

    line = f'You try it ("I tell a tale"), {FREE_ACTION_TOLD}'
    [told] = outcome_to_tell({"outcome_lines": [line], "summary": line})["outcome_lines"]
    assert told.startswith('You try it ("I tell a tale"), with what is here and what you carry')
    before, limit = told.split("(For the writer alone, a limit to keep to and never to tell of: ")
    assert "comes to hand" not in before and limit.endswith("no one's mind is changed by it.)")


def test_what_the_turn_did_to_someone_is_told_in_any_words() -> None:
    """The outcome's evidence is about those it names: "some of her strength comes back" was refused for "12 health
    comes back to Ines Okoro", and the player waited for a second telling."""
    from app.apps.rpg.narration.narrative_engine.claims import _semantic_support
    from app.apps.rpg.narration.narrative_engine.shadow import runtime_evidence

    people = {"ent:actors:ines-okoro": {"name": "Ines Okoro"}, "ent:actors:brother-static": {"name": "Brother Static"}}
    evidence = runtime_evidence({
        "resolved_result": {"outcome_lines": ["You use Triage, and 12 health comes back to Ines Okoro."]},
        "session": {"simulation_state": {"npc_index": people}, "runtime_state": {
            "current_scene": {"location_name": "Slip Nine", "summary": "A ferry stage."}}}})
    turn = next(row for row in evidence if row.evidence_id == "runtime:turn:outcome")
    assert turn.entity_refs == ("ent:actors:ines-okoro",)
    keeper = EvidenceRecord(evidence_id="npc:static", authority=AuthorityClass.OBJECTIVE_CANON,
                            visibility=VisibilityClass.PUBLIC, entity_refs=("ent:actors:brother-static",),
                            content="Brother Static keeps the bar.")

    def supported(text: str) -> bool:
        claim = ClaimAssertion(claim_id="c1", text=text, authority=AuthorityClass.CONFIRMED_TURN,
                               evidence_refs=(turn.evidence_id,), scope="narrator")
        return _semantic_support(claim, (turn,), (*evidence, keeper))

    assert supported("Ines draws an easier breath as the strain leaves her.")
    assert supported("On the boards of Slip Nine, the pain eases.")  # where the turn happens
    assert not supported("Brother Static mends her.")  # someone the turn is not about



def test_an_outcome_that_names_no_one_is_about_the_hero() -> None:
    """"The hero used Ping this turn." and "The purchase is refused." were refused, twice, for outcomes that name no
    one, and the player read the bare line."""
    from app.apps.rpg.narration.narrative_engine.claims import _semantic_support

    def supported(text: str, outcome: str, authority: AuthorityClass = AuthorityClass.CONFIRMED_TURN) -> bool:
        turn = EvidenceRecord(evidence_id="runtime:turn:outcome", authority=authority,
                              visibility=VisibilityClass.PUBLIC, entity_refs=(), content=outcome)
        nadi = EvidenceRecord(evidence_id="npc:nadi", authority=AuthorityClass.OBJECTIVE_CANON,
                              visibility=VisibilityClass.PUBLIC, entity_refs=("ent:actors:nadi-vale",),
                              content="Nadi Vale takes statements.")
        claim = ClaimAssertion(claim_id="c1", text=text, authority=authority,
                               evidence_refs=(turn.evidence_id,), scope="narrator")
        return _semantic_support(claim, (turn,), (turn, nadi))

    ping, poor = "You use Ping. Nothing is hidden here.", "You cannot afford a plain meal: it costs 6 credits."
    assert supported("The hero used Ping this turn.", ping)
    assert supported("The purchase is refused.", poor) and supported("No meal is served to you.", poor)
    assert not supported("Nadi hands over a sealed drive.", ping)  # someone the turn is not about
    assert not supported("The purchase is refused.", poor, AuthorityClass.RUMOR)  # no outcome: its wording, as before


def test_an_outcome_that_names_several_is_told_in_any_words() -> None:
    """World Forge numbers its ids ("ent:threats:001"): the check looked for the name in the id, found none, and "The
    creature strikes the hero" was refused in all three tellings of a round of a fight."""
    from app.apps.rpg.narration.narrative_engine.claims import _semantic_support

    turn = EvidenceRecord(
        evidence_id="runtime:turn:outcome", authority=AuthorityClass.CONFIRMED_TURN, visibility=VisibilityClass.PUBLIC,
        entity_refs=("ent:actors:005", "ent:threats:001"),
        content="You miss the Pit Sleeper. Ysolde Marr hits the Pit Sleeper for 6. The Pit Sleeper hits you for 9.")
    tam = EvidenceRecord(evidence_id="npc:tam", authority=AuthorityClass.OBJECTIVE_CANON,
                         visibility=VisibilityClass.PUBLIC, entity_refs=("ent:actors:003",),
                         content="She poles a raft.")
    names = {"ent:actors:005": "Ysolde Marr", "ent:threats:001": "Pit Sleeper", "ent:actors:003": "Tam Reed"}

    def supported(text: str, known: dict[str, str]) -> bool:
        claim = ClaimAssertion(claim_id="c1", text=text, authority=AuthorityClass.CONFIRMED_TURN,
                               evidence_refs=(turn.evidence_id,), scope="narrator")
        return _semantic_support(claim, (turn,), (turn, tam), known)

    for telling in ("The hero's pick goes wide of the creature.", "The creature strikes the hero, who reels.",
                    "The creature remains in the pit, still standing its ground."):
        assert supported(telling, names) and supported(telling, {})
    assert not supported("Tam pulls you clear.", names)  # someone the turn is not about, known by the name given


def test_the_evidence_of_a_numbered_world_is_given_its_names() -> None:
    from app.apps.rpg.session.scene_telling import names_of

    simulation = {"world_model": {"npcs": {"ent:actors:005": {"name": "Ysolde Marr"}, "ent:actors:nadi": {"name": "Nadi"}},
                                  "locations": {"ent:places:002": {"name": "The Pit"}}}}
    assert names_of(simulation, ["npc:ent:actors:005", "ent:places:002", "ent:actors:nadi", "ent:actors:009"]) == {
        "npc:ent:actors:005": "Ysolde Marr", "ent:places:002": "The Pit"}


def test_a_block_with_an_empty_quote_mark_is_refused_with_the_reason() -> None:
    from dataclasses import replace

    block = _block("The east road is muddy but passable.")
    assert "empty_quote" not in {issue.code for issue in _validate(block).issues}
    report = _validate(replace(block, metadata={**block.metadata, "empty_quote": True}))
    assert report.passed is False and "empty_quote" in {issue.code for issue in report.issues}


def test_a_name_the_evidence_writes_in_the_possessive_is_named_by_it() -> None:
    """"... behind the cleaners' office of Black Rain Station" was refused, for evidence that says "behind Black Rain
    Station's cleaners' office", and the player waited half a minute for another telling."""
    from app.apps.rpg.narration.narrative_engine.claims import _semantic_support

    def record(ref: str, content: str) -> EvidenceRecord:
        return EvidenceRecord(evidence_id=f"e:{ref}", authority=AuthorityClass.OBJECTIVE_CANON,
                              visibility=VisibilityClass.PUBLIC, entity_refs=(ref,), content=content)

    annex = record("ent:places:lost-property-annex", "A sealed annex behind Black Rain Station's cleaners' office.")
    station = record("ent:places:black-rain-station", "A half-drowned transit station.")
    claim = ClaimAssertion(claim_id="c1", text="The Annex is behind the cleaners' office of Black Rain Station.",
                           authority=AuthorityClass.OBJECTIVE_CANON, evidence_refs=(annex.evidence_id,), scope="narrator")
    assert _semantic_support(claim, (annex,), (annex, station))


def test_a_standing_the_writer_made_up_is_no_reason_to_write_again() -> None:
    from app.apps.rpg.narration.narrative_engine.writer import parse_structured_blocks

    blocks = parse_structured_blocks({"blocks": [{
        "beat_id": "beat:answer", "sequence": 1, "kind": "dialogue", "purpose": "direct_answer", "speaker_id": "npc:bran",
        "text": "The east road is muddy.", "claims": [{"claim_id": "c1", "text": "The east road is muddy.",
                                                       "authority": "member_interjection",
                                                       "evidence_refs": ["evidence:road"]}]}]}, _plan())
    assert blocks[0].claims[0].authority is AuthorityClass.PUBLIC_KNOWLEDGE


def test_a_telling_marked_with_a_speaker_is_still_a_telling() -> None:
    """Every telling of a talk with a surveyor came marked with his id, and each was written a second time."""
    from dataclasses import replace

    import pytest

    from app.apps.rpg.narration.narrative_engine.writer import parse_structured_blocks

    def spoken_by(beat_speaker: str | None, said: str) -> str | None:
        plan = _plan()
        plan = replace(plan, beats=(replace(plan.beats[0], speaker_id=beat_speaker),))
        (block,) = parse_structured_blocks({"blocks": [{
            "beat_id": "beat:answer", "sequence": 1, "kind": "dialogue", "purpose": "direct_answer",
            "speaker_id": said, "text": "The east road is muddy."}]}, plan)
        return block.speaker_id

    assert spoken_by(None, "npc:bran") is None
    with pytest.raises(ValueError, match="speaker changed"):
        spoken_by("npc:bran", "npc:oren")


def test_a_claim_that_cites_a_part_of_the_request_is_held_to_its_beats_evidence() -> None:
    """Two tellings running cited "player_input" and "scene_so_far", and each was written a second time."""
    from app.apps.rpg.narration.narrative_engine.writer import parse_structured_blocks

    def cited(*refs: str) -> tuple[str, ...]:
        plan = _plan()
        blocks = parse_structured_blocks({"blocks": [{
            "beat_id": "beat:answer", "sequence": 1, "kind": "dialogue", "purpose": "direct_answer",
            "speaker_id": "npc:bran", "text": "The east road is muddy.",
            "claims": [{"claim_id": "c1", "text": "The east road is muddy.", "evidence_refs": list(refs)}]}]}, plan)
        return blocks[0].claims[0].evidence_refs

    assert cited("scene_so_far") == cited() == tuple(_plan().beats[0].evidence_refs)
    assert cited("player_input", "evidence:road") == ("evidence:road",)
    assert cited("evidence:made-up") == ("evidence:made-up",)  # still refused by the validator
