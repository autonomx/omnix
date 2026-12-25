"""Version 47 (docs/rpg/design/weather-and-seasons.md, 2.2 and 3): the regions' skies.

The environment kept one weather front, its recent-condition memory and a short history for the whole campaign. A
version 47 environment keeps a sky per region instead (``environment.skies``), each a continuous timeline from an
anchor. Every region is anchored at the minute this upgrade runs (``weather_since``): the environment's own region
takes its stored front, cut at that minute so it lasts only what remained of it, with the stored memory taken as true
there (the front's past half is not counted twice). Other regions draw their front 0 there when first needed.
History before the anchor is outside the timeline. The provisions stalls gain the tent they sell from this version
(``shelter`` at camp, 2.3).
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.environment import timeline
from app.apps.rpg.rules.environment.climates import DEFAULT_CLIMATE_PROFILE_ID

DEFAULT_REGION_ID = "starting_region"
_RETIRED = ("active_events", "recent_conditions", "event_history", "event_history_limit")


def upgrade_weather_skies(document: dict[str, Any]) -> dict[str, Any]:
    """The simulation's environment, and the play screen's copy of it, as version 47 keeps them."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and isinstance(simulation.get("environment"), dict):
        simulation["environment"] = skies_from(simulation["environment"])
    state = document.get("state")
    world = state.get("world") if isinstance(state, dict) else None
    if isinstance(world, dict) and isinstance(world.get("environment"), dict):
        kept = simulation.get("environment") if isinstance(simulation, dict) else None
        # the play screen's copy is the simulation's, as every tick leaves it (``reducer``'s ``WorldTicked``)
        world["environment"] = dict(kept) if isinstance(kept, dict) else skies_from(world["environment"])
    model = _sections.world_model_of(simulation) if isinstance(simulation, dict) else None
    if isinstance(model, dict) and isinstance(model.get("offers"), dict):
        model["offers"] = _with_tents(model)
    return document


def _with_tents(model: dict[str, Any]) -> dict[str, Any]:
    """Every provisions stall's offers with the tent the stalls sell from version 47 (``rules/economy/staples``)."""
    from app.apps.rpg.rules.economy.staples import stall_offers
    from app.apps.rpg.rules.economy_figures import is_stall

    offers = dict(model["offers"])
    for provider_id, rows in offers.items():
        if not is_stall(str(provider_id)) or not isinstance(rows, list):
            continue
        if any(isinstance(row, dict) and row.get("offer_key") == "tent" for row in rows):
            continue
        offers[provider_id] = [*rows, *(row for row in stall_offers(model, str(provider_id))
                                        if row["offer_key"] == "tent")]
    return offers


def skies_from(environment: dict[str, Any]) -> dict[str, Any]:
    """One environment in its version 47 shape; one already there is returned as it is."""
    if isinstance(environment.get("skies"), dict):
        return environment
    minute = _whole(environment.get("absolute_minutes"))
    region = str(environment.get("region_id") or DEFAULT_REGION_ID)
    climate = str(environment.get("climate_profile_id") or DEFAULT_CLIMATE_PROFILE_ID)
    seed = _whole(environment.get("environment_seed"))
    calendar = environment.get("calendar") if isinstance(environment.get("calendar"), dict) else {}
    memory = environment.get("recent_conditions") if isinstance(environment.get("recent_conditions"), dict) else {}
    events = environment.get("active_events") if isinstance(environment.get("active_events"), list) else []
    front = next((event for event in events if isinstance(event, dict) and event.get("type") == "weather"), None)
    if front is not None:
        anchor = timeline.point(index=0, condition=str(front.get("condition") or "clear"),
                                intensity=str(front.get("intensity") or "light"), start=minute,
                                end=minute + max(10, _whole(front.get("remaining_minutes"))), memory=memory)
    else:
        anchor = timeline.anchored(seed=seed, region=region, climate=climate, calendar=calendar, minute=minute,
                                   memory=memory)
    upgraded = {key: value for key, value in environment.items() if key not in _RETIRED}
    others = [event for event in events if isinstance(event, dict) and event.get("type") != "weather"]
    if others:
        upgraded["active_events"] = others
    upgraded.update({"environment_version": 2, "weather_since": minute,
                     "skies": {region: {"anchor": anchor, "checkpoint": dict(anchor), "climate_profile_id": climate}}})
    return upgraded


def _whole(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


__all__ = ["skies_from", "upgrade_weather_skies"]
