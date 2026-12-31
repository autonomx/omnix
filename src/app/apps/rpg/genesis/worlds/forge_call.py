"""One question to the World Forge route's model, answered in a shape (``old_story_prompts``, ``reward_prompts``): the
route, the admission, the structured answer and its record. Every answer is a proposal. Off the turn path."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.apps.rpg.foundation.model_records import attach_structured, describe_conversation, model_call
from app.apps.rpg.foundation.provider_access import provider_for
from app.apps.rpg.genesis.worlds.generation_routing import WorldForgeRouteUnavailableError

Conversation = list[dict[str, str]]
Ask = Callable[[str, Conversation], Mapping[str, Any]]  # which call, the conversation so far -> the answer


@dataclass(frozen=True)
class ForgeCall:
    kind: str  # the record's (RQ-12.4)
    template: Any
    answer: type[BaseModel]
    temperature: float
    max_tokens: int


def opening(asked: ForgeCall, shown: str) -> Conversation:
    return [{"role": "system", "content": asked.template.text}, {"role": "user", "content": shown}]


def ask_forge(asked: ForgeCall, contract_id: str, conversation: Conversation,
              unavailable: type[RuntimeError]) -> Mapping[str, Any]:
    """The World Forge route's model answers; ``unavailable`` with no model or no answer."""
    from app.apps.rpg.genesis.worlds.generation_routing import resolve_world_forge_route
    from app.providers.base import ChatMessage
    from app.providers.llm_admission import llm_admission
    from app.providers.structured import StructuredOutputGateway, StructuredRetryBudget
    from app.providers.structured.contracts import StructuredContract

    try:
        route = resolve_world_forge_route()
    except WorldForgeRouteUnavailableError as exc:
        raise unavailable(f"no_world_forge_model:{exc}") from exc
    provider = provider_for(route.provider, counted=False) if not route.is_deterministic else None
    if provider is None:
        raise unavailable(f"provider_unavailable:{route.provider}")
    contract = StructuredContract(contract_id=contract_id, version=1, output_model=asked.answer,
                                  temperature=asked.temperature, max_tokens=asked.max_tokens)
    with model_call(asked.kind):
        describe_conversation(asked.template, conversation)
        with llm_admission(route.provider, timeout_seconds=240.0):
            outcome = StructuredOutputGateway(provider).try_generate(
                [ChatMessage(role=row["role"], content=row["content"]) for row in conversation],
                contract=contract, model=route.model or None,
                retry_budget=StructuredRetryBudget(max_provider_calls=1, max_transport_retries=1, deadline_seconds=300.0))
        attach_structured(outcome)
    if not outcome.succeeded or outcome.value is None:
        raise unavailable(f"model_answer_invalid:{type(outcome.error).__name__ if outcome.error else 'empty'}")
    return {**outcome.value.model_dump(), "_route": {"provider": route.provider, "model": route.model}}


__all__ = ["Ask", "Conversation", "ForgeCall", "ask_forge", "opening"]
