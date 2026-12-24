"""The hero's moves that stand beside any plan (docs/rpg/design/life-stories.md, section 4; life-stories-next.md,
sections 3 and 4): coin for a trouble (``giving``), a teacher or a pupil found (``wishing``) and what can be done between
two people at odds (``peacing``). Pure.

Each rule offers its own as rows of ``{"move", "trouble", "target", "label", "cost"?, "person"?}``, where ``trouble``
is the id of what it is for, and makes them with ``move``. Here they are one list, whoever asks: the scene's choices,
the buttons and the cards.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.rules.undertakings import giving, peacing, wishing

OFFERED = ("move", "target", "choice", "label", "cost")
MOVES = (*giving.MOVES, *wishing.MOVES, *peacing.MOVES)


def offers(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [*giving.offers(simulation), *wishing.offers(simulation), *peacing.offers(simulation)]


def move(simulation: Mapping[str, Any], name: str, *, trouble_id: str, target: str = "", money: str = "",
         days: int | None = None, turn_key: str = "") -> Any:
    if name in giving.MOVES:
        return giving.move(simulation, name, trouble_id=trouble_id, target=target, money=money, days=days,
                           turn_key=turn_key)
    rule = peacing if name in peacing.MOVES else wishing
    return rule.move(simulation, name, trouble_id=trouble_id, target=target, turn_key=turn_key)


def button(row: Mapping[str, Any]) -> dict[str, Any]:
    """An offer as a card shows it, with what its button sends."""
    return {**{key: row[key] for key in OFFERED if row.get(key)}, "trouble_id": row["trouble"]}


def by_person(simulation: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """What the hero could do beside a plan with each person here, for that person's own card; coin has its own way
    there, a story's card and the player's words."""
    out: dict[str, list[dict[str, Any]]] = {}
    for row in (*wishing.offers(simulation), *peacing.offers(simulation)):
        out.setdefault(row["person"], []).append(button(row))
    return out


__all__ = ["MOVES", "button", "by_person", "move", "offers"]
