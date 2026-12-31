"""Reductions of where the hero is and what the world shows: places, time, travel, inventions and population."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state, safe_dict
from . import kinship as _kinship
from .captives_book import held as _held
from .changes import (
    LocationChanged, PresenceChanged, PopulationFolded, DayBegan, RideAdded, RideFuelAdded, RideFuelUsed,
    RideHireExtended, RideMarked, RideMoved, RideNightsNoted, TripClosed, TripEventResolved, TripMoved, TripOpened,
    StateChange, AreaDetailed, InventionAdded, RoomCleared, PersonRead, PlaceRead, SiteFound, PressuresMoved,
    ServiceReserved, TimeAdvanced, TurnCounted, TurnPlayed, LocalMapEntered, WhereaboutsChanged, WorldTicked,
)

from .parting import left_behind
from .reduce_shown import _show_cooldowns, _show_party
from .reduce_story import _LAYER
from .reduce_table import writes
from .reduce_writer import (
    _ground, _INTRIGUE, _items, _key, _PLAYER, _put, _register_unique, _WORLD, _world_place, _world_places, _write_items, _Writer,
    ChangeRejected,
)


@writes(LocationChanged)
def _move_hero(writer: _Writer, change: LocationChanged) -> None:
    """Where the hero is, in every copy turn code and the play screen read (RQ-2.1: travel owns them all)."""
    location_id = change.location_id
    previous = str(writer.get(_PLAYER + ("location_id",)) or "")
    for path in (_PLAYER + ("location_id",), _PLAYER + ("current_location_id",), ("simulation_state", "location_id"),
                 ("simulation_state", "current_location_id"), ("simulation_state", "current_location")):
        writer.set(path, location_id)
    if previous and previous != location_id:
        writer.set(("simulation_state", "previous_location"), previous)
        visited = [str(place) for place in writer.get(("simulation_state", "visited_locations")) or ()]
        writer.set(("simulation_state", "visited_locations"),
                   [*visited, *(place for place in (previous, location_id) if place not in visited)])
    travel = writer.get(("simulation_state", "travel_state"))
    if isinstance(travel, dict):
        writer.set(("simulation_state", "travel_state"), {**travel, "current_location_id": location_id})
    party = writer.get(_PLAYER + ("party_state",))
    if isinstance(party, dict) and party.get("companions"):  # the party travels with the hero
        # Who waits where the hero was is seen for the last time now, as they are.
        now = int(writer.get(("simulation_state", "environment", "absolute_minutes")) or 0)
        rows = (left_behind(party["companions"], previous, now, _held(writer.get(_INTRIGUE)))
                if previous != location_id else party["companions"])
        writer.set(_PLAYER + ("party_state",), {**party, "companions": [
            {**companion, "location_id": location_id} if isinstance(companion, dict) else companion for companion in rows]})
    place = _world_place(writer, location_id)
    if place:
        exits = raw_exits if isinstance(raw_exits := place.get("exits"), dict) else {}
        writer.set(("simulation_state", "location_state"), {"current_location_id": location_id,
                                                             "current_location": copy_state(place),
                                                             "available_exits": dict(exits)})
    elif _world_places(writer):  # a spot no place of the world names (a stop on a road): the last place's is gone
        writer.set(("simulation_state", "location_state"), {"current_location_id": location_id,
                                                             "current_location": {}, "available_exits": {}})
    if not change.location_name:
        return
    name = change.location_name
    old_name = str(writer.get(("state", "current_location_name")) or writer.get(("state", "location")) or "")
    writer.set(("simulation_state", "current_location_name"), name)
    writer.set(("simulation_state", "location_name"), name)
    writer.set(("state", "current_location_id"), location_id)
    for key in ("current_location_name", "current_location", "location"):
        writer.set(("state", key), name)
    title = str(writer.get(("state", "title")) or "")
    if old_name and old_name != name and title.endswith(old_name):
        writer.set(("state", "title"), title[: len(title) - len(old_name)] + name)
    world = writer.get(("state", "world"))
    if isinstance(world, dict):
        world = {**world, "current_location_id": location_id, "current_location_name": name}
        region = str(place.get("region_id") or "")
        if region and isinstance(world.get("environment"), dict):
            world["environment"] = {**world["environment"], "region_id": region,
                                    "region_name": str(place.get("region_name") or "")}
            world["region"] = str(place.get("region_name") or world.get("region") or "")
        writer.set(("state", "world"), world)
    context = writer.get(("state", "scene", "environment_context"))
    if isinstance(context, dict):
        writer.set(("state", "scene", "environment_context"), {
            **context, "location_id": location_id, "location_label": name,
            "region_id": str(place.get("region_id") or context.get("region_id") or "")})


# Where the hero is and what the world shows: time, places, presence and the world's tick.
@writes(LocalMapEntered)
def _local_map_entered(writer: _Writer, change: LocalMapEntered) -> None:
    writer.set(("state", "current_map_instance_id"), change.map_instance_id)


@writes(PresenceChanged)
def _presence_changed(writer: _Writer, change: PresenceChanged) -> None:
    writer.set(("simulation_state", "present_npc_state"),
               {**dict(writer.get(("simulation_state", "present_npc_state")) or {}),
                "location_id": change.location_id, "present_npc_ids": list(change.present_npc_ids)})
    writer.set(("runtime_state", "current_scene", "present_npc_ids"), list(change.present_npc_ids))
    place = _world_place(writer, change.location_id)
    if place:  # the scene the narrator and the scene readers build on is the place the hero is in
        people = writer.get(("simulation_state", "world_model", "npcs"))
        people = people if isinstance(people, dict) else {}
        here = [{"id": npc_id, "name": str((people.get(npc_id) or {}).get("name") or npc_id),
                 "role": str((people.get(npc_id) or {}).get("role") or "")} for npc_id in change.present_npc_ids]
        writer.set(("simulation_state", "present_npcs"), here)
        scene = writer.get(("runtime_state", "current_scene"))
        name = str(place.get("name") or change.location_id)
        writer.set(("runtime_state", "current_scene"), {
            **(scene if isinstance(scene, dict) else {}), "scene_id": f"scene:{change.location_id}",
            "location_id": change.location_id, "location_name": name, "title": name,
            "summary": str(place.get("description") or name), "present_npc_ids": list(change.present_npc_ids),
            "actors": [person["name"] for person in here]})


@writes(WhereaboutsChanged)
def _whereabouts_changed(writer: _Writer, change: WhereaboutsChanged) -> None:
    for person in change.people:  # the npcs section's index: where each is, doing what
        kept = writer.get(("simulation_state", "npc_index", person.npc_id))
        row = {**(kept if isinstance(kept, dict) else {"npc_id": person.npc_id}),
               "location_id": person.location_id, "activity": person.activity, "lent": True}
        if not person.lent:
            del row["lent"]
        writer.set(("simulation_state", "npc_index", person.npc_id), row)


@writes(TimeAdvanced)
def _time_advanced(writer: _Writer, change: TimeAdvanced) -> None:
    writer.set(("simulation_state", "tick"), int(writer.get(("simulation_state", "tick")) or 0) + change.ticks)


@writes(DayBegan)
def _day_began(writer: _Writer, change: DayBegan) -> None:
    mark = writer.get(("runtime_state", "day_turned"))
    if isinstance(mark, int) and not isinstance(mark, bool) and change.day != mark + 1:
        raise ChangeRejected(f"the world's day stands at {mark}: day {change.day} is not the next")
    writer.set(("runtime_state", "day_turned"), change.day)


@writes(TurnCounted)
def _turn_counted(writer: _Writer, change: TurnCounted) -> None:
    for counter in (("manifest", "turn_count"), ("manifest", "current_turn"), ("state", "turn_count"),
                    ("state", "current_turn")):
        writer.set(counter, change.turn_count)


@writes(TurnPlayed)
def _turn_played(writer: _Writer, change: TurnPlayed) -> None:
    writer.set(("state", "played_turns"), change.played_turns)
    if writer.get(("state", "ability_state", "ready_at")):
        _show_cooldowns(writer)  # each turn played brings the hero's abilities nearer to ready


@writes(WorldTicked)
def _world_ticked(writer: _Writer, change: WorldTicked) -> None:
    for key, value in change.simulation.items():
        writer.set(("simulation_state", key), value)
    for key, value in change.runtime.items():
        writer.set(("runtime_state", key), value)
    environment = change.simulation.get("environment")
    if isinstance(environment, dict) and isinstance(writer.get(("state", "world")), dict):
        # The one clock is the simulation's environment; the play screen reads its copy and label.
        minutes = max(0, int(environment.get("absolute_minutes") or 0))
        writer.set(("state", "world", "environment"), environment)
        writer.set(("state", "world", "time"),
                   f"Day {minutes // 1440 + 1} • {minutes % 1440 // 60:02d}:{minutes % 60:02d}")
        if any(isinstance(row, dict) and row.get("power_uses")
               for row in writer.get(_PLAYER + ("party_state", "companions")) or ()):
            _show_party(writer)  # a power used up is theirs again at dawn (powers.md, 8)


@writes(ServiceReserved)
def _service_reserved(writer: _Writer, change: ServiceReserved) -> None:
    reserved = [dict(service) for service in writer.get(("simulation_state", "active_services")) or ()
                if isinstance(service, dict)]
    reserved.append({"service_id": change.offer_id, "offer_id": change.offer_id, "service_kind": change.service_kind,
                     "provider_id": change.provider_id, "provider_name": change.provider_name,
                     "label": change.label, "duration": change.duration, "status": "active",
                     "started_tick": int(writer.get(("simulation_state", "tick")) or 0),
                     "effects": {"duration": change.duration, f"{change.service_kind}_reserved": True}})
    writer.set(("simulation_state", "active_services"), reserved)


@writes(InventionAdded)
def _invention_added(writer: _Writer, change: InventionAdded) -> None:
    if writer.get(_LAYER + (change.entry_id,)) is not None:
        raise ChangeRejected(f"{change.entry_id} is already in the lore layer")
    writer.set(_LAYER + (change.entry_id,), {"family": change.family, "name": change.name, "row": change.row,
                                             "play": change.play, "provenance": change.provenance})
    _play_invention(writer, change)


@writes(AreaDetailed)
def _area_detailed(writer: _Writer, change: AreaDetailed) -> None:
    held = dict(writer.get(("simulation_state", "area_detail", change.area_id)) or {})
    entries = [dict(row) for row in held.get("entries") or () if isinstance(row, dict)]
    if any(row.get("entry_id") == change.entry_id for row in entries):
        raise ChangeRejected(f"{change.entry_id} is already part of {change.area_id}")
    held["entries"] = [*entries, {"entry_id": change.entry_id, "kind": change.kind}]
    if change.kind == "lore" and change.told:
        held["lore"] = [*(str(line) for line in held.get("lore") or ()), change.told]
    writer.set(("simulation_state", "area_detail", change.area_id), held)


@writes(SiteFound)
def _site_found(writer: _Writer, change: SiteFound) -> None:
    """Its author's places wait apart from the world's until they are found (rules/unfound.py)."""
    waiting = dict(writer.get(_WORLD + ("unfound",)) or {})
    place = waiting.pop(change.location_id, None) or writer.get(_WORLD + ("locations", change.location_id))
    if not isinstance(place, dict) or place.get("hidden") is not True:
        raise ChangeRejected(f"{change.location_id} is no hidden place")
    if writer.get(_WORLD + ("unfound", change.location_id)) is not None:
        writer.set(_WORLD + ("unfound",), waiting)
    writer.set(_WORLD + ("locations", change.location_id), {
        **place, "hidden": False, "found_after": change.found_after})
    layer = writer.get(_LAYER + (change.location_id,))
    invented = (layer or {}).get("play", {}).get("roads") if isinstance(layer, dict) else ()
    _join_roads(writer, change.location_id, str(place.get("name") or ""),
                invented or [road for road in place.get("roads") or () if isinstance(road, dict)
                             and writer.get(_WORLD + ("locations", str(road.get("to") or ""))) is not None])
    found = [str(row) for row in writer.get(("simulation_state", "exploration", "found")) or ()]
    writer.set(("simulation_state", "exploration", "found"), [*found, change.location_id])


@writes(RoomCleared)
def _room_cleared(writer: _Writer, change: RoomCleared) -> None:
    writer.set(("simulation_state", "exploration", "cleared", change.site_id, change.room_id), change.how)


@writes(PlaceRead)
def _place_read(writer: _Writer, change: PlaceRead) -> None:
    """Rows of other days say nothing any more (powers.md, 6): the day's turn clears them, here as the next is kept."""
    rows = {str(key): dict(row) for key, row in dict(writer.get(("simulation_state", "exploration", "read")) or {}).items()
            if isinstance(row, dict) and row.get("day") == change.day}
    read = rows.pop(change.place_id, {"day": change.day})
    if change.hidden:
        read["hidden"] = True
    if change.danger:
        read["dangers"] = [*(row for row in read.get("dangers") or () if row != change.danger), change.danger]
    if change.tracks:
        read["tracks"] = change.tracks
    if change.followed:
        read.pop("tracks", None)
    writer.set(("simulation_state", "exploration", "read"), {**rows, change.place_id: read})


