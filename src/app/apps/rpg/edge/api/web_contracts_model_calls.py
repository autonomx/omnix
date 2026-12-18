"""What the RPG web client reads from the prompt inspector's routes (takes-inspector-pacing-settings.md, part 2)."""
from __future__ import annotations

from typing import Any

from typing_extensions import Required, TypedDict


class RpgPromptInspectorResponse(TypedDict, total=False):
    ok: Required[bool]
    enabled: Required[bool]  # the workspace's switch
    operator: Required[bool]  # whether the caller may move it and read the records


class RpgModelCallSummary(TypedDict):
    id: int
    kind: str
    outcome: str
    latency_ms: int | None


class RpgModelCallTurn(TypedDict):
    turn_id: str  # the interaction id, or ``before-the-first-turn`` (its revision null) for the calls made then
    revision: int | None
    calls: list[RpgModelCallSummary]


class RpgModelCallTurnsResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    turns: Required[list[RpgModelCallTurn]]


class RpgModelCallPart(TypedDict, total=False):
    label: Required[str]
    text: str


class RpgModelCall(TypedDict):
    """One call: the application request as RPG handed it to the provider service, the parts that explain it, the
    reply, and what the code made of the reply."""

    id: int
    kind: str
    prompt_id: str
    prompt_version: str
    request: dict[str, Any]
    parts: list[RpgModelCallPart]
    result: dict[str, Any] | None
    outcome: dict[str, Any]
    route: str
    latency_ms: int | None
    tokens_in: int | None
    tokens_out: int | None
    created_at: str


class RpgModelCallsResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    turn_id: Required[str]
    calls: Required[list[RpgModelCall]]
