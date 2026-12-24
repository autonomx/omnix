"""When an undertaking is done (docs/rpg/design/undertakings.md, section 11). Pure.

The scheduler lives a turn's time in pieces, cut at each midnight. A window is settled in the piece its minute falls
in, after that piece's steps, **at its own minute**: who is there comes from ``routines.whereabouts`` at that minute,
and the law, the weather and the dark from the act's context (``crime/scene``). So a burglary at two in the morning
meets who was there at two, not at six, and nothing else is cut: the hero's own law, curfew, word, trips and the
pressures run over the whole piece as they did. Several in one piece go by minute, then by id, each on the world as
the one before left it.

- **The act's minute** is the window's start: it was chosen as the hour when fewest are awake there.
- **The hero standing there**, with no part in it: they wait, and it is done at the window's end with those who are
  there then. If the hero is still there at the end, it is missed.
- **The hero in it, or lying in wait, there at the start** (step 5): the window opens (``WindowOpened``) and is played
  (``played.py``): the act's minute is the turn that does it, else the end. Doing nothing, in it or lying in wait,
  the hero sees it done at the end without them.
- **The hero in it and away at the start:** the others wait to the end. If the hero is there by then and does nothing,
  they watch it done; if not, each of them holds the absence against the hero, and a careful leader (caution ``ABSENT_CALL_OFF``)
  calls it off while a bolder one goes on without them.
- **Missed** (a member the cells hold, one whose way goes elsewhere, or one the hero has with them or an open quest
  has come to need): put off once, two nights on at the same hour;
  missed again, it is dropped.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    PlanChanged,
    StateChange,
    UndertakingEnded,
    UndertakingSettled,
    WindowOpened,
)
from app.apps.rpg.rules.life_stories import causes
from app.apps.rpg.rules.undertakings import figures as F

DAY = 1440


def _minute(window: Mapping[str, Any]) -> int:
    """When it is done: the start; or the last minute of the window while the hero stood there at the start, it was
    opened with the hero in it, or they wait for the hero to come."""
    late = window.get("waiting") or window.get("open") or window.get("hero_away")
    return int(window.get("to") or 0) - 1 if late else int(window.get("from") or 0)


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
        moved = {**{key: value for key, value in window.items() if key not in ("waiting", "open", "hero_away")},
                 "from": int(window.get("from") or 0) + later, "to": int(window.get("to") or 0) + later,
                 "put_off": int(window.get("put_off") or 0) + 1}
        return [PlanChanged(undertaking_id=undertaking_id, window=moved, by="rules")]
    return [UndertakingSettled(undertaking_id=undertaking_id, result="dropped", cause={"missed": who},
                               day=minute // DAY), UndertakingEnded(undertaking_id=undertaking_id, day=minute // DAY)]


def _absent(simulation: Mapping[str, Any], row: Mapping[str, Any], minute: int) -> tuple[list[StateChange], bool]:
    """The hero in it, not there by its end: each member holds it against them; (those doubts, called off)."""
    from app.apps.rpg.rules.undertakings.bent import character_of
    from app.apps.rpg.rules.undertakings.doubts import leader, members, raised_by

    undertaking_id = _s(row.get("id"))
    doubts = raised_by(row, members(row), "absent", f"absent:{undertaking_id}:{minute}", minute // DAY)
    head = leader(row)
    return doubts, bool(head) and character_of(simulation, head).trait("caution") >= F.ABSENT_CALL_OFF


def settle(simulation: Mapping[str, Any], undertaking_id: str, minute: int, *, since: int,
           on_road: bool = False) -> list[StateChange]:
    """One window at its minute: opened when the hero is in it or lies in wait there; waited on while the hero stands
    there, or is in it and away; missed while a member is elsewhere or an open quest has come to need them
    (section 3); else done by its kind's rules, with the hero there or not. ``on_road``: the hero is on a journey at
    that minute, at no place, wherever the turn has them arrive."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.undertakings.choose import KINDS
    from app.apps.rpg.rules.undertakings.played import role
    from app.apps.rpg.rules.undertakings.steps import live

    row = live(simulation).get(undertaking_id) or {}
    module = KINDS.get(_s(row.get("kind")))
    window = _d(row.get("window"))
    if module is None or not window or row.get("end") or not hasattr(module, "at_window"):
        return []
    place = _s(window.get("at"))
    here = not on_road and routines.hero_location(simulation) == place
    hero = role(row)
    start = not (window.get("waiting") or window.get("open") or window.get("hero_away"))
    day = minute // DAY
    if start and hero and here:  # played with the hero (section 11)
        return [WindowOpened(undertaking_id=undertaking_id, how=hero, minute=minute)]
    if start and hero == "part":  # in it and away: they wait for the hero to the end
        return [PlanChanged(undertaking_id=undertaking_id, window={**window, "hero_away": True}, by="rules")]
    doubts: list[StateChange] = []
    if hero == "part" and not here:  # the end, and the hero hasn't come
        doubts, call_off = _absent(simulation, row, minute)
        if call_off:
            return [*doubts, UndertakingSettled(undertaking_id=undertaking_id, result="dropped",
                                                cause={"hero_absent": True}, day=day),
                    UndertakingEnded(undertaking_id=undertaking_id, day=day)]
    elif not hero and here:  # they wait for the hero to go, as they would for anyone
        if window.get("waiting") or window.get("open") or window.get("hero_away"):  # the end: the hero no longer
            return _missed(row, minute, "hero")  # in it, standing there, it is missed
        return [PlanChanged(undertaking_id=undertaking_id, window={**window, "waiting": True}, by="rules")]
    where = routines.whereabouts(simulation, minute, since=min(since, minute))
    members = [_s(_d(member).get("npc_id")) for member in _l(row.get("members")) if _d(member).get("in") is not False]
    needed = protected(simulation, offers=False)
    away = next((npc for npc in members if npc in needed
                 or getattr(where.get(npc), "location_id", None) != place), "")
    if away:
        return [*doubts, *_missed(row, minute, away)]
    seen_by = "watching" if hero and here else ""  # doing nothing, the hero sees it done without them
    made = module.at_window(simulation, row, minute, since, hero=seen_by)
    return [*doubts, *causes.stamped(made, causes.PLAN, undertaking_id)]


__all__ = ["due", "settle"]
