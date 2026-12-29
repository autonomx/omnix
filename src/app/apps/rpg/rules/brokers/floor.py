"""The broker's floor: others who do the work (guilds-and-fixers.md, section 11).

Workers are people the author wrote (the broker's ``worker_ids``) or people the population fold made, chosen on the
campaign side once their settlement is peopled. A worker's grade is always read from renown, which moves only when
they work beside the hero. Each has a three-hour window on the broker's floor every evening: a campaign-local
overlay of their day, read inside ``routines.whereabouts`` only, so the floor is never anyone's home and changes no
shop's hours.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.core.determinism import deterministic_rng
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import GroupMemberAdded, StateChange, WorkersNamed
from app.apps.rpg.rules import broker_ladder as L
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules.callings import calling

FEWEST, MOST = 2, 4  # workers chosen in play, per broker there
FLOOR_HOURS = 3
FLOOR_FROM = (17, 18, 19)  # the window starts at a seeded hour between 17:00 and 19:00
FLOOR_ACTIVITY = "looking over the work on offer"  # shown as what they are doing: "(on the floor)" read as lying there


def _record(simulation: Mapping[str, Any], row: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    broker_id = _s(row.get("id"))
    hero = L.hero_index(simulation, row) if S.is_member(simulation, broker_id) else 0
    grades = W.grades(row)
    rng = deterministic_rng(f"broker:renown:{broker_id}:{npc_id}")
    index = max(0, min(len(grades) - 1, hero - 1 + rng.randrange(3)))
    start = FLOOR_FROM[deterministic_rng(f"broker:floor:{broker_id}:{npc_id}").randrange(len(FLOOR_FROM))]
    return {"renown": L.floors(row)[index], "floor_from": start, "floor_until": start + FLOOR_HOURS}


def _taken_elsewhere(simulation: Mapping[str, Any], npc_id: str, broker_id: str) -> bool:
    found, _ = S.worker_of(simulation, npc_id)
    if found and found != broker_id:
        return True
    return any(npc_id in {_s(npc) for npc in _l(other.get("worker_ids"))} for other in W.brokers(simulation)
               if other.get("id") != broker_id)


def named(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str) -> list[StateChange]:
    """A broker's workers named once for a settlement: its authored workers, then 2 to 4 chosen there (a seeded roll,
    ``broker:workers:<broker>:<settlement>``) among people with a calling, of no group or its own, no other
    broker's worker. Nothing is invented: fewer can be chosen, and the floor has fewer."""
    from app.apps.rpg.rules.consequences import group_members

    broker_id = _s(row.get("id"))
    if not W.kept(row) or not settlement or any(_s(worker.get("settlement")) == settlement for worker in S.workers(simulation, broker_id).values()):
        return []
    world = _d(_sections.world_model_of(simulation))
    people = _d(world.get("npcs"))
    groups = group_members(simulation)
    group = _s(row.get("group_id"))
    held = S.workers(simulation, broker_id)
    workers: dict[str, dict[str, Any]] = {}
    for npc_id in (_s(npc) for npc in _l(row.get("worker_ids"))):
        if npc_id in people and npc_id not in held and settlement_of(
                world, _s(_d(people[npc_id]).get("location_id"))) == settlement:
            workers[npc_id] = {**_record(simulation, row, npc_id), "settlement": settlement}
    candidates = [str(npc_id) for npc_id, person in sorted(people.items())
                  if str(npc_id) not in held and str(npc_id) not in workers and str(npc_id) not in W.keepers(row)
                  and _d(person).get("dead") is not True
                  and settlement_of(world, _s(_d(person).get("location_id"))) == settlement
                  and calling(_d(person)) and groups.get(str(npc_id), group) == group
                  and not _taken_elsewhere(simulation, str(npc_id), broker_id)]
    rng = deterministic_rng(f"broker:workers:{broker_id}:{settlement}")
    want = FEWEST + rng.randrange(MOST - FEWEST + 1)
    rng.shuffle(candidates)
    changes: list[StateChange] = []
    for npc_id in sorted(candidates[:max(0, want - len(workers))]):
        workers[npc_id] = {**_record(simulation, row, npc_id), "settlement": settlement}
        if groups.get(npc_id) != group:
            changes.append(GroupMemberAdded(group_id=group, npc_id=npc_id))
    if not workers:
        return []  # no one to choose yet: the settlement is not peopled, or no one fits
    changes.append(WorkersNamed(broker_id=broker_id, workers=workers, settlement_id=settlement))
    return changes


