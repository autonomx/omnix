"""A published world's pressures as the plan its campaign's world clock runs (RQ-4.2).

The causal runtime (``world.causal_runtime``) ticks a pressure plan every turn, but only campaigns
made by the campaign World Forge had one: a campaign launched from a published world started with
no clock. Launch now builds the plan from the world's own ``pressures`` section (RQ-2.0) or, when the
world has none, from what it does say: its lore's pressures (``pressure`` entities, as World Forge writes
them: the region each bears on, which of its dimensions and how hard it presses; eased by the quests that
name them and, on the roads, by felling the region's creatures), then, if creatures roam it, each region's
roads as a danger that grows unless the player fights them back (``defeat:<creature id>`` levers).
"""
from __future__ import annotations

from typing import Any, Mapping

from pydantic import ValidationError

from app.apps.rpg.rules.pressures import INTENSITIES, REGION_DIMENSIONS
from app.apps.rpg.rules.wording import listed
from app.apps.rpg.world.causal_runtime import bootstrap_causal_runtime

from .lore_sections import lore_entities, lore_location_rows, lore_rows
from .world_play_sections import PressureLever, WorldPressure, parse_play_sections
from app.apps.rpg.foundation.safe_values import clean_text

# The bestiary rates threat; the most dangerous creature sets how dangerous a region's roads start.
_THREAT_SEVERITY = {"low": 25.0, "minor": 25.0, "medium": 40.0, "moderate": 40.0, "high": 55.0, "severe": 55.0,
                    "extreme": 70.0, "boss": 70.0, "legendary": 70.0, "mythic": 70.0, "deadly": 70.0}
# How much one turn of a pressure moves the region dimension it bears on.
_REGION_EFFECT_PER_TICK = 1.0
# The dimension a lore pressure that names none bears on: the first whose words its own words have.
_DIMENSION_WORDS = (
    (("trade", "market", "merchant", "smuggl", "caravan", "price", "shortage", "supply", "road"), "trade_access"),
    (("food", "water", "harvest", "famine", "power", "fuel", "resource", "mine"), "resource_access"),
    (("plague", "sickness", "disease", "refugee", "population", "exodus", "death"), "population_index"),
)
QUEST_EASES = 15.0  # how far finishing a quest that names a lore pressure eases it
FELLED_EASES = 8.0  # how far each of a region's creatures felled eases a pressure on its roads
_LORE_SEVERITY = INTENSITIES["pressing"]  # a lore pressure that says not how hard it presses
_QUEST_LINKS = ("pressure_ids", "local_pressure_ids")


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    return [clean_text(item) for item in value or () if clean_text(item)] if isinstance(value, (list, tuple)) else []


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _dimension(entity: Mapping[str, Any]) -> str:
    chosen = clean_text(entity.get("region_dimension") or entity.get("dimension"))
    if chosen in REGION_DIMENSIONS:
        return chosen
    text = " ".join(clean_text(entity.get(key)) for key in ("name", "short_summary", "consequence")).casefold()
    return next((dimension for words, dimension in _DIMENSION_WORDS if any(word in text for word in words)),
                "political_stability")


def _regions_of(creature: Mapping[str, Any]) -> list[str]:
    """Where a creature roams: as its play row says (``regions``), else its lore; empty is everywhere."""
    return _texts(creature.get("regions")) or _texts(creature.get("region_ids"))


def _roaming(creatures: list[Any], region_id: str) -> list[Any]:
    """The creatures met on a region's roads: those that roam it or anywhere. A creature that keeps to its lair (a
    region's master, a unique one) makes no road dangerous."""
    return [row for row in creatures if not (row.get("unique") or clean_text(row.get("master_of")))
            and (not (regions := _regions_of(row)) or region_id in regions)]


def _quests(canon: Mapping[str, Any], entities: Any) -> list[dict[str, Any]]:
    """The world's quests, each with the pressures it eases: as its section row names them, and as its lore does (a
    world that writes its quests' steps keeps their links beside the lore)."""
    quests: dict[str, set[str]] = {}
    for row in [*(row for row in canon.get("quests") or () if isinstance(row, Mapping)),
                *(row for row in entities if clean_text(row.get("kind")).casefold() == "quest")]:
        eased = quests.setdefault(clean_text(row.get("id")), set())
        eased.update(pressure for link in _QUEST_LINKS for pressure in _texts(row.get(link)))
    return [{"id": quest_id, "eases": eases} for quest_id, eases in quests.items() if quest_id]


