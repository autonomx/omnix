"""The simulation's plainest readers: the world, its people and places, the clock and where the hero stands.

One definition for the readers the rules used to copy locally. They only read, and this module needs nothing but the
section names and the quests' states, so any rule may import it at its top.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes_play import QUEST_TAKEN

MINUTES_PER_DAY = 1440


def world_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world as the campaign holds it; {} for none."""
    return _d(_sections.world_model_of(simulation))


def campaign_key(document: Mapping[str, Any]) -> str:
    """The campaign's id as its document says it: what the ids of the game master's own things start with."""
    manifest = _d(document.get("manifest"))
    return _s(manifest.get("id") or manifest.get("session_id")) or "campaign"


def people_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's people by id."""
    return _d(_d(_sections.world_model_of(simulation)).get("npcs"))


def places_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's places by id."""
    return _d(_d(_sections.world_model_of(simulation)).get("locations"))


def place_row(world: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """A place's row in a world; {} for none."""
    return _d(_d(world.get("locations")).get(place_id))


def region_of(world: Mapping[str, Any], place_id: str) -> str:
    """The region a place lies in; '' for none."""
    return _s(_d(_d(world.get("locations")).get(place_id)).get("region_id"))


def world_held_by(holder: Mapping[str, Any]) -> dict[str, Any]:
    """The world of a simulation, or the holder itself when it is the world already."""
    world = _sections.world_model_of(holder)
    return _d(world) if isinstance(world, Mapping) else _d(holder)


def person_name(simulation: Mapping[str, Any], npc_id: str) -> str:
    """What a person is called; their id when the world has no name for them."""
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name")) or npc_id


def place_name(simulation: Mapping[str, Any], place_id: str) -> str:
    """What a place is called; its id when the world has no name for it."""
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id)).get("name")) or place_id


def clock(simulation: Mapping[str, Any]) -> int:
    """The campaign clock's absolute minutes (the simulation's environment)."""
    return int(_d(simulation.get("environment")).get("absolute_minutes") or 0)


def today(simulation: Mapping[str, Any]) -> int:
    """The campaign's day index, 0 at the opening."""
    return clock(simulation) // MINUTES_PER_DAY


def hero_location(simulation: Mapping[str, Any]) -> str:
    """The id of the place the hero is at; '' for none."""
    return _s(_d(_sections.player_state_of(simulation)).get("location_id")) or _s(simulation.get("location_id"))


def hero_place_kept(simulation: Mapping[str, Any]) -> str:
    """``hero_location`` as the hero's own state has it, without the simulation's older field behind it."""
    return _s(_d(_sections.player_state_of(simulation)).get("location_id"))


def hero_level(simulation: Mapping[str, Any]) -> int:
    """The hero's level, 1 at the least."""
    return max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))


def simulation_of(document: Mapping[str, Any]) -> dict[str, Any]:
    """A campaign document's simulation; {} for none."""
    return _d(_sections.simulation_state_of(document))


def seed_of(simulation: Mapping[str, Any]) -> int:
    """The campaign's seed as an unsigned 64-bit number, for a rule's own seeded rolls."""
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def quest_rows(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The quest log's rows, in its order."""
    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]


def quest_id_of(quest: Mapping[str, Any]) -> str:
    """A quest row's id, under either name it is kept by."""
    return _s(quest.get("quest_id") or quest.get("id"))


def item_id_of(row: Mapping[str, Any]) -> str:
    """An item row's id, under any of the names it is kept by."""
    return _s(row.get("item_id") or row.get("id") or row.get("name"))


def pack_rows(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's pack rows, in its order."""
    return [_d(row) for row in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))]


def party_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's party state."""
    return _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))


def fighting(simulation: Mapping[str, Any]) -> bool:
    """Whether a fight is on."""
    return _d(_sections.combat_state_of(simulation)).get("active") is True


def is_hardcore(simulation_state: Mapping[str, Any]) -> bool:
    return _d(_sections.campaign_rules_of(simulation_state)).get("hardcore") is True


def campaign_ended(simulation_state: dict[str, Any]) -> dict[str, Any]:
    """How the campaign ended ({} while it goes on)."""
    return _d(_sections.campaign_end_of(simulation_state))


def reward_item_id(simulation: Mapping[str, Any], reward: str) -> str:
    """The item a reward line gives: one it names by its id, or the world's own, named exactly as the world names it;
    "" for a line that is only told ("Brother Static's trust")."""
    if reward.startswith("item:"):
        return reward
    items = (_d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("items")))
    return next((_s(row.get("id")) for row in items if reward and _s(row.get("name")).casefold() == reward.casefold()), "")


def quest_things(simulation: Mapping[str, Any]) -> set[str]:
    """What the quests the hero has taken on ask to hold or to hand over, by definition."""
    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, Mapping):
            found.update(_s(value.get(key)) for key in ("hold", "give") if isinstance(value.get(key), str))
            for one in value.values():
                walk(one)
        elif isinstance(value, list | tuple):
            for one in value:
                walk(one)

    for quest in quest_rows(simulation):
        if _s(quest.get("status")) in QUEST_TAKEN:
            walk(quest)
    return found - {""}


__all__ = ["campaign_key", "MINUTES_PER_DAY", "campaign_ended", "clock", "fighting", "hero_level", "hero_location",
           "hero_place_kept", "is_hardcore", "item_id_of", "pack_rows", "party_of", "people_of", "person_name",
           "place_name", "place_row", "places_of", "quest_id_of", "quest_rows", "quest_things", "region_of", "reward_item_id",
           "seed_of", "simulation_of", "today", "world_held_by", "world_of"]
