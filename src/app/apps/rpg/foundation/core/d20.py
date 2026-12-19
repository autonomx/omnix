"""The seeded roll, and the one d20 every rule rolls (docs/rpg/design/edge-reactions-and-sustain.md, 2.4).

A d20 with advantage is rolled twice and the higher kept; with disadvantage, the lower. Causes never stack: two that
give the same are one, and one of each leaves a single die. The first roll keeps the seed it would have had, so a roll
with no edge is the roll it always was; the second has a seed of its own and is drawn only when there is an edge. It
imports nothing of the rules, so the fight's turn order and every rule can call it.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Iterable

ADVANTAGE, DISADVANTAGE = "advantage", "disadvantage"


def deterministic_roll(seed: str, low: int, high: int) -> int:
    """A number from ``low`` to ``high``, the same for the same seed."""
    low = int(low)
    high = max(low, int(high))
    span = high - low + 1
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return low + (int(digest[:16], 16) % span)


@dataclass(frozen=True)
class Rolled:
    """A d20 rolled: the die kept, the one not kept (``None`` for a single die), and which edge it had."""

    natural: int
    other: int | None = None
    edge: str = ""


def edge_of(gives: Iterable[str]) -> str:
    """The edge all the causes come to: advantage, disadvantage, or "" for none or for some of each."""
    kinds = set(gives) & {ADVANTAGE, DISADVANTAGE}
    return kinds.pop() if len(kinds) == 1 else ""


def roll_d20(seed: str, *, gives: Iterable[str] = (), first: int | None = None) -> Rolled:
    """One d20, or two when ``gives`` comes to an edge. ``first`` is a first roll already drawn from a stream of its
    own: only the second then comes from ``seed``."""
    natural = deterministic_roll(seed, 1, 20) if first is None else int(first)
    edge = edge_of(gives)
    if not edge:
        return Rolled(natural)
    second = deterministic_roll(f"{seed}|2", 1, 20)
    kept = max(natural, second) if edge == ADVANTAGE else min(natural, second)
    return Rolled(kept, natural + second - kept, edge)


__all__ = ["ADVANTAGE", "DISADVANTAGE", "Rolled", "deterministic_roll", "edge_of", "roll_d20"]
