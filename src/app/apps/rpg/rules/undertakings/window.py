"""When an undertaking is done (docs/rpg/design/undertakings.md, section 11). Pure.

The scheduler lives a turn's time in pieces, cut at each midnight. A window is settled in the piece its minute falls
in, after that piece's steps, **at its own minute**: who is there comes from ``routines.whereabouts`` at that minute,
and the law, the weather and the dark from the act's context (``crime/scene``). So a burglary at two in the morning
meets who was there at two, not at six, and nothing else is cut: the hero's own law, curfew, word, trips and the
pressures run over the whole piece as they did. Several in one piece go by minute, then by id, each on the world as
the one before left it.

- **The act's minute** is the window's start: it was chosen as the hour when fewest are awake there.
- **The hero standing there** (step 2: the hero has no part in it yet): they wait, and it is done at the window's end
  with those who are there then. If the hero is still there at the end, it is missed.
- **Missed** (a member the cells hold, one whose way goes elsewhere, or one the hero has with them or an open quest
  has come to need): put off once, two nights on at the same hour;
  missed again, it is dropped.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import PlanChanged, StateChange, UndertakingEnded, UndertakingSettled
from app.apps.rpg.rules.undertakings import figures as F

DAY = 1440


def _minute(window: Mapping[str, Any]) -> int:
    """When it is done: the start, or, while the hero stood there at the start, the last minute of the window."""
    return int(window.get("to") or 0) - 1 if window.get("waiting") else int(window.get("from") or 0)


def due(simulation: Mapping[str, Any], before: int, after: int) -> list[tuple[int, str]]:
    """The windows whose minute falls in ``[before, after)`` and that are not yet settled, by minute, then id."""
    from app.apps.rpg.rules.undertakings.steps import live

    found = []
    for undertaking_id, row in live(simulation).items():
        window = _d(row.get("window"))
        if window and not row.get("end") and before <= _minute(window) < after:
            found.append((_minute(window), undertaking_id))
    return sorted(found)


def _missed(row: Mapping[str, Any], minute: int, who: str) -> list[StateChange]:
    """Missed: put off once, two nights on; then dropped."""
    undertaking_id = _s(row.get("id"))
    window = _d(row.get("window"))
    if int(window.get("put_off") or 0) < F.PUT_OFF_MOST:
        later = F.PUT_OFF_DAYS * DAY
        moved = {**{key: value for key, value in window.items() if key != "waiting"},
                 "from": int(window.get("from") or 0) + later, "to": int(window.get("to") or 0) + later,
                 "put_off": int(window.get("put_off") or 0) + 1}
        return [PlanChanged(undertaking_id=undertaking_id, window=moved, by="rules")]
    return [UndertakingSettled(undertaking_id=undertaking_id, result="dropped", cause={"missed": who},
                               day=minute // DAY), UndertakingEnded(undertaking_id=undertaking_id, day=minute // DAY)]


def settle(simulation: Mapping[str, Any], undertaking_id: str, minute: int, *, since: int) -> list[StateChange]:
    """One window at its minute: waited on while the hero stands there, missed while a member is elsewhere or an open
    quest has come to need them (section 3), else done by its kind's rules."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.undertakings.choose import KINDS
    from app.apps.rpg.rules.undertakings.steps import live

    row = live(simulation).get(undertaking_id) or {}
    module = KINDS.get(_s(row.get("kind")))
    window = _d(row.get("window"))
    if module is None or not window or row.get("end") or not hasattr(module, "at_window"):
        return []
    place = _s(window.get("at"))
    if routines.hero_location(simulation) == place:  # they wait for the hero to go, as they would for anyone
        if window.get("waiting"):
            return _missed(row, minute, "hero")
        return [PlanChanged(undertaking_id=undertaking_id, window={**window, "waiting": True}, by="rules")]
    where = routines.whereabouts(simulation, minute, since=min(since, minute))
    members = [_s(_d(member).get("npc_id")) for member in _l(row.get("members")) if _d(member).get("in") is not False]
    needed = protected(simulation, offers=False)
    away = next((npc for npc in members if npc in needed
                 or getattr(where.get(npc), "location_id", None) != place), "")
    if away:
        return _missed(row, minute, away)
    return module.at_window(simulation, row, minute, since)


__all__ = ["due", "settle"]
