"""The table of what changes people (docs/rpg/design/conduct-and-character.md, section 6): each event's gravity, which
settles who goes first, and the one-step moves it may make. Figures only, no rules."""
from __future__ import annotations

from app.apps.rpg.rules.character.now import Move

KIN_KILLED, KIN_DIED, CELLS, YIELDED, ROBBED, SPOILED, GAVE_UP, REACHED, QUARREL, OWN_ACTS, EXAMPLE, AUTHOR = (
    "kin_killed", "kin_died", "cells", "yielded", "robbed", "spoiled", "gave_up", "reached", "quarrel", "own_acts",
    "example", "author")

GRAVITY = {KIN_KILLED: 90, KIN_DIED: 80, CELLS: 70, YIELDED: 60, ROBBED: 50, SPOILED: 50, GAVE_UP: 40, REACHED: 30,
           QUARREL: 20, OWN_ACTS: 10, EXAMPLE: 5}


def _up(trait: str) -> Move:
    return Move(trait, step=1)


def _down(trait: str) -> Move:
    return Move(trait, step=-1)


def _for(leaning: str) -> Move:
    return Move(leaning, stance="for")


def _against(leaning: str) -> Move:
    return Move(leaning, stance="against")


MOVES: dict[str, tuple[Move, ...]] = {
    KIN_KILLED: (_against("mercy"), _up("temper"), _down("warmth")),
    KIN_DIED: (_down("warmth"), _up("caution")),
    CELLS: (_against("law"), _for("law"), _up("caution")),
    YIELDED: (_for("mercy"), _up("caution")),
    ROBBED: (_up("caution"), _for("law")),
    SPOILED: (_up("caution"), _for("law")),
    GAVE_UP: (_down("warmth"), _for("gain")),
    REACHED: (_up("warmth"), _down("caution")),
    QUARREL: (_up("caution"), _down("candour")),
}
# A pattern of their own thefts (section 7): for gain, or against the law for someone who is for gain already.
OWN_MOVES = (_for("gain"), _against("law"))

LEAVES_A_MARK_IN, NEAR_IN, RARE_TIMES = 4, 2, 2  # one time in four; in two for a child or a partner; Rare halves it
NEAR = frozenset({"child", "partner"})
WAITS_DAYS = 180
THEFTS, THEFTS_RARE = 3, 6  # unanswered ones that make a pattern
EXAMPLE_DAYS, EXAMPLE_DEEDS = 60, 8  # with the hero; seen on one scale, three in four of them the same way

__all__ = ["AUTHOR", "CELLS", "EXAMPLE", "EXAMPLE_DAYS", "EXAMPLE_DEEDS", "GAVE_UP", "GRAVITY", "KIN_DIED", "KIN_KILLED",
           "LEAVES_A_MARK_IN", "MOVES", "NEAR", "NEAR_IN", "OWN_ACTS", "OWN_MOVES", "QUARREL", "RARE_TIMES", "REACHED",
           "ROBBED", "SPOILED", "THEFTS", "THEFTS_RARE", "WAITS_DAYS", "YIELDED"]
