"""Durable causal-world runtime, event propagation, and deterministic replay."""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from .causal_reducer import WorldStateDelta, causal_state_hash, reduce_world_state
from .causal_state import build_mutable_world_state, validate_mutable_world_state
from .pressure_effects import apply_pressure_tick
from .world_event_log import add_world_event


class CausalWorldEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str = Field(min_length=1)
    tick: int = Field(ge=0)
    sequence: int = Field(ge=0)
    event_type: str = Field(min_length=1)
    parent_event_id: str = ""
    pressure_id: str = ""
    deltas: tuple[WorldStateDelta, ...] = ()
    before_state_hash: str = ""
    after_state_hash: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)


def _hash(value: Mapping[str, Any]) -> str:
    payload = copy.deepcopy(dict(value))
    payload.pop("runtime_hash", None)
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _initial_pressure_statuses(planning_topics: Mapping[str, Any]) -> dict[str, str]:
    pressure_plan = planning_topics.get("pressure_plan")
    if not isinstance(pressure_plan, Mapping):
        return {}
    return {
        str(row.get("pressure_id") or ""): "active"
        for row in pressure_plan.get("pressures") or ()
        if isinstance(row, Mapping) and str(row.get("pressure_id") or "")
    }


def _projection_plan(planning_topics: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: copy.deepcopy(dict(value))
        for key in (
            "political_claim_graph",
            "settlement_origin_plan",
            "culture_lineage_plan",
            "opening_scope_plan",
        )
        if isinstance((value := planning_topics.get(key)), Mapping)
    }


def bootstrap_causal_runtime(planning_topics: Mapping[str, Any]) -> dict[str, Any]:
    initial_state = build_mutable_world_state(planning_topics)
    built: dict[str, Any] = {
        # Additive lifecycle and projection fields remain compatible with v1 readers.
        "schema_version": "rpg_causal_world_runtime_v1",
        "revision": 1,
        "initial_state": copy.deepcopy(initial_state),
        "state": copy.deepcopy(initial_state),
        "pressure_plan": copy.deepcopy(
            dict(planning_topics.get("pressure_plan") or {})
        ),
        "projection_plan": _projection_plan(planning_topics),
        "pressure_statuses": _initial_pressure_statuses(planning_topics),
        "events": [],
        "last_tick": 0,
    }
    built["runtime_hash"] = _hash(built)
    return built


def _event_dict(event: CausalWorldEvent) -> dict[str, Any]:
    return event.model_dump(mode="python")


def _events(runtime: Mapping[str, Any]) -> tuple[CausalWorldEvent, ...]:
    return tuple(
        CausalWorldEvent.model_validate(row)
        for row in runtime.get("events") or ()
        if isinstance(row, Mapping)
    )


_DRIFT = "politics"  # the source of a tick's stability drift, which is reduced before its pressures are


def _stability_drift(state: Mapping[str, Any], targets: Mapping[str, float], tick: int) -> list[WorldStateDelta]:
    """Each governed region's ``political_stability`` a step of at most 1 toward its target (politics.md, section 9;
    Q-344: the causal runtime owns the dimension, politics only gives the target)."""
    cells = state.get("cells") if isinstance(state.get("cells"), Mapping) else {}
    deltas = []
    for region, target in sorted(targets.items()):
        cell = cells.get(region)
        if not isinstance(cell, Mapping) or str(cell.get("target_kind") or "") != "region":
            continue
        values = cell.get("values") if isinstance(cell.get("values"), Mapping) else {}
        before = float(values.get("political_stability", 60.0))
        step = max(-1.0, min(1.0, float(target) - before))
        if step:
            deltas.append(WorldStateDelta(
                delta_id=f"politics:stability:{tick}:{region}", tick=tick, target_id=region,
                dimension_id="political_stability", operation="increase" if step > 0 else "decrease",
                value=abs(step), source_kind=_DRIFT))
    return deltas


