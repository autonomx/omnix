from __future__ import annotations

import logging

from dataclasses import replace
from typing import Any, Callable, Mapping, Sequence, cast

from app.apps.rpg.narration.runtime_narration_legacy import (
    build_runtime_narration_payload as build_legacy_runtime_narration_payload,
)

from .context_compiler import EvidenceCard, NarrationContext, NarrationContextCompiler
from .contracts import ResponseRequest
from .forward_motion import ForwardMotionPlan, ForwardMotionPolicy
from .hermes_adapter import HermesRecoveryResult, RpgHermesRecoveryAdapter
from .orchestration import RpgResponseGenerator
from .profiles import ResponseGenerationProfile, ResponseProfileRegistry
from .proposal_policy import (
    ProposalBudget,
    ProposalPolicy,
    ProposalRisk,
    ProposalStore,
    WorldProposal,
)
from .recovery import LocalRecoveryAnalysis, LocalRecoveryCoordinator
from .rollout import ResponseRolloutController, rollout_stage_from_context
from .truth_lifetime import TruthLifetime
from .validated_delivery import ValidatedDeliverySession
from .production_candidates import HermesSidecarRecoveryClient, ProductionCandidateAdapter, ProfileBoundProvider
from .production_payloads import (
    _authoritative_result, _forward_payload, _hermes_enabled, _hermes_payload, _intent_payload, _known_entities,
    _known_locations, _mapping, _proposal_result_payload, _provider_policy, _recovery_history, _recovery_needed,
    _response_mode, _retrieval_payload, _retrieval_sources, _speaker_id, _stable_seed, _turn_id,
)

logger = logging.getLogger(__name__)


CANONICAL_NARRATION_SOURCE = "rpg_response_generator_v1"


