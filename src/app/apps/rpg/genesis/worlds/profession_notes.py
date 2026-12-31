"""What a release says of a world's trades without refusing it (docs/rpg/design/professions.md, section 11). Pure.

``professions_notes`` begins a campaign of the draft, with a hero who is nobody, and asks it what the trades page asks a
running one, with the whole world in view: which goods and patterns are to be had, and how far each trade goes. Each note
is ``play_section_<what>:professions:<which>``; the editor has its words and what would change it.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from types import SimpleNamespace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.genesis.forge.world_forge_professions import MAKINGS_DROPPED
from app.apps.rpg.genesis.worlds.published_opening_state import _opening_environment
from app.apps.rpg.genesis.worlds.published_world_setup import opening_kit, world_quest_row
from app.apps.rpg.rules.aspirations import trades as craft
from app.apps.rpg.rules.crafts import acts, knowing, patterns as P, recipes as R, teachers, trades as T

from .beginning import Hero, begun_economy, begun_ruins, begun_world
from .lore_sections import lore_rows
from .profession_checks import measured, ranges
from .published_finds import without_hidden
from .published_places import published_locations
from .quest_objectives import quests_as_played
from .telling_notes import night_notes
from app.apps.rpg.rules.economy.crafting import rents
from app.apps.rpg.rules.environment.calendar import CalendarError
from app.apps.rpg.rules.interactions.gear_items import definition
from app.apps.rpg.world.map_world_integration import MapWorldIntegrationError

UNREAD = "play_section_professions_unread:professions:world"
_FINER = ("uncommon", "rare", "epic", "legendary")
_TAUGHT = ("rare", "epic", "legendary")  # whose pattern has to come from somewhere


def _note(what: str, which: str) -> str:
    return f"play_section_{what}:professions:{which}"


def _opening(world: Mapping[str, Any], revision: Any, openings: Iterable[Any]) -> Any:
    """The opening a release looks from: the first by its id, else the world's own start on the calendar's first day.
    The start and the day decide no note: every person, quest and stall of the world counts."""
    first = min(openings, key=lambda one: _s(getattr(one, "scenario_id", "")), default=None)
    if first is not None:
        return first
    places = sorted(_s(row.get("id")) for row in without_hidden(published_locations(
        dict(revision.canon), dict(revision.topology), dict(revision.entity_manifest).get("locations") or ()))
        if _s(row.get("id")))
    start = _s(_d(world.get("metadata")).get("starting_location"))
    return SimpleNamespace(starting_location_id=start if start in places or not places else places[0], starting_epoch="",
                           starting_resources={}, opening_seed_ids=(), initial_npc_ids=())


def begun(revision: Any, world: Mapping[str, Any], openings: Sequence[Any], tree: Mapping[str, Any]) -> dict[str, Any]:
    """The draft's world as a campaign that has just begun, as much of it as the trades ask about."""
    canon, opening = dict(revision.canon), _opening(world, revision, openings)
    start = _s(opening.starting_location_id)
    world_model, _pack = begun_world(revision, world, opening, Hero(tree=tree))
    place = _d(_d(world_model.get("locations")).get(start))
    asked: dict[str, Any] = {"location_id": start, "location": place, "location_name": _s(place.get("name")) or start,
             "epoch": _s(opening.starting_epoch)}
    try:
        environment, _scene = _opening_environment({}, canon=canon, **asked)
    except CalendarError:  # the calendar is refused by its own check
        environment, _scene = _opening_environment({}, canon={}, **asked)
    simulation: dict[str, Any] = {
        "world_model": world_model,
        "player_state": {"level": 1, "current_location_id": start, "location_id": start, "inventory": [
            dict(row) for one in openings
            for row in opening_kit(revision, one, equipment=(), inventory=())["inventory"]]},
        "quest_state": {"quests": [{**world_quest_row(quest, start), "status": "available"}
                                   for quest in quests_as_played(canon, _d(getattr(revision, "topology", None)))
                                   if _s(quest.get("id"))]},
    }
    begun_ruins(simulation, world_model, environment)
    begun_economy(revision, world, simulation, environment)
    return simulation


def _recipes(simulation: Mapping[str, Any], seen: knowing.Seen, could: set[str]) -> list[str]:
    """What the world's own recipes lose, and which of their exact things are to be had nowhere."""
    notes = []
    for row in _l(_d(_d(simulation.get("world_model")).get("professions")).get("recipes")):
        made = _s(_d(_d(row).get("makes")).get("item_id"))
        loses = [level for level, worth, inputs in measured(simulation, made) if inputs > worth]
        if loses:
            notes.append(_note("recipe_loses", f"{made}:{ranges(loses)}"))
        notes += [_note("recipe_input_nowhere", one) for one in R.exact_items(_d(row))
                  if one not in could and not seen.there(one)]
    return notes


