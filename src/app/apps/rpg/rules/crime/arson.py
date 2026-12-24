"""Setting fire to a building (docs/rpg/design/building-and-places.md, section 4.2). Pure.

``burn`` is a serious act of the crime plan's kind: the building's owner is its victim, what mending the damage would
cost is its value, and those present notice it at the check's band, as they do a lock being picked. It takes something
to burn it with and ten minutes in the place. On a success the building is a step worse, on a strong one two, so no one
act ruins a sound one; a spared one is never worse than damaged. Whoever sleeps there wakes and gets out: a rule, not a
roll. What becomes of a building shut by it (the hero and everyone else out of it) is ``places/aftermath.py``'s, run by
the turn on the campaign as the act leaves it.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import RegardChanged, StateChange
from app.apps.rpg.foundation.state.places_book import OUT_OF_USE, SOUND
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules.places import condition as C

KIND = "burn"
CAUSE = "arson"
_KINDLING = frozenset({"light", "bomb"})  # the kinds of gear with a flame of their own
_PLAIN = frozenset({"", "curio", "goods", "material", "quest"})  # and those only a thing's name tells anything of
_COLD = frozenset({"flashlight", "electric", "glow", "glowing", "smoke", "stun"})  # a light or a bomb that burns nothing
_BURNS = frozenset({"torch", "lantern", "candle", "tinder", "tinderbox", "flint", "matches", "match", "matchbox",
                    "lighter", "kerosene", "petrol", "gasoline", "firebomb", "incendiary", "firestarter"})


@dataclass(frozen=True)
class Burned:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    rolls: tuple[dict[str, Any], ...] = ()
    record: dict[str, Any] = field(default_factory=dict)
    arrest: dict[str, Any] = field(default_factory=dict)
    attacker: str = ""
    refused: bool = False


def _no(line: str) -> Burned:
    return Burned(lines=[line], refused=True)


def kindling(simulation: Mapping[str, Any]) -> str:
    """The name of what the hero carries that would set a building alight, or "": a light with a flame, a bomb, or a
    plain thing named for what it does (matches, and not lantern bread). It isn't used up."""
    from app.apps.rpg.rules.interactions.equipment_runtime import gear_of
    from app.apps.rpg.rules.interactions.items import inventory_items

    for item in map(_d, inventory_items(simulation)):
        name = _s(item.get("name"))
        words = set(re.findall(r"[a-z]+", name.lower()))
        if words & _COLD:
            continue
        kind = _s(gear_of(simulation, item).get("kind"))
        if kind in _KINDLING or kind in _PLAIN and words & _BURNS:
            return name or "something to burn it with"
    return ""


def building_at(simulation: Mapping[str, Any], place_id: str) -> str:
    """The building ``place_id`` is, or is a room of; "" for open ground."""
    building = C.building_of(simulation, place_id) or place_id
    return building if C.is_building(simulation, building) else ""


def _heros(simulation: Mapping[str, Any], building: str) -> bool:
    from app.apps.rpg.rules.places import raising, works

    return raising.is_heros(simulation, building) or bool(works.heros_place(simulation, building))


def damage_cost(simulation: Mapping[str, Any], building: str, before: str, after: str) -> int:
    """What mending ``building`` costs more in ``after`` than it did in ``before`` (section 6.2), in coin; nothing
    where no settlement's economy could mend it."""
    from app.apps.rpg.rules.economy import market_trade, works as W
    from app.apps.rpg.rules.places import grounds, works

    model = market_trade.model_of(simulation)
    market = grounds.market_of(model, C.settlement_of(simulation, building))
    if not market:
        return 0
    wage = W.wage_of(model, market)

    def cost(condition: str) -> int:
        if condition == SOUND:
            return 0
        _, needs, scale_k, _ = works.needs_at(simulation, building, condition)
        return W.cost_of(W.needs_of(needs, wage, scale_k), wage)

    return max(0, cost(after) - cost(before))


def burn(simulation: Mapping[str, Any], place_id: str = "", *, turn_key: str) -> Burned:
    """A try at setting fire to the building the hero stands in (``place_id``: the one the line named, or a room of
    it): the check a lock is picked with, the act with whoever noticed, and the damage on a success."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import steal as S
    from app.apps.rpg.rules.places import works
    from app.apps.rpg.rules.places.causes import harmed

    here = routines.hero_location(simulation)
    building = building_at(simulation, here)
    named = (building_at(simulation, place_id) or place_id) if place_id else building
    if place_id and named != building:
        return _no(f"You would have to be in {C.place_name(simulation, named) or 'it'} to set fire to it.")
    if not building:
        return _no("There is no building here to set fire to.")
    name = C.place_name(simulation, building)
    if _heros(simulation, building):
        return _no(f"{name[:1].upper()}{name[1:]} is your own. You could have it taken down instead.")
    if not kindling(simulation):
        return _no("You have nothing to start a fire with.")
    owner = P.owner_of(L.world_of(simulation), building) or works.holder_at(simulation, building)  # an inn's keeper
    who = N.present(simulation, owner if owner in routines.present_now(simulation)[1] else "")
    rolled = check(simulation, KIND, building, turn_key=turn_key, bare=True, quick_work=True)
    changes: list[StateChange] = [change for change in rolled.changes if not isinstance(change, RegardChanged)]
    lines, value = list(rolled.lines), 0
    if rolled.band not in N.DONE_BANDS:
        lines.append(f"The fire doesn't catch, and the smell of smoke hangs about {name}.")
    else:
        before = C.condition_of(simulation, building)
        hurt = harmed(simulation, building, 2 if rolled.band == "strong" else 1, cause=CAUSE,
                      day=L.today(simulation), by="hero")
        if hurt is None:  # a spared building, damaged already
            lines.append(f"The fire catches in {name}, and is put out before it does worse than has been done.")
        else:
            changes.append(hurt)
            value = damage_cost(simulation, building, before, hurt.condition)
            lines.append(f"The fire takes hold of {name}" + (
                ", and there is no staying in it." if hurt.condition in OUT_OF_USE else ". It is put out, with harm done."))
        if who.sleepers:
            woken = N.named(L.world_of(simulation), who.sleepers)
            lines.append(f"{woken} {'wakes and gets' if len(who.sleepers) == 1 else 'wake and get'} out.")
    committed = S._committed(simulation, who, kind=KIND, act_id=S.act_id_for(turn_key, 0),
                             law_id=L.law_at(simulation, building), place_id=building, victim_id=owner, taken=[],
                             value=value, band=rolled.band, turn_key=turn_key, changes=changes, lines=lines,
                             rolls=tuple(rolled.rolls))
    return Burned(changes=committed.changes, lines=committed.lines, minutes=rolled.minutes, rolls=tuple(rolled.rolls),
                  record=dict(rolled.record), arrest=committed.arrest, attacker=committed.attacker)


__all__ = ["CAUSE", "KIND", "Burned", "building_at", "burn", "damage_cost", "kindling"]
