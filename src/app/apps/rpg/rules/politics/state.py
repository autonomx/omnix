"""The ``politics`` section's parts, named once (politics.md, section 22). Readers only: every part is {} or []
where a campaign keeps no politics, and a world without politics reads exactly as it did before politics.

The section::

    {"polities":      {polity id: {kit, form, name, origin, ground, claims, seat, offices, blocs, legitimacy, ...}},
     "authority":     {scope id: {sovereign, law, market, customs, occupier, resistance, since}},
     "watch_overlay": {location id: a watch row, or None where the authored row is suppressed},
     "policies":      {scope id: {policy: value}},
     "allegiance":    {settlement id: -100..100},
     "vassalages", "relations", "wars", "forces", "sieges", "captives", "obligations", "decisions",
     "petitions", "hero", "last_day"}
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l
from app.apps.rpg.foundation.state import access as _sections

POLITIES = "polities"
AUTHORITY = "authority"
WATCH_OVERLAY = "watch_overlay"
POLICIES = "policies"
ALLEGIANCE = "allegiance"
VASSALAGES = "vassalages"
RELATIONS = "relations"
WARS = "wars"
FORCES = "forces"
SIEGES = "sieges"
CAPTIVES = "captives"
OBLIGATIONS = "obligations"
DECISIONS = "decisions"
PETITIONS = "petitions"
HERO = "hero"
LAST_DAY = "last_day"
OFFERS = "offers"  # offers between polities awaiting the receiver's sitting (section 15)
PARTS = (POLITIES, AUTHORITY, WATCH_OVERLAY, POLICIES, ALLEGIANCE, VASSALAGES, RELATIONS, WARS, FORCES, SIEGES,
         CAPTIVES, OBLIGATIONS, DECISIONS, PETITIONS, HERO, LAST_DAY, OFFERS)


def section(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.politics_of(simulation))


def part(simulation: Mapping[str, Any], name: str) -> dict[str, Any]:
    return _d(section(simulation).get(name))


def polities(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return part(simulation, POLITIES)


def polity(simulation: Mapping[str, Any], polity_id: str) -> dict[str, Any]:
    return _d(polities(simulation).get(polity_id))


def authority(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return part(simulation, AUTHORITY)


def watch_overlay(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Occupiers' watch rows by location; a location mapped to None has its authored rows suppressed."""
    return _d(section(simulation).get(WATCH_OVERLAY))


def policies(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return part(simulation, POLICIES)


def ground_of(row: Mapping[str, Any]) -> list[str]:
    return [str(scope) for scope in _l(row.get("ground")) if scope]


def has_politics(simulation: Mapping[str, Any]) -> bool:
    return bool(section(simulation))


def acting(office: Mapping[str, Any]) -> str:
    """Who acts for the office: its regent while a minor heir holds it (family.md, section 10), else its holder."""
    return str(office.get("regent") or "") or str(office.get("holder") or "")


__all__ = ["ALLEGIANCE", "AUTHORITY", "CAPTIVES", "DECISIONS", "FORCES", "HERO", "LAST_DAY", "OBLIGATIONS", "PARTS",
           "PETITIONS", "POLICIES", "POLITIES", "RELATIONS", "SIEGES", "VASSALAGES", "WARS", "WATCH_OVERLAY",
           "acting", "authority", "ground_of", "has_politics", "part", "policies", "polities", "polity", "section",
           "watch_overlay"]
