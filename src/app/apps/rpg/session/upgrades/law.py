"""Version 46 (docs/rpg/design/crime-and-law.md, phase 1): the law's own record.

- **The economy's law record moves in** (section 0b): each of a faction's ``bounties`` rows becomes one open
  ``smuggling`` offence owing its amount, charging no standing (past acts aren't charged again, Q-260); the
  ``offences`` count, less those rows, becomes the law's history count of ``smuggling``, which arms the second-catch
  rule. No bounty record is posted. The book's ``law`` part is then gone.
- **The bundles' watch rows** (Q-265): a running campaign of a bundle that now keeps a watch gains its rows (with
  their groups and cells), when every place, person and group a row names is in its world and it keeps no row for
  that place.
- **Routine steps' state** (section 6): a step whose authored activity is sleep is ``asleep``, read once.

Deterministic and idempotent: past offences add nothing new, and an upgraded document is left as it is.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

LAW = "law"
SMUGGLING = "smuggling"


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def migrated_law(book: dict[str, Any], *, day: int) -> dict[str, Any]:
    """The law section the economy's records make: open smuggling offences and history counts, by law id."""
    cases: dict[str, dict[str, Any]] = {}
    history: dict[str, dict[str, Any]] = {}
    for scope, record in sorted(_d(book.get(LAW)).items()):
        record = _d(record)
        rows = [_d(row) for row in _l(record.get("bounties")) if _int(_d(row).get("amount")) > 0]
        mine: dict[str, Any] = {}
        for index, row in enumerate(rows):
            incident_id = f"inc:{scope}:migrated:{index}"
            amount = _int(row.get("amount"))
            when = _int(row.get("day")) or day
            mine[incident_id] = {
                "incident_id": incident_id, "act_id": "", "kind": SMUGGLING, "day": when, "place_id": "",
                "victim_id": "", "value": 0, "known_day": when, "how": "reported",
                "identified": {"day": when, "how": "caught"},
                "fine": {"assessed": amount, "base": amount, "remitted": 0, "paid": 0},
                "severity": 2, "bounty": "", "status": "open"}
        if mine:
            cases[scope] = mine
        earlier = max(0, _int(record.get("offences")) - len(rows))
        if earlier:
            history[scope] = {"summaries": [], "counts": {SMUGGLING: earlier}}
    out: dict[str, Any] = {}
    if cases:
        out["cases"] = cases
    if history:
        out["history"] = history
    return out


def watch_rows_for(world: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The bundle's rows this campaign's world can hold: every place and person they name is in it, their group too
    where the world lists its groups (one stored before it did makes a law of the id alone), and no row keeps that
    place."""
    places, people, groups = _d(world.get("locations")), _d(world.get("npcs")), _d(world.get("groups"))
    kept = {_s(_d(row).get("location_id")) for row in _l(world.get("watch"))}
    out = []
    for row in rows:
        named = [_s(row.get("location_id")), *([_s(row.get("jail_id"))] if row.get("jail_id") else [])]
        if (all(place in places for place in named) and all(_s(npc) in people for npc in _l(row.get("npc_ids")))
                and (not row.get("group_id") or not groups or _s(row.get("group_id")) in groups)
                and _s(row.get("location_id")) not in kept):
            out.append(dict(row))
    return out


# The shipped worlds whose watch is in their play sections (crime-and-law.md, 3; Q-265): a running campaign of one
# receives its rows, each kept only when the campaign's world names every id the row does.
_PLAY_SECTION_BUNDLES = ("aurelia-echoes-beyond-the-gate", "vesper-9-city-of-borrowed-minds")


def _bundle_watch_rows() -> list[dict[str, Any]]:
    import json

    from app.apps.rpg.genesis.worlds.builtin_worlds import BUNDLES_DIR, STARTER, world_source
    from app.apps.rpg.genesis.worlds.world_play_sections import Watch
    from app.runtime.paths import resources_root

    canon = _d(_d(world_source(STARTER).get("revision")).get("canon"))
    rows = list(_l(canon.get("watch")))
    for bundle in _PLAY_SECTION_BUNDLES:
        path = resources_root().joinpath(*BUNDLES_DIR, bundle, "play-sections.json")
        if path.is_file():
            rows += _l(_d(json.loads(path.read_text(encoding="utf-8"))).get("watch"))
    return [Watch.model_validate(row).model_dump(mode="json") for row in rows]


def with_sleep(world: dict[str, Any]) -> dict[str, Any]:
    """Each routine step's ``state``, derived from its activity where it has none."""
    from app.apps.rpg.genesis.worlds.world_play_sections import sleep_state

    routines = []
    changed = False
    for routine in _l(world.get("routines")):
        routine = _d(routine)
        schedule = []
        for step in _l(routine.get("schedule")):
            step = _d(step)
            if isinstance(step, dict) and not step.get("state"):
                step = {**step, "state": sleep_state(_s(step.get("activity")))}
                changed = True
            schedule.append(step)
        routines.append({**routine, "schedule": schedule} if "schedule" in routine else routine)
    return {**world, "routines": routines} if changed else world


def upgrade_law(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    world = _sections.world_model_of(simulation)
    if isinstance(world, dict) and world:
        world = with_sleep(world)
        added = watch_rows_for(world, _bundle_watch_rows()) if world.get("locations") else []
        if added:
            world = {**world, "watch": [*(_d(row) for row in _l(world.get("watch"))), *added]}
        simulation["world_model"] = world
    book = _sections.world_economy_of(simulation)
    if isinstance(book, dict) and LAW in book:
        environment = _d(simulation.get("environment"))
        minutes = environment.get("absolute_minutes")
        day = int(minutes) // (24 * 60) if isinstance(minutes, (int, float)) and not isinstance(minutes, bool) else 0
        moved = migrated_law(book, day=day)
        if moved and not _d(simulation.get(LAW)):
            simulation[LAW] = moved
        simulation["world_economy"] = {key: value for key, value in book.items() if key != LAW}
    return document


__all__ = ["migrated_law", "upgrade_law", "watch_rows_for", "with_sleep"]
