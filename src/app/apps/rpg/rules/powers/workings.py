"""Workings (docs/rpg/design/powers.md, section 10): a power that takes hours and something it uses up. The hero works
it, outside a fight, and its hours pass as a wait's do (``session/turn/working.py``); what it needs is at hand as it
begins and paid as it ends. Pure.

- ``begin``: whether one can be worked now, and on what.
- ``finish``: the hours over: paid for, its one check rolled, and what it does. A strong roll or a success does it; "at
  a cost" does it and brings what its source risks; a failure pays too, but keeps half of what it uses up.

What each kind does is another rule's: a **ward** halves the chance a band comes to tonight's camp (``wayside``,
``rest``), a **seek** reads where the world has somebody (``routines``), an **open** makes a place's ward give way
(``wards``), a **mend** makes a ride whole or a companion well.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionHpChanged, HpChanged, RideMarked, StateChange, WorkingDone
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ability_use, checks
from app.apps.rpg.rules.combat.fighters import companions, hero_hp, skills_of
from app.apps.rpg.rules.combat.runtime_core import combat_seed
from app.apps.rpg.rules.crime.notice import Present
from app.apps.rpg.rules.powers import contract, paying, risk, things, wards
from app.apps.rpg.rules.powers.trail import Use
from app.apps.rpg.rules.routines import clock, hero_location

BASE, PER_TIER = 8, 2  # its difficulty, but a ward's own strength for one worked against a ward
FAR_REACHING = 3  # the tier from which a seeking reaches past the hero's region
NOTHING_FOUND = "It finds nothing within its reach."
DONE = ("strong", "success", "cost")


@dataclass(frozen=True)
class Working:
    """One the hero sets about: what it is, and what it is worked on."""

    power: contract.Power
    kind: str
    minutes: int
    difficulty: int
    target: str = ""
    on: str = ""  # what it is worked on, by name
    ward: wards.Ward | None = None


@dataclass(frozen=True)
class Finished:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    band: str = ""
    rolls: tuple[dict[str, Any], ...] = ()
    record: dict[str, Any] = field(default_factory=dict)
    arrest: dict[str, Any] = field(default_factory=dict)
    attacker: str = ""
    used: tuple[Use, ...] = ()
    lacking: str = ""  # what it needs that isn't there any more: it is broken off, and nothing is paid


def is_working(ability: Mapping[str, Any]) -> bool:
    return bool(contract.working_of(ability)[0])


# -- what it is worked on ---------------------------------------------------------------------------------------------------

def _rides(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's broken rides that are here and not stolen."""
    from app.apps.rpg.rules.rides import BROKEN, STOLEN, WITH_PARTY, place_of, ride_rows

    here = hero_location(simulation)
    return [row for row in ride_rows(simulation) if row.get(BROKEN) is True and row.get(STOLEN) is not True
            and (place_of(row)[0] == WITH_PARTY or place_of(row)[1] == here)]


def _hurt(row: Mapping[str, Any]) -> bool:
    return int(row.get("hp") or 0) < int(row.get("max_hp") or 16)


