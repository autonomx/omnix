"""Authoritative apply-turn bridge for the deterministic causal world runtime."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping

from app.apps.rpg.world.causal_runtime import (
    advance_installed_causal_runtime,
    initialize_causal_runtime,
)
from app.apps.rpg.world.causal_runtime_projection import (
    project_causal_runtime_to_subsystems,
)
from app.apps.rpg.foundation.safe_values import copy_state
from app.apps.rpg.foundation.state import access as _sections


def _dict(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _bootstrap_from_session(session: Mapping[str, Any]) -> dict[str, Any]:
    simulation = _dict(_sections.simulation_state_of(session))
    public_state = _dict(session.get("state"))
    for candidate in (
        simulation.get("campaign_bible"),
        public_state.get("campaign_bible"),
        session.get("campaign_bible"),
    ):
        campaign_bible = _dict(candidate)
        manifest = _dict(campaign_bible.get("manifest"))
        bootstrap = manifest.get("causal_runtime_bootstrap")
        if isinstance(bootstrap, Mapping):
            return deepcopy(dict(bootstrap))
    return {}


def causal_tick(session: Mapping[str, Any], *, turn_key: str, turn: int, hour: int | None = None
                ) -> dict[str, Any] | None:
    """One causal tick of the world, on a copy: the sections it changed and its receipt.

    ``None`` when the world has no causal runtime; ``{"applied": False, ...}`` when this tick was already applied: with
    ``hour`` (the calendar's absolute hour, politics.md section 10), any hour at or before the stored high-water mark;
    without, a turn key already applied. The world tick turns the sections into a ``WorldTicked`` change.
    """
    # Only the sections a tick may change are copied deep (``WorldTicked`` refuses any other); the rest is read.
    from app.apps.rpg.foundation.state.changes import WORLD_TICK_SECTIONS

    shared = _dict(_sections.simulation_state_of(session))
    simulation = {key: copy_state(value) if key in WORLD_TICK_SECTIONS else value for key, value in shared.items()}
    session = {**dict(session), "simulation_state": simulation}
    runtime_state = _dict(_sections.runtime_state_of(session))
    runtime = simulation.get("causal_world_runtime")
    if not isinstance(runtime, Mapping):
        bootstrap = _bootstrap_from_session(session)
        if not bootstrap:
            return None
        runtime = initialize_causal_runtime(simulation, bootstrap)
    applied = [str(value) for value in _sections.causal_applied_turn_keys_of(runtime_state) or ()]
    mark = _sections.causal_applied_hour_of(runtime_state)
    done = (isinstance(mark, int) and hour <= mark) if hour is not None else turn_key in applied
    if done:
        return {"applied": False, "reason": "turn_already_applied", "turn_key": turn_key,
                "tick": int(_dict(runtime).get("last_tick") or 0),
                "projection": _dict(simulation.get("causal_runtime_projection")), "simulation": {}, "runtime": {}}
    before = {key: copy_state(value) if key in WORLD_TICK_SECTIONS else value for key, value in simulation.items()}
    last_tick = int(_dict(runtime).get("last_tick") or 0)
    target_tick = max(last_tick + 1, turn if turn > 0 else last_tick + 1)
    # politics gives each governed region its stability target; the runtime owns the dimension (Q-344)
    from app.apps.rpg.rules.politics.legitimacy import stability_targets

    next_runtime, emitted = advance_installed_causal_runtime(simulation, tick=target_tick,
                                                             stability_targets=stability_targets(simulation))
    projection = project_causal_runtime_to_subsystems(simulation, next_runtime, tick=target_tick)
    return {
        "applied": True,
        "reason": "causal_runtime_advanced",
        "turn_key": turn_key,
        "tick": target_tick,
        "event_ids": [event.event_id for event in emitted],
        "runtime_hash": str(next_runtime.get("runtime_hash") or ""),
        "projection": projection,
        "simulation": {key: value for key, value in simulation.items()
                       if key in WORLD_TICK_SECTIONS and before.get(key) != value},
        "runtime": {
            **({"causal_applied_hour": hour} if hour is not None
               else {"causal_applied_turn_keys": [*applied, turn_key][-256:]}),
            "causal_last_applied_turn_key": turn_key,
            "causal_last_applied_tick": target_tick,
        },
    }


__all__ = ["causal_tick"]
