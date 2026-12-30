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

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state.changes import (
    CareChanged, CarerPaid, CarerRemoved, ChildBorn, ClosenessChanged, HomeLost, HouseholdOwed, MarriageAsked,
    HomeSet, MarriageEnded, MilestoneReached, PersonProfiled, PurseChanged, RegardChanged, StateChange, StrainCounted,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.belief.cultures import family_custom
from app.apps.rpg.rules.dialogue.profiles import PLAIN, TRAITS
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.property import HELD, day_wage
from app.apps.rpg.rules.politics.matches import ended
from app.apps.rpg.rules.family.scenes import children_at_home
from app.apps.rpg.rules.party.romance import PAST, ending
from app.apps.rpg.rules.wording import sentence
from app.apps.rpg.foundation.state.reads import hero_location as _hero_at
from app.apps.rpg.foundation.state.reads import seed_of as _seed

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
    for carer, row in sorted(_d(K.family_of(simulation).get("carers")).items()):  # paid carers, at the home only
        row = _d(row)
        if (where and where == _s(home.get("place")) and _s(row.get("settlement")) == _s(home.get("settlement"))
                and (carer.startswith("carer:hand:") or (K.alive(simulation, carer) and not K.is_minor(simulation, carer)
                                                         and carer not in travelling))):
            found.append(carer)
    for kin in sorted(K.close_kin(simulation, child)):
        row = _d(K.people(simulation).get(kin))
        if (kin != K.HERO and where and _s(row.get("location_id")) == where and K.alive(simulation, kin)
                and not K.is_minor(simulation, kin) and kin not in travelling):
            found.append(kin)
    return list(dict.fromkeys(found))


# --- births ------------------------------------------------------------------------------------------------------------


def _born_home(simulation: Mapping[str, Any], row: Mapping[str, Any], other: str, place: str) -> tuple[str, str]:
    """Where a child lives from their birth (section 8, Q-400), from the parents as they are that day: the couple's
    home while they are together; parted, the home chosen at the parting (``home_with``), else the hero's if they
    have one; the other parent dead, the hero's. (where, the parent they live with away from the hero's home)."""
    other_home = _s(_d(K.people(simulation).get(other)).get("location_id"))
    together = bool(other) and _s(K.partner_tie(simulation, K.HERO, other).get("state")) in K.CURRENT
    if not other or not K.alive(simulation, other) or together:
        return place or other_home, ""
    if _s(row.get("home_with")) == "partner" or not place:
        return other_home, other
    return place, ""


def child_profile(simulation: Mapping[str, Any], child: str, parents: Sequence[str], day: int) -> dict[str, Any]:
    """A born child's temper and interests (section 8): each trait the parents' mean, moved a step by a seeded roll
    (``family:temper``), from the profiles' closed lists; an interest or two of the parents'. Never romance."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    rng = rng_for(_seed(simulation), day, "family:temper", stable_sub_index(child))
    profiles = [profile_of(simulation, parent) for parent in parents if parent != K.HERO]
    temperament = {}
    for trait in TRAITS:
        values = [profile.trait(trait) for profile in profiles] or [PLAIN]
        temperament[trait] = max(1, min(5, round(sum(values) / len(values)) + rng.choice((-1, 0, 0, 1))))
    interests = sorted({interest for profile in profiles for interest in profile.interests})
    picked = sorted(rng.sample(interests, min(2, len(interests)))) if interests else []
    return {"temperament": temperament, "interests": picked, "romance": "closed", "marriage": "never",
            "children": "never"}


def births(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """Each term whose due day has come, born that day (nothing ends a term early, Q-387)."""
    made: list[StateChange] = []
    lines: list[str] = []
    home = home_of(simulation)
    place = _s(home.get("place"))
    taken = set(K.people(simulation))
    for expecting_id, row in sorted(_d(K.family_of(simulation).get("expecting")).items()):
        row = _d(row)
        if int(row.get("due") or 0) > day:
            continue
        parents = sorted(_s(parent) for parent in _l(row.get("parents")) if _s(parent))
        if not parents:
            continue
        child = base = f"person:born:{parents[0]}:{day}"
        count = 1
        while child in taken:  # two born the same day to one parent (two partners' terms) are two people
            count += 1
            child = f"{base}:{count}"
        taken.add(child)
        other = next((parent for parent in parents if parent != K.HERO), "")
        where, with_whom_lives = _born_home(simulation, row, other, place)
        person = {"id": child, "name": CHILD_NAME, "unnamed": True, "role": "", "description": "",
                  "location_id": where, "born": {"day": day, "exact": True}, "age_band": "child", "stage": "infant",
                  "pronouns": pronouns.seeded(child)}
        ties = [{"id": f"kin:born:{child}:{parent}", "kind": "parent", "a": parent, "b": child, "by": "birth",
                 "since": day} for parent in parents]
        care_row = {"state": "cared", "since": day, "home": where, **({"with": with_whom_lives}
                                                                     if with_whom_lives else {})}
        able = able_carers(simulation, child, care=care_row)
        if not able:
            care_row = {"state": "grace", "since": day, "home": where}
        made.append(ChildBorn(expecting_id=expecting_id, person=person, ties=ties, care=care_row))
        made.append(PersonProfiled(npc_id=child, profile=child_profile(simulation, child, parents, day)))
        for parent in parents:
            home_now = parent in able or (parent != K.HERO and _s(home.get("keeper")) == parent)
            made.append(ClosenessChanged(npc_id=child, with_id=parent, delta=BORN_AT_HOME if home_now else BORN_AWAY,
                                         reason="born", day=day))
        with_whom = f" with {_name(simulation, other)}" if other else ""
        lines.append(f"Your child{with_whom} is born. They wait for a name." + (
            "" if able else " There is no one at home to care for them."))
    return made, lines


# --- care -------------------------------------------------------------------------------------------------------------


def able_kin(simulation: Mapping[str, Any], kin: Iterable[str]) -> list[str]:
    """Those of ``kin`` who can take a child in, by id: grown, alive, not the hero, not on the road with them."""
    travelling = _travelling(simulation)
    return [person for person in sorted(set(kin)) if person != K.HERO and K.alive(simulation, person)
            and not K.is_minor(simulation, person) and person not in travelling]


def _taken_by(simulation: Mapping[str, Any], child: str) -> str:
    """A close kin of the child's who is in the world, not on the road with the hero, else the town."""
    return next(iter(able_kin(simulation, K.close_kin(simulation, child))), "town")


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
    infancy = K.BRISK_INFANT_DAYS if brisk else year * K.INFANT_YEARS
    offset = {"infant": max(infancy * 2 // 3, infancy - MILESTONE_SPAN),  # no child walks in its first weeks
              "young_child": infancy,
              "adolescent": K.BRISK_YOUTH_DAYS if brisk else year * int(K.AGES["youth"])}.get(stage, 0)
    return max(int(born["day"]) + offset, since if not K.born_in_play(simulation, child) else int(born["day"]))


def _infancy_left(simulation: Mapping[str, Any], child: str, start: int) -> int:
    """The days of infancy left at ``start``: an infant's milestones fall inside it."""
    return next((days for days in range(MILESTONE_SPAN)
                 if K.stage_of(simulation, child, start + days) != "infant"), MILESTONE_SPAN)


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
        span = min(MILESTONE_SPAN, max(1, _infancy_left(simulation, child, start))) if stage == "infant" \
            else MILESTONE_SPAN
        for kind in MILESTONES.get(stage, ()):
            if kind in had:
                continue
            when = start + rng_for(_seed(simulation), start, f"family:milestone:{kind}",
                                   stable_sub_index(child)).randrange(span)
            if day >= when:
                made.append(MilestoneReached(npc_id=child, kind=kind, day=day))
                lines.append(f"{sentence(_name(simulation, child))} {MILESTONE_WORDS[kind]}.")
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


def _weeks_asked(since: int, today: int, until: int, week: int) -> int:
    """How many of the world's week days fall after ``today`` (and after ``since``) to ``until``."""
    return max(0, until // week - max(today, since) // week)


def family_due(simulation: Mapping[str, Any], *, today: int, until: int) -> int:
    """What ``household_day`` and ``wages_day`` will take for the days after ``today`` to ``until``, in copper."""
    if not market_trade.active(simulation):
        return 0
    week, home, due = max(1, market_trade.week(simulation)), home_of(simulation), 0
    if settlement := _s(home.get("settlement")):
        due += _week_costs(simulation, settlement) * _weeks_asked(int(home.get("since") or 0), today, until, week)
    for carer, row in _d(K.family_of(simulation).get("carers")).items():
        if carer.startswith("carer:hand:") or K.alive(simulation, carer):
            due += int(_d(row).get("wage") or 0) * _weeks_asked(int(_d(row).get("since") or 0), today, until, week)
    return due


def _week_costs(simulation: Mapping[str, Any], settlement: str) -> int:
    """What a week of the household costs in ``settlement``, by who lives there."""
    adults, children = _residents(simulation)
    return max(0, (day_wage(simulation, settlement) * (2 * adults + children)) // 2)


def household_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """The household's week, on the world's week day: paid where the purse holds it, else owed (section 7)."""
    from app.apps.rpg.rules.economy.trade import purse

    home = home_of(simulation)
    settlement = _s(home.get("settlement"))
    if not home or not settlement or not market_trade.active(simulation):
        return [], []
    week = max(1, market_trade.week(simulation))
    if day % week or day <= int(home.get("since") or 0):
        return [], []
    amount = _week_costs(simulation, settlement)
    if amount <= 0:
        return [], []
    if purse(simulation) >= amount:
        to = market_trade.payee(simulation, coin_book.households_of(settlement), "sink:households")
        return [PurseChanged(delta_copper=-amount, reason="household expenses", counterparty=to),
                HouseholdOwed(day=day, amount=amount, paid=True, days=week)], []
    owed = int(_d(K.family_of(simulation).get("household")).get("arrears") or 0) + week
    return [HouseholdOwed(day=day, amount=amount, paid=False, days=week)], [
        f"The household's week went unpaid; {owed} days are owed now."]


# --- paid carers, strain, absence ---------------------------------------------------------------------------------------

QUITS_AT = 14  # a paid carer's own unpaid days before they quit (section 8)
STRAIN_TRUST, STRAIN_DAYS = -20, 14  # a spouse's trust this low this many days running asks for an end (section 6)
ABSENCE_FLOOR = 50  # closeness below this falls a point a week while the hero is away more than a season


def wages_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """Each paid carer's week, on the world's week day, from the purse; a carer unpaid 14 days running quits, and
    only that carer (section 8). A named carer who died leaves the set."""
    from app.apps.rpg.rules.economy.trade import purse

    carers = _d(K.family_of(simulation).get("carers"))
    if not carers:
        return [], []
    made: list[StateChange] = []
    lines: list[str] = []
    for carer, row in sorted(carers.items()):
        if not carer.startswith("carer:hand:") and not K.alive(simulation, carer):
            made.append(CarerRemoved(carer_id=carer, why="died", day=day))
    if not market_trade.active(simulation):
        return made, lines
    week = max(1, market_trade.week(simulation))
    if day % week:
        return made, lines
    left = purse(simulation)
    gone = {change.carer_id for change in made if isinstance(change, CarerRemoved)}
    for carer, row in sorted(carers.items()):
        row = _d(row)
        wage = int(row.get("wage") or 0)
        if carer in gone or day <= int(row.get("since") or 0) or wage <= 0:
            continue
        if left >= wage:
            left -= wage
            fallback = coin_book.households_of(_s(row.get("settlement"))) if _s(row.get("settlement")) else "sink:carers"
            to = fallback if carer.startswith("carer:hand:") else market_trade.payee(simulation, carer, fallback)
            made += [PurseChanged(delta_copper=-wage, reason="a carer's wage", counterparty=to),
                     CarerPaid(carer_id=carer, day=day, amount=wage, paid=True, days=week)]
            continue
        made.append(CarerPaid(carer_id=carer, day=day, amount=wage, paid=False, days=week))
        if int(row.get("arrears") or 0) + week >= QUITS_AT:
            made.append(CarerRemoved(carer_id=carer, why="unpaid", day=day))
            lines.append(f"{_name(simulation, carer) if not carer.startswith('carer:hand:') else 'The hand of the town'}"
                         " has quit looking after your children: their wage went unpaid.")
        else:
            lines.append("Your children's carer went unpaid this week.")
    return made, lines


def strain_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """A spouse whose trust has been −20 or below 14 days running asks to end the marriage (section 6)."""
    spouse = K.current_partner(simulation, K.HERO)
    family = K.family_of(simulation)
    strain = _d(family.get("strain"))
    made: list[StateChange] = [StrainCounted(npc_id=npc, days=0) for npc in sorted(strain) if npc != spouse]
    if not spouse or _s(K.partner_tie(simulation, K.HERO, spouse).get("state")) != "wed":
        return made, []
    from app.apps.rpg.rules.politics.matches import war_since

    since = war_since(simulation, K.partner_tie(simulation, K.HERO, spouse))
    talked = _d(_d(family.get("talked_round")).get(spouse))
    # Talked round about this war (on or after the day it began): not asked again while it lasts.
    calmed = _s(talked.get("why")) == "war" and int(talked.get("day") or -1) >= since
    if since >= 0 and not calmed and spouse not in _d(family.get("requests")):
        made.append(MarriageAsked(npc_id=spouse, day=day, why="war"))  # a match's houses at war (section 6)
        return made, [f"{_name(simulation, spouse)} asks to end your marriage: their house is at war with yours."]
    row = _d(simulation.get("relationship_state")).get(spouse)
    trust = int(_d(row).get("trust") or 0) if isinstance(row, Mapping) else 0
    days = int(strain.get(spouse) or 0)
    if trust > STRAIN_TRUST:
        return made + ([StrainCounted(npc_id=spouse, days=0)] if days else []), []
    days += 1
    made.append(StrainCounted(npc_id=spouse, days=days))
    if days >= STRAIN_DAYS and spouse not in _d(family.get("requests")):
        made.append(MarriageAsked(npc_id=spouse, day=day, why="strain"))
        return made, [f"{_name(simulation, spouse)} asks to end your marriage. They have been unhappy too long."]
    return made, []


def absence_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """The hero away more than a season: each child at home below 50 closeness a point further away, once a week."""
    last = home_of(simulation).get("last_home_day")
    if not isinstance(last, int):
        return [], []
    away = day - last
    if away <= K.year_days(simulation) // 6 or away % 7:
        return [], []
    closeness = _d(K.family_of(simulation).get("closeness"))
    return [ClosenessChanged(npc_id=child, with_id=K.HERO, delta=-1, reason="absence", day=day)
            for child in children_at_home(simulation)
            if 0 < int(_d(_d(closeness.get(child)).get(K.HERO)).get("value") or 0) < ABSENCE_FLOOR], []


# --- a spouse's request, a home lost ------------------------------------------------------------------------------------


def requests_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """A spouse's request to end the marriage, still standing the day after it was made, ends it (Q-404)."""
    made: list[StateChange] = []
    lines: list[str] = []
    for npc_id, row in sorted(_d(K.family_of(simulation).get("requests")).items()):
        tie = K.partner_tie(simulation, K.HERO, npc_id)
        if tie.get("state") != "wed" or int(_d(row).get("day") or 0) >= day:
            continue

        separated = family_custom(simulation, K.HERO, "marriages_end") is False
        made.append(MarriageEnded(tie_id=_s(tie.get("id")), day=day, by="them", separated=separated))
        if not separated:
            made += ended(simulation, tie)
        lines.append(f"{_name(simulation, npc_id)} has ended your marriage." if not separated else
                     f"{_name(simulation, npc_id)} has left you: separated, still married by their custom.")
        from app.apps.rpg.rules.party.romance import stage_of

        if stage_of(simulation, npc_id) in PAST:  # the romance ends with it, as the hero's own ending does
            over, said = ending(simulation, npc_id, by="them", reason="marriage_ended")
            made += over
            lines += said
        lost, said = parted(simulation, npc_id, day)
        made += lost
        lines += said
    return made, lines


def parted(simulation: Mapping[str, Any], npc_id: str, day: int) -> tuple[list[StateChange], list[str]]:
    """A marriage ended or separated (Q-404): the home stays with whoever owns it. A home that was the partner's own
    is lost to the hero, its children going with their keeper as from any lost home; the reducer drops the partner
    as keeper of a home that is the hero's."""
    home = home_of(simulation)
    theirs = _s(_d(K.people(simulation).get(npc_id)).get("location_id"))
    if _s(home.get("kind")) != "partner" or (_s(home.get("keeper")) != npc_id and theirs != _s(home.get("place"))):
        return [], []
    return home_lost(simulation, day, f"it was {_name(simulation, npc_id)}'s home")


def moved_to(simulation: Mapping[str, Any], holding: str, row: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The home, with its keeper and children, in another place of the hero's own in the same town."""
    from app.apps.rpg.rules.economy.property import title

    home = home_of(simulation)
    old = _s(home.get("place"))
    place = _s(row.get("place_id")) or _s(row.get("settlement")) or old
    # the children living there come along, the home before their first move kept (as ``acts.set_home``)
    moved = [CareChanged(npc_id=child, care={**_d(care), "home": place,
                                             "first_home": _s(_d(care).get("first_home")) or old})
             for child, care in sorted(_d(K.family_of(simulation).get("care")).items())
             if old and old != place and _s(_d(care).get("home")) == old]
    return ([HomeSet(home={**home, "place": place, "kind": "holding", "holding_id": holding}), *moved],
            [f"Your home is {title(simulation, row)} now."])


def home_lost(simulation: Mapping[str, Any], day: int, why: str) -> tuple[list[StateChange], list[str]]:
    """The home lost (section 7): the keeper goes with the children in their care, still cared for; a child with no
    one left begins a grace. With another house or room of the hero's own in the town, the home moves there instead (the
    Hollowmere playthrough: the rent on the first house would have run out on the family living in the bought one)."""
    from app.apps.rpg.rules.economy.property import HOUSE, ROOM, holdings, usable

    home = home_of(simulation)
    if _s(home.get("kind")) == "holding":
        for kind in (HOUSE, ROOM):
            for key, row in sorted(holdings(simulation).items()):
                if (key != _s(home.get("holding_id")) and _s(row.get("kind")) == kind and _s(row.get("state")) == HELD
                        and _s(row.get("settlement")) == _s(home.get("settlement")) and usable(simulation, row)):
                    return moved_to(simulation, key, row)
    keeper = _s(home.get("keeper"))
    keeper_ok = bool(keeper) and K.alive(simulation, keeper)
    made: list[StateChange] = [HomeLost(day=day, why=why)]
    lines = ["Your home is lost" + (f": {why}." if why else ".")]
    for child, care in sorted(_d(K.family_of(simulation).get("care")).items()):
        care = _d(care)
        if _s(care.get("state")) not in ("cared", "grace") or _s(care.get("home")) != _s(home.get("place")):
            continue
        # the home before their first move kept as their ``first_home`` (belief-and-culture.md, section 4, step 1.4)
        first = {"first_home": _s(care.get("first_home")) or _s(care.get("home"))}
        if keeper_ok:
            made.append(CareChanged(npc_id=child, care={**care, "home": "", "with": keeper, **first}))
        elif _s(care.get("state")) == "cared":
            made.append(CareChanged(npc_id=child, care={**care, "home": "", "state": "grace", "since": day, **first}))
            lines.append(f"No one is left to care for {_name(simulation, child)}. "
                         f"Someone must be within {GRACE_DAYS} days.")
    return made, lines


def home_ended(simulation: Mapping[str, Any]) -> str:
    """Why the home's holding has ended, by property's own record ("" while it holds)."""
    from app.apps.rpg.rules.economy.property import holdings

    home = home_of(simulation)
    holding = _s(home.get("holding_id"))
    if _s(home.get("kind")) != "holding" or not holding:
        return ""
    state = _s(_d(holdings(simulation).get(holding)).get("state"))
    return state if state and state != HELD else ""


def home_day(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """The household's part of family's day rule, in order: births, then care, milestones, requests and the
    week's expenses; a home whose holding ended is lost first."""
    made: list[StateChange] = []
    lines: list[str] = []
    why = home_ended(simulation)
    steps = [lambda sim: home_lost(sim, day, why)] if why else []
    steps += [lambda sim: births(sim, day), lambda sim: wages_day(sim, day), lambda sim: care_day(sim, day),
              lambda sim: milestones_day(sim, day), lambda sim: requests_day(sim, day), lambda sim: strain_day(sim, day),
              lambda sim: absence_day(sim, day), lambda sim: household_day(sim, day)]
    document: dict[str, Any] = {"simulation_state": dict(simulation)}
    for step in steps:
        changes, said = step(_d(_sections.simulation_state_of(document)))
        if changes:
            document, _ = reduce(document, list(changes))
        made += changes
        lines += said
    return made, lines
