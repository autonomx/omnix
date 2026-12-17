"""The home and its children, day by day (docs/rpg/design/family.md, sections 6 to 8): what family's day rule
commits at each midnight for the hero's household. Pure; every value is decided here by code, keyed by its day.

- **a birth** on the due day (Q-386, Q-400): the child a new person of the world (``person:born:<first parent>:<day>``),
  tied ``by: birth`` to both parents (``kin:born:<child>:<parent>``), closeness 50 with a parent at the home and 30
  with one who isn't, their care begun (``cared`` with an able carer, else ``grace``);
- **care** (Q-388): ``cared`` while one carer is able (the hero at the home, a spouse keeping it, an adult close kin
  living there, the one they went with when the home was lost), ``grace`` the day none is, ``taken_in`` on the
  grace's 7th day by a close kin of the child's, else by the town; the other parent's trust −10 and the child's
  closeness −10 then, and nothing worse;
- **milestones** from a closed list by stage, each on a seeded day inside the stage (``family:milestone:<kind>``);
- **household expenses** on the world's week day (section 7): a hand's day wage a week for each adult resident
  beside the hero, half for a child, paid to the settlement's households where the purse holds it, else owed as
  arrears; never a cause for a carer to leave or a child to be taken in;
- **a spouse's request** to end the marriage, granted when it still stands the next day (Q-404);
- **the home lost** when property ended its holding (seized, lapsed, sold): the keeper goes with the children in
  their care, and a child left with no carer begins a grace.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    CareChanged, ChildBorn, ClosenessChanged, HomeLost, HouseholdOwed, MarriageEnded, MilestoneReached, PurseChanged,
    RegardChanged, StateChange,
)

GRACE_DAYS = 7
BORN_AT_HOME, BORN_AWAY = 50, 30
TAKEN_IN_COST = -10
MILESTONE_SPAN = 30  # days inside a stage a milestone may fall on
MILESTONES = {"infant": ("first_word", "first_steps"), "young_child": ("first_lessons", "first_friend"),
              "adolescent": ("first_wage",)}
MILESTONE_WORDS = {"first_word": "said a first word", "first_steps": "took a first step",
                   "first_lessons": "went to lessons for the first time", "first_friend": "made a first friend",
                   "first_wage": "earned a first wage"}
CHILD_NAME = "your child"  # until the player names them (the naming act is later work)


def _name(simulation: Mapping[str, Any], person: str) -> str:
    return _s(_d(K.people(simulation).get(person)).get("name")) or "Someone"


def _seed(simulation: Mapping[str, Any]) -> int:
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def _hero_at(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    return hero_location(simulation)


def _travelling(simulation: Mapping[str, Any]) -> set[str]:
    from app.apps.rpg.rules.routines import companions

    return set(companions(simulation))


def home_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(K.family_of(simulation).get("home"))


def able_carers(simulation: Mapping[str, Any], child: str, *, care: Mapping[str, Any] | None = None) -> list[str]:
    """Who can care for ``child`` today, where they live: the hero at the home, the home's keeper, an adult close kin
    living there, and the one they went with when the home was lost; in that order, each once."""
    care = _d(care if care is not None else _d(K.family_of(simulation).get("care")).get(child))
    home = home_of(simulation)
    where = _s(care.get("home")) or _s(home.get("place"))
    travelling = _travelling(simulation)
    found: list[str] = []
    if where and _hero_at(simulation) == where:
        found.append(K.HERO)
    keeper = _s(home.get("keeper"))
    if keeper and where == _s(home.get("place")) and K.alive(simulation, keeper) and keeper not in travelling:
        found.append(keeper)
    went_with = _s(care.get("with"))
    if went_with and K.alive(simulation, went_with) and went_with not in travelling:
        found.append(went_with)
    for kin in sorted(K.close_kin(simulation, child)):
        row = _d(K.people(simulation).get(kin))
        if (kin != K.HERO and where and _s(row.get("location_id")) == where and K.alive(simulation, kin)
                and not K.is_minor(simulation, kin) and kin not in travelling):
            found.append(kin)
    return list(dict.fromkeys(found))


# --- births ------------------------------------------------------------------------------------------------------------


def births(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """Each term whose due day has come, born that day (nothing ends a term early, Q-387)."""
    made: list[StateChange] = []
    lines: list[str] = []
    home = home_of(simulation)
    place = _s(home.get("place"))
    for expecting_id, row in sorted(_d(K.family_of(simulation).get("expecting")).items()):
        row = _d(row)
        if int(row.get("due") or 0) > day:
            continue
        parents = sorted(_s(parent) for parent in _l(row.get("parents")) if _s(parent))
        if not parents:
            continue
        child = f"person:born:{parents[0]}:{day}"
        other = next((parent for parent in parents if parent != K.HERO), "")
        where = place or _s(_d(K.people(simulation).get(other)).get("location_id"))
        person = {"id": child, "name": CHILD_NAME, "unnamed": True, "role": "", "description": "",
                  "location_id": where, "born": {"day": day, "exact": True}, "age_band": "child", "stage": "infant"}
        ties = [{"id": f"kin:born:{child}:{parent}", "kind": "parent", "a": parent, "b": child, "by": "birth",
                 "since": day} for parent in parents]
        care_row = {"state": "cared", "since": day, "home": where}
        able = able_carers(simulation, child, care=care_row)
        if not able:
            care_row = {"state": "grace", "since": day, "home": where}
        made.append(ChildBorn(expecting_id=expecting_id, person=person, ties=ties, care=care_row))
        for parent in parents:
            home_now = parent in able or (parent != K.HERO and _s(home.get("keeper")) == parent)
            made.append(ClosenessChanged(npc_id=child, with_id=parent, delta=BORN_AT_HOME if home_now else BORN_AWAY,
                                         reason="born", day=day))
        with_whom = f" with {_name(simulation, other)}" if other else ""
        lines.append(f"Your child{with_whom} is born." + ("" if able else
                                                          " There is no one at home to care for them."))
    return made, lines


# --- care -------------------------------------------------------------------------------------------------------------


def _taken_by(simulation: Mapping[str, Any], child: str) -> str:
    """A close kin of the child's who is in the world, not on the road with the hero, else the town."""
    travelling = _travelling(simulation)
    for kin in sorted(K.close_kin(simulation, child)):
        if kin != K.HERO and K.alive(simulation, kin) and not K.is_minor(simulation, kin) and kin not in travelling:
            return kin
    return "town"


