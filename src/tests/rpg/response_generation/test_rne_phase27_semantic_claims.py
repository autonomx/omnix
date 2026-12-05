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

