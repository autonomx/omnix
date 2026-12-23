"""Fast deterministic campaign launch from certified world releases."""
from __future__ import annotations

import json
import logging
from copy import deepcopy
from typing import TYPE_CHECKING, Any, Callable, Mapping

from app.security.tenant_context import current_tenant
from app.apps.rpg.foundation.persistence.rpg_campaign_bible_repository import campaign_bible_hash
from app.persistence.unit_of_work import unit_of_work

from app.apps.rpg.foundation.state.bond import tier
from app.apps.rpg.rules.player.growth import seat_state, world_tree

from .author_stories import fold_author_stories
from .lifecycle_service import require_scenario_writable
from .postgres_service import load_published_resources, load_release_definitions
from .progressive_materialization_job_service import (
    schedule_campaign_predictive_materialization,
)
from .published_canon_projection import project_published_canon
from .published_world_setup import (
    bestiary_mechanics,
    companion_candidates,
    creator_setup,
    location_label,
    opening_kit,
    opening_quests,
    withheld_seeds,
    picked_starting_items,
    session_world_model,
)
from .semantic_validation import (
    initialize_starting_map_snapshot,
    validate_scenario_against_release,
)
from .service import resolve_campaign_binding

if TYPE_CHECKING:
    from app.apps.rpg.genesis.contracts import CampaignSessions


