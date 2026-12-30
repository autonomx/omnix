"""What the pack holds that somebody would eat or drink without being told to (after-hollowmere-plan.md, 3, rule 5).

``survival.edible`` leaves out what a quest needs and what is spoiled. Nobody helps themselves to anything stolen either,
nor to what their own creed or the local culture forbids them: the player may still choose to. A creed is each eater's
own, so what a companion leaves the hero may eat. Pure: it reads the campaign.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.rules import survival
from app.apps.rpg.rules.belief import taboos

HERO = "player"

Row = tuple[dict[str, Any], dict[str, Any]]  # a stack of the pack, and what one of it gives (``survival.nourishment``)


def stolen(item: Mapping[str, Any]) -> bool:
    return bool(str(item.get("stolen_from") or ""))


def laid_out(simulation: Mapping[str, Any], eater: str, need: str) -> tuple[list[Row], list[Row]]:
    """The pack's food (or drink) for ``eater``: what they would take unasked, and what they leave because it was stolen
    or is forbidden to them; each the lowest quality first."""
    taken: list[Row] = []
    left: list[Row] = []
    for item, fed in survival.edible(simulation, need):
        leaves = stolen(item) or taboos.forbidden(simulation, eater, need, str(fed.get("goods") or ""))
        (left if leaves else taken).append((item, fed))
    return taken, left


def unasked(simulation: Mapping[str, Any], eater: str, need: str) -> list[Row]:
    """What ``eater`` would take from the pack without being told to, the lowest quality first."""
    return laid_out(simulation, eater, need)[0]


__all__ = ["HERO", "Row", "laid_out", "stolen", "unasked"]
