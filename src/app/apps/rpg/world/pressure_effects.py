"""Deterministic runtime effects generated from World Forge pressure plans."""
from __future__ import annotations

from typing import Any, Mapping, cast

from pydantic import BaseModel, ConfigDict, Field

from .causal_reducer import (
    WorldStateDelta,
    WorldStateReductionReceipt,
    reduce_world_state,
)
from .causal_state import mutable_dimension_registry

_PRESSURE_STATUSES = frozenset({"active", "escalated", "contained", "resolved"})
# The world answers its own pressures (roadmap §7 Q-10): a rising pressure that escalates is contained for a while (it
# falls as a contained one does) and stirs again this far below its escalation threshold, so it keeps turning; the
# hero's levers push it as before.
_RISING = frozenset({"escalating", "volatile"})
WORLD_ANSWER_SPAN = 10.0
# A region's measure a pressure lowers settles where the pressure presses it, at 100 less its severity (as a world
# starts it), and comes back as the pressure eases, to its normal at most (the dimension's default) and this much an
# hour. Without the first it would fall to nothing within days whatever the pressure, and stay there. A pressure that is
# resolved holds nothing down: what it took comes back as fast as it went (life-stories.md, Q-1008), unless another
# pressure still holds the same measure there.
REGION_RECOVERS = 1.0


class PressureEffectRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pressure_id: str = Field(min_length=1)
    tick: int = Field(ge=0)
    trend: str
    severity_before: float
    severity_delta: float
    affected_delta_ids: tuple[str, ...]
    status_before: str = "active"
    status_after: str = "active"
    transitioned: bool = False
    escalated: bool
    resolved: bool


class PressureTickResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = "rpg_pressure_tick_result_v1"
    tick: int = Field(ge=0)
    deltas: tuple[WorldStateDelta, ...]
    effects: tuple[PressureEffectRecord, ...]
    reduction: WorldStateReductionReceipt


def _severity_change(trend: str, tick: int) -> float:
    if trend == "escalating":
        return 3.0
    if trend == "contained":
        return -2.0
    if trend == "volatile":
        return 2.0 if tick % 2 else -1.0
    return 0.0


def _region_change(trend: str, base_value: float, tick: int) -> float:
    if trend == "escalating":
        return max(1.0, base_value)
    if trend == "contained":
        return max(0.0, base_value / 2.0)
    if trend == "volatile":
        return max(1.0, base_value + (1.0 if tick % 2 else 0.0))
    return max(0.0, base_value)


def _region_steps(pressures: list[dict[str, Any]], cells: Mapping[str, Any],
                  statuses: Mapping[str, str] | None) -> tuple[Any, Any]:
    """How each pressure that lowers a region's measure moves it this hour. Every such pressure wears the measure down
    until it stands at 100 less its severity and no further; the worst of them lets it back up to there as it eases.
    ``(step(pressure, cap) -> signed value or None, severity(pressure))``; ``None``: the pressure lowers no measure."""
    specs = {spec.dimension_id: spec for spec in mutable_dimension_registry()}

    def severity(pressure: Mapping[str, Any]) -> float:
        values = dict(dict(cells.get(str(pressure["pressure_id"])) or {}).get("values") or {})
        return float(values.get("pressure_severity", pressure.get("severity", 0)))

    def lowers(pressure: Mapping[str, Any]) -> tuple[str, str] | None:
        planned = pressure.get("next_tick_delta")
        if not isinstance(planned, Mapping) or str(planned.get("operation") or "decrease") != "decrease":
            return None
        key = str(planned.get("target_id") or ""), str(planned.get("dimension") or "")
        return key if key[1] in specs and specs[key[1]].target_kind == "region" and key[0] in cells else None

    def holds(pressure: Mapping[str, Any]) -> float:
        """How far down it holds what it lowers: its severity, and once resolved, not at all."""
        return 0.0 if _status_before(str(pressure["pressure_id"]), statuses) == "resolved" else severity(pressure)

    worst: dict[tuple[str, str], tuple[float, str]] = {}
    standing: dict[tuple[str, str], float] = {}
    for pressure in pressures:
        if key := lowers(pressure):
            worst[key] = max(worst.get(key, (-1.0, "")), (holds(pressure), str(pressure["pressure_id"])))
            values = dict(dict(cells[key[0]]).get("values") or {})
            standing[key] = float(values.get(key[1], specs[key[1]].default))

    def step(pressure: Mapping[str, Any], cap: float, back_by: float = REGION_RECOVERS) -> float | None:
        key = lowers(pressure)
        if key is None:
            return None
        gap = 100.0 - holds(pressure) - standing[key]
        if gap > 0:  # it presses no further; the worst trouble alone says how far the measure comes back
            back = min(gap, specs[key[1]].default - standing[key])
            gap = max(0.0, back) if worst[key][1] == str(pressure["pressure_id"]) else 0.0
        moved = max(-cap, min(back_by, gap))
        standing[key] += moved
        return moved

    return step, severity