@writes(PersonRead)
def _person_read(writer: _Writer, change: PersonRead) -> None:
    writer.set(("simulation_state", "dialogue", "read"), {} if change.used else {
        "npc_id": change.npc_id, "place_id": change.place_id, "day": change.day})


@writes(PressuresMoved)
def _pressures_moved(writer: _Writer, change: PressuresMoved) -> None:
    if change.runtime:
        writer.set(("simulation_state", "causal_world_runtime"), change.runtime)


def _play_invention(writer: _Writer, change: InventionAdded) -> None:
    """An invention joins the effective world model, which the rules read, as an authored entry of its family would
    (EV-0, part 2): only adding, under its own new id."""
    play, entry_id = change.play, change.entry_id
    if change.family == "person":
        writer.set(_WORLD + ("npcs", entry_id), dict(change.row))
        if play.get("schedule"):
            routines = [dict(row) for row in writer.get(_WORLD + ("routines",)) or () if isinstance(row, dict)]
            writer.set(_WORLD + ("routines",), [*routines, {"npc_id": entry_id, "schedule": list(play["schedule"]),
                                                            "goals": []}])
        if play.get("knowledge"):
            known = [dict(row) for row in writer.get(_WORLD + ("knowledge",)) or () if isinstance(row, dict)]
            writer.set(_WORLD + ("knowledge",), [*known, {"npc_id": entry_id, "facts": list(play["knowledge"])}])
    elif change.family == "place":
        writer.set(_WORLD + ("locations", entry_id), dict(change.row))
        if change.row.get("hidden") is not True:  # a hidden place joins the roads when it is found (EV-10)
            _join_roads(writer, entry_id, change.name, play.get("roads") or ())
        master = safe_dict(play.get("master"))
        if master.get("region") and master.get("creature"):  # a region's master's lair (enemies.md, 10)
            region = dict(writer.get(_WORLD + ("region_play", str(master["region"]))) or {})
            writer.set(_WORLD + ("region_play", str(master["region"])),
                       {**region, "master": {"creature": str(master["creature"]), "lair": entry_id}})
        for room in (play.get("site") or {}).get("rooms") or ():  # a site's rooms, each a place, one way to the next
            writer.set(_WORLD + ("locations", str(room["id"])), {
                "name": str(room.get("name") or ""), "description": str(room.get("description") or ""),
                "region_id": str(change.row.get("region_id") or ""), "deferred": True, "site_id": entry_id,
                "exits": {}, **({"map_id": str(room["map"]["map_id"])} if isinstance(room.get("map"), dict) else {}),
                # a room is its site's ground (enemies.md, 1)
                **({"land": dict(change.row["land"])} if isinstance(change.row.get("land"), dict) else {})})
            _join_roads(writer, str(room["id"]), str(room.get("name") or ""),
                        [{"to": str(room.get("from") or entry_id), "travel_time": "5 minutes"}])
            loot = str(room.get("loot_item_id") or "")
            item = next((dict(row) for row in writer.get(_WORLD + ("items",)) or ()
                         if isinstance(row, dict) and row.get("id") == loot), None)
            instance = room.get("loot") if isinstance(room.get("loot"), dict) else None
            unique = item is not None and isinstance(item.get("gear"), dict) and item["gear"].get("unique") is True
            # The site's reward, where its last room is: the instance the rule made; a bare row only for an older
            # rule's room, never for a unique (made once, gear-and-items.md section 5).
            reward: dict[str, Any] | None = dict(instance) if instance else None
            if reward is None and item is not None and not unique:
                reward = {"item_id": loot, "name": str(item.get("name") or loot), "quantity": 1,
                          "category": str(item.get("type") or "")}
            if reward is not None:
                ground = _ground(writer, str(room["id"]))
                _put(ground, reward)
                if instance and isinstance(instance.get("gear"), dict):
                    _register_unique(writer, instance["gear"], str(instance.get("definition_id") or loot))
                writer.set(("simulation_state", "world_items", "by_location", str(room["id"])), ground)
    elif change.family == "item":
        items = [dict(row) for row in writer.get(_WORLD + ("items",)) or () if isinstance(row, dict)]
        writer.set(_WORLD + ("items",), [*items, dict(change.row)])
        stack = dict(play["instance"]) if isinstance(play.get("instance"), dict) else {
            "item_id": entry_id, "name": change.name, "quantity": 1, "category": str(change.row.get("type") or ""),
            **({"description": change.row["effect"]} if change.row.get("effect") else {})}
        if play.get("location_id"):
            ground = _ground(writer, str(play["location_id"]))
            _put(ground, stack)
            if isinstance(stack.get("gear"), dict):
                _register_unique(writer, stack["gear"], entry_id)
            writer.set(("simulation_state", "world_items", "by_location", str(play["location_id"])), ground)
        if play.get("offer"):
            seller = str(play["offer"].get("provider_id") or "")
            offers = [dict(row) for row in writer.get(_WORLD + ("offers", seller)) or () if isinstance(row, dict)]
            writer.set(_WORLD + ("offers", seller), [*offers, dict(play["offer"])])
        for offer in play.get("stall_offers") or ():  # its shots, at every stall (ammunition.md, 5)
            seller = str(offer.get("provider_id") or "")
            offers = [dict(row) for row in writer.get(_WORLD + ("offers", seller)) or () if isinstance(row, dict)]
            if offers and offer.get("offer_key") not in {row.get("offer_key") for row in offers}:
                writer.set(_WORLD + ("offers", seller), [*offers, dict(offer)])
    elif change.family == "creature":
        writer.set(("simulation_state", "campaign_mechanics", "creatures", entry_id), dict(play.get("combat") or {}))
        if isinstance(play.get("item_definitions"), dict) and play["item_definitions"]:  # its drops (enemies.md, 11)
            held = dict(writer.get(_WORLD + ("item_definitions",)) or {})
            writer.set(_WORLD + ("item_definitions",), {**held, **play["item_definitions"]})
    else:
        writer.set(_WORLD + ("quests", entry_id), dict(change.row))


