"""Reading the ``brokers`` section (guilds-and-fixers.md, section 15). Its parts are named in ``broker_book``."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import broker_book as B

RUNNING = frozenset({"active", "inactive", "awaiting_chapter"})  # a quest still under way (section 6's guard)
ENDED = frozenset({"completed", "failed", "expired", "abandoned"})


def section(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.brokers_of(simulation))


def record(simulation: Mapping[str, Any], broker_id: str) -> dict[str, Any]:
    return _d(_d(section(simulation).get(B.RECORD)).get(broker_id))


def is_member(simulation: Mapping[str, Any], broker_id: str) -> bool:
    return record(simulation, broker_id).get(B.MEMBER) is True


def renown(simulation: Mapping[str, Any], broker_id: str) -> int:
    value = record(simulation, broker_id).get(B.RENOWN)
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else 0


def expelled(simulation: Mapping[str, Any], broker_id: str, day: int) -> bool:
    row = record(simulation, broker_id)
    until = row.get(B.EXPELLED_UNTIL)
    return row.get(B.FOR_GOOD) is True or (isinstance(until, int) and day < until)


def board(simulation: Mapping[str, Any], broker_id: str) -> dict[str, Any]:
    return _d(_d(section(simulation).get(B.BOARDS)).get(broker_id))


def listings(simulation: Mapping[str, Any], broker_id: str) -> dict[str, dict[str, Any]]:
    return {str(key): _d(row) for key, row in _d(board(simulation, broker_id).get(B.JOBS)).items()}


def opportunities(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(key): _d(row) for key, row in _d(section(simulation).get(B.OPPORTUNITIES)).items()}


def opportunity(simulation: Mapping[str, Any], opportunity_id: str) -> dict[str, Any]:
    return _d(_d(section(simulation).get(B.OPPORTUNITIES)).get(opportunity_id))


def counter(simulation: Mapping[str, Any], subject: str) -> int:
    value = _d(section(simulation).get(B.COUNTERS)).get(subject)
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else 0


def is_closed(simulation: Mapping[str, Any], subject: str) -> bool:
    return subject in _d(section(simulation).get(B.CLOSED))


def taken(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(key): _d(row) for key, row in _d(section(simulation).get(B.TAKEN)).items()}


def quest_of(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any]:
    quests = _d(_sections.quest_state_of(simulation)).get("quests")
    return next((_d(row) for row in quests or () if _s(_d(row).get("quest_id") or _d(row).get("id")) == quest_id), {})


def running_jobs(simulation: Mapping[str, Any], broker_id: str = "") -> list[tuple[str, dict[str, Any]]]:
    """The jobs taken through a broker (or any) whose quests are still under way."""
    out = []
    for job_id, row in sorted(taken(simulation).items()):
        if broker_id and row.get("broker_id") != broker_id:
            continue
        if not row.get("outcome") and _s(quest_of(simulation, _s(row.get("quest_id"))).get("status")) in RUNNING:
            out.append((job_id, row))
    return out


def workers(simulation: Mapping[str, Any], broker_id: str) -> dict[str, dict[str, Any]]:
    return {str(key): _d(row) for key, row in _d(_d(section(simulation).get(B.WORKERS)).get(broker_id)).items()}


def worker_of(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, dict[str, Any]]:
    """The broker a person works the floor of, and their record (("", {}) for none)."""
    for broker_id, floor in sorted(_d(section(simulation).get(B.WORKERS)).items()):
        if npc_id in _d(floor):
            return str(broker_id), _d(_d(floor)[npc_id])
    return "", {}


LIVE = frozenset({B.OPEN, B.CLAIMED})
_OPEN_ROWS = frozenset({"available", "active", "inactive", "awaiting_chapter"})


def open_rows_of(simulation: Mapping[str, Any], source: str) -> list[dict[str, Any]]:
    """The quest rows of a source still open, an opportunity's row counted once with its registry entry."""
    registry = opportunities(simulation)
    rows = []
    for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        row = _d(row)
        if _s(row.get("source")) != source or _s(row.get("status")) not in _OPEN_ROWS:
            continue
        if _s(row.get("opportunity_id")) in registry and registry[_s(row["opportunity_id"])].get("state") in LIVE:
            continue  # its registry entry counts it
        rows.append(row)
    return rows


def live_of(simulation: Mapping[str, Any], source: str) -> list[dict[str, Any]]:
    return [row for row in opportunities(simulation).values() if row.get("source") == source
            and row.get("state") in LIVE]


__all__ = ["ENDED", "LIVE", "RUNNING", "board", "counter", "expelled", "is_closed", "is_member", "listings",
           "live_of", "open_rows_of", "opportunities", "opportunity", "quest_of", "record", "renown",
           "running_jobs", "section", "taken", "worker_of", "workers"]