def mendable(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What a mending could be worked on here, (id, name): companions who have lost health, and broken rides."""
    return [*((_s(row.get("npc_id")), _s(row.get("name"))) for row in map(_d, companions(simulation)) if _hurt(row)),
            *((_s(row.get("item_id")), f"the {_s(row.get('name'))}") for row in _rides(simulation))]


def _sought(simulation: Mapping[str, Any], target: str) -> str:
    """The name of somebody or something the hero has met or heard of; "" for what they don't know."""
    from app.apps.rpg.rules.hero_knowledge import known_entries, world_entries

    entry = _d(world_entries(simulation).get(target))
    known = target in known_entries(simulation) or any(target == _s(row.get("npc_id")) for row in map(_d, companions(simulation)))
    return _s(entry.get("name")) if known and entry.get("family") in {"person", "item"} else ""


def seekable(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Whom and what the hero could name for a seeking, (id, name)."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    return [(entry, name) for entry in known_entries(simulation) if (name := _sought(simulation, entry))]


def begin(document: Mapping[str, Any], ability: Mapping[str, Any], target: str = "") -> tuple[Working | None, str]:
    """What the hero sets about, or why they can't: nothing is paid, and no time has passed."""
    refusal = ability_use.not_ready(document, ability)
    power = contract.power_of(ability)
    if refusal or power is None:
        return None, refusal or "That is no working."
    simulation = _d(_sections.simulation_state_of(document))
    kind, hours = contract.working_of(ability)
    begun = Working(power, kind, hours * 60, BASE + PER_TIER * power.strength)
    if kind == contract.WARDING:
        return _camp(simulation, begun)
    if kind == contract.SEEKING:
        name = _sought(simulation, target)
        if not name:
            return None, (f"{power.name} seeks only someone or something you have met or heard of by name." if target
                          else f"Whom or what is {power.name} to seek?")
        return _on(begun, target, name), ""
    if kind == contract.UNWARDING:
        ward, why = wards.one_for(simulation, target, power)
        if ward is None:
            return None, why
        return Working(power, kind, begun.minutes, ward.strength, ward.ward_id, ward.name, ward), ""
    could = mendable(simulation)
    named = next((row for row in could if row[0] == target), None) if target else could[0] if len(could) == 1 else None
    if named is None:
        return None, ("Which is it to mend? " + ", ".join(name for _id, name in could) + "." if could and not target
                      else f"{power.name} mends a companion who has lost health, or a broken ride that is here.")
    return _on(begun, *named), ""


def _on(begun: Working, target: str, name: str) -> Working:
    return Working(begun.power, begun.kind, begun.minutes, begun.difficulty, target, name)


def _camp(simulation: Mapping[str, Any], begun: Working) -> tuple[Working | None, str]:
    from app.apps.rpg.rules.wayside import in_the_wild

    here = hero_location(simulation)
    if not in_the_wild(simulation):
        return None, f"{begun.power.name} guards a camp in the wild: there is none to make here."
    if wards.camp_warded(simulation, here):
        return None, "Your camp here is warded until dawn already."
    return _on(begun, here, "the camp"), ""


def _still_there(simulation: Mapping[str, Any], work: Working) -> bool:
    """Whether what a mending is worked on is still here when its hours are over."""
    if work.kind != contract.MENDING:
        return True
    return any(_s(_d(row).get("npc_id")) == work.target for row in companions(simulation)) \
        or any(_s(row.get("item_id")) == work.target for row in _rides(simulation))


# -- its end ----------------------------------------------------------------------------------------------------------------

def finish(document: Mapping[str, Any], ability: Mapping[str, Any], work: Working, *, turn_key: str, who: Present,
           again: int = 0) -> Finished:
    """The hours over, with the campaign as it stands then: ``who`` was there to notice as it began, ``again``: how
    often the same was tried on the same thing in the two hours before. A repeat costs all it costs, and teaches nothing."""
    simulation = _d(_sections.simulation_state_of(document))
    lacking = ability_use.not_ready(document, ability) or (
        "" if _still_there(simulation, work) else f"{work.on[:1].upper()}{work.on[1:]} isn't here any more.")
    if lacking:
        return Finished(lacking=lacking)
    power, ability_id = work.power, _s(ability.get("ability_id"))
    skill = power.rolls_with
    seed = combat_seed({}, "power:working", _s(_sections.rng_seed_of(simulation)), turn_key, ability_id, work.target)
    rolled = checks.check(simulation, checks.WORKING, work.target, turn_key=turn_key, difficulty=work.difficulty,
                          worked=checks.Worked(ability_id, power.name, skill, _s(_d(skills_of(simulation).get(skill)).get("attribute")),
                                               seed, on=work.on, again=again))
    band, done = rolled.band, rolled.band in DONE
    _supply, count = contract.supply_of(ability)
    # Its use teaches on top of what its roll has taught, when both are practice in one skill.
    practised = [change for change in rolled.changes if change.type == "skill_progressed"]
    changes: list[StateChange] = [*rolled.changes, *ability_use.spend(
        reduce(document, practised)[0] if practised else document, ability, turn_key=turn_key, supplies=None if done else count - count // 2, teaches=not again)]
    lines = [*rolled.lines, *paying.told(changes)]
    if not done:
        lines.append(f"{power.name} comes to nothing." + (" Half of what it takes is saved." if count > 1 else ""))
    if band == "cost" or _natural(rolled) == 1:
        turned = _backlash(simulation, power, changes)
        changes += turned
        lines += [f"It turns on you: {-turned[0].delta} health."] if turned else []
    here = hero_location(simulation)
    row = WorkingDone(ability_id=ability_id, name=power.name, working=work.kind, target_id=work.target, band=band,  # type: ignore[arg-type]
                      place_id=here, at=clock(simulation),
                      camp_until=things.dawn_after(simulation) if done and work.kind == contract.WARDING else None,
                      ward_told=work.ward.ward_id if work.ward and not done and work.ward.owner else "")
    changes.append(row)
    if work.ward is not None:
        return _against(simulation, work, work.ward, row, changes, lines, rolled, turn_key=turn_key, who=who)
    if done:
        made, told = _effect(simulation, work)
        changes += made
        lines.append(told)
    return Finished(changes, lines, band, tuple(rolled.rolls), dict(rolled.record), used=(Use("player", power, here),))


def _natural(rolled: checks.CheckOutcome) -> int:
    return next((change.natural for change in rolled.changes if change.type == "check_resolved"), 0)


def _backlash(simulation: Mapping[str, Any], power: contract.Power, paid: list[StateChange]) -> list[HpChanged]:
    """A tenth of the hero's full health for each tier, never below 1: once, whichever of the two brought it."""
    if risk.of(simulation, power) != contract.BACKLASH:
        return []
    health, most = hero_hp(simulation)
    left = health + sum(change.delta for change in paid if isinstance(change, HpChanged))
    taken = min(max(1, most * power.strength // 10), left - 1)
    return [HpChanged(delta=-taken)] if taken > 0 else []


def _effect(simulation: Mapping[str, Any], work: Working) -> tuple[list[StateChange], str]:
    if work.kind == contract.WARDING:
        return [], "The camp you make here tonight is warded until dawn."
    if work.kind == contract.SEEKING:
        return _found(simulation, work)
    hurt = next((_d(row) for row in companions(simulation) if _s(_d(row).get("npc_id")) == work.target), {})
    if hurt:
        return ([CompanionHpChanged(npc_id=work.target, hp=int(hurt.get("max_hp") or 16))],
                f"{work.on} is whole again.")
    from app.apps.rpg.rules.rides import BROKEN

    return [RideMarked(item_id=work.target, marks={BROKEN: False})], f"{work.on[:1].upper()}{work.on[1:]} is whole again."


# -- seeking ------------------------------------------------------------------------------------------------------------------

def _whereabouts(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The place somebody is at now, and their settlement for one at a home that is no place; "" for the dead, those
    gone, and those keeping out of sight."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.others import HIDING

    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    found = routines.whereabouts(simulation, clock(simulation)).get(npc_id)
    if not person or person.get("dead") is True or found is None or found.activity == HIDING:
        return ""
    return found.location_id or (_s(person.get("location_id")) if found.activity else "")


def _whereabouts_of_thing(simulation: Mapping[str, Any], item_id: str) -> list[str]:
    """The places a thing of the world is at: with the party, then where one lies, then where one is sold."""
    from app.apps.rpg.rules.interactions.items import inventory_items
    from app.apps.rpg.rules.powers.learning import sellers_of

    packs = [_d(row) for each in companions(simulation) for row in _l(_d(_d(each).get("inventory")).get("items"))]
    held = any(things.is_it(row, item_id) for row in (*inventory_items(simulation), *packs))
    lying = _d(_d(simulation.get("world_items")).get("by_location"))
    lies = [place for place, rows in sorted(lying.items()) if any(things.is_it(_d(row), item_id) for row in _l(rows))]
    world = _d(_sections.world_model_of(simulation))
    people, stalls = _d(world.get("npcs")), _d(world.get("providers"))
    sold = [_whereabouts(simulation, seller) if seller in people else _s(_d(stalls.get(seller)).get("location_id"))
            for seller in sellers_of(world, item_id)]
    return [place for place in dict.fromkeys([hero_location(simulation) if held else "", *lies, *sold]) if place]


def _found(simulation: Mapping[str, Any], work: Working) -> tuple[list[StateChange], str]:
    """Where it is, by the settlement or the site it is in; the one answer for every reason there is none. Of a thing there
    are several of, the first in this region that can be told, else the first beyond it: one hidden or too far hides no other."""
    from app.apps.rpg.rules.crime.law import settlement_of
    from app.apps.rpg.rules.ways import indoors

    world = _d(_sections.world_model_of(simulation))
    places = _d(world.get("locations"))
    here = _s(_d(places.get(hero_location(simulation))).get("region_id"))
    told: list[tuple[bool, str, dict[str, Any], dict[str, Any]]] = []
    for place in ([_whereabouts(simulation, work.target)] if work.target in _d(world.get("npcs"))
                  else _whereabouts_of_thing(simulation, work.target)):
        row = _d(places.get(place))
        site, far = _d(places.get(_s(row.get("site_id")))) or row, _s(row.get("region_id")) != here
        if row and True not in (row.get("hidden"), site.get("hidden")) and (not far or work.power.strength >= FAR_REACHING):
            told.append((far, place, row, site))
    if not told:
        return [], NOTHING_FOUND
    far, place, row, site = min(told, key=lambda one: one[0])
    named = _s(_d(places.get(settlement_of(world, place))).get("name"))
    if not named and (site is not row or not indoors(world, place)):
        named = _s(site.get("name"))
    # A house that belongs to no settlement: the region, since the very house is never given away.
    named = named or _s(_d(_d(world.get("regions")).get(_s(row.get("region_id")))).get("name"))
    if not named and far:
        return [], NOTHING_FOUND
    from app.apps.rpg.rules.intrigue.captives import sought_out

    very_place = named == _s(row.get("name")) and site is row
    return ([*sought_out(simulation, work.target, named, known=very_place)],
            f"{work.on} is in {named or 'this region'} now.")


# -- against a ward -----------------------------------------------------------------------------------------------------------

def _against(simulation: Mapping[str, Any], work: Working, ward: wards.Ward, row: WorkingDone, changes: list[StateChange],
             lines: list[str], rolled: checks.CheckOutcome, *, turn_key: str, who: Present) -> Finished:
    """One worked against a ward: a ``break_in``, whether it gives or not, and noticed as one."""
    from app.apps.rpg.rules.crime.steal import act_id_for

    done = rolled.band in DONE
    if done:
        opened, told = wards.given_way(simulation, ward, work.power.name)
        changes += opened
        lines.append(told)
    act = wards.act_against(simulation, ward, work.power, band=rolled.band, changes=changes, lines=lines,
                            rolls=tuple(rolled.rolls), turn_key=turn_key, who=who)
    changes, lines = list(act.changes), list(act.lines)
    if row.ward_told and not wards.told_of_failure(simulation, ward):  # whatever its job, it saw who failed on it: once
        told_of, said = wards.told_owner(simulation, ward, changes)
        changes += told_of
        lines += said
    return Finished(changes, lines, rolled.band, tuple(rolled.rolls), dict(rolled.record), act.arrest, act.attacker,
                    (Use("player", work.power, ward.place_id, on_owner=True, act_id=act_id_for(turn_key, 0)),))


__all__ = ["DONE", "Finished", "NOTHING_FOUND", "Working", "begin", "finish", "is_working", "mendable", "seekable"]