def _kin_kept(writer: _Writer, npc_id: str, rows: list[Any]) -> list[dict[str, Any]]:
    """A folded person's ``kin`` rows less any partner tie the one-partner invariant refuses, read against the world
    as folded so far (family.md, section 3): population's breach is dropped, as its package check drops one."""
    simulation = writer.get(("simulation_state",)) or {}
    kept: list[dict[str, Any]] = []
    partnered = False
    for row in rows:
        row = dict(row) if isinstance(row, dict) else {}
        tie = _kinship.tie_from_view(npc_id, row, source="population")
        if tie is None:
            continue
        if tie["kind"] == "partner" and tie["state"] in _kinship.CURRENT:
            other = _kinship.other_end(tie, npc_id)
            if partnered or _kinship.partner_free(simulation, npc_id, tie["state"], other=other) or (
                    other in _kinship.people(simulation)
                    and _kinship.partner_free(simulation, other, tie["state"], other=npc_id)):
                continue
            partnered = True
        kept.append(row)
    return kept


@writes(PopulationFolded)
def _fold_population(writer: _Writer, change: PopulationFolded) -> None:
    """A slice of a town's made people joins the world model (population.md, 4): each person, their day, and for a
    trader their stall and offers, with the kinds of trade added to the place's services; the unit's record notes
    the slice (a second fold of it is refused) and, with the first slice, the crowd."""
    record = dict(writer.get(("simulation_state", "population", change.unit_id)) or {})
    slices = dict(record.get("slices") or {})
    if str(change.slice) in slices:
        raise ChangeRejected(f"slice {change.slice} of {change.unit_id} is folded in already")
    if record and record.get("digest") != change.digest:
        raise ChangeRejected(f"{change.unit_id} was peopled from another package")
    routines = [dict(row) for row in writer.get(_WORLD + ("routines",)) or () if isinstance(row, dict)]
    added: list[str] = []
    for made in change.people:
        npc = dict(made.get("npc") or {})
        npc_id = str(npc.get("id") or "")
        if not npc_id or writer.get(_WORLD + ("npcs", npc_id)) is not None:
            raise ChangeRejected(f"{npc_id or 'a made person'} is already one of the world's people")
        if npc.get("kin"):  # a tie that would give someone a second partner is dropped, never the person (family.md, 3)
            npc["kin"] = _kin_kept(writer, npc_id, list(npc.get("kin") or ()))
        writer.set(_WORLD + ("npcs", npc_id), npc)
        routines.append(dict(made.get("routine") or {"npc_id": npc_id, "schedule": [], "goals": []}))
        added.append(npc_id)
        provider = made.get("provider")
        if isinstance(provider, dict):
            writer.set(_WORLD + ("providers", npc_id), dict(provider))
            writer.set(_WORLD + ("offers", npc_id), [dict(row) for row in made.get("offers") or () if isinstance(row, dict)])
            if isinstance(made.get("item_definitions"), dict) and made["item_definitions"]:  # their goods' definitions
                held = dict(writer.get(_WORLD + ("item_definitions",)) or {})
                writer.set(_WORLD + ("item_definitions",), {**held, **made["item_definitions"]})
            place = str(provider.get("location_id") or "")
            services = [str(kind) for kind in writer.get(_WORLD + ("locations", place, "services")) or ()]
            wanted = [str(kind) for kind in provider.get("service_kinds") or () if str(kind) not in services]
            if wanted and isinstance(writer.get(_WORLD + ("locations", place)), dict):
                writer.set(_WORLD + ("locations", place, "services"), [*services, *wanted])
    writer.set(_WORLD + ("routines",), routines)
    slices[str(change.slice)] = len(added)
    record.update(anchor=change.anchor, places=list(change.places), digest=change.digest, slices=slices,
                  slice_count=change.slice_count, people=[*(str(npc) for npc in record.get("people") or ()), *added],
                  minute=change.minute)
    if change.slice == 0:
        record["crowd"] = {place: dict(counts) for place, counts in change.crowd.items()}
    writer.set(("simulation_state", "population", change.unit_id), record)