def advance_causal_runtime(
    runtime: Mapping[str, Any],
    *,
    tick: int,
    stability_targets: Mapping[str, float] | None = None,
) -> tuple[dict[str, Any], tuple[CausalWorldEvent, ...]]:
    """Advance one monotonic tick and emit a replayable aggregate event chain. ``stability_targets`` (a governed
    region's political target, politics.md section 9) draw its stability a step before the pressures tick."""

    current = copy.deepcopy(dict(runtime))
    existing = _events(current)
    aggregate_id = f"world:event:causal:{tick}:pressure_tick"
    existing_tick = tuple(event for event in existing if event.event_id == aggregate_id)
    if existing_tick:
        related = tuple(
            event
            for event in existing
            if event.event_id == aggregate_id or event.parent_event_id == aggregate_id
        )
        return current, related
    last_tick = int(current.get("last_tick") or 0)
    if tick <= last_tick:
        raise ValueError(f"causal_runtime_tick_not_monotonic:{tick}:{last_tick}")
    state = dict(current.get("state") or {})
    issues = validate_mutable_world_state(state)
    if issues:
        raise ValueError("invalid_causal_runtime_state:" + ",".join(issues))
    before_hash = str(state.get("state_hash") or causal_state_hash(state))
    drift = _stability_drift(state, stability_targets or {}, tick)
    if drift:
        state, _ = reduce_world_state(state, drift)
    statuses = {
        str(key): str(value)
        for key, value in dict(current.get("pressure_statuses") or {}).items()
    }
    next_state, pressure_result = apply_pressure_tick(
        dict(current.get("pressure_plan") or {}),
        state,
        tick=tick,
        pressure_statuses=statuses,
    )
    next_statuses = dict(statuses)
    for effect in pressure_result.effects:
        next_statuses[effect.pressure_id] = effect.status_after
    aggregate = CausalWorldEvent(
        event_id=aggregate_id,
        tick=tick,
        sequence=0,
        event_type="pressure_tick",
        deltas=(*drift, *pressure_result.deltas),
        before_state_hash=before_hash,
        after_state_hash=next_state["state_hash"],
        payload={
            "effects": [
                effect.model_dump(mode="python") for effect in pressure_result.effects
            ],
            "reduction": pressure_result.reduction.model_dump(mode="python"),
            "pressure_statuses_before": statuses,
            "pressure_statuses_after": next_statuses,
        },
    )
    emitted: list[CausalWorldEvent] = [aggregate]
    sequence = 1
    for effect in pressure_result.effects:
        if not effect.transitioned:
            continue
        event_type = ""
        if effect.status_after == "escalated":
            event_type = "pressure_escalated"
        elif effect.status_after == "resolved":
            event_type = "pressure_resolved"
        elif effect.status_after == "contained":
            event_type = "pressure_contained"
        elif effect.status_after == "active":
            event_type = "pressure_reactivated"
        if not event_type:
            continue
        emitted.append(
            CausalWorldEvent(
                event_id=(
                    f"world:event:causal:{tick}:{effect.pressure_id}:{event_type}"
                ),
                tick=tick,
                sequence=sequence,
                event_type=event_type,
                parent_event_id=aggregate_id,
                pressure_id=effect.pressure_id,
                before_state_hash=next_state["state_hash"],
                after_state_hash=next_state["state_hash"],
                payload={
                    "severity_before": effect.severity_before,
                    "severity_delta": effect.severity_delta,
                    "affected_delta_ids": list(effect.affected_delta_ids),
                    "status_before": effect.status_before,
                    "status_after": effect.status_after,
                },
            )
        )
        sequence += 1
    all_events = sorted(
        (*existing, *emitted),
        key=lambda event: (event.tick, event.sequence, event.event_id),
    )
    current["state"] = next_state
    current["pressure_statuses"] = next_statuses
    current["events"] = [_event_dict(event) for event in all_events]
    _keep_recent(current)
    current["last_tick"] = tick
    current["revision"] = int(current.get("revision") or 1) + 1
    current["runtime_hash"] = _hash(current)
    return current, tuple(emitted)


# The world's recent history kept in the campaign (F2): each pressure tick is a few kilobytes, and a campaign of a
# thousand turns kept them all. The state before the kept events is the runtime's ``initial_state``, rolled forward
# over the events let go, so the initial state and the events still replay to the current state.
MAX_KEPT_EVENTS = 12


def _keep_recent(current: dict[str, Any]) -> None:
    events = list(current.get("events") or ())
    if len(events) <= MAX_KEPT_EVENTS:
        return
    dropped, kept = events[:-MAX_KEPT_EVENTS], events[-MAX_KEPT_EVENTS:]
    try:
        rolled = replay_causal_events(dict(current.get("initial_state") or {}), dropped)
    except ValueError:
        return  # a history that does not replay is kept whole rather than cut where it breaks
    current["initial_state"] = rolled
    current["events"] = kept


def pull_levers(
    runtime: Mapping[str, Any],
    pulls: Mapping[str, float],
    *,
    cause: str,
) -> tuple[dict[str, Any], CausalWorldEvent | None]:
    """What the hero did to the world's pressures (RQ-5.4): each pressure's severity moved by its pull (negative
    eases it), as one replayable event at the runtime's current tick, after that tick's own events. The next pressure
    tick judges the statuses (a pressure eased below its resolution threshold resolves)."""

    current = copy.deepcopy(dict(runtime))
    moves = {str(key): float(value) for key, value in pulls.items() if float(value)}
    cells = dict(dict(current.get("state") or {}).get("cells") or {})
    moves = {key: value for key, value in moves.items() if key in cells}
    if not moves:
        return current, None
    existing = _events(current)
    tick = int(current.get("last_tick") or 0)
    at_tick = [event for event in existing if event.tick == tick]
    pulled = sum(1 for event in at_tick if event.event_type == "lever_pulled")
    event_id = f"world:event:causal:{tick}:lever:{pulled + 1}"
    sequence = max((event.sequence for event in at_tick), default=-1) + 1
    deltas = tuple(
        WorldStateDelta(
            delta_id=f"delta:lever:{tick}:{pulled + 1}:{pressure_id}",
            tick=tick,
            sequence=index,
            target_id=pressure_id,
            dimension_id="pressure_severity",
            operation="decrease" if value < 0 else "increase",
            value=abs(value),
            source_event_id=event_id,
            source_kind="lever_pulled",
        )
        for index, (pressure_id, value) in enumerate(sorted(moves.items()))
    )
    state = dict(current.get("state") or {})
    before_hash = str(state.get("state_hash") or causal_state_hash(state))
    next_state, _ = reduce_world_state(state, deltas)
    event = CausalWorldEvent(
        event_id=event_id,
        tick=tick,
        sequence=sequence,
        event_type="lever_pulled",
        deltas=deltas,
        before_state_hash=before_hash,
        after_state_hash=next_state["state_hash"],
        payload={"cause": cause, "pulls": dict(sorted(moves.items()))},
    )
    current["state"] = next_state
    current["events"] = [
        _event_dict(row)
        for row in sorted((*existing, event), key=lambda row: (row.tick, row.sequence, row.event_id))
    ]
    _keep_recent(current)
    current["revision"] = int(current.get("revision") or 1) + 1
    current["runtime_hash"] = _hash(current)
    return current, event


