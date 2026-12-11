"""A broker's perks (guilds-and-fixers.md, section 12): a closed list, each held by a member at its grade and above.

- ``discount``: a named shop sells to members for less, at most 20%, out of the shop holder's own price
  (``economy.trade.discount_of`` adds it beside trust and a haggle).
- ``access``: the broker's restricted places let members in (``crime.places.let_in``).
- ``intel``: a job's notice says what scouting would learn: the creatures and their strength (``board_view``).

Pure reads: a perk changes no state, only what a price, a door or a notice reads.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.brokers import ladder as L
from app.apps.rpg.rules.brokers import world as W

MOST_DISCOUNT = 20


def held(simulation: Mapping[str, Any], row: Mapping[str, Any], kind: str) -> list[dict[str, Any]]:
    """The broker's perks of ``kind`` the hero holds now: a member at the perk's grade or above."""
    index = L.hero_index(simulation, row)
    if index < 0:
        return []
    return [perk for perk in map(_d, _l(row.get("perks")))
            if _s(perk.get("kind")) == kind and 0 <= L.index_of(row, _s(perk.get("grade"))) <= index]


def discount(simulation: Mapping[str, Any], provider_id: str) -> tuple[int, str]:
    """The best discount a broker's perk gives at ``provider_id``, in percent (at most 20), and the broker's name."""
    best, why = 0, ""
    for row in W.brokers(simulation):
        for perk in held(simulation, row, "discount"):
            percent = min(MOST_DISCOUNT, max(0, int(perk.get("percent") or 0)))
            if _s(perk.get("shop_id")) == provider_id and percent > best:
                best, why = percent, W.name(row)
    return best, why


def admits(simulation: Mapping[str, Any], place_id: str) -> str:
    """The broker whose ``access`` perk lets the hero into ``place_id`` ("" when none)."""
    for row in W.brokers(simulation):
        for perk in held(simulation, row, "access"):
            if place_id in {_s(place) for place in _l(perk.get("location_ids"))}:
                return _s(row.get("id"))
    return ""


def _creatures(opportunity: Mapping[str, Any], row: Mapping[str, Any]) -> list[tuple[str, int]]:
    facts = _d(opportunity.get("facts"))
    source = _s(opportunity.get("source"))
    if source == "master":
        return [(_s(facts.get("creature_id")), 1)]
    if source == "pressure":
        return [(_s(facts.get("creature_id")), int(facts.get("count") or 1))]
    if source == "authored":
        template = next((_d(job) for job in _l(row.get("jobs")) if _s(_d(job).get("id")) == _s(facts.get("template"))),
                        {})
        return [(_s(_d(condition).get("subject")), int(_d(condition).get("count") or 1))
                for condition in _l(template.get("conditions"))
                if _s(_d(condition).get("kind")) == "defeat" and _s(_d(condition).get("subject"))]
    return []


def intel(simulation: Mapping[str, Any], row: Mapping[str, Any], opportunity: Mapping[str, Any]) -> str:
    """What scouting would learn of a job, told on its notice to a member holding ``intel`` ("" otherwise): the
    creatures it means, how many and how strong."""
    if not held(simulation, row, "intel"):
        return ""
    from app.apps.rpg.rules.brokers.opportunities import creature_level
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

    told = []
    for creature_id, count in _creatures(opportunity, row):
        creature = _d(campaign_creature_definition(simulation, creature_id))
        if not creature:
            continue
        name = _s(creature.get("name")) or creature_id
        told.append(f"{count} × {name}, level {creature_level(simulation, creature_id)}" if count > 1
                    else f"{name}, level {creature_level(simulation, creature_id)}")
    return f"Scouting says: {'; '.join(told)}." if told else ""


__all__ = ["MOST_DISCOUNT", "admits", "discount", "held", "intel"]
