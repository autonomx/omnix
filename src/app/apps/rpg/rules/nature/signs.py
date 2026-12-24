"""What shows that creatures are on the move (docs/rpg/design/living-nature.md, 3.6). Pure.

``on_arriving`` compares where the hero's turn began and where it ended: coming into a region while one of its
creatures is on passage, or within ten days after one left, shows one line, at most one a day for each region. Only a
creature the hero has met or heard of is named; of any other there are tracks. ``talked_of`` is what people who live
there say of it, as small talk.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, nature_book
from app.apps.rpg.foundation.state.changes import NatureSignTold, StateChange
from app.apps.rpg.rules.nature import ranges

SHOWN_AFTER = 10  # days after a creature left that its going still shows


@dataclass(frozen=True)
class Going:
    """A creature on its way through a region, or lately gone from it."""

    creature: str
    name: str
    toward: str  # where it goes, in the game's words; "" where the hero couldn't say
    gone: bool


def heard_of(simulation: Mapping[str, Any], creature: str) -> bool:
    """Whether the hero has met a kind of creature, or knows of it: from its entry, or a quest taken that wants it."""
    from app.apps.rpg.rules.combat.meetings import still_wanted
    from app.apps.rpg.rules.hero_knowledge import known_entries

    return (creature in _d(_d(_sections.ecology_of(simulation)).get("bestiary"))
            or creature in known_entries(simulation) or still_wanted(simulation, creature))


def _in_region(simulation: Mapping[str, Any], grounds: ranges.Grounds, region: str) -> bool:
    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    return any(_s(_d(row).get("region_id")) == region and ranges.lives_on(simulation, grounds, place)
               for place, row in places.items())


def goings(simulation: Mapping[str, Any], region: str) -> list[Going]:
    """The creatures on their way through a region today, or gone from it within ``SHOWN_AFTER`` days: those the hero
    knows of first, then those still on the way, then by id."""
    from app.apps.rpg.rules.ecology import definitions, toward
    from app.apps.rpg.rules.weather import now

    day, found = now(simulation) // ranges.DAY, []
    for creature, definition in sorted(definitions(simulation).items()):
        change = ranges.passage(simulation, definition)
        if change is None or not change.sets_out <= day < change.arrived + SHOWN_AFTER:
            continue
        was, will = _in_region(simulation, change.old, region), _in_region(simulation, change.new, region)
        on_way = day < change.arrived
        if not was and not (will and on_way):
            continue
        row = Going(creature, _s(definition.get("name")) or creature, toward(simulation, change.old, change.new),
                    gone=not on_way)
        found.append((not heard_of(simulation, creature), not on_way, creature, row))
    return [row for *_order, row in sorted(found, key=lambda one: one[:3])]


def _line(simulation: Mapping[str, Any], going: Going, *, wild: bool) -> str:
    toward = f" toward {going.toward}" if going.toward else ""
    if heard_of(simulation, going.creature):
        return (f"The {going.name} has left these parts,{toward or ' as it does at this time of year'}." if going.gone
                else f"The {going.name} is on the move{toward}, as it is at this time of year.")
    if not wild:  # there is nothing to see of it where people live
        return ""
    return (f"Old tracks, many of one kind, all lead away{toward}." if going.gone
            else f"Fresh tracks, many of one kind, all go one way{toward and ','}{toward}.")


def on_arriving(before: Mapping[str, Any], after: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The sign shown to a hero who came into a region this turn, and that it was."""
    from app.apps.rpg.rules.routines import is_wild
    from app.apps.rpg.rules.weather import hero_place, now, region_of

    if not any(ranges.entries(after, row) for row in _d(_d(_sections.campaign_mechanics_of(after)).get("creatures")).values()
               if isinstance(row, Mapping)):
        return [], []
    region, day = region_of(after, hero_place(after)), now(after) // ranges.DAY
    if region == region_of(before, hero_place(before)):
        return [], []
    told = nature_book.told_on(_d(_sections.nature_of(after)), region)
    if told is not None and told >= day:
        return [], []
    line = next((line for going in goings(after, region) if (line := _line(after, going, wild=is_wild(after)))), "")
    return ([NatureSignTold(region_id=region, day=day)], [line]) if line else ([], [])


def talked_of(simulation: Mapping[str, Any], place: str) -> str:
    """What the people of a place say of a creature on the move there, "" when none is."""
    from app.apps.rpg.rules.weather import region_of

    going = next(iter(goings(simulation, region_of(simulation, place))), None)
    if going is None:
        return ""
    toward = f" toward {going.toward}" if going.toward else ""
    return f"the {going.name} has left these parts{toward}" if going.gone else f"the {going.name} is on the move{toward}"


__all__ = ["Going", "SHOWN_AFTER", "goings", "heard_of", "on_arriving", "talked_of"]
