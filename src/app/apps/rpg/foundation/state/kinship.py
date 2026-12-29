"""Kinship, read low (docs/rpg/design/family.md, sections 3 and 4): the one reading the reducer may call.

The reducer holds the one-partner invariant and the child-safety refusal, and the reducer is foundation, which can't
import ``rules`` (AL017). So the tie graph, partner states, a person's age band and stage, their resolved shields and
the set of minors are read here, from the campaign document alone, and returned as plain values. Rules' readers in
``rules/family/`` build on this; the reducer calls only it.

**A tie** is ``{"id", "kind", "a", "b", ...}``: ``partner`` (``state``: couple, wed, separated), ``parent`` (``a`` is a
parent of ``b``; ``by``: birth, adoption, step, raising), ``sibling`` (``half``), ``guardian`` (``a`` cares for ``b``;
``as``: foster, legal, charge). The world's people carry their ties in a ``kin`` block from their own view (``tie``
names what ``with`` is to them); the campaign's own ties are ``family.ties``; a change in play to a world's tie is
``family.tie_changes[tie id]``. An ended tie has ``ended`` (a day) and ``why``.

**Ages** are signed campaign days (section 4): day 0 is the opening, so a forty-year-old was born near -40 years.
``born`` is ``{"day", "exact"}``; a person with no age keeps ``age_band``, ``stage`` and ``age_known: false``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import calendar_figures
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import today
from app.apps.rpg.foundation.state.reads import world_of as _world

HERO = "hero"
KINDS = ("partner", "parent", "sibling", "guardian")
PARTNER_STATES = ("couple", "wed", "separated")
CURRENT = ("couple", "wed")  # a current partner (section 3, the partner states)
PARENT_BY = ("birth", "adoption", "step", "raising")
GUARDIAN_AS = ("foster", "legal", "charge")
BANDS = ("child", "youth", "adult", "elder")
MINOR_BANDS = ("child", "youth")
STAGES = ("infant", "young_child", "adolescent")
STAGE_BAND = {"infant": "child", "young_child": "child", "adolescent": "youth"}
# The years at which a person is a youth, an adult and an elder, unless the world's customs name others (section 4).
AGES = {"youth": 12, "adult": 18, "elder": 60}
INFANT_YEARS = 1
# A child born in play at the Brisk pace (Q-386): an infant for a season, a young child until a year, then a youth.
BRISK_INFANT_DAYS, BRISK_YOUTH_DAYS = 60, 360
PACES = ("brisk", "lifelike")
# From a person's own view, what ``with`` is to them: the tie's kind, and whether they are its ``a``.
_VIEW = {"partner": ("partner", True), "parent": ("parent", False), "child": ("parent", True),
         "sibling": ("sibling", True), "guardian": ("guardian", False), "ward": ("guardian", True)}
MINUTES_PER_DAY = 1440


def family_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.family_of(simulation))


def people(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_world(simulation).get("npcs"))


def is_person(simulation: Mapping[str, Any], one: Any) -> bool:
    """Whether an id is one of the world's people, living or dead: never the hero, a place or a plain word. Asked of
    the world, not of how the id begins (a world made in the World Forge writes ``ent:actors:...``, another ``npc:``)."""
    return isinstance(one, str) and one != HERO and isinstance(people(simulation).get(one), Mapping)


def customs(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's ``family_customs`` (section 14), its own namespace apart from the economy's ``customs`` law."""
    return _d(_world(simulation).get("family_customs"))


# --- ties -----------------------------------------------------------------------------------------------------------


def tie_from_view(person: str, row: Mapping[str, Any], *, source: str) -> dict[str, Any] | None:
    """A ``kin`` block row of ``person``'s (``tie`` naming what ``with`` is to them) as a tie, or None if it isn't one."""
    view, other, tie_id = _s(row.get("tie")), _s(row.get("with")), _s(row.get("id"))
    if view not in _VIEW or not other or not tie_id or other == person:
        return None
    kind, first = _VIEW[view]
    a, b = (person, other) if first else (other, person)
    if kind in ("partner", "sibling"):
        a, b = sorted((a, b))
    tie: dict[str, Any] = {"id": tie_id, "kind": kind, "a": a, "b": b, "source": source,
                           "since": row.get("since", "before")}
    if kind == "partner":
        tie["state"] = _s(row.get("state")) if _s(row.get("state")) in PARTNER_STATES else "couple"
    elif kind == "parent":
        tie["by"] = _s(row.get("by")) if _s(row.get("by")) in PARENT_BY else "birth"
    elif kind == "guardian":
        tie["as"] = _s(row.get("as")) if _s(row.get("as")) in GUARDIAN_AS else "legal"
    else:
        tie["half"] = row.get("half") is True
    return tie


