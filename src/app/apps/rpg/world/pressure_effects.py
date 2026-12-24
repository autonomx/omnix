"""Deterministic runtime effects generated from World Forge pressure plans."""
from __future__ import annotations

from typing import Any, Mapping, cast

from pydantic import BaseModel, ConfigDict, Field

from .causal_reducer import (
    WorldStateDelta,
    WorldStateReductionReceipt,
    reduce_world_state,
)

_PRESSURE_STATUSES = frozenset({"active", "escalated", "contained", "resolved"})
# The world answers its own pressures (roadmap §7 Q-10): a rising pressure that escalates is contained for a while (it
# falls as a contained one does) and stirs again this far below its escalation threshold, so it keeps turning; the
# hero's levers push it as before.
_RISING = frozenset({"escalating", "volatile"})
WORLD_ANSWER_SPAN = 10.0
# What comes back once nothing presses on it any more, and how far (life-stories.md, Q-1008): trade finds its way again
# to where a region's trade starts when nothing says otherwise. Stability is politics' to draw (Q-344), and what people
# or stores a pressure cost a region doesn't return by itself.
COMES_BACK = {"trade_access": 50.0}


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


def _aim(pressure: Mapping[str, Any]) -> tuple[str, str]:
    """The region and the dimension a pressure bears on."""
    planned = pressure.get("next_tick_delta")
    row = planned if isinstance(planned, Mapping) else {}
    return str(row.get("target_id") or ""), str(row.get("dimension") or "")


def _recovery(pressure: Mapping[str, Any], cells: Mapping[str, Any], still_pressed: set[tuple[str, str]]) -> float:
    """How much of what a resolved pressure took comes back this hour: as much as it took in one, never past where the
    dimension comes back to, and nothing while another pressure bears on the same."""
    region, dimension = _aim(pressure)
    planned = dict(pressure.get("next_tick_delta") or {})
    if (dimension not in COMES_BACK or (region, dimension) in still_pressed
            or str(planned.get("operation") or "decrease") != "decrease"):
        return 0.0
    values = dict(dict(cells.get(region) or {}).get("values") or {})
    if dimension not in values:
        return 0.0
    return max(0.0, min(max(1.0, float(planned.get("value") or 0)), COMES_BACK[dimension] - float(values[dimension])))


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
    still_pressed = {_aim(row) for row in pressures
                     if _status_before(str(row["pressure_id"]), pressure_statuses) != "resolved"}
    for pressure_index, pressure in enumerate(pressures):
        pressure_id = str(pressure["pressure_id"])
        pressure_cell = dict(cells.get(pressure_id) or {})
        values = dict(pressure_cell.get("values") or {})
        severity_before = float(
            values.get("pressure_severity", pressure.get("severity", 0))
        )
        trend = str(pressure.get("trend") or "contained")
        status_before = _status_before(pressure_id, pressure_statuses)
        if status_before == "resolved":
            returned: tuple[str, ...] = ()
            if back := _recovery(pressure, cells, still_pressed):
                still_pressed.add(_aim(pressure))  # once an hour, however many pressures bore on it
                returned = (f"delta:pressure:{tick}:{pressure_id}:recovered",)
                deltas.append(
                    WorldStateDelta(
                        delta_id=returned[0],
                        tick=tick,
                        sequence=pressure_index * 10 + 1,
                        target_id=_aim(pressure)[0],
                        dimension_id=_aim(pressure)[1],
                        operation="increase",
                        value=back,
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

        planned = pressure.get("next_tick_delta")
        if (
            isinstance(planned, Mapping)
            and planned.get("target_id")
            and planned.get("dimension")
        ):
            region_delta_id = f"delta:pressure:{tick}:{pressure_id}:affected"
            base_value = float(planned.get("value") or 0)
            deltas.append(
                WorldStateDelta(
                    delta_id=region_delta_id,
                    tick=tick,
                    sequence=pressure_index * 10 + 1,
                    target_id=str(planned["target_id"]),
                    dimension_id=str(planned["dimension"]),
                    operation=str(planned.get("operation") or "decrease"),  # type: ignore[arg-type]
                    value=_region_change(moving, base_value, tick),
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
