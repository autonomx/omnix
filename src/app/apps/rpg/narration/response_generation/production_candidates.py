"""The candidates a production answer is written from: the bound provider, the Hermes sidecar and the adapter."""
from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, Mapping, Sequence
import logging

from .claim_ledger import ClaimLedger
from .context_compiler import NarrationContext
from .contracts import (
    CandidateSource, ResponseCandidate, ResponseMode, ResponseRequest, SectionType, SemanticResponsePlan,
    SemanticSection,
)
from .fallback_library import DeterministicFallbackLibrary, FallbackInput
from .forward_motion import ForwardMotionPlan
from .hermes_adapter import HermesRecoveryResult
from .orchestration import semantic_plan_from_legacy_payload
from .profiles import ResponseGenerationProfile
from .recovery import LocalRecoveryAnalysis

from .production_payloads import _slug

logger = logging.getLogger(__name__)

_HARD_CLAIM_KEYWORDS: dict[str, tuple[str, ...]] = {
    "currency": ("gold", "silver", "copper", "coin", "coins", "paid", "payment"),
    "inventory": ("inventory", "item", "items", "sword", "torch", "rope", "key"),
    "combat": ("damage", "wound", "wounded", "blood", "dead", "dies", "defeated", "killed", "attack"),
    "location": ("arrive", "arrives", "travel", "travels", "enter", "enters", "leave", "leaves", "reach", "reaches"),
    "quest": ("quest", "objective", "mission", "completed", "complete"),
    "relationship": ("trust", "loyalty", "reputation", "relationship", "faction"),
}


class ProfileBoundProvider:
    """Apply the resolved authoritative profile before calling a provider."""

    def __init__(self, provider: Any, profile: ResponseGenerationProfile) -> None:
        self.provider = provider
        self.profile = profile
        self.applied: dict[str, Any] = {
            "provider": profile.provider,
            "model": profile.model,
            "temperature": profile.temperature,
            "max_tokens": profile.max_tokens,
            "timeout_seconds": profile.timeout_seconds,
            "retry_count": profile.retry_count,
        }
        self.calls: list[dict[str, Any]] = []
        self._apply_attributes()

    def _apply_attributes(self) -> None:
        for name, value in (
            ("model", self.profile.model),
            ("model_name", self.profile.model),
            ("temperature", self.profile.temperature),
            ("timeout", self.profile.timeout_seconds),
            ("timeout_seconds", self.profile.timeout_seconds),
        ):
            if not hasattr(self.provider, name):
                continue
            try:
                setattr(self.provider, name, value)
            except Exception:
                logger.debug("suppressed error in %s", "ProfileBoundProvider._apply_attributes", exc_info=True)
                continue

    def _call(self, method_name: str, *args: Any, **kwargs: Any) -> Any:
        method = getattr(self.provider, method_name)
        effective = dict(kwargs)
        effective["max_tokens"] = self.profile.max_tokens
        effective.setdefault("temperature", self.profile.temperature)
        effective.setdefault("model", self.profile.model)
        self.calls.append({"method": method_name, **effective})
        attempts: tuple[dict[str, Any], ...] = (
            effective,
            {key: value for key, value in effective.items() if key != "model"},
            {
                key: value
                for key, value in effective.items()
                if key not in {"model", "temperature"}
            },
            {"max_tokens": self.profile.max_tokens},
            {},
        )
        last_error: Exception | None = None
        for candidate in attempts:
            try:
                return method(*args, **candidate)
            except TypeError as exc:
                last_error = exc
        if last_error is not None:
            raise last_error
        return method(*args)

    def __getattr__(self, name: str) -> Any:
        value = getattr(self.provider, name)
        if callable(value):
            return lambda *args, **kwargs: self._call(name, *args, **kwargs)
        return value


