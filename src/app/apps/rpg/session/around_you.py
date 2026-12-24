"""What the play screen's "Around you" strip and the journal's *Overheard* read (docs/rpg/design/ambient-talk.md,
sections 4, 5 and 8): the conversations the document lists, joined to their lines by id, each with the state of its
lines (``written``, ``pending`` while its job can still write, else ``gist``).

Only a conversation the current document lists is ever shown (the valid timeline): lines are joined to its record,
never listed from their store by themselves. Reading changes nothing.
"""
from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d

logger = logging.getLogger(__name__)
MOST_IDS = 50  # the lines-by-ids read: the rail's threads, or a page of the journal


def _simulation(document: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as sections

    return _d(sections.simulation_state_of(document))


def _joined(session_id: str, views: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each view with its lines and their state; a read that fails leaves every thread its gist."""
    from app.apps.rpg.foundation.persistence.rpg_talk_lines_repository import line_state

    if not views:
        return []
    try:
        from app.persistence.unit_of_work import unit_of_work
        from app.runtime.tenant_context import current_tenant

        context = current_tenant()
        with unit_of_work() as work:
            rows = work.rpg_talk_lines.rows(context, session_id, [view["id"] for view in views])
            jobs = [row["job_id"] for row in rows.values() if row["job_id"] and not row["lines"] and not row["closed"]]
            live = work.jobs.live_job_ids(context, jobs) if jobs else []
            work.rollback()
    except Exception:
        logger.warning("rpg_talk_lines_read_failed session=%s", session_id, exc_info=True)
        rows, live = {}, []
    joined = []
    for view in views:
        row = rows.get(view["id"])
        state = line_state(row, live)
        joined.append({**view, "state": state, "lines": list(row["lines"]) if state == "written" and row else []})
    return joined


def around_you(session_id: str, document: Mapping[str, Any]) -> dict[str, Any]:
    """The strip: shown while either talk setting is on; the open threads at the hero's place, with their lines. And
    what the land shows of a flood or a wildfire, as the hero knows it, and the beast being won with food here, whatever
    those settings say (living-nature.md, 8)."""
    from app.apps.rpg.rules.ambient_talk import shown, threads_here
    from app.apps.rpg.rules.nature.known import about
    from app.apps.rpg.session.turn.animals import handling_here

    simulation = _simulation(document)
    if not simulation:
        return {"shown": False, "threads": []}
    signs, handling = about(simulation), handling_here(document)
    return {"shown": shown(simulation), "threads": _joined(session_id, threads_here(simulation)),
            **({"signs": signs} if signs else {}), **({"handling": handling} if handling else {})}


def overheard(session_id: str, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The journal's *Overheard*, newest first, with lines where they are written."""
    from app.apps.rpg.rules.ambient_talk import overheard as listed

    return _joined(session_id, listed(_simulation(document)))


def lines_by_ids(session_id: str, document: Mapping[str, Any], conversation_ids: Iterable[str]) -> dict[str, Any]:
    """The lines-by-ids read the rail re-reads while a thread is pending: only conversations the document lists."""
    from app.apps.rpg.rules.ambient_talk import overheard as listed, threads_here

    wanted = list(dict.fromkeys(str(value) for value in conversation_ids if str(value)))[:MOST_IDS]
    simulation = _simulation(document)
    views = {view["id"]: view for view in (*threads_here(simulation), *listed(simulation)) if view["id"] in wanted}
    joined = _joined(session_id, [views[key] for key in wanted if key in views])
    return {row["id"]: {"state": row["state"], "lines": row["lines"]} for row in joined}


__all__ = ["MOST_IDS", "around_you", "lines_by_ids", "overheard"]
