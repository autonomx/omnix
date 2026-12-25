"""Somebody held goes free (docs/rpg/design/stealth-and-intrigue.md, section 15). Pure.

What freeing does, whichever way was used: a member is with the party again, or waits where they were freed while it is
full; anybody else walks with the hero (``led``, one at a time) until they are safe. Freeing a captive is no offence and
is remembered: twenty of trust with whoever they take the hero for (``as_seen`` says who). A law's prisoner is another
matter: that is a ``jailbreak``, and they are sought.
"""
from __future__ import annotations

from typing import Any, Collection, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import captives_book as CB
from app.apps.rpg.foundation.state.changes import (
    CaptiveFreed,
    CaptiveLed,
    OtherDoerMoved,
    RegardChanged,
    StandingChanged,
    StateChange,
)
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.foundation.state.reads import person_name as name_of
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.party_book import member

RESCUED = "rescued"
RESCUED_TRUST = 20
TOOK = "took_captive"
TOOK_TRUST = -10  # of each captor fought for a captive, and of their group once if one knew the hero


def place_name(simulation: Mapping[str, Any], place_id: str) -> str:
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id))
    return _s(row.get("name")) or place_id


def leading(simulation: Mapping[str, Any]) -> str:
    """Whoever the hero leads already, freed or taken in for a law: one at a time."""
    from app.apps.rpg.rules.crime import wanted

    return captives.led(simulation) or _s(wanted.escort(simulation).get("npc_id"))


def freed(simulation: Mapping[str, Any], npc_id: str, how: str, *, regard: bool = True) -> tuple[list[StateChange], list[str]]:
    """A captive freed by the hero, where the hero stands beside them; nothing for somebody nobody holds."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.settings import party_size as limit

    row = captives.row_of(simulation, npc_id)
    if not row:
        return [], []
    name, place, now = name_of(simulation, npc_id), _s(row.get("place_id")), L.now(simulation)
    theirs = member(simulation, npc_id) is not None
    changes: list[StateChange] = [CaptiveFreed(npc_id=npc_id, how=how, place_id=place, rejoin=theirs,  # type: ignore[arg-type]
                                               limit=limit(simulation) if theirs else 0, since=now)]
    if regard:
        changes.append(RegardChanged(npc_id=npc_id, name=name, delta=RESCUED_TRUST, reason=RESCUED))
    if theirs:
        return changes, [f"{name} is free."]
    if leading(simulation):
        return changes, [f"{name} is free, and goes their own way."]
    changes.append(CaptiveLed(npc_id=npc_id, by=_s(row.get("by")), place_id=place))
    return changes, [f"{name} is free, and comes with you until they are safe."]


def act_of(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, dict[str, Any]]:
    """The act a law holds somebody for, with its id."""
    from app.apps.rpg.rules.crime import others

    return next(((act_id, _d(act)) for act_id, act in sorted(others.acts(simulation).items())
                 if _d(_d(_d(act).get("doers")).get(npc_id)).get("state") == "held"), ("", {}))


def broken_out(simulation: Mapping[str, Any], npc_id: str) -> tuple[list[StateChange], list[str]]:
    """A law's prisoner out of their cell by the hero's doing: sought from now on, and with the hero until they are
    safe. No trust is owed for it here: the act is a crime, and what it does is the ``jailbreak``'s."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import others
    from app.apps.rpg.rules.party.join import home

    act_id, act = act_of(simulation, npc_id)
    if not act_id:
        return [], []
    day, name = L.today(simulation), name_of(simulation, npc_id)
    held_at = _s(_d(_d(act.get("doers")).get(npc_id)).get("place_id"))
    place = others.hideout(simulation, act, npc_id, day) or home(simulation, npc_id)
    changes: list[StateChange] = [OtherDoerMoved(act_id=act_id, npc_id=npc_id, state="sought", place_id=place,
                                                 reward=others.reward_for(simulation, act), day=day)]
    if leading(simulation):
        return changes, [f"{name} is out of the cell, and goes their own way."]
    changes.append(CaptiveLed(npc_id=npc_id, by=_s(act.get("law_id")), place_id=held_at))
    return changes, [f"{name} is out of the cell, and comes with you until they are safe."]


def grudge(simulation: Mapping[str, Any], npc_id: str, fought: Collection[str]) -> list[StateChange]:
    """What the captors who lived think of whoever took a captive from them in a fight; and their group, where one of
    them knew the hero. A price paid, or a captive gone without a sight of anybody, is nobody's grudge."""
    from app.apps.rpg.rules.intrigue import marks

    world = _d(_sections.world_model_of(simulation))
    living = [npc for npc in sorted(fought) if _d(_d(world.get("npcs")).get(npc))
              and _d(_d(world.get("npcs")).get(npc)).get("dead") is not True]
    changes: list[StateChange] = [RegardChanged(npc_id=npc, name=name_of(simulation, npc), delta=TOOK_TRUST, reason=TOOK)
                                  for npc in living]
    group = captives.group_of(simulation, captives.row_of(simulation, npc_id))
    if group and any(marks.knows(simulation, npc) for npc in living):
        changes.append(StandingChanged(group_id=group, delta=TOOK_TRUST, source=TOOK))
    return changes


def _settlement(simulation: Mapping[str, Any], place_id: str) -> str:
    from app.apps.rpg.rules.crime import law as L

    return settlement_of(L.world_of(simulation), place_id) or L.law_at(simulation, place_id)


def safe(simulation: Mapping[str, Any], here: str) -> bool:
    """Whether whoever the hero leads is out of reach here of those who held them: in a settlement that isn't where
    they were held, or at home, on no ground of theirs; a law's prisoner, on another law's ground or where none is."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.whose_place import group_of_place
    from app.apps.rpg.rules.party.join import home

    row = _d(captives.part(simulation).get(CB.LED))
    npc_id, by, held_at = _s(row.get("npc_id")), _s(row.get("by")), _s(row.get("place_id"))
    if not npc_id or not here or here == held_at:
        return False
    world = L.world_of(simulation)
    settled = _settlement(simulation, here)
    if by in {L.law_of_row(one) for one in L.rows(world)}:
        law = L.law_at(simulation, here)
        return law != by if law else bool(settled) and settled != _settlement(simulation, held_at)
    group = captives.group_of(simulation, row)
    if group and group_of_place(world, here) == group:
        return False
    return here == home(simulation, npc_id) or (bool(settled) and settled != _settlement(simulation, held_at))


def arrived(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """Whoever the hero leads takes their leave where they are safe."""
    from app.apps.rpg.rules.routines import hero_location

    row = _d(captives.part(simulation).get(CB.LED))
    if not row:
        return [], []
    npc_id = _s(row.get("npc_id"))
    if not captives.led(simulation):  # they died on the way
        return [CaptiveLed()], []
    if not safe(simulation, hero_location(simulation)):
        return [], []
    return [CaptiveLed()], [f"{name_of(simulation, npc_id)} is safe here, and takes their leave of you."]


__all__ = ["RESCUED", "RESCUED_TRUST", "TOOK", "act_of", "arrived", "broken_out", "freed", "grudge", "leading", "name_of", "place_name", "safe"]