def care_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """Each child in the hero's care moved by the state machine (section 8)."""
    made: list[StateChange] = []
    lines: list[str] = []
    for child, care in sorted(_d(K.family_of(simulation).get("care")).items()):
        care = _d(care)
        state = _s(care.get("state"))
        if state not in ("cared", "grace") or not K.alive(simulation, child):
            continue
        able = able_carers(simulation, child, care=care)
        name = _name(simulation, child)
        if state == "cared" and not able:
            made.append(CareChanged(npc_id=child, care={**care, "state": "grace", "since": day}))
            lines.append(f"No one is at home to care for {name}. Someone must be within {GRACE_DAYS} days.")
        elif state == "grace" and able:
            made.append(CareChanged(npc_id=child, care={**care, "state": "cared", "since": day}))
        elif state == "grace" and day - int(care.get("since") or 0) >= GRACE_DAYS:
            by = _taken_by(simulation, child)
            made.append(CareChanged(npc_id=child, care={**care, "state": "taken_in", "since": day, "by": by}))
            made.append(ClosenessChanged(npc_id=child, with_id=K.HERO, delta=TAKEN_IN_COST, reason="taken_in",
                                         day=day))
            for parent, word in sorted(K.close_kin(simulation, child).items()):
                if word == "parent" and parent not in (K.HERO, by) and K.alive(simulation, parent) and isinstance(
                        _d(simulation.get("relationship_state")).get(parent), Mapping):
                    made.append(RegardChanged(npc_id=parent, name=_name(simulation, parent), delta=TAKEN_IN_COST,
                                              reason="child_taken_in"))
            lines.append(f"{name} has been taken in by " + ("the town" if by == "town" else _name(simulation, by))
                         + ", with no one at home to care for them.")
    return made, lines


# --- milestones -------------------------------------------------------------------------------------------------------


def _stage_start(simulation: Mapping[str, Any], child: str, stage: str, care: Mapping[str, Any]) -> int:
    since = int(care.get("since") or 0)
    born = K.born_of(simulation, child)
    if not born:
        return since
    brisk = K.born_in_play(simulation, child) and born["exact"] and K.pace(simulation) == "brisk"
    year = K.year_days(simulation)
    offset = ({"infant": 0, "young_child": K.BRISK_INFANT_DAYS, "adolescent": K.BRISK_YOUTH_DAYS} if brisk else
              {"infant": 0, "young_child": year * K.INFANT_YEARS,
               "adolescent": year * int(K.AGES["youth"])}).get(stage, 0)
    return max(int(born["day"]) + offset, since if not K.born_in_play(simulation, child) else int(born["day"]))


def milestones_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """Each milestone of a child's stage whose seeded day has come, once."""
    family = K.family_of(simulation)
    made: list[StateChange] = []
    lines: list[str] = []
    for child, care in sorted(_d(family.get("care")).items()):
        care = _d(care)
        if _s(care.get("state")) not in ("cared", "grace") or not K.alive(simulation, child):
            continue
        stage = K.stage_of(simulation, child, day)
        had = {_s(_d(row).get("kind")) for row in _l(_d(family.get("milestones")).get(child))}
        start = _stage_start(simulation, child, stage, care)
        for kind in MILESTONES.get(stage, ()):
            if kind in had:
                continue
            when = start + rng_for(_seed(simulation), start, f"family:milestone:{kind}",
                                   stable_sub_index(child)).randrange(MILESTONE_SPAN)
            if day >= when:
                made.append(MilestoneReached(npc_id=child, kind=kind, day=day))
                lines.append(f"{_name(simulation, child).capitalize()} {MILESTONE_WORDS[kind]}.")
    return made, lines


# --- the household ----------------------------------------------------------------------------------------------------