def floor_schedules(simulation: Mapping[str, Any], schedules: Mapping[str, list[Any]], only: str = ""
                    ) -> dict[str, list[Any]]:
    """Each worker's effective day (section 11): the hours their routine leaves uncovered filled at their own place,
    then the floor window spliced in at the broker's first place; steps asleep stay as they are and come first. Only
    for brokers with a place. With ``only``, that person's alone."""
    out: dict[str, list[Any]] = {}
    world = _d(_sections.world_model_of(simulation))
    people = _d(world.get("npcs"))
    for row in W.brokers(simulation):
        place = next((_s(location) for location in _l(row.get("location_ids")) if _s(location)), "")
        if not place:
            continue
        for npc_id, worker in sorted(S.workers(simulation, _s(row.get("id"))).items()):
            if npc_id not in people or only and npc_id != only or not isinstance(worker.get("floor_from"), int):
                continue
            home = _s(_d(people[npc_id]).get("location_id"))
            out[npc_id] = spliced(list(schedules.get(npc_id) or []), home, place, int(worker["floor_from"]),
                                  int(worker.get("floor_until") or int(worker["floor_from"]) + FLOOR_HOURS))
    return out


def _pieces(step: Mapping[str, Any]) -> list[tuple[float, float]]:
    start, end = float(step.get("from_hour") or 0), float(step.get("to_hour") or 24)
    return [(start, end)] if start < end else [(start, 24.0), (0.0, end)]


def spliced(schedule: list[Any], home: str, place: str, start: int, end: int) -> list[dict[str, Any]]:
    asleep: list[dict[str, Any]] = []
    awake: list[dict[str, Any]] = []
    covered: list[tuple[float, float]] = []
    for step in map(_d, schedule):
        for low, high in _pieces(step):
            piece = {**step, "from_hour": low, "to_hour": high}
            covered.append((low, high))
            (asleep if _s(step.get("state")) == "asleep" else awake).append(piece)
    for hour in range(24):  # every hour left uncovered, at the person's own place
        if not any(low <= hour + 0.5 < high for low, high in covered):
            awake.append({"from_hour": float(hour), "to_hour": float(hour + 1), "location_id": home, "activity": ""})
    trimmed: list[dict[str, Any]] = []
    for piece in awake:
        low, high = float(piece["from_hour"]), float(piece["to_hour"])
        for part_low, part_high in ((low, min(high, start)), (max(low, end), high)):
            if part_low < part_high:
                trimmed.append({**piece, "from_hour": part_low, "to_hour": part_high})
    window = {"from_hour": float(start), "to_hour": float(end), "location_id": place, "activity": FLOOR_ACTIVITY}
    return [*asleep, window, *sorted(trimmed, key=lambda step: step["from_hour"])]


def wage(simulation: Mapping[str, Any], npc_id: str, base_wage: int) -> int:
    """A worker's wage at grade index ``i``: ``base_wage * (10 + 3 * i) // 10``; anyone else keeps the base wage."""
    broker_id, worker = S.worker_of(simulation, npc_id)
    if not broker_id:
        return base_wage
    index = L.worker_index(W.broker(simulation, broker_id), worker)
    return base_wage * (10 + 3 * index) // 10


__all__ = ["FLOOR_ACTIVITY", "floor_schedules", "named", "spliced", "wage"]
