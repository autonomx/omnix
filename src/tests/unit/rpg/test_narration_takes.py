"""Another take of a turn's narration: written from the first telling's request and evidence alone, never fallback
prose, never the canonical response (docs/rpg/design/takes-inspector-pacing-settings.md, part 1). What the rows decide
is in ``tests/persistence/test_rpg_narration_takes_integration.py``."""
from __future__ import annotations

import ast
import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.apps.rpg.narration.narration_style import narration_style_scope, styled_profile
from app.apps.rpg.narration.narrative_engine import (
    AuthorityClass,
    EvidenceBroker,
    EvidenceRecord,
    InMemoryEvidenceSource,
    InMemoryNarrativeResponseRepository,
    NarrativeEngineService,
    PresentationProfile,
    SceneChange,
    StructuredNarrativeWriter,
    TurnPresentationRequest,
    VisibilityClass,
    stable_hash,
)
from app.apps.rpg.narration.narrative_engine import service as narrative_service
from app.apps.rpg.narration.narrative_engine.idempotent_service import request_identity_hash
from app.apps.rpg.narration.narrative_engine.serialization import (
    evidence_record_from_dict,
    presentation_request_from_dict,
)
from app.apps.rpg.narration.narrative_engine.validation import NarrativeProviderRequiredError
from app.apps.rpg.session import narration_takes
from app.apps.rpg.session.narration_takes import TakeNotWritten, told_again

APP = Path(__file__).resolve().parents[3] / "app"
EVIDENCE = (
    EvidenceRecord("runtime:turn:outcome", "You look around the mill. The wheel stands still.",
                   AuthorityClass.CONFIRMED_TURN, VisibilityClass.PLAYER_KNOWN, source_revision=3, confidence=1.0),
    EvidenceRecord("npc:miller:secret", "The miller broke the wheel.", AuthorityClass.SECRET_CANON,
                   VisibilityClass.NPC_PRIVATE, known_by=("npc:miller",)),
)


def _request(profile: PresentationProfile = PresentationProfile.IMMERSIVE) -> TurnPresentationRequest:
    return TurnPresentationRequest(
        request_id="action:campaign:1", turn_id="interaction:1", campaign_id="campaign:takes",
        player_input="look around the mill", authoritative_outcome={"response_mode": "action", "roll": {"total": 14}},
        scene_snapshot={"location": "mill"}, scene_changes=(SceneChange("location_changed", "major", ("runtime:turn:outcome",)),),
        presentation_profile=profile,
        metadata={"response_mode": "action", "response_id": "narrative:campaign:1:1", "evidence_limit": 12,
                  "scene_so_far": ["You walked up the road."], "llm_prose_required": False})


def _blocks(payload, words: str) -> dict:
    blocks = []
    for beat in payload["beats"]:
        records = beat.get("approved_evidence") or [{}]
        blocks.append({"beat_id": beat["beat_id"], "sequence": beat["sequence"], "kind": beat["kind"],
                       "purpose": beat["purpose"], "speaker_id": beat.get("speaker_id") or "",
                       "text": f"{words} {records[0].get('content') or 'All is quiet.'}"})
    return {"blocks": blocks}


def _writer(words: str, payloads: list | None = None) -> StructuredNarrativeWriter:
    def write(payload):
        if payloads is not None:
            payloads.append(payload)
        return _blocks(payload, words)

    return StructuredNarrativeWriter(write, provider="scripted", model="scripted")


def _kept(request: TurnPresentationRequest | None = None, default: PresentationProfile = PresentationProfile.IMMERSIVE):
    """The first telling and its kept request, as JSON brought back from the store."""
    request = request or _request()
    first = NarrativeEngineService(
        evidence_broker=EvidenceBroker([InMemoryEvidenceSource(EVIDENCE)]), writer=_writer("First."),
        repository=InMemoryNarrativeResponseRepository()).generate(request)
    evidence = [record.as_dict() for record in first.grants.all_records()]
    kept = {"request": request.as_dict(), "default_profile": default.value, "evidence": evidence,
            "evidence_hash": stable_hash(evidence), "identity_hash": first.response.metadata["request_identity_hash"],
            "linked_entry_ids": []}
    return first, json.loads(json.dumps(kept))


@pytest.fixture
def writer(monkeypatch):
    def install(with_this) -> None:
        monkeypatch.setattr(narrative_service, "_production_writer", lambda: with_this)

    return install


def test_the_request_and_the_evidence_come_back_whole() -> None:
    request = _request()
    again = presentation_request_from_dict(json.loads(json.dumps(request.as_dict())))
    assert again.request_hash == request.request_hash and request_identity_hash(again) == request_identity_hash(request)
    assert again.scene_changes == request.scene_changes and again.presentation_profile is request.presentation_profile
    assert [evidence_record_from_dict(json.loads(json.dumps(record.as_dict()))) for record in EVIDENCE] == list(EVIDENCE)


def test_a_take_is_the_same_turn_from_the_same_evidence_in_other_words(writer) -> None:
    first, kept = _kept()
    payloads: list = []
    writer(_writer("Again.", payloads))
    take = told_again(kept, response_id="take:campaign:interaction:1:2")
    assert take.response_id == "take:campaign:interaction:1:2"
    assert (take.request_id, take.turn_id, take.campaign_id) == (first.response.request_id, first.response.turn_id,
                                                                first.response.campaign_id)
    assert [block.beat_id for block in take.blocks] == [block.beat_id for block in first.response.blocks]
    assert [block.evidence_refs for block in take.blocks] == [block.evidence_refs for block in first.response.blocks]
    assert take.blocks[0].text != first.response.blocks[0].text
    assert narration_takes_certified(take)
    assert "The miller broke the wheel." not in json.dumps(payloads)  # no grant the first telling did not have