class RpgProductionResponsePipeline:
    """Canonical production integration for runtime, scene, and recovery responses."""

    def __init__(
        self,
        *,
        context_compiler: NarrationContextCompiler | None = None,
        recovery: LocalRecoveryCoordinator | None = None,
        forward_policy: ForwardMotionPolicy | None = None,
        profile_registry: ResponseProfileRegistry | None = None,
        proposal_policy: ProposalPolicy | None = None,
        hermes_adapter_factory: Callable[[float], RpgHermesRecoveryAdapter] | None = None,
    ) -> None:
        self.context_compiler = context_compiler or NarrationContextCompiler()
        self.recovery = recovery or LocalRecoveryCoordinator()
        self.forward_policy = forward_policy or ForwardMotionPolicy()
        self.profile_registry = profile_registry or ResponseProfileRegistry()
        self.proposal_policy = proposal_policy or ProposalPolicy(ProposalBudget())
        self.hermes_adapter_factory = hermes_adapter_factory

    def build_runtime_payload(
        self,
        *,
        provider: Any = None,
        player_action: str,
        simulation_state: Mapping[str, Any] | None = None,
        turn_contract: Mapping[str, Any] | None = None,
        prefer_provider: bool = True,
        max_tokens: int | None = None,
        max_provider_attempts: int | None = None,
    ) -> dict[str, Any]:
        state = _mapping(simulation_state)
        contract = _mapping(turn_contract)
        turn_id = _turn_id(contract, state, player_action)
        base_result = _authoritative_result(contract, state)
        mode = _response_mode(base_result)
        recovery_needed = _recovery_needed(base_result, mode)
        profile, ignored = self.profile_registry.resolve_from_request(
            mode,
            _provider_policy(contract, state),
            recovery_needed=recovery_needed,
        )
        wrapped_provider = (
            ProfileBoundProvider(provider, profile)
            if provider is not None and prefer_provider and profile.use_provider
            else None
        )
        legacy_payload = build_legacy_runtime_narration_payload(
            provider=wrapped_provider,
            player_action=player_action,
            simulation_state=state,
            turn_contract=contract,
            prefer_provider=bool(wrapped_provider),
            max_tokens=profile.max_tokens,
            max_provider_attempts=profile.retry_count + 1,
        )
        return self.finalize_payload(
            legacy_payload,
            player_input=player_action,
            authoritative_turn_result=base_result,
            simulation_state=simulation_state,
            turn_contract=contract,
            profile=profile,
            ignored_profile_overrides=ignored,
            provider_profile_applied=(
                dict(wrapped_provider.applied) if wrapped_provider is not None else {}
            ),
            runtime_mode="runtime",
        )

    def finalize_payload(
        self,
        legacy_payload: Mapping[str, Any],
        *,
        player_input: str,
        authoritative_turn_result: Mapping[str, Any] | None = None,
        simulation_state: Mapping[str, Any] | None = None,
        turn_contract: Mapping[str, Any] | None = None,
        profile: ResponseGenerationProfile | None = None,
        ignored_profile_overrides: Sequence[str] = (),
        provider_profile_applied: Mapping[str, Any] | None = None,
        runtime_mode: str = "canonical",
        on_chunk: Callable[[str], None] | None = None,
        hermes_client: Any | None = None,
    ) -> dict[str, Any]:
        original = dict(legacy_payload or {})
        state = _mapping(simulation_state)
        contract = _mapping(turn_contract)
        turn_id = _turn_id(contract, state, player_input)
        base_result = {
            **_authoritative_result(contract, state),
            **_mapping(authoritative_turn_result),
        }
        preliminary_request = ResponseRequest(
            turn_id=turn_id,
            player_input=player_input,
            authoritative_turn_result=base_result,
            session_id=str(base_result.get("session_id") or state.get("session_id") or ""),
            world_id=str(base_result.get("world_id") or state.get("world_id") or ""),
            scene_id=str(base_result.get("scene_id") or state.get("scene_id") or ""),
            speaker_id=_speaker_id(original, base_result),
            runtime_mode=runtime_mode,
            provider_policy=_provider_policy(contract, state),
            feature_flags={"strict_claim_refs": True},
            legacy_payload=dict(legacy_payload),
        )
        evidence_sources = _retrieval_sources(original, state)
        analysis = self.recovery.analyze(
            player_input,
            # Name tuples: the classifier reads mappings, so these are not used yet.
            known_entities=cast(Any, _known_entities(state)),
            known_locations=cast(Any, _known_locations(state)),
            supported_mechanics=tuple(
                str(value)
                for value in original.get("supported_mechanics", ())
                if str(value)
            ),
            retrieval_sources=evidence_sources,
            speaker_id=preliminary_request.speaker_id,
            narrator_mode=not bool(preliminary_request.speaker_id),
            hermes_allowed=True,
        )
        evidence_cards = tuple(
            EvidenceCard(
                evidence_id=row.evidence_id,
                source=row.source,
                content=row.content,
                visibility=row.visibility,
                confidence=row.confidence,
                entity_ids=row.entity_ids,
                timestamp=row.timestamp,
            )
            for row in analysis.retrieval.evidence
        )
        context = self.context_compiler.compile(
            preliminary_request,
            visible_state=state,
            evidence=evidence_cards,
        )
        policy_result = {
            **original,
            **context.claim_ledger.as_policy_payload(),
            "production_rpg_response": True,
            "strict_claim_refs": True,
            "grounding_required": True,
            "allowed_claim_refs": [
                *context.claim_ledger.allowed_claim_refs,
                "turn.resolved",
            ],
        }
        mode = context.response_mode
        recovery_needed = _recovery_needed(policy_result, mode)
        if profile is None:
            profile, ignored_profile_overrides = self.profile_registry.resolve_from_request(
                mode,
                preliminary_request.provider_policy,
                recovery_needed=recovery_needed,
            )
        forward_plan = self.forward_policy.select(
            analysis,
            history=_recovery_history(state),
            target=str(
                analysis.intent.selected.entities[0]
                if analysis.intent.selected.entities
                else ""
            ),
            clear_player_intent=bool(base_result.get("clear_player_intent")),
            mechanic_resolved=bool(base_result.get("mechanic_resolved")),
        )
        hermes_result = self._hermes_result(
            analysis,
            forward_plan,
            context,
            profile,
            state,
            explicit_client=hermes_client,
        )
        store, truth_records, proposal_results = self._apply_proposals(
            state,
            hermes_result,
            turn_id=turn_id,
            scene_id=preliminary_request.scene_id,
        )
        policy_result.update(
            {
                "approved_proposal_refs": [
                    result.truth.truth_ref
                    for result in proposal_results
                    if result.truth is not None
                ],
                "recovery_needed": recovery_needed,
                "resolver_status": (
                    "unresolved" if recovery_needed else "resolved"
                ),
                "response_mode": mode.value,
            }
        )
        request = replace(
            preliminary_request,
            authoritative_turn_result=policy_result,
            runtime_mode=(
                "supported_mechanic"
                if base_result.get("mechanic_resolved")
                else runtime_mode
            ),
        )
        adapter = ProductionCandidateAdapter(
            legacy_payload=original,
            context=context,
            analysis=analysis,
            forward_plan=forward_plan,
            hermes_result=hermes_result,
            truth_records=truth_records,
        )
        rendered = RpgResponseGenerator(candidate_adapter=adapter).generate(request)
        rendered = replace(
            rendered,
            truth_classes=tuple(
                dict.fromkeys(
                    str(row.get("truth_class") or "")
                    for row in truth_records
                    if row.get("truth_class")
                )
            ),
            lifetimes=tuple(
                dict.fromkeys(
                    str(row.get("lifetime") or "")
                    for row in truth_records
                    if row.get("lifetime")
                )
            ),
            metadata={
                **dict(rendered.metadata),
                "response_profile": profile.debug_payload(),
                "ignored_runtime_profile_overrides": list(
                    ignored_profile_overrides
                ),
                "provider_profile_applied": dict(provider_profile_applied or {}),
                "narration_context": context.as_dict(),
                "claim_ledger": context.claim_ledger.as_policy_payload(),
                "intent_analysis": _intent_payload(analysis),
                "retrieval": _retrieval_payload(analysis),
                "recovery_plan": _forward_payload(forward_plan),
                "hermes": _hermes_payload(hermes_result),
                "proposal_results": [
                    _proposal_result_payload(result)
                    for result in proposal_results
                ],
                "truth_records": list(truth_records),
            },
        )
        rollout = ResponseRolloutController().config(
            rollout_stage_from_context({**state, **contract})
        )
        selected_text = (
            rendered.text
            if rollout.publishes_canonical and rendered.text.strip()
            else str(original.get("narration") or "").strip()
        )
        delivery = ValidatedDeliverySession.prepare(rendered, profile)
        if rollout.publishes_canonical and on_chunk is not None:
            while (unit := delivery.next_unit()) is not None:
                on_chunk(unit.text)
                delivery.acknowledge(unit)
        checkpoint = delivery.checkpoint()
        payload = dict(original)
        if selected_text:
            payload["narration"] = selected_text
        payload["source"] = (
            "provider_runtime_narration"
            if rollout.publishes_canonical
            else "canonical_shadow_runtime_narration"
        )
        payload["canonical_response_source"] = CANONICAL_NARRATION_SOURCE
        payload["canonical_response"] = {
            "source": CANONICAL_NARRATION_SOURCE,
            "mode": rendered.mode.value,
            "text": rendered.text,
            "approved_section_ids": list(rendered.approved_section_ids),
            "resolved_claim_refs": list(rendered.resolved_claim_refs),
            "quality_report": dict(rendered.quality_report),
            "repair_history": list(rendered.repair_history),
            "delivery_units": [unit.text for unit in delivery.units],
            "delivery_checkpoint": {
                "state": checkpoint.state.value,
                "prepared_unit_ids": list(checkpoint.prepared_unit_ids),
                "delivered_unit_ids": list(checkpoint.delivered_unit_ids),
                "next_index": checkpoint.next_index,
                "interruption_reason": checkpoint.interruption_reason,
                "validation_token": checkpoint.validation_token,
            },
            "metadata": dict(rendered.metadata),
            "rollout": rollout.as_dict(),
        }
        payload["rollout_comparison"] = ResponseRolloutController().compare(
            turn_id=turn_id,
            legacy_text=str(original.get("narration") or ""),
            canonical_text=rendered.text,
            authoritative_state_hash_before="unchanged",
            authoritative_state_hash_after="unchanged",
        )
        payload["response_soft_truth"] = store.as_dict()
        return payload

    def _hermes_result(
        self,
        analysis: LocalRecoveryAnalysis,
        forward_plan: ForwardMotionPlan,
        context: NarrationContext,
        profile: ResponseGenerationProfile,
        state: Mapping[str, Any],
        *,
        explicit_client: Any | None,
    ) -> HermesRecoveryResult | None:
        if not profile.allow_hermes or not analysis.hermes_eligible:
            return None
        client = explicit_client
        if client is None:
            if not _hermes_enabled(state):
                return None
            client = HermesSidecarRecoveryClient()
        factory = self.hermes_adapter_factory or (
            lambda timeout: RpgHermesRecoveryAdapter(
                client,
                timeout_seconds=min(timeout, 4.0),
            )
        )
        adapter = factory(profile.timeout_seconds)
        return adapter.recover(
            campaign_id=str(state.get("campaign_id") or "runtime"),
            lore_version=str(state.get("lore_version") or "v1"),
            query=context.player_input,
            unresolved_question=context.must_answer,
            evidence=tuple(
                {
                    "evidence_id": row.evidence_id,
                    "source": row.source,
                    "content": row.content,
                    "visibility": row.visibility,
                    "confidence": row.confidence,
                }
                for row in analysis.retrieval.evidence
            ),
            local_strategy=forward_plan.strategy,
        )

    def _apply_proposals(
        self,
        state: Mapping[str, Any],
        hermes_result: HermesRecoveryResult | None,
        *,
        turn_id: str,
        scene_id: str,
    ) -> tuple[ProposalStore, tuple[dict[str, Any], ...], tuple[Any, ...]]:
        store_payload = _mapping(state.get("response_soft_truth"))
        store = ProposalStore.from_dict(store_payload) if store_payload else ProposalStore()
        turn_number = int(state.get("turn_index") or state.get("tick") or 0)
        store.garbage_collect(current_turn=turn_number, scene_id=scene_id)
        results = []
        if hermes_result is not None and hermes_result.ok:
            for row in hermes_result.proposals:
                proposal = WorldProposal(
                    proposal_id=row.proposal_id,
                    proposal_type=row.proposal_type,
                    summary=row.summary,
                    content=row.content,
                    risk=ProposalRisk(str(row.risk or "low")),
                    requested_lifetime=TruthLifetime(
                        str(row.lifetime or "turn")
                    ),
                    source="hermes_recovery",
                    seed=_stable_seed(turn_id, row.proposal_id),
                    provenance_refs=tuple(row.evidence_refs),
                    scene_id=scene_id,
                    created_turn=turn_number,
                    created_turn_id=turn_id,
                    visibility=row.visibility,
                    confidence=row.confidence,
                    world_consistent=not bool(row.conflicts),
                    metadata={"proposal_only": True},
                )
                result = self.proposal_policy.evaluate(
                    proposal,
                    existing=store.truths.values(),
                    turn_id=turn_id,
                )
                results.append(result)
                store.apply(result)
        if isinstance(state, dict):
            state["response_soft_truth"] = store.as_dict()
        truth_records = tuple(row.as_dict() for row in store.truths.values())
        return store, truth_records, tuple(results)