def _residents(simulation: Mapping[str, Any]) -> tuple[int, int]:
    """(adults, children) living at the home beside the hero."""
    home = home_of(simulation)
    place = _s(home.get("place"))
    keeper = _s(home.get("keeper"))
    adults = 1 if keeper and K.alive(simulation, keeper) and keeper not in _travelling(simulation) else 0
    children = sum(1 for child, care in _d(K.family_of(simulation).get("care")).items()
                   if _s(_d(care).get("state")) in ("cared", "grace") and _s(_d(care).get("home")) == place
                   and K.alive(simulation, child))
    return adults, children


def household_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """The household's week, on the world's week day: paid where the purse holds it, else owed (section 7)."""
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.property import day_wage
    from app.apps.rpg.rules.economy.trade import purse

    home = home_of(simulation)
    settlement = _s(home.get("settlement"))
    if not home or not settlement or not market_trade.active(simulation):
        return [], []
    week = max(1, market_trade.week(simulation))
    if day % week or day <= int(home.get("since") or 0):
        return [], []
    adults, children = _residents(simulation)
    amount = (day_wage(simulation, settlement) * (2 * adults + children)) // 2
    if amount <= 0:
        return [], []
    if purse(simulation) >= amount:
        to = market_trade.payee(simulation, coin_book.households_of(settlement), "sink:households")
        return [PurseChanged(delta_copper=-amount, reason="household expenses", counterparty=to),
                HouseholdOwed(day=day, amount=amount, paid=True, days=week)], []
    owed = int(_d(K.family_of(simulation).get("household")).get("arrears") or 0) + week
    return [HouseholdOwed(day=day, amount=amount, paid=False, days=week)], [
        f"The household's week went unpaid; {owed} days are owed now."]


# --- a spouse's request, a home lost ------------------------------------------------------------------------------------


def requests_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """A spouse's request to end the marriage, still standing the day after it was made, ends it (Q-404)."""
    made: list[StateChange] = []
    lines: list[str] = []
    for npc_id, row in sorted(_d(K.family_of(simulation).get("requests")).items()):
        tie = K.partner_tie(simulation, K.HERO, npc_id)
        if tie.get("state") != "wed" or int(_d(row).get("day") or 0) >= day:
            continue
        separated = K.customs(simulation).get("marriages_end") is False
        made.append(MarriageEnded(tie_id=_s(tie.get("id")), day=day, by="them", separated=separated))
        lines.append(f"{_name(simulation, npc_id)} has ended your marriage." if not separated else
                     f"{_name(simulation, npc_id)} has left you: separated, still married by their custom.")
    return made, lines


def home_lost(simulation: Mapping[str, Any], day: int, why: str) -> tuple[list[StateChange], list[str]]:
    """The home lost (section 7): the keeper goes with the children in their care, still cared for; a child with no
    one left begins a grace."""
    home = home_of(simulation)
    keeper = _s(home.get("keeper"))
    keeper_ok = bool(keeper) and K.alive(simulation, keeper)
    made: list[StateChange] = [HomeLost(day=day, why=why)]
    lines = ["Your home is lost" + (f": {why}." if why else ".")]
    for child, care in sorted(_d(K.family_of(simulation).get("care")).items()):
        care = _d(care)
        if _s(care.get("state")) not in ("cared", "grace") or _s(care.get("home")) != _s(home.get("place")):
            continue
        if keeper_ok:
            made.append(CareChanged(npc_id=child, care={**care, "home": "", "with": keeper}))
        elif _s(care.get("state")) == "cared":
            made.append(CareChanged(npc_id=child, care={**care, "home": "", "state": "grace", "since": day}))
            lines.append(f"No one is left to care for {_name(simulation, child)}. "
                         f"Someone must be within {GRACE_DAYS} days.")
    return made, lines


def home_ended(simulation: Mapping[str, Any]) -> str:
    """Why the home's holding has ended, by property's own record ("" while it holds)."""
    from app.apps.rpg.rules.economy.property import HELD, holdings

    home = home_of(simulation)
    holding = _s(home.get("holding_id"))
    if _s(home.get("kind")) != "holding" or not holding:
        return ""
    state = _s(_d(holdings(simulation).get(holding)).get("state"))
    return state if state and state != HELD else ""


def home_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """The household's part of family's day rule, in order: births, then care, milestones, requests and the
    week's expenses; a home whose holding ended is lost first."""
    from app.apps.rpg.foundation.state.reducer import reduce

    made: list[StateChange] = []
    lines: list[str] = []
    why = home_ended(simulation)
    steps = [lambda sim: home_lost(sim, day, why)] if why else []
    steps += [lambda sim: births(sim, day), lambda sim: care_day(sim, day), lambda sim: milestones_day(sim, day),
              lambda sim: requests_day(sim, day), lambda sim: household_day(sim, day)]
    document: dict[str, Any] = {"simulation_state": dict(simulation)}
    for step in steps:
        changes, said = step(_d(_sections.simulation_state_of(document)))
        if changes:
            document, _ = reduce(document, list(changes))
        made += changes
        lines += said
    return made, lines
