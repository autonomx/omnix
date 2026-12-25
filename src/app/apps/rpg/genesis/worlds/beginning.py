"""A published world as a campaign begins in it: its places on their ground, its things defined, its stalls stocked and
its economy founded (docs/rpg/design/professions.md, section 11). The launch builds a campaign from these, and the notes of
a release ask the same functions what a hero could do in the world, so the two can't come apart. They are several because
the launch makes its weather, and the rest of the campaign, in between."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .published_world_setup import bestiary_mechanics, session_world_model


def _record(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


@dataclass(frozen=True)
class Hero:
    """What a hero brings that decides what the first stalls sell: their pack, level, tree, path and known powers. For
    a release they are nobody."""

    pack: Sequence[Mapping[str, Any]] = ()
    level: int = 1
    tree: Mapping[str, Any] = field(default_factory=dict)
    path_id: str = ""
    known: Any = ()


def ground_places(world_model: dict[str, Any], revision: Any, world: Mapping[str, Any]) -> None:
    """Each place's ground for the needs (needs.md): from the atlas the world's author adopted, else the one its
    revision carries, else the one its lore implies, kept on the world model's places (rules never read the atlas). The
    wizard's creed choices read their places through it too, so it offers what the launch accepts."""
    from app.apps.rpg.genesis.worlds.map_atlas_source import ATLAS_KEY, atlas_inputs_from_revision
    from app.apps.rpg.rules.unfound import unfound
    from app.apps.rpg.world.map_atlas import LAND_KEY, place_fields, stored_atlas, world_model_graph
    from app.apps.rpg.world.map_hidden import hidden_ground

    published, lore = atlas_inputs_from_revision(
        {"canon": _record(getattr(revision, "canon", None)), "topology": _record(getattr(revision, "topology", None)),
         "blueprint_requirements": list(getattr(revision, "blueprint_requirements", None) or ())},
        genre=str(world.get("genre") or ""))
    adopted = _record(_record(world.get("metadata")).get(ATLAS_KEY))
    atlas = stored_atlas(adopted or published, world_model_graph(world_model), lore)
    locations = _record(world_model.get("locations"))
    for location_id, land in place_fields(atlas, world_model).items():
        if isinstance(locations.get(location_id), dict) and land:
            locations[location_id][LAND_KEY] = land
    # The hidden places' after them, on their own rows: they change nobody else's (finds-and-old-stories.md, 4.4).
    waiting = unfound(world_model)
    for location_id, land in hidden_ground(atlas, world_model, waiting, lore, adopted or published).items():
        world_model["unfound"] = {**world_model["unfound"], location_id: {**waiting[location_id], LAND_KEY: land}}


def begun_world(revision: Any, world: Mapping[str, Any], opening: Any, hero: Hero,
                present_at_start: tuple[str, ...] = ()) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The world model a campaign begins with, from ``opening`` (a scenario), and the hero's pack in it."""
    from app.apps.rpg.genesis.worlds.gear_kit import outfitted, starting_pack, with_definitions
    from app.apps.rpg.genesis.worlds.power_kit import with_things
    from app.apps.rpg.rules.belief.world import checked as belief_checked
    from app.apps.rpg.rules.brokers.world import households_of, with_default_broker
    from app.apps.rpg.rules.ecology import with_bands
    from app.apps.rpg.rules.economy.ammunition_trade import with_ammunition
    from app.apps.rpg.rules.economy.staples import with_stalls
    from app.apps.rpg.rules.environment.calendar import CalendarError, world_calendar
    from app.apps.rpg.rules.health.kits import checked as illnesses_checked
    from app.apps.rpg.rules.places import authored as buildings_authored
    from app.apps.rpg.rules.player.tree import abilities
    from app.apps.rpg.rules.powers.world import with_powers
    from app.apps.rpg.rules.survival import graded_items
    from app.apps.rpg.rules.unfound import with_unfound

    world_model = session_world_model(revision, opening, present_at_start=present_at_start)
    ground_places(world_model, revision, world)
    world_model = with_stalls(world_model)  # a provisions stall in every settlement (needs.md, Q-82)
    canon = _record(getattr(revision, "canon", None))
    try:
        calendar = world_calendar(canon.get("calendar"))
    except CalendarError:
        calendar = {}
    # the world's creeds and cultures (belief-and-culture.md, sections 3 and 5.2), checked again on its grounded places
    belief, _refused = belief_checked(canon.get("belief"), calendar=calendar,
                                      locations=_record(world_model.get("locations")),
                                      regions=list(_record(world_model.get("regions"))))
    if belief:
        world_model["belief"] = belief
    illnesses, _unfit = illnesses_checked(canon.get("illnesses"))  # disease-and-medicine.md, section 13
    if illnesses:
        world_model["illnesses"] = illnesses
    # its buildings and public works (building-and-places.md, 12), held to the world's ground as it is launched
    place_works = buildings_authored.held(canon.get("place_works"), world_model)
    if place_works:
        world_model["place_works"] = place_works
    # every world has a broker of paid work: its own, else its genre's (guilds-and-fixers.md, 15; Q-310)
    world_model = with_default_broker(world_model, str(world.get("genre") or ""), households_of(world_model))
    bands = with_bands(with_unfound(world_model))
    if bands:  # each region's danger band, its author's or derived once (enemies.md, 7)
        world_model["region_play"] = bands
    world_model["items"] = graded_items(world_model)  # food's and drink's quality, from their prices (needs.md)
    world_model = with_definitions(world_model)  # each item's kind; the kit and staples beside them (gear-and-items.md)
    # The starting pack as instances, made at the kit's level (gear-and-items.md section 3).
    world_model, pack = starting_pack(world_model, hero.pack)
    # What the hero's abilities and weapons shoot, and the stalls that sell it (ammunition.md, 4 and 5).
    pack = [*pack, *outfitted(world_model, pack, hero.known, level=hero.level)]
    world_model = with_ammunition(world_model, pack=pack, abilities=abilities(hero.tree).values())
    world_model = with_powers(world_model, hero.tree)  # what a foe's own power is called
    world_model, tools = with_things(world_model, hero.tree, path_id=hero.path_id, known=hero.known, pack=pack)
    return world_model, [*pack, *tools]  # with what powers ask to have to hand