def _record(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


LAUNCH_TRUST = 50  # a launch member's bond when the opening names none (party.md, 2)
_BIBLE_PROJECTION_KEYS = (
    "documents",
    "entities",
    "facts",
    "retrieval_cards",
    "relationships",
    "knowledge_rules",
    "mechanics_catalog",
    "story_threads",
    "indexes",
    "discovery_state",
)


def _attach_published_canon(
    session: dict[str, Any],
    canon: Mapping[str, Any],
    *,
    campaign_id: str,
    topology: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Attach immutable world canon as the new campaign's initial Bible."""

    bible = project_published_canon(
        canon,
        campaign_id=campaign_id,
        canon_revision=int(canon.get("canon_revision") or 1),
        topology=topology,
    )
    revision = int(bible.get("canon_revision") or 1)
    digest = campaign_bible_hash(bible)
    projection = {
        key: deepcopy(
            bible.get(
                key,
                {}
                if key in {
                    "entities",
                    "indexes",
                    "discovery_state",
                    "mechanics_catalog",
                }
                else [],
            )
        )
        for key in _BIBLE_PROJECTION_KEYS
    }
    projection.update(
        {
            "schema_version": str(bible.get("schema_version") or "rpg_campaign_bible_v2"),
            "manifest": deepcopy(_record(bible.get("manifest"))),
            "content_hash": digest,
            "canon_revision": revision,
        }
    )
    session["campaign_bible_projection"] = projection

    state = _record(session.get("state"))
    state["campaign_bible"] = {
        "schema_version": projection["schema_version"],
        "canon_revision": revision,
        "content_hash": digest,
        "manifest": deepcopy(projection["manifest"]),
        "discovery_state": deepcopy(projection["discovery_state"]),
    }
    session["state"] = state
    runtime = _record(session.get("runtime_state"))
    runtime["campaign_bible_revision"] = revision
    runtime["campaign_bible_content_hash"] = digest
    session["runtime_state"] = runtime
    manifest = _record(session.get("manifest"))
    manifest["campaign_bible_revision"] = revision
    manifest["campaign_bible_content_hash"] = digest
    session["manifest"] = manifest
    return session, bible, digest


def _resources_from_kit(resources: Mapping[str, Any], kit: Mapping[str, Any]) -> dict[str, Any]:
    """The player's HP and mana from the opening's health and aether, when the opening sets them."""
    result = deepcopy(dict(resources))
    for key, value in (("hp", int(kit.get("health") or 0)), ("mana", int(kit.get("aether") or 0))):
        if value > 0:
            result[key] = {"max": value, "current": value}
    return result


def opening_climate(world_model: Mapping[str, Any], canon: Mapping[str, Any], region: str) -> str:
    """The opening region's climate, as every other region takes its own (weather-and-seasons.md, 2.2 and 2.7): the
    world's word for it, its places' (``controlled`` when every one is), its land's, else the engine's own."""
    from app.apps.rpg.rules.environment.climates import world_climates
    from app.apps.rpg.rules.weather import climate_of

    return climate_of({"world_model": dict(world_model), "environment": {
        "climates": dict(world_climates(canon.get("climates"))),
        "region_climates": _record(canon.get("region_climates"))}}, region)


def _opening_environment(
    session: Mapping[str, Any],
    *,
    location_id: str,
    location: Mapping[str, Any],
    location_name: str,
    epoch: str,
    region_climate: str = "",
    canon: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """A live environment (weather, calendar, light) for the opening's own place and region; the world's ``canon``
    gives its own calendar, climates and regions' climates (weather-and-seasons.md, 2.7), checked on import."""
    from app.apps.rpg.rules.environment.calendar import world_calendar
    from app.apps.rpg.rules.environment.climates import world_climates
    from app.apps.rpg.world.environment import DEFAULT_REGION_ID, build_initial_environment_seed_state

    state = _record(session.get("state"))
    metadata = _record(state.get("metadata"))
    region_id = str(location.get("region_id") or DEFAULT_REGION_ID)
    authored = _record(location.get("environment"))
    # The opening's region always names the sky (weather-and-seasons.md, 2.2), authored environment or not.
    place_environment = {
        "region_id": region_id,
        "climate_profile_id": region_climate or str(authored.get("climate_profile_id") or ""),
        "scene": {"exposure": authored.get("exposure"), "shelter": authored.get("shelter"),
                  "light_override": authored.get("light")},
    } if authored else {"region_id": region_id, "climate_profile_id": region_climate}
    seeded = build_initial_environment_seed_state(
        campaign_seed=int(metadata.get("seed") or 0),
        campaign_contract={"location_id": location_id},
        location_id=location_id,
        location={"time_label": epoch, "location": location_name, "weather": str(authored.get("weather") or "clear")},
        place_environment=place_environment,
        world_calendar=world_calendar(_record(canon).get("calendar")),
        climates=dict(world_climates(_record(canon).get("climates"))),
        region_climates={str(region): str(climate)
                         for region, climate in sorted(_record(_record(canon).get("region_climates")).items())},
    )
    environment = {
        **seeded["environment"],
        "region_id": region_id,
        "region_name": str(location.get("region_name") or ""),
    }
    context = {
        **seeded["scene_environment_context"],
        "region_id": region_id,
        "location_id": location_id,
        "location_label": location_name,
    }
    return environment, context


def _continue_in_progress(session: dict[str, Any], scenario: Any, world_model: Mapping[str, Any]) -> None:
    """An opening that starts a campaign already under way (a demo): the turn it starts at, the journal so far, the
    quests already taken up, who travels with the hero, and how the hero stands with people. All of it is the
    scenario's ``starting_resources``; an opening without them starts at the beginning."""
    resources = _record(scenario.starting_resources)
    state = _record(session.get("state"))
    npcs = _record(world_model.get("npcs"))
    turn = int(resources.get("turn") or 0)
    if turn:  # the sheet's count, which the next turn counts on from (not the campaign's revision, which is 0)
        state["current_turn"] = state["turn_count"] = state["played_turns"] = turn
    journal = [_record(entry) for entry in resources.get("journal") or () if _record(entry).get("title")]
    if journal:
        timeline = [*journal, *[_record(entry) for entry in state.get("timeline") or ()]]
        state["timeline"] = timeline
        state["journal"] = {"entries": timeline}
    active = {str(quest_id) for quest_id in resources.get("active_quest_ids") or ()}
    if active:
        state["quests"] = [{**quest, "status": "active"} if quest.get("id") in active else quest
                           for quest in (_record(row) for row in state.get("quests") or ())]
    standing = {str(npc_id): int(trust) for npc_id, trust in _record(resources.get("standing")).items() if npc_id in npcs}
    simulation = _record(session.get("simulation_state"))
    player_state = _record(simulation.get("player_state"))
    level = int(resources.get("level") or 0)
    if level:  # the simulation's own record of the hero, as the sheet shows them
        player_state.update(level=level, xp=0, xp_to_next=100 * level)
    party = [str(npc_id) for npc_id in resources.get("party") or () if str(npc_id) in npcs]
    if party:
        from app.apps.rpg.rules.combat.fighters import member_health, member_level
        from app.apps.rpg.rules.party.members import limit

        location_id = str(scenario.starting_location_id)
        # A launch's members join as companions, with no ask (party.md, 1); their bond is the relation row's trust,
        # one store (party.md, 2): 50 unless the opening's standing says otherwise. Those past the party's size wait
        # at the start (party.md, 3).
        size = limit(simulation)
        health = {npc_id: member_health(_record(npcs[npc_id]), member_level(int(player_state.get("level") or 1)))
                  for npc_id in party}  # their calling's health, at the hero's level less one (party.md, 4)
        place = str(_record(_record(_record(simulation.get("world_model")).get("locations")).get(location_id))
                    .get("name") or location_id)
        waits = {npc_id: {"waiting_at": location_id, "waiting_since": 0} for npc_id in party[size:]}
        player_state["party_state"] = {
            **{key: value for key, value in _record(player_state.get("party_state")).items() if key != "max_size"},
            "companions": [{"npc_id": npc_id, "name": str(_record(npcs[npc_id]).get("name") or npc_id),
                            "role": str(_record(npcs[npc_id]).get("role") or "companion"), "hp": health[npc_id],
                            "max_hp": health[npc_id], "level": member_level(int(player_state.get("level") or 1)),
                            "status": "active", "follow_mode": "following_player", "location_id": location_id,
                            "kind": "companion", "wage": 0, "joined_for": "", "joined_at": 0, "warned_at": 0,
                            "offer_made": False, **waits.get(npc_id, {})} for npc_id in party],
        }
        standing = {**{npc_id: LAUNCH_TRUST for npc_id in party}, **standing}
        state["party"] = [{"name": str(_record(npcs[npc_id]).get("name") or npc_id),
                           "class": str(_record(npcs[npc_id]).get("role") or "companion"), "kind": "companion",
                           "bond": tier(int(standing[npc_id])), **({"waiting": place} if npc_id in waits else {})}
                          for npc_id in party]
    if standing:
        from app.apps.rpg.foundation.state.affection import romance_default

        simulation["relationship_state"] = {**_record(simulation.get("relationship_state")),
                                            **{npc_id: {"trust": trust, "history": [], "affection": 0,
                                                        "romance": romance_default()}  # party.md, 10
                                               for npc_id, trust in standing.items()}}
        # a member's standing in their bond's words, the number hidden (party.md, 2)
        state["relationships"] = [{"name": str(_record(npcs[npc_id]).get("name") or npc_id),
                                   **({"stance": tier(int(trust)).capitalize(), "member": True} if npc_id in party
                                      else {"stance": "Neutral", "score": trust})}
                                  for npc_id, trust in standing.items()]
    simulation["player_state"] = player_state
    session["simulation_state"] = simulation
    session["state"] = state


def ground_places(world_model: dict[str, Any], revision: Any, world: Mapping[str, Any]) -> None:
    """Each place's ground for the needs (needs.md): from the atlas the world's author adopted, else the one its
    revision carries, else the one its lore implies, kept on the world model's places (rules never read the atlas). The
    wizard's creed choices read their places through it too, so it offers what the launch accepts."""
    from app.apps.rpg.genesis.worlds.map_atlas_source import ATLAS_KEY, atlas_inputs_from_revision
    from app.apps.rpg.world.map_atlas import LAND_KEY, place_fields, stored_atlas, world_model_graph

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


def opening_creeds(revision: Any, start: str, world: Mapping[str, Any]) -> list[str]:
    """The creeds a new hero may hold at an opening (belief-and-culture.md, section 4, Q-471): those held where it
    starts, its world's places grounded as the launch grounds them before anyone is placed in them. The wizard offers
    these and the launch accepts these, one reading for both; a world whose roads can't be drawn reads its places
    ungrounded (its launch fails on them anyway)."""
    from types import SimpleNamespace

    from app.apps.rpg.rules.belief.world import creed_choices
    from app.apps.rpg.world.map_world_integration import MapWorldIntegrationError

    belief = _record(getattr(revision, "canon", None)).get("belief")
    if not belief or not start:
        return []
    world_model = session_world_model(revision, SimpleNamespace(starting_location_id=start))
    try:
        ground_places(world_model, revision, world)
    except MapWorldIntegrationError:
        pass
    return [str(row["id"]) for row in creed_choices(belief, _record(world_model.get("locations")))
            if start in row["held_at"]]


def _apply_published_opening_state(
    session: dict[str, Any],
    *,
    revision: Any,
    scenario: Any,
    world: Mapping[str, Any],
    present_at_start: tuple[str, ...],
    lead_seed_id: str = "",
    starting_items: Any = (),
    story_running: bool = False,
    arc_opening: tuple[str, ...] = (),
) -> None:
    """Replace the new-game bootstrap with the published world: its place, people, kit, quests and weather;
    ``starting_items`` are the world's things the player picked for the hero's pack (Q-59), added to the kit."""

    location_id = str(scenario.starting_location_id)
    from app.apps.rpg.rules.economy.staples import with_stalls

    world_model = session_world_model(revision, scenario, present_at_start=present_at_start)
    ground_places(world_model, revision, world)
    world_model = with_stalls(world_model)  # a provisions stall in every settlement (needs.md, Q-82)
    from app.apps.rpg.rules.belief.world import checked as belief_checked
    from app.apps.rpg.rules.environment.calendar import CalendarError, world_calendar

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
    from app.apps.rpg.rules.brokers.world import households_of, with_default_broker

    # every world has a broker of paid work: its own, else its genre's (guilds-and-fixers.md, 15; Q-310)
    world_model = with_default_broker(world_model, str(world.get("genre") or ""), households_of(world_model))
    from app.apps.rpg.rules.ecology import kind_habitats, with_bands

    if with_bands(world_model):  # each region's danger band, its author's or derived once (enemies.md, 7)
        world_model["region_play"] = with_bands(world_model)
    from app.apps.rpg.rules.survival import graded_items

    world_model["items"] = graded_items(world_model)  # food's and drink's quality, from their prices (needs.md)
    from app.apps.rpg.genesis.worlds.gear_kit import outfitted, starting_pack, starting_uniques, with_definitions

    world_model = with_definitions(world_model)  # each item's kind; the kit and staples beside them (gear-and-items.md)
    locations = _record(world_model.get("locations"))
    location = _record(locations.get(location_id))
    location_name = location_label(revision, location_id)
    description = str(location.get("description") or f"You arrive at {location_name}.")
    epoch = str(scenario.starting_epoch or "Day 1, 08:00")
    state = _record(session.get("state"))
    player = _record(state.get("player"))
    # The gear the player chose, as the new game keeps it (its metadata; the hero's sheet has the items themselves).
    chosen = bool(_record(state.get("metadata")).get("starter_gear"))
    if not chosen:  # the build's default kit, as the world's kind has it (a world to come: no dagger)
        from app.apps.rpg.rules.contracts import gear_of_kind, genre_kind

        inventory, equipment = gear_of_kind(genre_kind(str(world.get("genre") or "")),
                                            [_record(item) for item in player.get("inventory") or ()],
                                            [_record(item) for item in player.get("equipment") or ()])
        player.update(inventory=inventory, equipment=equipment)
    kit = opening_kit(
        revision,
        scenario,
        equipment=[_record(item) for item in player.get("equipment") or ()],
        inventory=[_record(item) for item in player.get("inventory") or ()],
    )
    if chosen:
        # The player chose their own starting gear and purse: they set out with that, not the opening's kit.
        kit = {**kit, "inventory": [_record(item) for item in player.get("inventory") or ()],
               "currency": dict(_record(player.get("currency")))}
    elif not _record(_record(scenario.starting_resources).get("currency")):
        # An opening that names no purse: the build's (the playtest: a hero of Vesper-9 set out with nothing).
        kit = {**kit, "currency": dict(_record(player.get("currency"))) or kit["currency"]}
    picked = picked_starting_items(_record(getattr(revision, "canon", None)), starting_items)
    if picked:
        pack = [dict(item) for item in kit["inventory"]]
        for item in picked:
            held = next((row for row in pack if row.get("id") == item["id"]), None)
            if held is None:
                pack.append(item)
            else:
                held["quantity"] = int(held.get("quantity") or 1) + 1
        kit = {**kit, "inventory": pack}
    # The starting pack as instances, made at the kit's level (gear-and-items.md section 3).
    world_model, pack = starting_pack(world_model, kit["inventory"])
    # What the hero's abilities and weapons shoot, and the stalls that sell it (ammunition.md, 4 and 5).
    from app.apps.rpg.rules import ability_use
    from app.apps.rpg.rules.economy.ammunition_trade import with_ammunition
    from app.apps.rpg.genesis.worlds.power_kit import with_things
    from app.apps.rpg.rules.player.progression import growth_of
    from app.apps.rpg.rules.player.tree import abilities
    from app.apps.rpg.rules.powers.world import with_powers

    pack = [*pack, *outfitted(world_model, pack, ability_use.known(session), level=max(1, int(player.get("level") or 1)))]
    world_model = with_ammunition(world_model, pack=pack, abilities=abilities(_record(state.get("ability_tree"))).values())
    world_model = with_powers(world_model, _record(state.get("ability_tree")))  # what a foe's own power is called
    world_model, tools = with_things(world_model, _record(state.get("ability_tree")), path_id=growth_of(player)["path_id"],
                                     known=ability_use.known(session), pack=pack)  # what powers ask to have to hand
    pack = [*pack, *tools]
    kit = {**kit, "inventory": pack}
    if kit["equipment"]:
        player["equipment"] = kit["equipment"]
    player.update(
        {
            "inventory": kit["inventory"],
            "currency": kit["currency"],
            "resources": _resources_from_kit(_record(player.get("resources")), kit),
            "location_id": location_id,
        }
    )
    if kit["knowledge"]:
        player["knowledge"] = kit["knowledge"]
    present = [_record(npc) for npc in location.get("present_npcs") or ()]
    exits = sorted(
        str(_record(locations.get(target)).get("name") or target)
        for target in _record(location.get("exits")).values()
    )
    quick_actions = [f"Look around {location_name}"]  # the people here are named on the play screen, not cards
    quick_actions += [f"Travel to {name}" for name in exits[:1]]
    quick_actions.append("Check my quests")
    arrival = {
        "turn": 0,
        "time": epoch,
        "title": f"Arrived at {location_name}",
        "detail": description,
        "kind": "published_opening",
    }
    canon = _record(getattr(revision, "canon", None))
    region_climate = opening_climate(world_model, canon, str(location.get("region_id") or ""))
    environment, scene_context = _opening_environment(
        session, location_id=location_id, location=location, location_name=location_name, epoch=epoch,
        region_climate=region_climate, canon=canon,
    )
    state.update(
        {
            "title": f"{player.get('name') or 'Player'} — {location_name}",
            "player": player,
            "location": location_name,
            "current_location": location_name,
            "current_location_id": location_id,
            "current_location_name": location_name,
            "summary": description,
            # The quest the opening starts on is taken up now: a deadline it has runs from the opening's clock.
            "quests": [{**quest, "accepted_at_minute": int(environment.get("absolute_minutes") or 0)}
                       if quest["status"] == "active" else quest
                       for quest in opening_quests(revision, scenario, lead_seed_id=lead_seed_id,
                                                   story_running=story_running, arc_opening=arc_opening)],
            "relationships": [],
            "party": [],
            "quick_actions": quick_actions,
            "timeline": [arrival],
            "journal": {"entries": [arrival]},
            "scene": {**_record(state.get("scene")), "environment_context": scene_context},
        }
    )
    state.pop("environment_snapshot", None)
    authored_environment = _record(location.get("environment"))
    state["world"] = {
        **{key: value for key, value in _record(state.get("world")).items() if key != "temperature"},
        "weather": str(authored_environment.get("weather") or "Clear"),
        **({"temperature": authored_environment["temperature"]} if "temperature" in authored_environment else {}),
        "time": epoch,
        "region": str(location.get("region_name") or ""),
        "environment": environment,
        "current_location_id": location_id,
        "current_location_name": location_name,
    }
    state["narrative_affordances"] = {
        **_record(state.get("narrative_affordances")),
        "opening_story": {
            "title": f"Arrival at {location_name}",
            "summary": description,
            "source": "published_scenario",
        },
        "suggested_actions": quick_actions,
    }
    metadata = _record(state.get("metadata"))
    # The hook the opening leads with: the story seed the player chose, or the opening's own.
    lead_hook = next((str(_record(seed).get("opening_hook") or "") for seed in revision.adventure_seeds or ()
                      if lead_seed_id and str(_record(seed).get("id") or "") == lead_seed_id), "")
    state["metadata"] = {
        **metadata,
        "starting_location_id": location_id,
        "starting_location_name": location_name,
        "opening_source": "published_scenario",
        "opening_hook": lead_hook or "published_opening",
    }
    session["state"] = state
    _continue_in_progress(session, scenario, world_model)
    setup = creator_setup(revision, scenario, world_model, world)
    first_quest = _record((state.get("quests") or [{}])[0])
    setup["opening"] = {
        "location_id": location_id,
        "location_name": location_name,
        "scene_frame": description,
        "immediate_problem": str(first_quest.get("hook") or first_quest.get("objective") or ""),
        "player_involvement_reason": str(first_quest.get("objective") or ""),
        "present_npc_ids": list(setup["starting_npc_ids"]),
        "first_choices": quick_actions,
    }
    # The turn engine reads its world from the creator setup each turn; without the world's own setup it fills in
    # its built-in starter town.
    session["setup_payload"] = {**_record(session.get("setup_payload")), **setup}
    # Who is here from the very first turn: the world's people, and the opening scene with those present.
    present_ids = [str(npc.get("id")) for npc in present]
    runtime = _record(session.get("runtime_state"))
    runtime.update(
        {
            "current_location_id": location_id,
            "current_location_name": location_name,
            "current_scene": {
                "scene_id": f"scene:{location_id}:opening",
                "location_id": location_id,
                "location_name": location_name,
                "summary": description,
                "present_npc_ids": present_ids,
            },
        }
    )
    session["runtime_state"] = runtime
    simulation = _record(session.get("simulation_state"))
    player_state = _record(simulation.get("player_state"))
    player_state["location_id"] = location_id
    uniques = starting_uniques(_record(state.get("player")).get("inventory") or ())
    if uniques:  # a unique the hero sets out with is made (gear-and-items.md section 5)
        player_state["inventory_state"] = {**_record(player_state.get("inventory_state")), "uniques_made": uniques}
    simulation.update(
        {
            "world_model": world_model,
            "npc_index": {
                str(npc_id): {**_record(npc), "npc_id": str(npc_id)}
                for npc_id, npc in _record(world_model.get("npcs")).items()
            },
            "present_npc_state": {"location_id": location_id, "present_npc_ids": present_ids},
            "player_state": player_state,
            "location_id": location_id,
            "current_location_id": location_id,
            "location_name": location_name,
            "travel_state": {
                **_record(simulation.get("travel_state")),
                "current_location_id": location_id,
            },
            "location_state": {
                **_record(simulation.get("location_state")),
                "current_location_id": location_id,
                "location_name": location_name,
            },
        }
    )
    from app.apps.rpg.world.npc_evolution_state import apply_npc_evolution_event

    for npc_id, trust in companion_candidates(world_model).items():
        apply_npc_evolution_event(
            simulation,
            npc_id=npc_id,
            event_id=f"published_world:{npc_id}:companion",
            kind="published_companion",
            party_join_eligibility={"eligible": True, "requires_player_trust": trust, "reason": "published_companion"},
            tick=0,
        )
    # The world's creatures fight as themselves, not as the starter town's bandits.
    mechanics = bestiary_mechanics(revision)
    if mechanics:
        simulation["campaign_mechanics"] = {**_record(simulation.get("campaign_mechanics")), **mechanics}
    # The world's clock: its pressures (or the danger of its creatures) tick from the first turn (RQ-4.2).
    from .published_pressures import published_causal_runtime

    causal_runtime = published_causal_runtime(_record(getattr(revision, "canon", None)))
    if causal_runtime:
        simulation["causal_world_runtime"] = causal_runtime
    # A creature whose habitats name nothing lives where its kind usually does, and where the world puts it (16).
    placed = kind_habitats(simulation)
    if placed:
        creatures = _record(_record(simulation.get("campaign_mechanics")).get("creatures"))
        simulation["campaign_mechanics"] = {**_record(simulation.get("campaign_mechanics")), "creatures": {
            key: {**_record(row), "habitats": placed[key]} if key in placed else row for key, row in creatures.items()}}
    # What its creatures leave when they fall, defined as they enter the campaign (enemies.md, 11).
    from app.apps.rpg.rules.loot import all_drop_definitions

    drops = all_drop_definitions(_record(_record(simulation.get("campaign_mechanics")).get("creatures")))
    if drops:
        model = _record(simulation.get("world_model"))
        simulation["world_model"] = {**model, "item_definitions": {**_record(model.get("item_definitions")), **drops}}
    # The world's economy, founded from its world model (world-economy.md, phase 2): its markets, their stalls and
    # stock, every account's starting coin; the hero's purse the ledger's base. The upgrade founds it the same way.
    from app.apps.rpg.foundation.state.sections import copper_in
    from app.apps.rpg.rules.economy.markets import founded

    # The world's rides, era and fuel resolved into the campaign (travel-modes.md, section 3): its sellers sell them.
    from app.apps.rpg.rules.rides import resolved

    model = _record(simulation.get("world_model"))
    simulation["world_model"] = {**model, "travel": resolved(world, model)}
    # Where the licences for a forbidden power are sold (powers.md, section 9): an office is made with the economy.
    from app.apps.rpg.genesis.worlds.lore_sections import polity_rows
    from app.apps.rpg.rules.crime.licences import with_offices

    simulation["world_model"] = with_offices(simulation["world_model"], distrusting=any(
        _record({**row, **_record(row.get("metadata"))}.get("polity")).get("distrusts")
        for row in map(_record, polity_rows(_record(getattr(revision, "canon", None))))))
    # The simulation has no clock of its own yet; its economy is founded on the opening's (the world's own year).
    simulation["world_model"], simulation["world_economy"] = founded(
        _record(simulation.get("world_model")), {**simulation, "environment": environment}, day=int(environment.get("absolute_minutes") or 0) // (24 * 60),
        purse=copper_in(kit["currency"]), genre=str(world.get("genre") or ""))
    session["simulation_state"] = simulation
    _politics(simulation, _record(getattr(revision, "canon", None)),
              day=int(environment.get("absolute_minutes") or 0) // (24 * 60))
    _held(simulation, minute=int(environment.get("absolute_minutes") or 0))
    _not_held_elsewhere(session)
    # The day scheduler's mark (politics.md, section 10): its first day is the world's own, as the economy's is.
    session["runtime_state"] = {**_record(session.get("runtime_state")),
                                "day_turned": int(environment.get("absolute_minutes") or 0) // (24 * 60)}


def _held(simulation: dict[str, Any], *, minute: int) -> None:
    """Whom the world holds as the campaign opens (stealth-and-intrigue.md, 15): a world with none keeps no section."""
    from app.apps.rpg.foundation.state.captives_book import apply
    from app.apps.rpg.rules.intrigue.captives_taken import authored

    part = _record(simulation.get("intrigue"))
    for change in authored(_record(simulation.get("world_model")), minute):
        part = apply(part, change)
    if part:
        simulation["intrigue"] = part


def _not_held_elsewhere(session: dict[str, Any]) -> None:
    """Those there as the campaign opens: nobody who is held somewhere else, and whoever is held right there."""
    simulation, setup = session["simulation_state"], session["setup_payload"]
    held = _record(_record(simulation.get("intrigue")).get("captives"))
    if not held:
        return
    present = simulation["present_npc_state"]
    here = str(present.get("location_id") or "")
    for row, key in ((present, "present_npc_ids"), (session["runtime_state"]["current_scene"], "present_npc_ids"),
                     (setup, "starting_npc_ids"), (setup["opening"], "present_npc_ids")):
        if key in row:
            there = [npc for npc in row[key] or [] if npc not in held or _record(held[npc]).get("place_id") == here]
            row[key] = there + [npc for npc, one in sorted(held.items())
                                if _record(one).get("place_id") == here and npc not in there]


def _politics(simulation: dict[str, Any], canon: Mapping[str, Any], *, day: int) -> None:
    """The world's polities (politics.md, sections 5 and 13): its canon factions with a ``polity`` block, their
    vassalages, and each one's treasury opened with its authored subsidy, minted once at the campaign's start. A world
    with none keeps no section, and every reading resolves as it did before politics (Q-340)."""
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.genesis.worlds.lore_sections import polity_rows
    from app.apps.rpg.rules.politics.polities import from_factions, vassalages_from

    factions = polity_rows(canon)
    era = str(_record(_record(simulation.get("world_model")).get("travel")).get("era") or "")
    polities = from_factions(factions, era=era)
    if not polities:
        return
    # each sits first a full interval after the world's first day (politics.md, section 11)
    polities = {pid: {**row, "next_sitting": day + int(row.get("sits") or 7)} for pid, row in polities.items()}
    vassalages = vassalages_from(factions)
    simulation["politics"] = {"polities": polities, **({"vassalages": vassalages} if vassalages else {})}
    book = simulation.get("world_economy")
    if not isinstance(book, dict):
        return
    for polity_id, row in polities.items():
        account = coin_book.treasury_of(polity_id)
        book = coin_book.opened(book, coin_book.TREASURIES, account)
        book = coin_book.with_record(book, coin_book.TREASURIES, account,
                                     {**coin_book.record(book, account), coin_book.POLITY: True})
        if int(row.get("treasury") or 0):
            book = coin_book.transfer(book, coin_book.WORLD_START, account, int(row["treasury"]))
    simulation["world_economy"] = book


def _seed(new_game: Mapping[str, Any] | None, world: Mapping[str, Any]) -> int:
    """The new game's own seed when it names one (0 included), else the world's."""
    seed = dict(new_game or {}).get("seed")
    return int(seed) if seed is not None else int(world.get("seed") or 0)


def _with_completed_creation(session: dict[str, Any], session_id: str) -> dict[str, Any]:
    from app.apps.rpg.genesis.creation_progress import (
        attach_creation_metadata,
        build_creation_job,
        build_creation_progress_snapshot,
    )

    job = build_creation_job(session_id=session_id, status="completed")
    return attach_creation_metadata(session, job, build_creation_progress_snapshot(session_id=session_id,
                                                                                   status="completed"))


def _main_story(world: Mapping[str, Any], canon: Mapping[str, Any], new_game: Mapping[str, Any] | None,
                scenario_id: str = "", world_id: str = "", revision: Any = None) -> tuple[str, dict[str, Any] | None]:
    """The new campaign's main story (main-story.md, 1): the player's premise from the wizard (Q-96), and the
    world's own arc, checked against the canon it is launched from (one that no longer fits is left out), with the
    launched opening's own first quests where the story names them (Q-144). The world's id qualifies a lore
    opening's scenario on a second import, as ``launch_repair_service._opening_scenario_id`` does."""
    from app.apps.rpg.rules.arc.setup import MAIN_STORY_KEY, ArcRefused, checked_main_story, clean_premise, for_opening

    from .author_main_story import story_canon
    from .world_bundle import safe_bundle_segment

    premise = clean_premise(dict(new_game or {}).get("main_story_premise"))
    raw = _record(_record(world.get("metadata")).get(MAIN_STORY_KEY))
    if not raw:
        return premise, None
    try:
        segment = safe_bundle_segment(world_id) if world_id else ""
        return premise, for_opening(checked_main_story(raw, story_canon(canon, revision)), scenario_id, segment)
    except ArcRefused as exc:
        logging.getLogger(__name__).info("rpg_main_story_left_out world=%s reason=%s", world.get("id"), exc)
        return premise, None


_HERO_KIN_KEYS = ("hero_family", "hero_band")


def _make_hero_kin(session: dict[str, Any], new_game: Mapping[str, Any] | None) -> dict[str, Any]:
    """The wizard's family step committed as one ``HeroKinMade`` (family.md, section 9, Q-393); a choice that can't be
    made whole refuses the launch with its reason."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
    from app.apps.rpg.rules.family.hero_kin import KinRefused, hero_kin

    asked = dict(new_game or {})
    choices = asked.get("hero_family")
    choices = choices if isinstance(choices, list) else []
    if not choices and asked.get("hero_band") in (None, "", "adult"):
        return session
    simulation = _record(sections.simulation_state_of(session))
    home = str(_record(sections.player_state_of(simulation)).get("location_id") or "")
    try:
        made = hero_kin(simulation, [item for item in choices if isinstance(item, Mapping)],
                        band=str(asked.get("hero_band") or "adult"), home=home)
    except KinRefused as exc:
        raise ValueError(f"hero_family_refused:{exc}") from exc
    try:
        return reduce(session, [made])[0] if made else session
    except ChangeRejected as exc:  # a family the reducer can't make whole: refused with its reason, as the wizard's are
        raise ValueError(f"hero_family_refused:{exc}") from exc


def _take_hero_creed(session: dict[str, Any], new_game: Mapping[str, Any] | None, *, revision: Any,
                     world: Mapping[str, Any]) -> dict[str, Any]:
    """The wizard's creed for the hero (belief-and-culture.md, section 4, Q-471): one of the creeds held where the
    campaign opens (``opening_creeds``, the wizard's own reading), held from before the campaign, the first entry of
    the hero's creed history; none by default. A creed the start does not hold refuses the launch."""
    from app.apps.rpg.foundation.state import access as sections

    chosen = str(dict(new_game or {}).get("hero_creed") or "").strip()
    if not chosen:
        return session
    simulation = _record(sections.simulation_state_of(session))
    start = str(_record(sections.player_state_of(simulation)).get("location_id") or "")
    if chosen not in opening_creeds(revision, start, world):
        raise ValueError(f"hero_creed_refused:{chosen} is not held where the campaign opens")
    simulation["belief"] = {**_record(simulation.get("belief")),
                            "creed": {"held": chosen, "since": None, "past": []}}
    session["simulation_state"] = simulation
    return session


def _begin_main_story(session: dict[str, Any], *, main_story: Mapping[str, Any] | None, premise: str,
                      withheld: list[str]) -> dict[str, Any]:
    """The main thread begun before the campaign's first save (Q-35's moment), or nothing to begin."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.arc.setup import begin_main_story

    revision = int(sections.state_revision_of(sections.runtime_state_of(session)) or 0)
    changes = begin_main_story(_record(sections.simulation_state_of(session)), main_story=main_story,
                               premise=premise, withheld=withheld, revision=revision)
    return reduce(session, changes)[0] if changes else session


def launch_published_scenario(
    *,
    sessions: CampaignSessions,
    world_id: str,
    world_revision: int,
    world_release: int,
    scenario_id: str,
    scenario_revision: int,
    player: Mapping[str, Any] | None = None,
    gameplay: Mapping[str, Any] | None = None,
    features: Mapping[str, Any] | None = None,
    new_game: Mapping[str, Any] | None = None,
    lead_seed_id: str = "",
    prepare: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    session_id: str = "",
    database: Any | None = None,
) -> dict[str, Any]:
    """Create a playable campaign without invoking World Forge or any model provider.

    ``new_game`` is the rest of a new game's request (the hero's class, stats and chosen gear), kept under what the
    world decides; ``lead_seed_id`` is the opening's story seed the player chose to start with; ``prepare`` adds
    the caller's own records to the campaign (the creation wizard's genesis) before its one save; ``session_id``
    is the campaign's id when the caller already gave the player one (the wizard's, while its world was made).
    An opening that starts a campaign already under way (the starter world's demo) begins no main story: like a
    campaign already running (Q-101), it is past the story's start.
    """

    revision, release, scenario = load_published_resources(
        world_id=world_id,
        world_revision=world_revision,
        world_release=world_release,
        scenario_id=scenario_id,
        scenario_revision=scenario_revision,
        database=database,
    )
    definitions = load_release_definitions(revision, release, database=database)
    starting_definition = validate_scenario_against_release(
        scenario,
        release,
        definitions,
    )
    certification = _record(release.certification)
    if not bool(certification.get("launch_ready")):
        raise ValueError(
            "world_release_not_launch_ready:"
            + ",".join(
                str(item) for item in certification.get("missing_requirements") or ()
            )
        )

    context = current_tenant()
    with unit_of_work(database) as work:
        require_scenario_writable(work, context, scenario_id)
        world = work.world_scenarios.get_world(context, world_id)
        work.rollback()
    if world is None:
        raise KeyError(f"world_not_found:{world_id}")

    canon = _record(revision.canon)
    under_way = bool(int(_record(scenario.starting_resources).get("turn") or 0))  # as _continue_in_progress reads it
    premise, main_story = ("", None) if under_way else _main_story(world, canon, new_game, str(scenario.scenario_id),
                                                                          str(world_id), revision)
    gameplay_payload = dict(gameplay or {})
    player_payload = dict(player or {})
    player_payload.setdefault("name", "Alyndra")
    player_payload.setdefault("pronouns", "they/them")
    player_payload.setdefault("background", "World Traveler")
    player_payload.setdefault("build", "balanced_adventurer")
    opening_level = int(_record(scenario.starting_resources).get("level") or 0)
    request = sessions.new_game_request(
        {
            **{key: value for key, value in dict(new_game or {}).items() if key not in _HERO_KIN_KEYS},
            **({"level": opening_level} if opening_level else {}),
            "campaign_template": str(
                canon.get("campaign_template") or "classic_fantasy"
            ),
            "genre": str(world.get("genre") or "classic_fantasy"),
            "tone": str(world.get("tone") or "heroic adventure"),
            "background": str(player_payload.get("background") or "World Traveler"),
            "starting_location": scenario.starting_location_id,
            "player": player_payload,
            "difficulty": str(gameplay_payload.get("difficulty") or "normal"),
            "world_activity": str(
                gameplay_payload.get("world_activity") or "standard"
            ),
            "economy_pressure": str(
                gameplay_payload.get("economy_pressure") or "normal"
            ),
            "combat_lethality": str(
                gameplay_payload.get("combat_lethality") or "normal"
            ),
            "companions_enabled": bool(
                gameplay_payload.get("companions_enabled", True)
            ),
            "permadeath": bool(gameplay_payload.get("permadeath", False)),
            "seed": _seed(new_game, world),
            "features": dict(features or {}),
        }
    )
    # Built, not saved: the campaign is saved once, opened in its world (and with the creation's progress).
    session = sessions.build_new_game(request)
    built_id = str(_record(session.get("manifest")).get("session_id") or "")
    if not built_id:
        raise RuntimeError("published_scenario_session_creation_failed")
    if session_id and session_id != built_id:
        # The new game was built under a fresh id; the campaign keeps the one the player was given.
        session = json.loads(json.dumps(session).replace(json.dumps(built_id)[1:-1], json.dumps(session_id)[1:-1]))
    session_id = session_id or built_id
    session = _with_completed_creation(session, session_id)
    # The world's own growth tree, copied in: the campaign keeps it whatever the world later adopts (ability-trees.md).
    tree = world_tree(world)
    if tree is not None:
        session["state"] = seat_state(_record(session.get("state")), tree,
                                      path=str(dict(new_game or {}).get("path") or ""))

    binding = resolve_campaign_binding(
        campaign_id=session_id,
        world_revision=revision,
        world_release=release,
        scenario_revision=scenario,
    )
    map_instance_id = f"{session_id}:map:{starting_definition.map_id}:1"
    protagonist_actor_id = f"player:{session_id}"
    starting_snapshot = initialize_starting_map_snapshot(
        map_instance_id=map_instance_id,
        campaign_id=session_id,
        protagonist_actor_id=protagonist_actor_id,
        scenario=scenario,
        definition=starting_definition,
    )

    _apply_published_opening_state(
        session,
        revision=revision,
        scenario=scenario,
        world=world,
        lead_seed_id=lead_seed_id,
        starting_items=dict(new_game or {}).get("starting_items") or (),
        story_running=bool(main_story or premise),
        arc_opening=() if premise else tuple(str(quest) for quest in (main_story or {}).get("opening") or ()),
        present_at_start=tuple(
            actor.actor_id for actor in starting_snapshot.actors if actor.actor_id != protagonist_actor_id
        ),
    )

    state = _record(session.get("state"))
    manifest = _record(session.get("manifest"))
    runtime = _record(session.get("runtime_state"))
    setup = _record(session.get("setup_payload"))
    state["world_binding"] = binding.model_dump(mode="json")
    state["current_map_instance_id"] = map_instance_id
    state["published_world"] = {
        "world_id": revision.world_id,
        "world_revision": revision.revision,
        "world_release": release.release,
        "title": revision.title,
        "starting_location_id": scenario.starting_location_id,
        "starting_epoch": scenario.starting_epoch,
        "activated_conflict_ids": list(scenario.activated_conflict_ids),
        "initial_npc_ids": list(scenario.initial_npc_ids),
        "opening_seed_ids": list(scenario.opening_seed_ids),
        "starting_resources": dict(scenario.starting_resources),
        "starting_map_instance_id": map_instance_id,
    }
    manifest["world_id"] = revision.world_id
    manifest["world_revision"] = revision.revision
    manifest["world_release"] = release.release
    manifest["scenario_id"] = scenario.scenario_id
    manifest["scenario_revision"] = scenario.revision
    manifest["title"] = str(state.get("title") or revision.title)
    manifest["creation_status"] = "completed"
    manifest["created_from"] = "published_scenario"
    runtime["campaign_launch_gate"] = {
        "ready": True,
        "required_before_first_turn": True,
        "missing_requirements": [],
    }
    runtime["published_scenario_initialization"] = {
        "status": "applied",
        "map_instance_id": map_instance_id,
        "operation_ids": list(starting_snapshot.initialization_operation_ids),
    }
    runtime["starting_map_snapshot"] = starting_snapshot.model_dump(mode="json")
    setup["published_world_binding"] = binding.model_dump(mode="json")
    session["state"] = state
    session["manifest"] = manifest
    session["runtime_state"] = runtime
    session["setup_payload"] = setup
    session, campaign_bible, campaign_bible_digest = _attach_published_canon(
        session,
        canon,
        campaign_id=session_id,
        topology=revision.topology,
    )
    if prepare is not None:
        session = prepare(session)
    # The author's own stories, held until their givers meet the hero (director-quests.md, Q-35).
    session = fold_author_stories(session, world)
    # The main story (main-story.md, 1): the author's arc, or the player's premise in its place (Q-96).
    session = _begin_main_story(session, main_story=main_story, premise=premise,
                                withheld=withheld_seeds(revision, scenario, lead_seed_id=lead_seed_id,
                                                        arc_opening=() if premise else tuple(
                                                            str(quest) for quest in (main_story or {}).get("opening") or ()))
                                if main_story or premise else [])
    session = _make_hero_kin(session, new_game)  # the hero's own kin (family.md, 9), before the first save
    session = _take_hero_creed(session, new_game, revision=revision, world=world)  # the hero's creed, chosen in the wizard (belief-and-culture.md, 4)
    if _record(world.get("metadata")).get("story_quests") is False:
        # Its author switched the game master's stories off (Q-21): the campaign keeps the setting it was made with.
        simulation = _record(session.get("simulation_state"))
        simulation["campaign_rules"] = {**_record(simulation.get("campaign_rules")), "story_quests": False}
        session["simulation_state"] = simulation
    state = _record(session.get("state"))
    manifest = _record(session.get("manifest"))
    # A campaign that opens in a drawn room stands on the room's grid from the start, not on the place's own grid
    # (maps.md "One layout", Q-63): the opening's people are those the scenario placed, wherever the grid has them.
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import drawn_opening

    opening = drawn_opening(session_id, session, scenario.starting_location_id)
    opening_grid = None
    if opening is not None:
        opening_grid, starting_snapshot = opening
        map_instance_id = starting_snapshot.map_instance_id
        state["current_map_instance_id"] = map_instance_id
        state["published_world"] = {**_record(state.get("published_world")), "starting_map_instance_id": map_instance_id}
        runtime = _record(session.get("runtime_state"))
        runtime["published_scenario_initialization"] = {
            **_record(runtime.get("published_scenario_initialization")), "map_instance_id": map_instance_id}
        runtime["starting_map_snapshot"] = starting_snapshot.model_dump(mode="json")
        session["state"] = state
        session["runtime_state"] = runtime
    saved = sessions.save_created(session)["session"]

    try:
        with unit_of_work(database) as work:
            campaign = work.rpg.get_campaign(context, session_id, for_update=True)
            if campaign is None:
                work.rpg.create_campaign(
                    context,
                    campaign_id=session_id,
                    title=str(state.get("title") or revision.title),
                    state=state,
                    engine_version="published-world-launch-v1",
                    schema_version=str(
                        manifest.get("schema_version") or "rpg-session-v1"
                    ),
                    seed=str(world.get("seed") or 0),
                    metadata={
                        "launch_mode": "published_scenario",
                        "world_id": revision.world_id,
                        "world_revision": revision.revision,
                        "world_release": release.release,
                        "scenario_id": scenario.scenario_id,
                        "scenario_revision": scenario.revision,
                        "starting_map_instance_id": map_instance_id,
                        "campaign_bible_content_hash": campaign_bible_digest,
                    },
                )
            stored_bible = work.campaign_bibles.get(
                context,
                session_id,
                for_update=True,
            )
            if stored_bible is None:
                stored_bible = work.campaign_bibles.put(
                    context,
                    campaign_id=session_id,
                    document=campaign_bible,
                    expected_revision=0,
                    provenance={
                        "source": "published_world_release",
                        "world_id": revision.world_id,
                        "world_revision": revision.revision,
                        "world_release": release.release,
                    },
                    consistency_report=_record(certification.get("consistency_report")),
                    completeness=_record(certification.get("completeness")),
                )
            elif str(stored_bible.get("content_hash") or "") != campaign_bible_digest:
                raise RuntimeError(
                    f"published_campaign_bible_conflict:{session_id}"
                )
            stored_binding = work.world_scenarios.bind_campaign(
                context,
                campaign_id=session_id,
                world_id=binding.world_id,
                world_revision=binding.world_revision,
                world_release=binding.world_release,
                scenario_id=binding.scenario_id,
                scenario_revision=binding.scenario_revision,
                binding=binding.model_dump(mode="json"),
            )
            if opening_grid is not None:  # the drawn room's grid: the campaign's own, stored before its instance
                work.map_instances.put_definition(
                    context, map_id=opening_grid.map_id, definition_revision=opening_grid.definition_revision,
                    world_id=opening_grid.world_id, world_revision=opening_grid.world_revision,
                    document=opening_grid.model_dump(mode="json"), definition_hash=opening_grid.definition_hash,
                    semantic_interface_hash=opening_grid.semantic_interface_hash, campaign_id=session_id)
            stored_map_instance = work.map_instances.create_instance(
                context,
                map_instance_id=starting_snapshot.map_instance_id,
                campaign_id=starting_snapshot.campaign_id,
                location_id=starting_snapshot.location_id,
                map_id=starting_snapshot.map_id,
                definition_revision=starting_snapshot.definition_revision,
                definition_hash=starting_snapshot.definition_hash,
                snapshot=starting_snapshot.model_dump(mode="json"),
            )
            work.commit()
    except Exception:
        sessions.archive(session_id)
        raise

    try:
        materialization_schedule = schedule_campaign_predictive_materialization(
            session_id,
            current_location_id=scenario.starting_location_id,
            database=database,
            kick_worker=database is None,
            allow_missing_plan=True,
        )
    except Exception as exc:
        materialization_schedule = {
            "ok": False,
            "status": "deferred",
            "scheduled": [],
            "worker_started": False,
            "error": str(exc),
        }

    return {
        "ok": True,
        "status": "ready",
        "session_id": session_id,
        "session": saved,
        "game": saved.get("state", {}),
        "binding": stored_binding,
        "map_instance": stored_map_instance,
        "materialization_schedule": materialization_schedule,
        "launch_mode": "published_scenario",
        "world_forge_invoked": False,
    }