def _join_roads(writer: _Writer, place_id: str, name: str, roads: Any) -> None:
    """A place's roads, both ways: a route to each place it names, and an exit there back to it."""
    routes = [dict(row) for row in writer.get(_WORLD + ("routes",)) or () if isinstance(row, dict)]
    for road in roads or ():
        other = str(road.get("to") or "")
        routes.append({"id": f"route:{place_id}:{other}", "from": place_id, "to": other,
                       "travel_time": str(road.get("travel_time") or "30 minutes")})
        exits = dict(writer.get(_WORLD + ("locations", other, "exits")) or {})
        writer.set(_WORLD + ("locations", other, "exits"), {**exits, name.casefold(): place_id})
        own = dict(writer.get(_WORLD + ("locations", place_id, "exits")) or {})
        other_name = str(writer.get(_WORLD + ("locations", other, "name")) or other)
        writer.set(_WORLD + ("locations", place_id, "exits"), {**own, other_name.casefold(): other})
    writer.set(_WORLD + ("routes",), routes)


# -- travel modes (docs/rpg/design/travel-modes.md, sections 9, 10 and 12) -------------------------------------------

_PASSAGE = ("simulation_state", "passage")
_TRAVEL_CHANGES = (RideAdded, RideMoved, RideFuelUsed, RideFuelAdded, RideNightsNoted, RideMarked, RideHireExtended,
                   TripOpened, TripMoved, TripEventResolved, TripClosed)
