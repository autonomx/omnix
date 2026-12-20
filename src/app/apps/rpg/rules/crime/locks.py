"""Picking a lock: a place's door or a strongbox (docs/rpg/design/crime-and-law.md, section 6). Pure.

``pick_lock`` aimed at a lock is a ``break_in`` act whether it gives or not. The action check rolls even with nobody
there; those present where the hero stands (the street outside a door, the room a strongbox is in) notice at its band,
sleepers only on a failure. On a success the lock stays open (``LockOpened``) until its owner's day next turns; going
in is the next turn.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import LockOpened, RegardChanged, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.crime import places as P

OPEN_HOURS = 8  # a lock with no owner to come back stays open this long


@dataclass(frozen=True)
class Picked:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    rolls: tuple[dict[str, Any], ...] = ()
    record: dict[str, Any] = field(default_factory=dict)
    arrest: dict[str, Any] = field(default_factory=dict)
    attacker: str = ""
    refused: bool = False


def lock_of(simulation: Mapping[str, Any], target_id: str) -> str:
    """The place whose lock ``target_id`` is, when it is one the hero can reach: a strongbox where the hero stands,
    or the door of a place a road away (or of the place itself, from outside it); "" otherwise."""
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    world = L.world_of(simulation)
    boxed = P.strongbox_place(target_id)
    if boxed:
        return boxed if boxed == here and P.has_strongbox_at(simulation, boxed) else ""
    if target_id not in _d(world.get("locations")) or target_id == here:
        return ""
    near = any({_s(_d(route).get("from")), _s(_d(route).get("to"))} == {here, target_id}
               for route in _l(world.get("routes")))  # its door is a road away
    return target_id if near and P.shut(simulation, target_id) else ""


def _until(simulation: Mapping[str, Any], place_id: str) -> int:
    """Until the owner's day next turns (their next routine step); ``OPEN_HOURS`` with no owner."""
    owner = P.box_owner(simulation, place_id) if P.has_strongbox_at(simulation, place_id) else P.owner_of(
        L.world_of(simulation), place_id)
    now = L.now(simulation)
    return N.next_step_minute(simulation, owner, now) if owner else now + OPEN_HOURS * 60


def pick(simulation: Mapping[str, Any], target_id: str, *, turn_key: str) -> Picked:
    """A try at the lock: the check, the ``break_in`` act with whoever noticed, and the lock opened on a success."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import steal as S

    place_id = lock_of(simulation, target_id)
    if not place_id:
        return Picked(lines=["There is no lock like that here to pick."], refused=True)
    if not P.locked(simulation, target_id):
        return Picked(lines=["It isn't locked."], refused=True)
    world = L.world_of(simulation)
    owner = (P.box_owner(simulation, place_id) if P.strongbox_place(target_id) else P.owner_of(world, place_id))
    present = routines.present_now(simulation)[1]
    who = N.present(simulation, owner if owner in present else "")
    rolled = check(simulation, "pick_lock", target_id, turn_key=turn_key)
    band = rolled.band
    changes: list[StateChange] = [change for change in rolled.changes if not isinstance(change, RegardChanged)]
    from app.apps.rpg.rules.crime.chest import NAME as CHEST, is_chest

    name = ((CHEST if is_chest(simulation, place_id) else "the strongbox") if P.strongbox_place(target_id)
            else _s(_d(_d(world.get("locations")).get(place_id)).get("name")) or "the door")
    lines = [*rolled.lines[:1], *rolled.lines[2:]]
    done = band in N.DONE_BANDS
    if done:
        changes.append(LockOpened(target_id=target_id, until=_until(simulation, place_id)))
        lines.append(f"The lock of {name} gives." + (" It takes longer than it should." if band == "cost" else ""))
    else:
        lines.append(f"The lock of {name} holds, and the scrape of it carries.")
    law_id = L.law_at(simulation, place_id)
    committed = S._committed(simulation, who, kind="break_in", act_id=S.act_id_for(turn_key, 0), law_id=law_id,
                             place_id=place_id, victim_id=owner, taken=[], value=0, band=band, turn_key=turn_key,
                             changes=changes, lines=lines, rolls=tuple(rolled.rolls))
    return Picked(changes=committed.changes, lines=committed.lines, minutes=rolled.minutes, rolls=tuple(rolled.rolls),
                  record=dict(rolled.record), arrest=committed.arrest, attacker=committed.attacker)


__all__ = ["OPEN_HOURS", "Picked", "lock_of", "pick"]
