"""Where a creature lives as the year turns (docs/rpg/design/living-nature.md, 3). Pure.

A definition's ``grounds`` name where it goes and when: in a season an entry names, the entry's regions, terrains and
site kinds stand in place of the creature's own, and what it leaves out stays. One that ``follows`` another takes that
creature's entries, one step only. When a season begins whose grounds differ from the season before, the creature sets
out on a seeded day of it and is then on passage for a few days, living in both. ``ecology.lives_at`` stays the one
answer to where a creature lives, and asks here for its grounds today.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.core.seasons import SEASON_ORDER, calendar_figures, day_of_year_for
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

DAY = 24 * 60
PASSAGE_DAYS = 4
SETTING_OUT = 10  # a creature sets out on one of a season's first ten days, or of its first quarter if shorter
WHOLE = 1_000  # a creature's usual weight, in thousandths
ON_PASSAGE = 2 * WHOLE  # its weight on a road it goes by


@dataclass(frozen=True)
class Grounds:
    """Where a creature lives for a time. Regions empty: any; terrains and site kinds both empty: anywhere wild."""

    regions: frozenset[str] = frozenset()
    terrains: frozenset[str] = frozenset()
    kinds: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Passage:
    """A change of grounds in the season it falls in: the first day it is on the way, and the first it isn't."""

    old: Grounds
    new: Grounds
    season: str
    sets_out: int  # the campaign's day, from 0
    arrived: int


def own(definition: Mapping[str, Any]) -> Grounds:
    """A creature's own grounds, wherever the year has it."""
    from app.apps.rpg.rules.ecology import habitats_of, regions_of

    terrains, kinds = habitats_of(definition)
    return Grounds(regions_of(definition), terrains, kinds)


