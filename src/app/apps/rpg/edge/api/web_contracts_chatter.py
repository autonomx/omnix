"""What the play screen reads of chatter (docs/rpg/design/npc-chatter.md, 8 to 10)."""
from __future__ import annotations

from typing_extensions import Required, TypedDict


class RpgChatterSpeaker(TypedDict, total=True):
    npc_id: str
    name: str


class RpgChatterLine(TypedDict, total=True):
    npc_id: str
    name: str
    text: str


class RpgChatterConversation(TypedDict, total=True):
    """One conversation as it was written: for which revision and place, and how many times the two have gone on."""

    id: int
    revision: int
    place_id: str
    thread: int
    speakers: list[RpgChatterSpeaker]
    lines: list[RpgChatterLine]


class RpgChatterResponse(TypedDict, total=False):
    """One conversation, or why there is none: held, no_one, resting, busy, too_soon, stale, stopped, refused, failed,
    no_model, cannot_stop or ceiling."""

    ok: Required[bool]
    conversation: Required[RpgChatterConversation | None]
    reason: Required[str]
    retry_after_seconds: int
    why: str
    limit: int


class RpgChatterStopResponse(TypedDict, total=True):
    ok: bool


class RpgChatterNowResponse(TypedDict, total=True):
    """Read before each line: whether something the player waits for is running, and the campaign's revision."""

    ok: bool
    held: bool
    revision: int


class RpgChatterHour(TypedDict, total=True):
    calls: int
    tokens: int
    estimated: bool


class RpgChatterCeiling(TypedDict, total=True):
    limit: int
    used: int


class RpgChatterPause(TypedDict, total=True):
    """A wait after failures: the seconds left, and limit, slow or unanswered."""

    seconds: int
    why: str


class RpgChatterModel(TypedDict, total=True):
    ready: bool
    local: bool
    cannot_stop: bool


class RpgChatterViewResponse(TypedDict, total=True):
    """The card's last conversations here, and what the settings show."""

    ok: bool
    recent: list[RpgChatterConversation]
    hour: RpgChatterHour
    ceiling: RpgChatterCeiling | None
    pause: RpgChatterPause | None
    model: RpgChatterModel


__all__ = ["RpgChatterNowResponse", "RpgChatterResponse", "RpgChatterViewResponse"]
