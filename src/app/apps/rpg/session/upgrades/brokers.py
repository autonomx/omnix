"""Version 48 (docs/rpg/design/guilds-and-fixers.md, section 15): brokers of paid work.

- **The section:** ``simulation_state.brokers``, empty; the reducer fills it as the hero meets a broker.
- **The world's brokers** (Q-310, Q-314): a running campaign of a bundle that now writes brokers gains them, each
  kept only when its world names every place, person and group the row does; a world with none gets its genre's
  default (``rules/brokers/world.with_default_broker``), with its group row and keeper's membership written here.

The upgrade only adds data. It posts no jobs; the first board comes on the first visit. Deterministic and
idempotent: a world that has brokers is left as it is.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

BROKERS = "brokers"
# The shipped worlds whose brokers are in their play sections (section 13): a running campaign of one receives them.
_PLAY_SECTION_BUNDLES = ("aurelia-echoes-beyond-the-gate", "vesper-9-city-of-borrowed-minds")


def _bundle_brokers() -> list[dict[str, Any]]:
    import json

    from app.apps.rpg.genesis.worlds.builtin_worlds import BUNDLES_DIR, STARTER, world_source
    from app.apps.rpg.genesis.worlds.world_play_sections import Broker
    from app.runtime.paths import resources_root

    canon = _d(_d(world_source(STARTER).get("revision")).get("canon"))
    rows = list(_l(canon.get(BROKERS)))
    for bundle in _PLAY_SECTION_BUNDLES:
        path = resources_root().joinpath(*BUNDLES_DIR, bundle, "play-sections.json")
        if path.is_file():
            rows += _l(_d(json.loads(path.read_text(encoding="utf-8"))).get(BROKERS))
    return [Broker.model_validate(row).model_dump(mode="json") for row in rows]


def brokers_for(world: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The bundle's brokers this campaign's world can hold: every place and person they name in it, and their group
    among its groups where the world lists them (one stored before it did holds the group by its id alone, as the
    law's upgrade keeps a watch row)."""
    places, people, groups = _d(world.get("locations")), _d(world.get("npcs")), _d(world.get("groups"))
    out = []
    for row in rows:
        named_people = [*map(_s, _l(row.get("keeper_ids"))), *map(_s, _l(row.get("worker_ids")))]
        if (all(_s(place) in places for place in _l(row.get("location_ids")))
                and all(npc in people for npc in named_people)
                and (not groups or _s(row.get("group_id")) in groups)):
            out.append(dict(row))
    return out


def upgrade_brokers(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.brokers.world import households_of, with_default_broker, with_keepers

    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    if not isinstance(_sections.brokers_of(simulation), dict):
        simulation[BROKERS] = {}
    world = _sections.world_model_of(simulation)
    if not isinstance(world, dict) or not world or _l(world.get(BROKERS)):
        return document
    found = brokers_for(world, _bundle_brokers()) if world.get("locations") else []
    if found:
        world = with_keepers({**world, BROKERS: found})
    else:
        genre = _s(_d(document.get("setup_payload")).get("genre"))
        world = with_default_broker(world, genre, households_of(world))
    simulation["world_model"] = world
    return document


__all__ = ["brokers_for", "upgrade_brokers"]