class HermesSidecarRecoveryClient:
    """Adapt the existing proposal-only Hermes RPG endpoint to the recovery protocol."""

    def __init__(self, sidecar: Any | None = None) -> None:
        if sidecar is None:
            from app.apps.rpg.foundation.provider_access import hermes_client

            sidecar = hermes_client(timeout=4.0)
        self._sidecar = sidecar

    def plan(
        self,
        payload: Mapping[str, Any],
        *,
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        base_url = str(getattr(self._sidecar, "base_url", "") or "").rstrip("/")
        if not base_url:
            result = self._sidecar.rpg_plan({"context": dict(payload)})
            return dict(result) if isinstance(result, Mapping) else {}
        from app.runtime.http_client import shared_http_client

        headers = {"Content-Type": "application/json"}
        api_key = getattr(self._sidecar, "api_key", None)
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        request_payload = {
            "model": "hermes-agent",
            "stream": False,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Return one JSON object only. You are a read-only RPG lore "
                        "researcher and proposal generator. Never execute tools, mutate "
                        "state, expose hidden facts, or choose for the player. Use only "
                        "these fields: evidence, inferences, uncertainty, "
                        "forward_strategies, proposals, executes, state_mutation_allowed."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(dict(payload), sort_keys=True),
                },
            ],
        }

        def ask() -> Any:
            response = shared_http_client("hermes").post(
                f"{base_url}/v1/chat/completions",
                headers=headers,
                data=json.dumps(request_payload),
                timeout=min(float(timeout_seconds), 4.0),
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

        from app.apps.rpg.foundation import model_records

        # Posted here rather than through a method of the client, so recorded here as its calls are.
        content = model_records.recorded(
            "hermes", "chat/completions", (request_payload["messages"],),
            {key: request_payload[key] for key in ("model", "stream", "response_format")},
            provider=self._sidecar, call=ask)
        if isinstance(content, str):
            return json.loads(content.strip().strip("`").removeprefix("json").strip())
        return dict(content) if isinstance(content, Mapping) else {}


class ProductionCandidateAdapter:
    """Build provider, local-recovery, Hermes, and deterministic candidates."""

    def __init__(
        self,
        *,
        legacy_payload: Mapping[str, Any],
        context: NarrationContext,
        analysis: LocalRecoveryAnalysis,
        forward_plan: ForwardMotionPlan,
        hermes_result: HermesRecoveryResult | None,
        truth_records: Sequence[Mapping[str, Any]],
    ) -> None:
        self.legacy_payload = dict(legacy_payload)
        self.context = context
        self.analysis = analysis
        self.forward_plan = forward_plan
        self.hermes_result = hermes_result
        self.truth_records = tuple(dict(row) for row in truth_records)

    def __call__(self, request: ResponseRequest) -> Sequence[ResponseCandidate]:
        candidates: list[ResponseCandidate] = []
        legacy = self._legacy_candidate(request)
        if legacy is not None:
            candidates.append(legacy)
        hermes = self._hermes_candidate(request)
        if hermes is not None:
            candidates.append(hermes)
        candidates.append(self._fallback_candidate(request))
        return tuple(candidates)

    def _legacy_candidate(self, request: ResponseRequest) -> ResponseCandidate | None:
        plan = semantic_plan_from_legacy_payload(
            self.legacy_payload,
            mode=self.context.response_mode,
        )
        sections = tuple(
            self._normalize_section(section, request)
            for section in plan.sections
            if section.text.strip()
        )
        if not sections:
            return None
        recovery_mode = self.context.response_mode in {
            ResponseMode.RECOVERY,
            ResponseMode.INVESTIGATION,
        }
        return ResponseCandidate(
            candidate_id=f"{request.turn_id}:provider-or-legacy",
            plan=replace(
                plan,
                sections=sections,
                forward_strategy=self.forward_plan.strategy,
                metadata={
                    **dict(plan.metadata),
                    "takes_player_choice": False,
                    "recovery_mode": recovery_mode,
                },
            ),
            source=(
                CandidateSource.PROVIDER
                if str(self.legacy_payload.get("source") or "").startswith("provider")
                else CandidateSource.LEGACY_RUNTIME
            ),
            current_turn_relevance=0.45 if recovery_mode else 0.9,
            forward_motion=0.35 if recovery_mode else 0.75,
            specificity=0.7,
            naturalness=0.75,
            provider_metadata={
                "legacy_source": self.legacy_payload.get("source") or "",
                "grounded_safe_fallback": bool(
                    self.legacy_payload.get("grounding_fallback")
                ),
            },
        )

    def _normalize_section(
        self,
        section: SemanticSection,
        request: ResponseRequest,
    ) -> SemanticSection:
        speaker_id = section.speaker_id
        if section.section_type is SectionType.NPC_DIALOGUE:
            speaker_id = _resolve_speaker_id(
                speaker_id,
                request,
                self.context.claim_ledger,
            )
        claim_refs = list(section.claim_refs)
        allowed = set(self.context.claim_ledger.allowed_claim_refs)
        if section.section_type in {
            SectionType.ACTION,
            SectionType.RESULT,
            SectionType.STATE_CHANGE,
        } and "turn.resolved" in set(
            request.authoritative_turn_result.get("allowed_claim_refs", ())
        ):
            claim_refs.append("turn.resolved")
        claim_refs.extend(
            _hard_claim_refs_from_text(
                section.text,
                allowed_claim_refs=allowed,
                turn_id=request.turn_id,
            )
        )
        factual = bool(claim_refs) or section.section_type in {
            SectionType.ACTION,
            SectionType.RESULT,
            SectionType.STATE_CHANGE,
        }
        return replace(
            section,
            speaker_id=speaker_id,
            claim_refs=tuple(dict.fromkeys(claim_refs)),
            metadata={**dict(section.metadata), "factual": factual},
        )

    def _hermes_candidate(self, request: ResponseRequest) -> ResponseCandidate | None:
        result = self.hermes_result
        if result is None or not result.ok:
            return None
        sections: list[SemanticSection] = []
        for index, inference in enumerate(result.inferences[:2]):
            sections.append(
                SemanticSection(
                    section_id=f"hermes.inference.{index}",
                    section_type=SectionType.NARRATION,
                    text=inference,
                    soft_truth_refs=(f"hermes.inference.{index}",),
                    metadata={"factual": False, "source": "hermes"},
                )
            )
        for index, strategy in enumerate(result.forward_strategies[:2]):
            sections.append(
                SemanticSection(
                    section_id=f"hermes.strategy.{index}",
                    section_type=SectionType.CHOICE,
                    text=strategy,
                    metadata={"factual": False, "offer_only": True},
                )
            )
        if not sections:
            return None
        return ResponseCandidate(
            candidate_id=f"{request.turn_id}:hermes",
            plan=SemanticResponsePlan(
                mode=self.context.response_mode,
                sections=tuple(sections),
                forward_strategy=self.forward_plan.strategy,
                proposal_refs=tuple(
                    proposal.proposal_id for proposal in result.proposals
                ),
                metadata={"takes_player_choice": False, "source": "hermes"},
            ),
            source=CandidateSource.HERMES_ASSISTED,
            current_turn_relevance=0.82,
            forward_motion=0.85,
            specificity=0.72,
            naturalness=0.68,
        )

    def _fallback_candidate(self, request: ResponseRequest) -> ResponseCandidate:
        evidence_map = {
            record.evidence_id: str(record.content)
            for record in self.analysis.retrieval.evidence
            if str(record.content or "").strip()
        }
        selected_refs = tuple(
            ref
            for ref in self.forward_plan.answer_evidence_ids
            if ref in evidence_map
        )
        visible_facts = {
            ref: evidence_map[ref]
            for ref in selected_refs
        }
        fallback = DeterministicFallbackLibrary().candidate(
            FallbackInput(
                turn_id=request.turn_id,
                player_input=request.player_input,
                mode=self.context.response_mode,
                forward_plan=self.forward_plan,
                speaker_id=request.speaker_id,
                visible_facts=visible_facts,
                soft_truth_refs=selected_refs,
            )
        )
        return replace(
            fallback,
            plan=replace(
                fallback.plan,
                metadata={
                    **dict(fallback.plan.metadata),
                    "takes_player_choice": False,
                },
            ),
        )


def _resolve_speaker_id(
    value: str,
    request: ResponseRequest,
    ledger: ClaimLedger,
) -> str:
    if value in set(ledger.allowed_speakers):
        return value
    normalized = _slug(value)
    for speaker in ledger.allowed_speakers:
        if _slug(speaker) == normalized or _slug(speaker).endswith(normalized):
            return speaker
    return request.speaker_id or value


def _hard_claim_refs_from_text(
    text: str,
    *,
    allowed_claim_refs: set[str],
    turn_id: str,
) -> tuple[str, ...]:
    lowered = str(text or "").casefold()
    refs: list[str] = []
    for family, keywords in _HARD_CLAIM_KEYWORDS.items():
        if not any(keyword in lowered for keyword in keywords):
            continue
        matching = sorted(
            ref for ref in allowed_claim_refs if ref.startswith(f"{family}.")
        )
        if matching:
            refs.extend(matching)
        else:
            refs.append(f"unsupported.{family}.{_slug(turn_id)}")
    return tuple(dict.fromkeys(refs))
