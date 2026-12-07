"""What the RPG web client reads from the game master's route (EV-0; docs/rpg/design/game-master-directions.md); see
``web_contracts``."""
from __future__ import annotations

from typing_extensions import NotRequired, Required, TypedDict


class RpgGameMasterWish(TypedDict, total=False):
    """A wish for the story the game master proposes, for the player to confirm (EV-0): its kind and value."""

    kind: Required[str]
    value: Required[str]


class RpgGameMasterEntry(TypedDict, total=False):
    """One question to the game master, and the answer shown (EV-0)."""

    id: Required[int]
    question: Required[str]
    answer: Required[str]
    withheld: Required[bool]
    wish: NotRequired[RpgGameMasterWish | None]
    asked_at: NotRequired[str]


class RpgGameMasterDirection(TypedDict, total=False):
    """A direction the player gave the game master, and where it stands (game-master-directions.md): ``waiting``,
    ``taken_up`` (still standing), ``done``, ``could_not`` (with the reason; still standing) or ``withdrawn``."""

    id: Required[str]
    text: Required[str]
    given_turn: NotRequired[int]
    status: Required[str]
    taken_turn: NotRequired[int]
    reason: NotRequired[str]


class RpgGameMasterResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    entry: NotRequired[RpgGameMasterEntry]
    entries: NotRequired[list[RpgGameMasterEntry]]
    # The player's standing wishes for the story, by kind (pace, danger, tone, focus): the latest of each.
    wishes: NotRequired[dict[str, str]]
    directions: NotRequired[list[RpgGameMasterDirection]]