def _taught(simulation: Mapping[str, Any], seen: knowing.Seen) -> list[str]:
    """The things a person or a writing is said to teach the making of that nobody has to learn or can make."""
    taught = [row for who in sorted(seen.people) for row in P.rows_of(teachers.person(simulation, who).get("teaches_patterns"))]
    taught += [row for one in sorted(seen.all_ids()) for row in P.rows_of(definition(simulation, one).get("teaches_patterns"))]
    return [_note("teaches_no_pattern", one) for one in dict.fromkeys(_s(row["item_id"]) for row in taught)
            if definition(simulation, one) and not R.ingredients(simulation, one).get("pattern")]


def _trade(simulation: Mapping[str, Any], trade: str, seen: knowing.Seen, things: Mapping[str, Mapping[str, Any]],
           could: set[str], again: set[str]) -> list[str]:
    """How far one trade goes in the world as it stands, the first thing that stops it."""
    able = [who for who in seen.people if craft.able(simulation, who, trade)]
    notes = [] if able else [_note("trade_nobody", trade)]
    if trade == T.MASONRY:  # it has works in place of things, and ends at able for everyone
        return notes
    of_it = {one: made for one, made in things.items() if made["trade"] == trade}
    teaches = any(teachers.will_teach(simulation, who) for who in able)
    if not teaches and not any(made["rarity"] in ("common", "uncommon") and one in could for one, made in of_it.items()):
        return [*notes, _note("trade_no_start", trade)]
    if not any(made["rarity"] in _FINER for made in of_it.values()):
        notes.append(_note("trade_nothing_finer", trade))
    elif not knowing.attainable(simulation, trade, seen):
        notes.append(_note("trade_closed", trade))
    elif not any(craft.master(simulation, who, trade) for who in able) and not _named_work(simulation, trade, seen):
        notes.append(_note("trade_no_master", trade))
    if teaches and not any(one in again for one in of_it):
        notes.append(_note("trade_lessons_only", trade))
    return notes


def _named_work(simulation: Mapping[str, Any], trade: str, seen: knowing.Seen) -> bool:
    return any(acts.named_work(simulation, definition(simulation, one)) == trade for one in seen.all_ids())


def _stations(simulation: Mapping[str, Any], things: Iterable[str]) -> list[str]:
    providers = [_d(row) for row in _d(_d(simulation.get("world_model")).get("providers")).values()]
    needed = {station for one in things if (station := R.recipe(simulation, one).get("station"))}
    return [_note("station_nobody", station) for station in sorted(needed)
            if not any(rents(simulation, row, station) for row in providers)]


def _lived_by(simulation: Mapping[str, Any], seen: knowing.Seen) -> list[str]:
    """The trades somebody in the world keeps a shop by, and none of its own recipes is of."""
    named = {_s(seen.made_of(_s(_d(_d(row).get("makes")).get("item_id"))).get("trade"))
             for row in _l(_d(_d(simulation.get("world_model")).get("professions")).get("recipes"))}
    lived = {trade for who in seen.people if teachers.keeps_shop(simulation, who)
             for trade in craft.able_in(simulation, who) if trade in T.TRADES and trade != T.MASONRY}
    return [_note("trade_lives_unnamed", trade) for trade in sorted(lived - named)]


def dropped_notes(revision: Any, sections: Any) -> list[str]:
    """The makings World Forge proposed for a world it wrote and publication left out, each with the check's word for
    why; none for a thing that has a recipe by now, or a writing that teaches something by now."""
    made = {recipe.makes.item_id for recipe in sections.professions.recipes}
    teach = {_s(row.get("id")) for row in lore_rows(_d(revision.canon), "items") if row.get("teaches_patterns")}
    rows = [_s(row) for row in _l(_d(getattr(revision, "provenance", None)).get(MAKINGS_DROPPED))]
    split = [(row, *row.rpartition(":")[::2]) for row in rows if row]
    return [_note("making_dropped", row) for row, which, why in split
            if which not in (teach if why.startswith("teaches_") else made)]


def professions_notes(revision: Any, world: Mapping[str, Any], openings: Sequence[Any],
                      tree: Mapping[str, Any]) -> list[str]:
    """``revision`` with the draft's canon; ``openings``, the world's that can be started; ``tree``, its heroes' own.
    The beds dear against the wages are read in the same pass: the world is begun once."""
    try:
        simulation = begun(revision, world, openings, tree)
    except MapWorldIntegrationError:
        return [UNREAD]
    seen = knowing.known(simulation, everything=True)
    things = {one: made for one in R.makeable(simulation) if (made := seen.made_of(one))}
    could = knowing.could_be_made(seen, things)
    again = knowing.could_be_made(seen, things, again=True)
    notes = _recipes(simulation, seen, could)
    notes += [_note("pattern_nowhere", one) for one, made in things.items()
              if made["rarity"] in _TAUGHT and not knowing.pattern_to_be_had(seen, one)]
    notes += _taught(simulation, seen)
    for trade in T.TRADES:
        notes += _trade(simulation, trade, seen, things, could, again)
    return list(dict.fromkeys([*notes, *_stations(simulation, things), *_lived_by(simulation, seen),
                               *night_notes(simulation)]))


__all__ = ["UNREAD", "begun", "dropped_notes", "professions_notes"]