def entries(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """What a creature's year is made of: its own entries, else those of the creature it follows. One of a kind and a
    region's master have their lair and don't move (3.4)."""
    from app.apps.rpg.rules.ecology import definitions, is_unique, master_region

    rows = _l(definition.get("grounds"))
    followed = _s(definition.get("follows"))
    if not rows and not followed:
        return []
    if is_unique(definition) or master_region(simulation, _s(definition.get("definition_id"))):
        return []
    if not rows:
        rows = _l(_d(definitions(simulation).get(followed)).get("grounds"))
    return [row for row in map(_d, rows) if _l(row.get("seasons"))]


def _entered(base: Grounds, row: Mapping[str, Any]) -> Grounds:
    from app.apps.rpg.rules.ecology import SITE_KINDS, TERRAINS

    regions = frozenset(_s(region) for region in _l(row.get("regions")) if _s(region))
    terrains = frozenset(_s(word) for word in _l(row.get("terrains")) if _s(word) in TERRAINS)
    kinds = frozenset(_s(word) for word in _l(row.get("site_kinds")) if _s(word) in SITE_KINDS)
    return Grounds(regions or base.regions, terrains or base.terrains, kinds or base.kinds)


def in_season(simulation: Mapping[str, Any], definition: Mapping[str, Any], season: str) -> Grounds:
    """A creature's grounds once it has settled in ``season``: the first entry that names it, else its own."""
    base = own(definition)
    row = next((row for row in entries(simulation, definition) if season in _l(row.get("seasons"))), None)
    return base if row is None else _entered(base, row)


def nowhere(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> bool:
    """Whether one of a creature's entries would leave it no place in the world to live."""
    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    base = own(definition)
    return any(not any(lives_on(simulation, _entered(base, row), place) for place in places)
               for row in entries(simulation, definition))


def _calendar(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.weather import environment

    return calendar_figures(_d(environment(simulation).get("calendar")))


def seasons_of(simulation: Mapping[str, Any]) -> list[str]:
    """The seasons the world's year has, in their order."""
    return [season for season, days in zip(SEASON_ORDER, _calendar(simulation)["season_days"]) if days > 0]


def of_the_year(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> dict[str, Grounds]:
    """A creature's grounds in each season the world has."""
    return {season: in_season(simulation, definition, season) for season in seasons_of(simulation)}


def moves(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> bool:
    """Whether a creature goes anywhere as the year turns."""
    return bool(entries(simulation, definition)) and len(set(of_the_year(simulation, definition).values())) > 1


def _season_at(simulation: Mapping[str, Any], day: int) -> tuple[int, str, int, int]:
    """(year, season, its length, the day of it, from 0) of the campaign's ``day``."""
    figures = _calendar(simulation)
    year, of_year = day_of_year_for(day, days_per_year=figures["days_per_year"], opening_day=figures["opening_day"])
    into = of_year - 1
    for season, length in zip(SEASON_ORDER, figures["season_days"]):
        if into < length:
            return year, season, length, into
        into -= length
    return year, SEASON_ORDER[-1], figures["season_days"][-1], into


def _today(simulation: Mapping[str, Any], minute: int | None) -> int:
    from app.apps.rpg.rules.weather import now

    return max(0, now(simulation) if minute is None else int(minute)) // DAY


def passage(simulation: Mapping[str, Any], definition: Mapping[str, Any], minute: int | None = None) -> Passage | None:
    """The change of grounds of the season it is, before, during or after it; ``None`` when this season has none."""
    if not entries(simulation, definition):
        return None
    day = _today(simulation, minute)
    year, season, length, into = _season_at(simulation, day)
    seasons = seasons_of(simulation)
    before = seasons[seasons.index(season) - 1] if season in seasons else season
    old, new = in_season(simulation, definition, before), in_season(simulation, definition, season)
    if old == new:
        return None
    window = max(1, min(SETTING_OUT, length // 4))
    creature = _s(definition.get("definition_id")) or _s(definition.get("name"))
    rng = rng_for(int(_sections.rng_seed_of(simulation) or 0) % 2**64, 0, "creature_passage",
                  stable_sub_index(f"creature_passage|{creature}|{year}|{season}"))
    sets_out = day - into + rng.randrange(window)
    return Passage(old, new, season, sets_out, sets_out + PASSAGE_DAYS)


def on_passage(simulation: Mapping[str, Any], definition: Mapping[str, Any], minute: int | None = None) -> Passage | None:
    """The passage a creature is on now, or ``None``."""
    change = passage(simulation, definition, minute)
    return change if change and change.sets_out <= _today(simulation, minute) < change.arrived else None


def today(simulation: Mapping[str, Any], definition: Mapping[str, Any], minute: int | None = None) -> tuple[Grounds, ...]:
    """Where a creature lives now: one set of grounds, or on passage both its old and its new."""
    if not entries(simulation, definition):
        return (own(definition),)
    day = _today(simulation, minute)
    change = passage(simulation, definition, minute)
    if change is None:
        return (in_season(simulation, definition, _season_at(simulation, day)[1]),)
    if day < change.sets_out:
        return (change.old,)
    return (change.new,) if day >= change.arrived else (change.old, change.new)


def all_year(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> tuple[Grounds, ...]:
    """Every grounds a creature has in some season: what ``lives_at(anytime=True)`` asks."""
    if not entries(simulation, definition):
        return (own(definition),)
    return tuple(dict.fromkeys(of_the_year(simulation, definition).values()))


def lives_on(simulation: Mapping[str, Any], grounds: Grounds, location_id: str) -> bool:
    """Whether a place is of these grounds: in their regions, if they name any; outdoors where their terrains include
    the place's; in a site where their site kinds include the site's (a ruin site too where the terrains name the
    ruins), or their terrains the ground around it."""
    from app.apps.rpg.rules.ecology import region_of_place, site_kind_of, terrain_of

    if grounds.regions and region_of_place(simulation, location_id) not in grounds.regions:
        return False
    if not grounds.terrains and not grounds.kinds:
        return True
    kind = site_kind_of(simulation, location_id)
    if kind and (kind in grounds.kinds or (kind == "ruin" and "ruin" in grounds.terrains)):
        return True
    return terrain_of(simulation, location_id) in grounds.terrains


def still_sought(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> bool:
    """Whether a quest the hero has taken still asks for a creature that moves: it is then met at its ordinary grounds
    too, so that no season makes a quest impossible (3.4)."""
    from app.apps.rpg.rules.combat.meetings import still_wanted

    creature = _s(definition.get("definition_id"))
    return bool(creature and entries(simulation, definition)) and still_wanted(simulation, creature)


def at_home(simulation: Mapping[str, Any], definition: Mapping[str, Any], location_id: str) -> bool:
    """Whether a place is of a creature's grounds today, whatever the hour and whatever has driven it from them."""
    grounds = today(simulation, definition)
    if any(lives_on(simulation, one, location_id) for one in grounds):
        return True
    ordinary = own(definition)
    return (ordinary not in grounds and lives_on(simulation, ordinary, location_id)
            and still_sought(simulation, definition))


def lives_today(simulation: Mapping[str, Any], definition: Mapping[str, Any], location_id: str, *,
                known: bool = False) -> bool:
    """Whether a creature lives at a place today, whatever the hour: on its grounds, unless a flood or a wildfire keeps
    it from there, or where one has driven it (3.3). ``known``: of floods and fires, as far as the hero knows."""
    from app.apps.rpg.rules.nature.driven import driven_by, takes_refuge

    if definition.get("bred") is True:  # kept and sold, never met in the wild (living-nature.md, 9)
        return False
    if at_home(simulation, definition, location_id):
        return driven_by(simulation, definition, location_id, known=known) is None
    return takes_refuge(simulation, definition, location_id, known=known)


def lives_ever(simulation: Mapping[str, Any], definition: Mapping[str, Any], location_id: str) -> bool:
    """Whether a place is of a creature's grounds in some season, or a taken quest still has it at its ordinary ones."""
    return definition.get("bred") is not True and (
        any(lives_on(simulation, one, location_id) for one in all_year(simulation, definition))
        or at_home(simulation, definition, location_id))


def kinds_today(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> frozenset[str]:
    """The kinds of site a creature lives in today."""
    return frozenset().union(*(one.kinds for one in today(simulation, definition)))


def by_its_way(simulation: Mapping[str, Any], place: str, change: Passage) -> bool:
    """Whether a road from a place leads between a region of a passage's old grounds and one of its new, the two being
    of different regions (3.2): where a creature on its way is met."""
    from app.apps.rpg.rules.ecology import region_of_place
    from app.apps.rpg.rules.weather import roads_out

    old, new = change.old.regions, change.new.regions
    if not old or not new or old == new:
        return False
    here = region_of_place(simulation, place)
    ends = {(here, region_of_place(simulation, other)) for other, _road in roads_out(simulation, place)}
    return any(one != two and ((one in old and two in new) or (two in old and one in new)) for one, two in ends)


def share(simulation: Mapping[str, Any], definition: Mapping[str, Any], place: str) -> int:
    """How much of its usual weight a creature has at a place, in thousandths: twice it by the way it goes by while it
    is on passage."""
    change = on_passage(simulation, definition)
    return ON_PASSAGE if change and by_its_way(simulation, place, change) else WHOLE


__all__ = ["Grounds", "ON_PASSAGE", "PASSAGE_DAYS", "Passage", "SETTING_OUT", "WHOLE", "all_year", "at_home", "by_its_way",
           "entries", "in_season", "kinds_today", "lives_ever", "lives_on", "lives_today", "moves", "nowhere", "of_the_year",
           "on_passage", "own", "passage", "seasons_of", "share", "still_sought", "today"]