def lore_pressures(canon: Mapping[str, Any]) -> tuple[WorldPressure, ...]:
    """The world's own pressures as its lore writes them (``pressure`` entities): each in its region (as written,
    else its first place's, else the world's first), on its dimension, as hard as its intensity says, eased by every
    quest that names it and, where it bears on trade (the roads), by felling the creatures of its region."""
    entities = lore_entities(canon)
    regions = [clean_text(row.get("id")) for row in lore_rows(canon, "regions") if clean_text(row.get("id"))]
    places = {clean_text(row.get("id")): clean_text(row.get("region_id")) for row in lore_location_rows(canon, {})}
    quests = _quests(canon, entities)
    creatures = [row for row in lore_rows(canon, "bestiary") if clean_text(row.get("id"))]
    pressures = []
    for entity in entities:
        if clean_text(entity.get("kind")).casefold() != "pressure":
            continue
        pressure_id = clean_text(entity.get("id"))
        region_id = clean_text(entity.get("region_id"))
        if region_id not in regions:
            region_id = next((places[place] for place in _texts(entity.get("place_ids")) if places.get(place)), "")
        region_id = region_id or (regions[0] if regions else "")
        if not region_id:
            continue
        dimension = _dimension(entity)
        levers = [{"action": f"quest:{quest['id']}", "effect": "lower", "amount": QUEST_EASES}
                  for quest in quests if pressure_id in quest["eases"] and " " not in quest["id"]]
        if dimension == "trade_access":
            levers += [{"action": f"defeat:{clean_text(row.get('id'))}", "effect": "lower", "amount": FELLED_EASES}
                       for row in creatures if region_id in _regions_of(row)]
        try:
            pressures.append(WorldPressure(
                pressure_id=pressure_id, name=_short(clean_text(entity.get("name")) or pressure_id, 120),
                description=_short(clean_text(entity.get("short_summary") or entity.get("description")), 600),
                region_id=region_id, dimension=dimension,  # type: ignore[arg-type]
                severity=INTENSITIES.get(clean_text(entity.get("intensity")).casefold(), _LORE_SEVERITY),
                levers=tuple(levers),  # type: ignore[arg-type]
            ))
        except ValidationError:
            continue
    return tuple(pressures)


def world_pressures(canon: Mapping[str, Any]) -> tuple[WorldPressure, ...]:
    """The pressures a world without a ``pressures`` section plays: its lore's, then its roads' danger."""
    return lore_pressures(canon) + derived_pressures(canon)


def derived_pressures(canon: Mapping[str, Any]) -> tuple[WorldPressure, ...]:
    """Road danger in every region that creatures roam, as grave as the most dangerous of them, and eased by felling
    them; nothing where none do."""
    known = [row for row in lore_rows(canon, "bestiary") if clean_text(row.get("id"))]
    pressures = []
    for region in lore_rows(canon, "regions"):
        region_id, name = clean_text(region.get("id")), clean_text(region.get("name"))
        creatures = _roaming(known, region_id)
        if not region_id or not creatures:
            continue
        severity = max(_THREAT_SEVERITY.get(clean_text(row.get("threat")).casefold(), 40.0) for row in creatures)
        names = listed([clean_text(row.get("name")) or clean_text(row.get("id")) for row in creatures[:3]])
        pressures.append(
            WorldPressure(
                pressure_id=f"pressure:roads:{region_id.split(':', 1)[-1]}",
                name=f"Danger on the roads of {name or region_id}",
                description=f"Travellers fall prey to {names}; trade suffers while the roads go unchecked.",
                region_id=region_id,
                dimension="trade_access",
                severity=severity,
                trend="volatile",
                levers=tuple(
                    PressureLever(action=f"defeat:{clean_text(row.get('id'))}", effect="lower", amount=8.0)
                    for row in creatures
                ),
            )
        )
    return tuple(pressures)


def pressure_planning(canon: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
    """The planning topics the causal runtime bootstraps from, and whether they are ``authored`` or ``derived``."""
    authored = parse_play_sections(canon)[0].pressures
    pressures = authored or world_pressures(canon)
    regions: dict[str, dict[str, float]] = {}
    plan = []
    for pressure in pressures:
        regions.setdefault(pressure.region_id, {})[pressure.dimension] = max(0.0, 100.0 - pressure.severity)
        plan.append(
            {
                "pressure_id": pressure.pressure_id,
                "name": pressure.name,
                "summary": pressure.description,
                "severity": pressure.severity,
                "trend": pressure.trend,
                "escalation_threshold": pressure.escalation_threshold,
                "resolution_threshold": pressure.resolution_threshold,
                "next_tick_delta": {
                    "target_id": pressure.region_id,
                    "dimension": pressure.dimension,
                    "operation": "decrease",
                    "value": _REGION_EFFECT_PER_TICK,
                },
                "levers": [lever.model_dump() for lever in pressure.levers],
            }
        )
    planning = {
        "present_day_state": {"state": regions},
        "pressure_plan": {"pressures": plan},
    }
    return planning, "authored" if authored else "derived"


def published_causal_runtime(canon: Mapping[str, Any]) -> dict[str, Any]:
    """The world clock a new campaign starts with; empty when the world has neither pressures nor creatures."""
    planning, source = pressure_planning(canon)
    if not planning["pressure_plan"]["pressures"]:
        return {}
    del source  # the world model's authorship records whether pressures were authored or derived
    return bootstrap_causal_runtime(planning)


__all__ = ["derived_pressures", "lore_pressures", "pressure_planning", "published_causal_runtime", "world_pressures"]
