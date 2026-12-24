"""The state a campaign opens in: its place, weather, people, politics and creeds, from the published world."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping

from app.apps.rpg.foundation.state import places_book
from app.apps.rpg.foundation.state.bond import tier
from app.apps.rpg.foundation.state.quest_layers import begun
from .published_world_setup import (
    bestiary_mechanics, companion_candidates, creator_setup, location_label, opening_kit, opening_quests,
    picked_starting_items, session_world_model, spot_things,
)


def _record(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


LAUNCH_TRUST = 50  # a launch member's bond when the opening names none (party.md, 2)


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


def grounded_world(revision: Any, world: Mapping[str, Any], start: str = "") -> dict[str, Any]:
    """The world model as a launch at ``start`` grounds it, before anyone is placed in it: what the wizard, the editor
    and a release's checks read a place's land from. A world whose roads can't be drawn keeps its places ungrounded
    (its launch fails on them anyway)."""
    from types import SimpleNamespace

    from app.apps.rpg.world.map_world_integration import MapWorldIntegrationError

    world_model = session_world_model(revision, SimpleNamespace(starting_location_id=start))
    try:
        ground_places(world_model, revision, world)
    except MapWorldIntegrationError:
        pass
    return world_model


def opening_creeds(revision: Any, start: str, world: Mapping[str, Any]) -> list[str]:
    """The creeds a new hero may hold at an opening (belief-and-culture.md, section 4, Q-471): those held where it
    starts, its world's places grounded as the launch grounds them before anyone is placed in them. The wizard offers
    these and the launch accepts these, one reading for both."""
    from app.apps.rpg.rules.belief.world import creed_choices

    belief = _record(getattr(revision, "canon", None)).get("belief")
    if not belief or not start:
        return []
    world_model = grounded_world(revision, world, start)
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
    from app.apps.rpg.rules.health.kits import checked as illnesses_checked

    illnesses, _unfit = illnesses_checked(canon.get("illnesses"))  # disease-and-medicine.md, section 13
    if illnesses:
        world_model["illnesses"] = illnesses
    from app.apps.rpg.rules.places import authored as buildings_authored

    # its buildings and public works (building-and-places.md, 12), held to the world's ground as it is launched
    place_works = buildings_authored.held(canon.get("place_works"), world_model)
    if place_works:
        world_model["place_works"] = place_works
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
            "quests": [begun({**quest, "accepted_at_minute": int(environment.get("absolute_minutes") or 0)},
                             int(environment.get("absolute_minutes") or 0))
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
    if world_model.get("place_works"):  # the ruins its author wrote, and that the hero knows of them
        minute = int(_record(environment).get("absolute_minutes") or 0)
        simulation["place_works"] = {**places_book.empty(), **buildings_authored.opening(world_model["place_works"], minute)}
    lying = spot_things(revision)
    if lying:  # what the world's spots hold (deep-quests.md, 2): on the ground, each row naming its spot
        items = _record(simulation.get("world_items"))
        ground = _record(items.get("by_location"))
        simulation["world_items"] = {**items, "by_location": {
            **ground, **{place: [*(ground.get(place) or ()), *rows] for place, rows in lying.items()}}}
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
    _debts(simulation, day=int(environment.get("absolute_minutes") or 0) // (24 * 60))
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


def _debts(simulation: dict[str, Any], *, day: int) -> None:
    """The debts between the world's people that its author wrote (life-stories.md, section 5). A world with none keeps
    no section."""
    from app.apps.rpg.foundation.state import undertakings_book
    from app.apps.rpg.rules.undertakings.troubles import written

    for change in written(simulation, day):
        simulation["undertakings"] = undertakings_book.apply(_record(simulation.get("undertakings")), change)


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