def _status_before(
    pressure_id: str,
    pressure_statuses: Mapping[str, str] | None,
) -> str:
    status = str(dict(pressure_statuses or {}).get(pressure_id) or "active")
    return status if status in _PRESSURE_STATUSES else "active"


def _status_after(
    status_before: str,
    *,
    trend: str,
    projected: float,
    escalation_threshold: float,
    resolution_threshold: float,
) -> str:
    if status_before == "resolved":
        return "resolved"
    if projected <= resolution_threshold:
        return "resolved"
    if projected >= escalation_threshold:
        return "escalated"
    if trend == "contained":
        return "contained"
    return "active"


def _answered_status(projected: float, *, escalation_threshold: float, resolution_threshold: float) -> str:
    """A rising pressure the world is answering: held in check until it has fallen ``WORLD_ANSWER_SPAN`` below its
    escalation threshold, then active again (it stirs); resolved if it falls that far."""
    if projected <= resolution_threshold:
        return "resolved"
    if projected <= escalation_threshold - WORLD_ANSWER_SPAN:
        return "active"
    return "contained"


def pressure_deltas_for_tick(
    pressure_plan: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    tick: int,
    pressure_statuses: Mapping[str, str] | None = None,
) -> tuple[tuple[WorldStateDelta, ...], tuple[PressureEffectRecord, ...]]:
    cells = dict(state.get("cells") or {})
    deltas: list[WorldStateDelta] = []
    effects: list[PressureEffectRecord] = []
    pressures = sorted(
        (
            dict(row)
            for row in pressure_plan.get("pressures") or ()
            if isinstance(row, Mapping) and str(row.get("pressure_id") or "")
        ),
        key=lambda row: str(row["pressure_id"]),
    )
    region_step, severity_of = _region_steps(pressures, cells, pressure_statuses)
    for pressure_index, pressure in enumerate(pressures):
        pressure_id = str(pressure["pressure_id"])
        severity_before = severity_of(pressure)
        trend = str(pressure.get("trend") or "contained")
        status_before = _status_before(pressure_id, pressure_statuses)
        planned = pressure.get("next_tick_delta")
        if status_before == "resolved":
            returned: tuple[str, ...] = ()
            taken = float(planned.get("value") or 0) if isinstance(planned, Mapping) else 0.0
            freed = region_step(pressure, 0.0, max(REGION_RECOVERS, taken))  # its trouble is over: what it wore down comes back
            if freed and isinstance(planned, Mapping):
                returned = (f"delta:pressure:{tick}:{pressure_id}:recovered",)
                deltas.append(
                    WorldStateDelta(
                        delta_id=returned[0],
                        tick=tick,
                        sequence=pressure_index * 10 + 1,
                        target_id=str(planned["target_id"]),
                        dimension_id=str(planned["dimension"]),
                        operation="increase",
                        value=freed,
                        source_event_id=f"event:pressure:{tick}:{pressure_id}",
                        source_kind="pressure_tick",
                    )
                )
            effects.append(
                PressureEffectRecord(
                    pressure_id=pressure_id,
                    tick=tick,
                    trend=trend,
                    severity_before=severity_before,
                    severity_delta=0.0,
                    affected_delta_ids=returned,
                    status_before="resolved",
                    status_after="resolved",
                    transitioned=False,
                    escalated=False,
                    resolved=False,
                )
            )
            continue

        answering = status_before in {"escalated", "contained"} and trend in _RISING
        moving = "contained" if answering else trend  # how it moves this hour: as the world answers it, or its own way
        severity_delta = _severity_change(moving, tick)
        effect_delta_ids: list[str] = []
        severity_delta_id = f"delta:pressure:{tick}:{pressure_id}:severity"
        deltas.append(
            WorldStateDelta(
                delta_id=severity_delta_id,
                tick=tick,
                sequence=pressure_index * 10,
                target_id=pressure_id,
                dimension_id="pressure_severity",
                operation="increase",
                value=severity_delta,
                source_event_id=f"event:pressure:{tick}:{pressure_id}",
                source_kind="pressure_tick",
            )
        )
        effect_delta_ids.append(severity_delta_id)

        if (
            isinstance(planned, Mapping)
            and planned.get("target_id")
            and planned.get("dimension")
        ):
            region_delta_id = f"delta:pressure:{tick}:{pressure_id}:affected"
            change = _region_change(moving, float(planned.get("value") or 0), tick)
            step = region_step(pressure, change)
            operation = str(planned.get("operation") or "decrease")
            if step is not None:
                operation, change = ("increase", step) if step > 0 else ("decrease", abs(step))  # never -0.0, which a patch takes for 0.0
            deltas.append(
                WorldStateDelta(
                    delta_id=region_delta_id,
                    tick=tick,
                    sequence=pressure_index * 10 + 1,
                    target_id=str(planned["target_id"]),
                    dimension_id=str(planned["dimension"]),
                    operation=operation,  # type: ignore[arg-type]
                    value=change,
                    source_event_id=f"event:pressure:{tick}:{pressure_id}",
                    source_kind="pressure_tick",
                )
            )
            effect_delta_ids.append(region_delta_id)

        projected = max(0.0, min(100.0, severity_before + severity_delta))
        escalation_threshold = float(
            cast(Any, pressure.get("escalation_threshold"))
            if pressure.get("escalation_threshold") is not None
            else 101
        )
        resolution_threshold = float(
            cast(Any, pressure.get("resolution_threshold"))
            if pressure.get("resolution_threshold") is not None
            else -1
        )
        if answering:
            status_after = _answered_status(projected, escalation_threshold=escalation_threshold,
                                            resolution_threshold=resolution_threshold)
        else:
            status_after = _status_after(
                status_before,
                trend=trend,
                projected=projected,
                escalation_threshold=escalation_threshold,
                resolution_threshold=resolution_threshold,
            )
        transitioned = status_after != status_before
        effects.append(
            PressureEffectRecord(
                pressure_id=pressure_id,
                tick=tick,
                trend=trend,
                severity_before=severity_before,
                severity_delta=severity_delta,
                affected_delta_ids=tuple(effect_delta_ids),
                status_before=status_before,
                status_after=status_after,
                transitioned=transitioned,
                escalated=transitioned and status_after == "escalated",
                resolved=transitioned and status_after == "resolved",
            )
        )
    return tuple(deltas), tuple(effects)


def apply_pressure_tick(
    pressure_plan: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    tick: int,
    pressure_statuses: Mapping[str, str] | None = None,
) -> tuple[dict[str, Any], PressureTickResult]:
    deltas, effects = pressure_deltas_for_tick(
        pressure_plan,
        state,
        tick=tick,
        pressure_statuses=pressure_statuses,
    )
    next_state, receipt = reduce_world_state(state, deltas)
    return next_state, PressureTickResult(
        tick=tick,
        deltas=deltas,
        effects=effects,
        reduction=receipt,
    )


__all__ = [
    "PressureEffectRecord",
    "PressureTickResult",
    "apply_pressure_tick",
    "pressure_deltas_for_tick",
]
