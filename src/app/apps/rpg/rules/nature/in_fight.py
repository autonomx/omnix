"""The hero's animal in a fight (docs/rpg/design/living-nature.md, 5.5): its row, its health carried back with every
command, and what a fight costs it. Pure.

It fights at the hero's side as an ally, with its kind's numbers at its own level and not as large as a foe is made. Whom
a foe turns on is ``combat/tactics``'s: one that is marked ``animal`` only for a reason. With no health left it is away
for three days (Q-1031, Q-1063), and a blow of the hero's own costs its trust.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import AnimalChanged, AnimalLeft, StateChange
from app.apps.rpg.rules.nature import animals
from app.apps.rpg.rules.nature.course import DAY

STRUCK = 30  # the trust a blow of the hero's own costs
_LEFT_OUT = ("loot_table_id", "powers", "power_user", "phases", "leader", "carries", "no_escape", "moves_from")


def animal_in_fight(simulation: Mapping[str, Any]) -> dict[str, Any] | None:
    """The animal as it stands in a fight that begins now; ``None`` when it doesn't fight, or the world has lost its kind."""
    from app.apps.rpg.rules.combat import habits
    from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
    from app.apps.rpg.rules.combat.fighters import ALLY

    if not animals.fights(simulation):
        return None
    held = animals.animal(simulation)
    made = instantiate_campaign_creature(simulation, _s(held.get("creature")), level=int(held.get("level") or 1))
    if made is None or made["definition_id"] != held.get("creature"):
        return None
    row, name = habits.fitted(made, later=True), _s(held.get("name"))
    own_name = bool(name) and name.casefold() != _s(made.get("name")).casefold()  # one the hero gave it, told without "the"
    return {**{key: value for key, value in row.items() if key not in _LEFT_OUT},
            "actor_id": held["id"], "enemy_id": held["id"], "side": ALLY, **({"name": name, "own_name": True} if own_name else {}),
            "hp": int(held.get("hp") or 0), "max_hp": int(held.get("max_hp") or 1), "xp_value": 0, "behaviour": "fights",
            "animal": True, "guards_hero": held.get("guards") is True}


def as_it_stands(simulation: Mapping[str, Any], participants: Mapping[str, Any]) -> None:
    """Its row between two commands: its health is the one it keeps, and one that is gone from the hero's side is out."""
    held = animals.at_side(simulation)
    for actor_id, row in participants.items():
        if not _d(row).get("animal"):
            continue
        if actor_id == held.get("id"):
            row.update(hp=min(int(row.get("max_hp") or 1), int(held.get("hp") or 0)), guards_hero=held.get("guards") is True)
        elif _s(row.get("status")) == "active":
            row["status"] = "left"


def came_of_it(simulation: Mapping[str, Any], combat: Mapping[str, Any], since: int) -> tuple[list[StateChange], list[str]]:
    """What the command did to it, its log read from ``since`` on: the health it has left, three days away with none,
    and the trust that a blow or an area of the hero's own took."""
    held = animals.animal(simulation)
    row = _d(_d(combat.get("participants")).get(_s(held.get("id")))) if held else {}
    if not row or row.get("status") == "left" or held.get("state") == animals.AWAY:  # gone already, and told so
        return [], []
    now: dict[str, Any] = {}
    lines: list[str] = []
    health = max(0, int(row.get("hp") or 0))
    if health != int(held.get("hp") or 0):
        now["hp"] = health
    if any(_s(blow.get("actor_id")) == "player" and _s(blow.get("target_id")) == held["id"] and blow.get("hit")
           for blow in map(_d, _l(combat.get("combat_log"))[since:])):
        trust = int(held.get("trust") or 0) - STRUCK
        if trust <= 0:
            return ([AnimalLeft(animal_id=held["id"], reason="trust")],
                    [animals.sentence(simulation, held, "won't forget that blow. It is gone, back to its own country.")])
        now["trust"] = trust
        lines.append(animals.sentence(simulation, held, "shies from you: that blow was yours."))
    if health <= 0:
        from app.apps.rpg.rules.routines import clock

        now.update(state=animals.AWAY, away_until=clock(simulation) // DAY + animals.AWAY_DAYS)
        lines.append(animals.sentence(simulation, held, "drags itself off, badly hurt. It will find you again when it can walk."))
    return ([AnimalChanged(animal_id=held["id"], **now)] if now else []), lines


__all__ = ["STRUCK", "animal_in_fight", "as_it_stands", "came_of_it"]