def replay_causal_events(
    initial_state: Mapping[str, Any],
    events: Sequence[CausalWorldEvent | Mapping[str, Any]],
) -> dict[str, Any]:
    """Rebuild state solely from aggregate event deltas and verify hash continuity."""

    state = copy.deepcopy(dict(initial_state))
    ordered = sorted(
        (
            event
            if isinstance(event, CausalWorldEvent)
            else CausalWorldEvent.model_validate(event)
            for event in events
        ),
        key=lambda event: (event.tick, event.sequence, event.event_id),
    )
    for event in ordered:
        if not event.deltas:
            continue
        current_hash = str(state.get("state_hash") or causal_state_hash(state))
        if event.before_state_hash and event.before_state_hash != current_hash:
            raise ValueError(f"causal_replay_before_hash_mismatch:{event.event_id}")
        # A tick draws the stability first and its pressures judge what that left: two reductions, here as there.
        for deltas in ([row for row in event.deltas if row.source_kind == _DRIFT],
                       [row for row in event.deltas if row.source_kind != _DRIFT]):
            if deltas:
                state, _ = reduce_world_state(state, deltas)
        if event.after_state_hash and event.after_state_hash != state["state_hash"]:
            raise ValueError(f"causal_replay_after_hash_mismatch:{event.event_id}")
    return state


# Installing and advancing the runtime write the simulation they are handed: on a turn that is the causal tick's working
# copy (``session/causal_turn_runtime.causal_tick``), whose changes the tick hands the reducer as ``WorldTicked``.
def initialize_causal_runtime(
    working: dict[str, Any],
    runtime_bootstrap: Mapping[str, Any],
) -> dict[str, Any]:
    installed = copy.deepcopy(dict(runtime_bootstrap))
    working["causal_world_runtime"] = installed
    return installed


def ensure_causal_runtime_installed(
    working: dict[str, Any],
) -> dict[str, Any]:
    runtime = working.get("causal_world_runtime")
    if isinstance(runtime, Mapping):
        return dict(runtime)
    campaign_bible = working.get("campaign_bible")
    if isinstance(campaign_bible, Mapping):
        manifest = campaign_bible.get("manifest")
        if isinstance(manifest, Mapping):
            bootstrap = manifest.get("causal_runtime_bootstrap")
            if isinstance(bootstrap, Mapping):
                return initialize_causal_runtime(working, bootstrap)
    raise ValueError("causal_world_runtime_not_installed")


def advance_installed_causal_runtime(
    working: dict[str, Any],
    *,
    tick: int,
    stability_targets: Mapping[str, float] | None = None,
) -> tuple[dict[str, Any], tuple[CausalWorldEvent, ...]]:
    runtime = ensure_causal_runtime_installed(working)
    next_runtime, emitted = advance_causal_runtime(runtime, tick=tick, stability_targets=stability_targets)
    working["causal_world_runtime"] = next_runtime
    for event in emitted:
        add_world_event(
            working,
            {
                "event_id": event.event_id,
                "kind": event.event_type,
                "title": event.event_type.replace("_", " ").title(),
                "summary": (
                    f"Causal world state advanced at tick {event.tick}."
                    if event.event_type == "pressure_tick"
                    else f"{event.pressure_id} changed status at tick {event.tick}."
                ),
                "tick": event.tick,
                "source": "deterministic_causal_runtime",
                "parent_event_id": event.parent_event_id,
                "pressure_id": event.pressure_id,
                "before_state_hash": event.before_state_hash,
                "after_state_hash": event.after_state_hash,
            },
        )
    return next_runtime, emitted


__all__ = [
    "CausalWorldEvent",
    "advance_causal_runtime",
    "advance_installed_causal_runtime",
    "bootstrap_causal_runtime",
    "ensure_causal_runtime_installed",
    "initialize_causal_runtime",
    "pull_levers",
    "MAX_KEPT_EVENTS",
    "replay_causal_events",
]