def world_ties(world_people: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's ties, from every person's ``kin`` block, each once by its id (the first listing kept)."""
    return _world_ties(world_people, None, {})


def _world_ties(world_people: Mapping[str, Any], of: str | None, changed: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The same; with ``of``, only that person's and those changed in play. Which listing is the first is settled among
    everybody's, whoever is asked about."""
    found: dict[str, dict[str, Any]] = {}
    listed: set[str] = set()
    for npc_id in sorted(world_people):
        row = _d(world_people.get(npc_id))
        kin = _l(row.get("kin"))
        if not kin:
            continue
        person, source = _s(npc_id), "population" if _s(row.get("made")) else "authored"
        for raw in map(_d, kin):
            other, tie_id = _s(raw.get("with")), _s(raw.get("id"))
            if tie_id in listed or _s(raw.get("tie")) not in _VIEW or not other or not tie_id or other == person:
                continue
            listed.add(tie_id)
            if of is None or of in (person, other) or tie_id in changed:
                tie = tie_from_view(person, raw, source=source)
                if tie is not None:
                    found[tie_id] = tie
    return found


def ties(simulation: Mapping[str, Any], *, include_ended: bool = False, of: str | None = None
         ) -> dict[str, dict[str, Any]]:
    """Every tie of the campaign by id: the world's with their changes in play, then the campaign's own. A tie with a
    missing end (a person not folded in yet, or gone from the world) is left out: the readers ignore it. ``of`` is one
    person whose ties are all the asker needs: the world's others needn't be read out (``ties_of``)."""
    family, everyone = family_of(simulation), people(simulation)
    changed = _d(family.get("tie_changes"))
    merged = {tie_id: {**tie, **_d(changed.get(tie_id))}
              for tie_id, tie in _world_ties(everyone, of, changed).items()}
    for tie_id, tie in _d(family.get("ties")).items():
        merged[_s(tie_id)] = dict(_d(tie))

    def known(one: str) -> bool:
        return one in everyone or one == HERO

    return {tie_id: tie for tie_id, tie in merged.items()
            if known(_s(tie.get("a"))) and known(_s(tie.get("b")))
            and (include_ended or tie.get("ended") in (None, ""))}


def ties_of(simulation: Mapping[str, Any], person: str, *, include_ended: bool = False) -> list[dict[str, Any]]:
    return [tie for tie_id, tie in sorted(ties(simulation, include_ended=include_ended, of=person).items())
            if person in (_s(tie.get("a")), _s(tie.get("b")))]


def other_end(tie: Mapping[str, Any], person: str) -> str:
    return _s(tie.get("b")) if _s(tie.get("a")) == person else _s(tie.get("a"))


def partner_ties(simulation: Mapping[str, Any], person: str) -> list[dict[str, Any]]:
    """``person``'s partner ties that haven't ended, any state."""
    return [tie for tie in ties_of(simulation, person) if tie.get("kind") == "partner"]


def current_partner(simulation: Mapping[str, Any], person: str) -> str:
    """``person``'s current partner (``couple`` or ``wed``), or ``""``."""
    return next((other_end(tie, person) for tie in partner_ties(simulation, person) if tie.get("state") in CURRENT), "")


def partner_tie(simulation: Mapping[str, Any], person: str, other: str) -> dict[str, Any]:
    """The standing partner tie between two people, any state, or ``{}``."""
    return next((tie for tie in partner_ties(simulation, person) if other_end(tie, person) == other), {})


def partner_free(simulation: Mapping[str, Any], person: str, state: str, *, other: str = "") -> str:
    """Why ``person`` may not hold a partner tie in ``state`` (with ``other``), or ``""`` (section 3, Q-381). A person
    has at most one current partner, and none wed while a ``separated`` tie of theirs stands."""
    if state not in PARTNER_STATES:
        return f"{state} is no partner state"
    held = [tie for tie in partner_ties(simulation, person) if other_end(tie, person) != other]
    if state in CURRENT and any(tie.get("state") in CURRENT for tie in held):
        return f"{person} already has a partner"
    if state == "wed" and any(tie.get("state") == "separated" for tie in held):
        return f"{person} is separated, and may not wed while that stands"
    if state == "couple" and any(tie.get("state") == "separated" for tie in held) and (
            customs(simulation).get("separated_may_partner") is False):
        return f"{person} is separated, and their custom allows no new partner"
    return ""


def close_kin(simulation: Mapping[str, Any], person: str) -> dict[str, str]:
    """``person``'s living close kin (section 3): a current partner, parents, children and siblings, each with the
    word of the tie (``partner``, ``parent``, ``child``, ``sibling``)."""
    found: dict[str, str] = {}
    for tie in ties_of(simulation, person):
        kind, other = _s(tie.get("kind")), other_end(tie, person)
        if kind == "partner" and tie.get("state") not in CURRENT:
            continue
        if kind == "guardian":
            continue
        word = ("parent" if _s(tie.get("b")) == person else "child") if kind == "parent" else kind
        if alive(simulation, other):
            found.setdefault(other, word)
    return dict(sorted(found.items()))


def alive(simulation: Mapping[str, Any], person: str) -> bool:
    if person == HERO:
        return True
    row = people(simulation).get(person)
    return isinstance(row, Mapping) and row.get("dead") is not True


# --- ages -----------------------------------------------------------------------------------------------------------


def year_days(simulation: Mapping[str, Any]) -> int:
    return int(calendar_figures(_d(_d(_sections.environment_of(simulation)).get("calendar")))["days_per_year"])


def pace(simulation: Mapping[str, Any]) -> str:
    kept = _s(_d(_d(_sections.campaign_rules_of(simulation)).get("settings")).get("family_pace"))
    return kept if kept in PACES else "brisk"


def born_of(simulation: Mapping[str, Any], person: str) -> dict[str, Any]:
    """``{"day", "exact"}`` for a person with a birth date or a clock start, else ``{}``: the campaign's own record
    (a child born or taken in during play) first, then the world's row, then the hero's."""
    family = family_of(simulation)
    held = _d(_d(family.get("born")).get(person)) or (
        _d(_d(family.get("hero")).get("born")) if person == HERO else _d(_d(people(simulation).get(person)).get("born")))
    day = held.get("day")
    if not isinstance(day, int) or isinstance(day, bool):
        return {}
    return {"day": day, "exact": held.get("exact") is not False}


def born_in_play(simulation: Mapping[str, Any], person: str) -> bool:
    return _d(_d(family_of(simulation).get("born")).get(person)).get("in_play") is True


def age_years(simulation: Mapping[str, Any], person: str, day: int | None = None) -> int | None:
    """A person's age in whole years of the world's calendar, by floored arithmetic on signed days (never
    ``day_of_year_for``, which clamps a day before the opening), or None without a birth date."""
    born = born_of(simulation, person)
    if not born:
        return None
    when = today(simulation) if day is None else day
    return (when - int(born["day"])) // year_days(simulation)


def _thresholds(simulation: Mapping[str, Any]) -> dict[str, int]:
    named = _d(customs(simulation).get("ages"))
    out = dict(AGES)
    for key in out:
        value = named.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            out[key] = value
    return out


def _stage_by_days(days: int, simulation: Mapping[str, Any], *, brisk: bool) -> tuple[str, str]:
    """(band, stage) for someone ``days`` old: a Brisk child born in play by its quicker clock, else by years."""
    if brisk:
        if days < BRISK_INFANT_DAYS:
            return "child", "infant"
        if days < BRISK_YOUTH_DAYS:
            return "child", "young_child"
        return "youth", "adolescent"  # a child born in play never comes of age in this version (Q-386)
    years, ages = days // year_days(simulation), _thresholds(simulation)
    if years < INFANT_YEARS:
        return "child", "infant"
    if years < ages["youth"]:
        return "child", "young_child"
    if years < ages["adult"]:
        return "youth", "adolescent"
    return ("elder" if years >= ages["elder"] else "adult"), ""


def band_and_stage(simulation: Mapping[str, Any], person: str, day: int | None = None) -> tuple[str, str]:
    """A person's age band and development stage (section 4): from their birth date where there is one (a child
    born in play by the family pace; an approximate child taken in by the Lifelike spans from their clock start),
    else as stored (``age_band``, ``stage``), else ``adult``."""
    when = today(simulation) if day is None else day
    if person == HERO:
        hero = _d(family_of(simulation).get("hero"))
        band = _s(hero.get("band"))
        return (band if band in ("adult", "elder") else "adult"), ""
    born = born_of(simulation, person)
    if born:
        in_play = born_in_play(simulation, person)
        return _stage_by_days(max(0, when - int(born["day"])), simulation,
                              brisk=in_play and born["exact"] and pace(simulation) == "brisk")
    row = _d(people(simulation).get(person))
    band, stage = _s(row.get("age_band")), _s(row.get("stage"))
    if band in BANDS:
        return band, (stage if STAGE_BAND.get(stage) == band else ("young_child" if band == "child" else
                                                                  "adolescent" if band == "youth" else ""))
    return "adult", ""


def band_of(simulation: Mapping[str, Any], person: str, day: int | None = None) -> str:
    return band_and_stage(simulation, person, day)[0]


def stage_of(simulation: Mapping[str, Any], person: str, day: int | None = None) -> str:
    return band_and_stage(simulation, person, day)[1]


def wordless(simulation: Mapping[str, Any], person: str) -> bool:
    """A babe in arms: they make sounds and no words, so no line is ever theirs (a one-day-old answered its naming
    with "a name that fits a street like that will do")."""
    return bool(person) and person != HERO and stage_of(simulation, person) == "infant"


def is_minor(simulation: Mapping[str, Any], person: str) -> bool:
    return bool(person) and person != HERO and band_of(simulation, person) in MINOR_BANDS


def minors(simulation: Mapping[str, Any]) -> set[str]:
    """Every living child and youth of the world (section 4): whom no rule harms, threatens, captures or kills."""
    return {_s(npc_id) for npc_id, row in people(simulation).items()
            if isinstance(row, Mapping) and row.get("dead") is not True and is_minor(simulation, _s(npc_id))}


def years_may_be_said(simulation: Mapping[str, Any], person: str) -> bool:
    """Whether words may give ``person``'s age in years (section 12): an exact birth date, and not a child born in
    play at the Brisk pace, whose quicker clock has no years."""
    born = born_of(simulation, person)
    return bool(born) and born["exact"] and not (born_in_play(simulation, person) and pace(simulation) == "brisk")


# --- grief ----------------------------------------------------------------------------------------------------------


def grief_of(simulation: Mapping[str, Any], person: str) -> dict[str, Any]:
    """``person``'s grief while it lasts (section 5: ``{"since", "until", "angry", "for"}``), else ``{}``."""
    row = _d(_d(family_of(simulation).get("grief")).get(person))
    until = row.get("until")
    return row if isinstance(until, int) and today(simulation) < until else {}


def kept_stall(simulation: Mapping[str, Any], provider_id: str) -> dict[str, str] | None:
    """A dead seller's stall kept for their child heir (section 5): ``{"heir", "runner"}``, the runner now (the heir
    once grown, else the runner named while they live, "" for a closed stall); None for any other seller."""
    row = _d(_d(family_of(simulation).get("stalls")).get(provider_id))
    heir = _s(row.get("for"))
    if not heir:
        return None
    if not alive(simulation, heir):
        return {"heir": heir, "runner": ""}
    if not is_minor(simulation, heir):
        return {"heir": heir, "runner": heir}
    runner = _s(row.get("runner"))
    return {"heir": heir, "runner": runner if runner and alive(simulation, runner) else ""}


# --- shields --------------------------------------------------------------------------------------------------------


def shields_of(simulation: Mapping[str, Any], person: str, authored: Any = ()) -> list[str]:
    """Whom ``person`` protects (section 3, Q-142): their profile's authored ``shields`` and their current close kin,
    read each time, so a death or a separation changes it at once. Close kin don't count against the three."""
    own = [_s(item) for item in (authored if isinstance(authored, (list, tuple)) else ()) if _s(item)]
    return [*own, *(kin for kin in close_kin(simulation, person) if kin not in own)]


__all__ = ["AGES", "BANDS", "CURRENT", "GUARDIAN_AS", "HERO", "KINDS", "MINOR_BANDS", "PACES", "PARENT_BY",
           "PARTNER_STATES", "STAGES", "age_years", "alive", "band_and_stage", "band_of", "born_in_play", "born_of",
           "close_kin", "current_partner", "customs", "family_of", "grief_of", "is_minor", "kept_stall", "minors", "other_end", "pace",
           "partner_free", "partner_tie", "partner_ties", "people", "shields_of", "stage_of", "wordless", "tie_from_view", "ties",
           "ties_of", "today", "world_ties", "year_days", "years_may_be_said"]