_TRIPS_KEPT = 5  # the last trips closed, for the narrator and the play screen


def _passage_section(writer: _Writer) -> dict[str, Any]:
    held = writer.get(_PASSAGE)
    return dict(held) if isinstance(held, dict) else {}


def _ride_update(writer: _Writer, item_id: str, step) -> None:
    items = _items(writer)
    for index, item in enumerate(items):
        if _key(item) == item_id:
            items[index] = step(dict(item))
            _write_items(writer, items)
            return
    raise ChangeRejected(f"the hero has no ride {item_id}")


@writes(*_TRAVEL_CHANGES)
def _travel(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    if isinstance(change, RideAdded):
        items = _items(writer)
        if any(_key(item) == change.item_id for item in items):
            raise ChangeRejected(f"{change.item_id} is already a ride of the hero's")
        items.append({**change.fields, "item_id": change.item_id, "name": change.name, "qty": 1,
                      "category": change.category, "definition_id": change.definition_id,
                      **({"gear": dict(change.gear)} if change.gear else {})})
        _write_items(writer, items)
        passage = _passage_section(writer)
        passage["next_ride_number"] = max(int(passage.get("next_ride_number") or 1), change.number + 1)
        writer.set(_PASSAGE, passage)
    elif isinstance(change, RideMoved):
        def moved(row: dict[str, Any]) -> dict[str, Any]:
            row["place"] = change.place
            if change.place == "with_party":
                row.pop("place_id", None)
            else:
                row["place_id"] = change.place_id
            return row
        _ride_update(writer, change.item_id, moved)
    elif isinstance(change, RideFuelUsed):
        _ride_update(writer, change.item_id, lambda row: {**row, "fuel_units": change.fuel_units,
                                                          "fuel_minutes_used": change.fuel_minutes_used})
    elif isinstance(change, RideFuelAdded):
        _ride_update(writer, change.item_id, lambda row: {**row, "fuel_units": int(row.get("fuel_units") or 0)
                                                          + change.units})
    elif isinstance(change, RideNightsNoted):
        _ride_update(writer, change.item_id, lambda row: {**row, "nights": {
            **dict(row.get("nights") or {}), **change.nights}})
    elif isinstance(change, RideMarked):
        def marked(row: dict[str, Any]) -> dict[str, Any]:
            row.update(change.marks)
            if change.cleared:
                row["nights"] = {day: where for day, where in dict(row.get("nights") or {}).items()
                                 if day not in set(change.cleared)}
            return row
        _ride_update(writer, change.item_id, marked)
    elif isinstance(change, RideHireExtended):
        _ride_update(writer, change.item_id, lambda row: {**row, "hired_until": change.hired_until})
    elif isinstance(change, TripOpened):
        passage = _passage_section(writer)
        if dict(passage.get("trip") or {}):
            raise ChangeRejected("a trip is already open")
        passage["trip"] = change.trip
        writer.set(_PASSAGE, passage)
    elif isinstance(change, (TripMoved, TripEventResolved, TripClosed)):
        passage = _passage_section(writer)
        trip = dict(passage.get("trip") or {})
        if str(trip.get("trip_id") or "") != change.trip_id:
            raise ChangeRejected(f"no open trip {change.trip_id}")
        if isinstance(change, TripMoved):
            passage["trip"] = {**trip, **change.fields}
        elif isinstance(change, TripEventResolved):
            passage["trip"] = {**trip, "event": {**dict(trip.get("event") or {}), "resolved_at": change.resolved_at}}
        else:
            closed = [dict(row) for row in passage.get("closed") or () if isinstance(row, dict)]
            passage["closed"] = [*closed, {"trip_id": change.trip_id, "reason": change.reason,
                                           "line_id": str(trip.get("line_id") or "")}][-_TRIPS_KEPT:]
            passage["trip"] = {}
        writer.set(_PASSAGE, passage)