def narration_takes_certified(take) -> bool:
    from app.apps.rpg.narration.narrative_engine.certification import certify_narrative_persistence_and_delivery

    return certify_narrative_persistence_and_delivery(take)["passed"] is True


def test_a_request_or_evidence_that_is_not_the_first_tellings_is_refused(writer) -> None:
    _, kept = _kept()
    writer(_writer("Again."))
    other = {**kept, "request": {**kept["request"], "authoritative_outcome": {"roll": {"total": 20}}}}
    with pytest.raises(TakeNotWritten, match="request"):
        told_again(other, response_id="take:2")
    with pytest.raises(TakeNotWritten, match="request"):
        told_again({**kept, "identity_hash": ""}, response_id="take:2")
    lied = [{**kept["evidence"][0], "content": "The wheel turns."}, *kept["evidence"][1:]]
    with pytest.raises(TakeNotWritten, match="evidence"):
        told_again({**kept, "evidence": lied}, response_id="take:2")


@pytest.mark.parametrize("told_in", [PresentationProfile.FAST, PresentationProfile.CINEMATIC])
def test_a_style_is_worn_over_the_modes_own_profile_not_the_first_tellings(writer, told_in) -> None:
    _, kept = _kept(_request(told_in))
    writer(_writer("Again."))
    profiles = {style: told_again(kept, response_id="take:2", style=style).metadata["profile"]
                for style in ("", "brief", "vivid", "immersive")}
    assert profiles == {"": told_in.value, "brief": "fast", "vivid": "immersive", "immersive": "cinematic"}
    with narration_style_scope("brief"):  # the play screen's own style is not the take's, and is not changed by it
        told_again(kept, response_id="take:2", style="immersive")
        assert styled_profile(PresentationProfile.IMMERSIVE) is PresentationProfile.FAST


class _Raises:
    def write(self, request, plan, evidence):
        raise RuntimeError("the storyteller is down")


class _Elsewhere:
    """A writer whose words pass but are not the storyteller's."""

    def write(self, request, plan, evidence):
        return replace(_writer("Again.").write(request, plan, evidence), source="deterministic_writer")


def _invalid() -> StructuredNarrativeWriter:
    def write(payload):
        answer = _blocks(payload, "Again.")
        for block in answer["blocks"]:
            block["claims"] = [{"claim_id": "claim:made-up", "text": "The king is dead.", "scope": "narrator",
                                "authority": "canonical", "evidence_refs": ["no:such:record"]}]
            block["text"] = ""
        return answer

    return StructuredNarrativeWriter(write, provider="scripted", model="scripted")


@pytest.mark.parametrize("failing", [_Raises(), _Elsewhere(), _invalid()], ids=["raises", "elsewhere", "invalid"])
def test_fallback_prose_is_never_a_take(writer, failing) -> None:
    _, kept = _kept()
    writer(failing)
    # The engine itself refuses a writer that is not the storyteller; the take path refuses what it lets through.
    with pytest.raises((TakeNotWritten, NarrativeProviderRequiredError), match="no words of its own|not publishable"):
        told_again(kept, response_id="take:2")


def test_a_take_links_only_what_it_may() -> None:
    from app.apps.rpg.narration.lore_links import linked_entries, links_to, with_links

    from tests.unit.rpg.test_lore_links import LIORA, VILLAGE, _simulation

    document = {"simulation_state": _simulation()}
    visible = {"narration": "Liora Fen waves you toward Starfall Village.", "messages": [{"text": "Liora Fen waits."}]}
    whole = linked_entries(with_links(visible, document)["links"])
    assert whole == [LIORA, VILLAGE]
    only = with_links(visible, document, only={whole[0]})
    assert linked_entries(only["links"]) == [whole[0]] and only["narration"] == visible["narration"]
    assert linked_entries(links_to(whole)) == whole


def test_the_canonical_responses_are_read_by_those_who_must_and_no_one_else() -> None:
    """A turn's words are read through ``narration/chosen_response.py``; these alone read the first telling itself."""
    allowed = {
        "narration/chosen_response.py",
        "narration/narrative_engine/idempotent_service.py",
        "narration/narrative_repository.py",
        "narration/narrative_replay.py",
        "narration/persistence/rpg_narrative_response_repository.py",
        "session/persistence/campaign_transfer.py",
        "session/persistence/rpg_turn_service.py",
    }
    root = APP / "apps" / "rpg"
    readers = set()
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "get_for_turn" not in text and "NarrationTakeRepository" not in text and "narrative_responses" not in text \
                and "build_production_narrative_repository" not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Attribute) and (
                    node.attr in {"get_for_turn", "shown"} or (node.attr in {"get", "list_campaign"} and (
                        isinstance(node.value, ast.Attribute) and node.value.attr == "narrative_responses"))):
                readers.add(path.relative_to(root).as_posix())
    assert readers <= allowed, sorted(readers - allowed)


def test_every_reason_a_take_is_refused_for_is_told_in_words() -> None:
    assert all(text.endswith(".") for text in narration_takes.REFUSED.values())
    assert narration_takes.take_submission_id("interaction:4", 2) == "take:interaction:4:2"


def test_a_takes_stream_ends_with_its_words_or_its_refusal() -> None:
    from app.apps.rpg.foundation import turn_stream

    assert {"take.final", "take.refused"} <= turn_stream.TERMINAL and "take.started" not in turn_stream.TERMINAL
