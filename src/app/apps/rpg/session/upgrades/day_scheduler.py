"""Version 50 (docs/rpg/design/politics.md, section 10; build step 3): the world's day scheduler.

What a running campaign is given once:

- **``day_turned``**, the last day whose turn-over ran, at the clock's current day: the next turn runs the turn-over
  of the next midnight it crosses, and nothing twice. (The economy's ``last_day`` was founded at the same day.)
- **The causal runtime's high-water mark**, ``causal_applied_hour``, at the clock's current hour, in place of the set
  of turn keys it applied: its ticks are now keyed by the calendar's hours, which only rise.

A trespass warning keeps its turn (``warned_turn``): ``still_there`` asks whether the hero stayed into a later turn of
their own, which is per turn by nature (politics.md, Q-376).

Deterministic and idempotent: a document that has them is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections

MINUTES_PER_DAY = 24 * 60


def _clock(simulation: dict[str, Any]) -> int:
    value = _d(simulation.get("environment")).get("absolute_minutes")
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def upgrade_day_scheduler(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    clock = _clock(simulation)
    runtime = _sections.runtime_state_of(document)
    if not isinstance(runtime, dict):
        runtime = document["runtime_state"] = {}
    if _sections.day_turned_of(runtime) is None:
        runtime["day_turned"] = clock // MINUTES_PER_DAY
    if _sections.causal_applied_hour_of(runtime) is None and _sections.causal_applied_turn_keys_of(runtime) is not None:
        runtime["causal_applied_hour"] = clock // 60
        runtime.pop("causal_applied_turn_keys", None)
    return document


__all__ = ["upgrade_day_scheduler"]
