"""A member's bond with the hero, read in tiers (docs/rpg/design/party.md, 2).

The bond is the relation row's trust (-100 to 100), one store; the party reads it in tiers. Shared by the party's
rules and the reducer (which shows a member's tier on the play screen, never the number).
"""
from __future__ import annotations

LEAVING, STRAINED, AT_EASE, FRIEND, DEVOTED = "leaving", "strained", "at ease", "friend", "devoted"
TIERS = (LEAVING, STRAINED, AT_EASE, FRIEND, DEVOTED)  # lowest first
STRAINED_AT, AT_EASE_AT, FRIEND_AT, DEVOTED_AT = -15, 10, 40, 70  # the lowest bond of each tier above leaving
HISTORY_KEPT = 20  # the trust moves kept on a relation row, newest last


def tier(trust: int) -> str:
    """The tier a bond is in: below -15 leaving; -15 to 9 strained; 10 to 39 at ease; 40 to 69 friend; 70 up devoted."""
    if trust < STRAINED_AT:
        return LEAVING
    if trust < AT_EASE_AT:
        return STRAINED
    if trust < FRIEND_AT:
        return AT_EASE
    return FRIEND if trust < DEVOTED_AT else DEVOTED


def at_least(trust: int, wanted: str) -> bool:
    """Whether a bond is in ``wanted``'s tier or above."""
    return TIERS.index(tier(trust)) >= TIERS.index(wanted)


__all__ = ["AT_EASE", "AT_EASE_AT", "DEVOTED", "DEVOTED_AT", "FRIEND", "FRIEND_AT", "HISTORY_KEPT", "LEAVING", "STRAINED",
           "STRAINED_AT", "TIERS", "at_least", "tier"]
