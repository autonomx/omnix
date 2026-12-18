"""What the RPG web client reads from the routes of another take (takes-inspector-pacing-settings.md, part 1)."""
from __future__ import annotations

from typing import Any, Literal

from typing_extensions import Required, TypedDict


class RpgNarrationTake(TypedDict):
    take: int  # 1 is the turn's first telling
    status: Literal["writing", "ready", "late", "failed"]
    style: str  # how much was asked of the storyteller; empty for the turn's own
    visible_response: dict[str, Any] | None  # its words, when ready


class RpgNarrationTakesResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    turn_id: Required[str]
    can_ask: Required[bool]
    reason: Required[str]  # why not, a code; empty when one can be asked for
    message: Required[str]  # the same in words
    chosen: Required[int]  # the take the turn shows
    left: Required[int]  # how many more may be asked for
    takes: Required[list[RpgNarrationTake]]  # empty once the turn is no longer the latest


class RpgNarrationTakeAskedResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    turn_id: Required[str]
    take: Required[int]
    style: Required[str]
    submission_id: Required[str]  # the take's own stream: take.started, then take.final or take.refused
    stream_path: Required[str]