def begun_ruins(simulation: dict[str, Any], world_model: Mapping[str, Any], environment: Mapping[str, Any]) -> None:
    """The ruins its author wrote, and that the hero knows of them, put into a beginning ``simulation``."""
    from app.apps.rpg.foundation.state import places_book
    from app.apps.rpg.rules.places import authored

    if world_model.get("place_works"):
        minute = int(_record(environment).get("absolute_minutes") or 0)
        simulation["place_works"] = {**places_book.empty(), **authored.opening(world_model["place_works"], minute)}


def begun_economy(revision: Any, world: Mapping[str, Any], simulation: dict[str, Any], environment: Mapping[str, Any],
                  purse: int = 0) -> None:
    """The world's creatures, what they leave, its rides, offices and markets, put into a beginning ``simulation``."""
    from app.apps.rpg.genesis.worlds.lore_sections import polity_rows
    from app.apps.rpg.rules.crime.licences import with_offices
    from app.apps.rpg.rules.ecology import kind_habitats
    from app.apps.rpg.rules.economy.markets import founded
    from app.apps.rpg.rules.loot import all_drop_definitions
    from app.apps.rpg.rules.nature.ranges import nowhere
    from app.apps.rpg.rules.rides import resolved
    from app.apps.rpg.rules.unfound import with_unfound

    from .published_pressures import published_causal_runtime

    # The world's creatures fight as themselves, not as the starter town's bandits.
    mechanics = bestiary_mechanics(revision)
    if mechanics:
        simulation["campaign_mechanics"] = {**_record(simulation.get("campaign_mechanics")), **mechanics}
    # The world's clock: its pressures (or the danger of its creatures) tick from the first turn (RQ-4.2).
    causal_runtime = published_causal_runtime(_record(getattr(revision, "canon", None)))
    if causal_runtime:
        simulation["causal_world_runtime"] = causal_runtime
    # A creature whose habitats name nothing lives where its kind usually does, and where the world puts it (16).
    placed = kind_habitats({**simulation, "world_model": with_unfound(_record(simulation.get("world_model")))})
    if placed:
        creatures = _record(_record(simulation.get("campaign_mechanics")).get("creatures"))
        simulation["campaign_mechanics"] = {**_record(simulation.get("campaign_mechanics")), "creatures": {
            key: {**_record(row), "habitats": placed[key]} if key in placed else row for key, row in creatures.items()}}
    # One sent for a season where the world has no such ground stays where it is (living-nature.md, 3.1).
    creatures = _record(_record(simulation.get("campaign_mechanics")).get("creatures"))
    lost = {key for key, row in creatures.items() if nowhere(simulation, _record(row))}
    if lost:
        simulation["campaign_mechanics"] = {**_record(simulation.get("campaign_mechanics")), "creatures": {
            key: {name: value for name, value in _record(row).items() if key not in lost or name not in ("grounds", "follows")}
            for key, row in creatures.items()}}
    # What its creatures leave when they fall, defined as they enter the campaign (enemies.md, 11).
    drops = all_drop_definitions(_record(_record(simulation.get("campaign_mechanics")).get("creatures")))
    if drops:
        model = _record(simulation.get("world_model"))
        simulation["world_model"] = {**model, "item_definitions": {**_record(model.get("item_definitions")), **drops}}
    # The world's rides, era and fuel resolved into the campaign (travel-modes.md, section 3): its sellers sell them.
    model = _record(simulation.get("world_model"))
    simulation["world_model"] = {**model, "travel": resolved(world, model)}
    # Where the licences for a forbidden power are sold (powers.md, section 9): an office is made with the economy.
    simulation["world_model"] = with_offices(simulation["world_model"], distrusting=any(
        _record({**row, **_record(row.get("metadata"))}.get("polity")).get("distrusts")
        for row in map(_record, polity_rows(_record(getattr(revision, "canon", None))))))
    # The world's economy, founded from its world model (world-economy.md, phase 2): its markets, their stalls and
    # stock, every account's starting coin; the hero's purse the ledger's base. The upgrade founds it the same way.
    # The simulation has no clock of its own yet; its economy is founded on the opening's (the world's own year).
    simulation["world_model"], simulation["world_economy"] = founded(
        _record(simulation.get("world_model")), {**simulation, "environment": environment},
        day=int(environment.get("absolute_minutes") or 0) // (24 * 60),
        purse=purse, genre=str(world.get("genre") or ""))
