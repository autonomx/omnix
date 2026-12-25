"""What the production pipeline reads from a turn, and what it writes of each step."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, Mapping

from .contracts import ResponseMode, coerce_response_mode
from .forward_motion import ForwardMotionPlan, RecoveryHistoryEntry
from .hermes_adapter import HermesRecoveryResult
from .recovery import LocalRecoveryAnalysis
from .retrieval import EvidenceRecord, build_retrieval_sources


def _authoritative_result(
    contract: Mapping[str, Any],
    state: Mapping[str, Any],
) -> dict[str, Any]:
    resolved = _mapping(
        contract.get("resolved_result")
        or contract.get("resolved_action")
        or contract.get("result")
    )
    state_delta = _mapping(contract.get("state_delta") or resolved.get("state_delta"))
    mechanic_resolved = bool(
        contract.get("ok")
        or resolved.get("ok")
        or state_delta
    )
    response_mode = (
        contract.get("response_mode")
        or contract.get("semantic_family")
        or resolved.get("response_mode")
        or resolved.get("semantic_family")
        or contract.get("action_type")
        or resolved.get("action_type")
        or "recovery"
    )
    return {
        **dict(contract),
        **resolved,
        "resolved_result": resolved,
        "state_delta": state_delta,
        "mechanic_resolved": mechanic_resolved,
        "response_mode": str(response_mode),
        "production_rpg_response": True,
        "session_id": state.get("session_id") or contract.get("session_id"),
        "scene_id": state.get("scene_id") or state.get("location_id"),
    }


def _response_mode(result: Mapping[str, Any]) -> ResponseMode:
    if _recovery_needed(result, None):
        return ResponseMode.RECOVERY
    return coerce_response_mode(
        result.get("response_mode")
        or result.get("semantic_family")
        or result.get("action_type"),
        ResponseMode.ACTION,
    )


def _recovery_needed(
    result: Mapping[str, Any],
    mode: ResponseMode | None,
) -> bool:
    if result.get("recovery_needed"):
        return True
    if str(result.get("resolver_status") or "").casefold() in {
        "unresolved",
        "partial",
        "unsupported",
        "unknown",
    }:
        return True
    if mode in {ResponseMode.RECOVERY, ResponseMode.INVESTIGATION}:
        return not bool(result.get("mechanic_resolved"))
    return not bool(result.get("mechanic_resolved"))


def _turn_id(
    contract: Mapping[str, Any],
    state: Mapping[str, Any],
    player_input: str,
) -> str:
    direct = contract.get("turn_id") or state.get("turn_id")
    if direct:
        return str(direct)
    payload = json.dumps(
        [
            state.get("session_id") or "runtime",
            state.get("tick") or state.get("turn_index") or 0,
            player_input,
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"turn:{hashlib.sha256(payload.encode()).hexdigest()[:20]}"


def _provider_policy(
    contract: Mapping[str, Any],
    state: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        **_mapping(state.get("response_profile")),
        **_mapping(contract.get("response_profile")),
        **_mapping(contract.get("provider_policy")),
    }


def _retrieval_sources(
    payload: Mapping[str, Any],
    state: Mapping[str, Any],
) -> dict[str, Iterable[EvidenceRecord | Mapping[str, Any]]]:
    explicit = _mapping(state.get("response_retrieval_sources"))
    if explicit:
        return build_retrieval_sources(
            resolved_turn=_records(explicit.get("resolved_turn")),
            scene=_records(explicit.get("scene")),
            speaker=_records(explicit.get("speaker")),
            party=_records(explicit.get("party")),
            journal=_records(explicit.get("journal")),
            campaign=_records(explicit.get("campaign")),
            lorebook=_records(explicit.get("lorebook")),
            approved_proposals=_records(explicit.get("approved_proposal")),
        )
    rows: dict[str, list[dict[str, Any]]] = {
        "resolved_turn": [],
        "scene": [],
        "speaker": [],
        "party": [],
        "journal": [],
        "campaign": [],
        "lorebook": [],
        "approved_proposal": [],
    }
    narration = str(payload.get("narration") or "").strip()
    if narration:
        rows["resolved_turn"].append(
            {
                "evidence_id": "legacy.visible_narration",
                "content": narration,
                "visibility": "player_visible",
                "confidence": 0.8,
            }
        )
    for source, key in (
        ("scene", "visible_scene_facts"),
        ("speaker", "speaker_knowledge"),
        ("party", "party_knowledge"),
        ("journal", "journal_entries"),
        ("campaign", "campaign_history"),
        ("lorebook", "lorebook"),
    ):
        for index, value in enumerate(_iter_values(state.get(key))):
            if isinstance(value, Mapping):
                row = dict(value)
                row.setdefault("evidence_id", f"{source}.{index}")
                row.setdefault("content", value.get("text") or value.get("summary") or value)
            else:
                row = {"evidence_id": f"{source}.{index}", "content": value}
            rows[source].append(row)
    soft_store = _mapping(state.get("response_soft_truth"))
    for row in soft_store.get("truths", ()):
        if isinstance(row, Mapping) and row.get("visibility") != "hidden":
            rows["approved_proposal"].append(
                {
                    "evidence_id": row.get("truth_ref"),
                    "content": row.get("content"),
                    "visibility": row.get("visibility") or "player_visible",
                    "confidence": row.get("confidence") or 0.5,
                    "metadata": row.get("metadata") or {},
                }
            )
    return build_retrieval_sources(**rows)


def _records(value: Any) -> tuple[Any, ...]:
    return tuple(_iter_values(value))


def _iter_values(value: Any) -> Iterable[Any]:
    if value is None:
        return ()
    if isinstance(value, Mapping):
        return tuple(value.values())
    if isinstance(value, str):
        return (value,)
    try:
        return tuple(value)
    except TypeError:
        return (value,)


def _known_entities(state: Mapping[str, Any]) -> tuple[str, ...]:
    values: list[str] = []
    for source in (
        state.get("npc_index"),
        state.get("entities"),
        state.get("present_npcs"),
    ):
        if isinstance(source, Mapping):
            for key, row in source.items():
                values.append(str(key))
                if isinstance(row, Mapping):
                    values.append(str(row.get("name") or ""))
        else:
            values.extend(str(value) for value in _iter_values(source))
    return tuple(dict.fromkeys(value for value in values if value))


def _known_locations(state: Mapping[str, Any]) -> tuple[str, ...]:
    values: list[str] = []
    for source in (
        state.get("locations"),
        state.get("location_index"),
        state.get("known_locations"),
    ):
        if isinstance(source, Mapping):
            for key, row in source.items():
                values.append(str(key))
                if isinstance(row, Mapping):
                    values.append(str(row.get("name") or ""))
        else:
            values.extend(str(value) for value in _iter_values(source))
    current = state.get("location_id") or state.get("current_location")
    if current:
        values.append(str(current))
    return tuple(dict.fromkeys(value for value in values if value))


def _speaker_id(
    payload: Mapping[str, Any],
    result: Mapping[str, Any],
) -> str:
    npc = _mapping(payload.get("npc"))
    return str(
        npc.get("speaker_id")
        or npc.get("speaker")
        or result.get("speaker_id")
        or result.get("target_id")
        or ""
    )


def _recovery_history(state: Mapping[str, Any]) -> tuple[RecoveryHistoryEntry, ...]:
    rows = []
    for row in state.get("response_recovery_history", ()):
        if not isinstance(row, Mapping):
            continue
        rows.append(
            RecoveryHistoryEntry(
                turn_id=str(row.get("turn_id") or ""),
                strategy=str(row.get("strategy") or ""),
                target=str(row.get("target") or ""),
                produced_progress=bool(row.get("produced_progress")),
            )
        )
    return tuple(rows)


def _hermes_enabled(state: Mapping[str, Any]) -> bool:
    explicit = state.get("hermes_enabled")
    if explicit is not None:
        return bool(explicit)
    try:
        from app.providers.hermes_status import hermes_runtime_config

        return bool(hermes_runtime_config().enabled)
    except Exception:
        return False


def _intent_payload(analysis: LocalRecoveryAnalysis) -> dict[str, Any]:
    return {
        "selected": {
            "intent": analysis.intent.selected.intent,
            "affordance": analysis.intent.selected.affordance,
            "confidence": analysis.intent.selected.confidence,
            "ambiguity": analysis.intent.selected.ambiguity,
            "entities": list(analysis.intent.selected.entities),
            "underlying_goal": analysis.intent.selected.underlying_goal,
        },
        "alternatives": [
            {
                "intent": row.intent,
                "affordance": row.affordance,
                "confidence": row.confidence,
            }
            for row in analysis.intent.hypotheses[1:]
        ],
    }


def _retrieval_payload(analysis: LocalRecoveryAnalysis) -> dict[str, Any]:
    return {
        "knowledge_status": analysis.retrieval.knowledge_status,
        "local_hit": analysis.retrieval.local_hit,
        "evidence": [
            {
                "evidence_id": row.evidence_id,
                "source": row.source,
                "visibility": row.visibility,
                "confidence": row.confidence,
            }
            for row in analysis.retrieval.evidence
        ],
        "hidden_evidence_ids": list(analysis.retrieval.hidden_evidence_ids),
        "conflicting_evidence_ids": list(
            analysis.retrieval.conflicting_evidence_ids
        ),
        "trace": list(analysis.retrieval.trace),
    }


def _forward_payload(plan: ForwardMotionPlan) -> dict[str, Any]:
    return {
        "forward_strategy": plan.strategy,
        "outcome": plan.outcome,
        "rationale": plan.rationale,
        "options": list(plan.options),
        "offer_only": plan.offer_only,
        "starts_path": plan.starts_path,
        "irreversible": plan.irreversible,
        "requires_player_confirmation": plan.requires_player_confirmation,
        "state_mutation_allowed": plan.state_mutation_allowed,
    }


def _hermes_payload(result: HermesRecoveryResult | None) -> dict[str, Any]:
    if result is None:
        return {"status": "not_invoked", "state_changed": False}
    return {
        "status": result.status,
        "ok": result.ok,
        "reason": result.reason,
        "evidence": [row.as_dict() for row in result.evidence],
        "inferences": list(result.inferences),
        "uncertainty": list(result.uncertainty),
        "forward_strategies": list(result.forward_strategies),
        "proposals": [row.as_dict() for row in result.proposals],
        "state_changed": False,
    }


def _proposal_result_payload(result: Any) -> dict[str, Any]:
    return {
        "decision": result.decision.value,
        "proposal_id": result.proposal.proposal_id,
        "accepted": result.accepted,
        "persistent": result.persistent,
        "reason": result.reason,
        "truth_ref": result.truth.truth_ref if result.truth is not None else "",
        "event_id": result.event.event_id if result.event is not None else "",
    }


def _stable_seed(*values: Any) -> str:
    return hashlib.sha256(
        json.dumps([str(value) for value in values], separators=(",", ":")).encode()
    ).hexdigest()


def _slug(value: Any) -> str:
    return "_".join(
        part
        for part in "".join(
            char if char.isalnum() else " "
            for char in str(value or "").casefold()
        ).split()
        if part
    )


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}
