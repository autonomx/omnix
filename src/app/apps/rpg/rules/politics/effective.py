"""The laws as they hold today: ``effective_laws`` over the economy's derived profile (politics.md, section 8). Pure.

The economy never reads the world's law rows at run time: they were derived once into the stored profile, whose
``laws`` list and each settlement's ``tax_k``, ``faction`` and ``guards`` are what every reader reads. So the
overlay goes on those fields, and the stored profile is never re-derived or rewritten:

- **Rates** (tax, customs) replace the field, by steps over the derived rate.
- **Guards** don't follow the tax: ``guards`` moves only by the sovereign's ``guards`` policy (up by half, down by
  half), paid by the town.
- **Bans, monopolies, export bans, embargoes and licences** made at run time are laws rows added to the list, so they
  act only where the economy checks a law (a sale, a caravan); derived goods lists and holders never change.
- **``faction``** is replaced only where a market authority was explicitly set; else it keeps its derived value.

A policy held over a region holds in its settlements, and one held over a settlement overrides it (section 4).
With no policies and no market authority set, the model comes back as it was (the same object).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import state as S

TAX_STEPS = {"none": 0, "light": 500, "usual": 1000, "heavy": 1500, "crushing": 2000}  # thousandths of the derived
GUARD_STEPS = ("down", "usual", "up")
RULE_POLICIES = ("ban", "monopoly", "export_ban", "embargo")  # rows added to the laws list


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


@dataclass(frozen=True)
class EffectiveLaws:
    """The fields of the profile the economy reads, as they hold today."""

    laws: list[dict[str, Any]] = field(default_factory=list)
    settlements: dict[str, dict[str, Any]] = field(default_factory=dict)  # {sid: {tax_k, faction, guards}}


def _nearest(simulation: Mapping[str, Any], place: str, policy: str) -> Any:
    table = S.policies(simulation)
    for scope in A.chain(simulation, place):
        row = _d(table.get(scope))
        if policy in row:
            return row[policy]
    return None


def _stepped(base: int, step: Any, *, floor_base: int) -> int:
    factor = TAX_STEPS.get(_s(step))
    if factor is None:
        return base
    return min(F.LAW_RATE_MOST_K, F.half_up((base or floor_base) * factor, F.K))


def _guards(derived: int, step: Any) -> int:
    if _s(step) == "up":
        return derived + (derived + 1) // 2
    if _s(step) == "down":
        return derived // 2
    return derived


def _rule_rows(scope: str, scope_kind: str, policy: str, values: Any) -> list[dict[str, Any]]:
    out = []
    for item in _l(values):
        row = _d(item) if isinstance(item, Mapping) else {"faction": _s(item)} if policy == "embargo" else {}
        named = _s(row.get("definition")) or _s(row.get("group")) or _s(row.get("faction"))
        if not named:
            continue
        law = {"kind": policy, "place": scope if scope_kind == "place" else "",
               "region": scope if scope_kind == "region" else "",
               **{key: _s(row.get(key)) for key in ("group", "definition", "faction", "holder") if _s(row.get(key))}}
        if policy == "monopoly" and not (law["place"] and law.get("holder")):
            continue
        law["id"] = f"law:politics:{policy}:{scope}:{named}"
        out.append(law)
    return out


def effective_laws(simulation: Mapping[str, Any], model: Mapping[str, Any]) -> EffectiveLaws:
    places = _d(model.get("settlements"))
    regions = {_s(_d(row).get("region")) for row in places.values()} - {""}
    table = S.policies(simulation)
    laws = [dict(_d(row)) for row in _l(model.get("laws"))]
    customs_steps = {region: _d(table.get(region)).get("customs") for region in regions
                     if "customs" in _d(table.get(region))}
    for row in laws:
        if _s(row.get("kind")) == "customs" and _s(row.get("region")) in customs_steps:
            row["rate_k"] = _stepped(_int(row.get("rate_k")), customs_steps[_s(row.get("region"))],
                                     floor_base=F.MARKET_TAX_K)
    for scope, row in sorted(table.items()):
        kind = "place" if scope in places else "region" if scope in regions else ""
        if not kind:
            continue
        for policy in RULE_POLICIES:
            laws += _rule_rows(scope, kind, policy, _d(row).get(policy))
        price = _int(_d(row).get("licence"))
        if kind == "place" and price > 0:
            laws = [law for law in laws if not (_s(law.get("kind")) == "licence" and _s(law.get("place")) == scope)]
            laws.append({"id": f"law:politics:licence:{scope}", "kind": "licence", "place": scope, "region": "",
                         "price": price})
    settlements: dict[str, dict[str, Any]] = {}
    for sid, place in sorted(places.items()):
        place = _d(place)
        tax = _nearest(simulation, sid, "tax")
        guards = _nearest(simulation, sid, "guards")
        market = A.market_authority_set(simulation, sid)
        settlements[sid] = {
            "tax_k": _int(place.get("tax_k")) if tax is None else _stepped(_int(place.get("tax_k")), tax,
                                                                           floor_base=F.MARKET_TAX_K),
            "faction": market or _s(place.get("faction")),
            "guards": _int(place.get("guards")) if guards is None else _guards(_int(place.get("guards")), guards),
        }
    return EffectiveLaws(laws=sorted(laws, key=lambda row: _s(row.get("id"))), settlements=settlements)


def watch_policy(simulation: Mapping[str, Any], places: list[str]) -> dict[str, Any]:
    """The law authority's policies over a law's places (section 8: strictness and curfew aren't laws of the market):
    ``strictness`` "up" or "down" where any of them holds one (up first), and the places under a ``curfew``."""
    steps = {_s(_nearest(simulation, place, "strictness")) for place in places}
    return {"strictness": "up" if "up" in steps else "down" if "down" in steps else "",
            "curfew": sorted(place for place in places if _nearest(simulation, place, "curfew") is True)}


def curfew_at(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether a curfew holds at the place (crackdown, section 8)."""
    return bool(S.policies(simulation)) and _nearest(simulation, place, "curfew") is True


def quarantined(simulation: Mapping[str, Any], day: int | None = None) -> frozenset[str]:
    """The settlements shut on ``day`` (today by default): a decree there and an outbreak it was made for still open
    (disease-and-medicine.md, section 7). A decree ends with its outbreaks by itself; one that begins later needs
    its own. Sickness turned Off leaves a decree standing until its outbreak's end."""
    decreed = {sid: row["quarantine"] for sid, row in S.policies(simulation).items()
               if _int(_d(row).get("quarantine")) > 0}
    if not decreed:
        return frozenset()
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.health import outbreaks

    today = routines.clock(simulation) // (24 * 60) if day is None else day
    return frozenset(_s(row.get("settlement")) for row in outbreaks.running(simulation, today).values()
                     if _int(row.get("begins")) <= decreed.get(_s(row.get("settlement")), -1))


def quarantine_at(simulation: Mapping[str, Any], place: str, day: int | None = None) -> bool:
    """Whether the settlement ``place`` is in is shut."""
    from app.apps.rpg.rules.word.travel import unit

    return unit(_d(_sections.world_model_of(simulation)), place) in quarantined(simulation, day)


def shut_between(simulation: Mapping[str, Any], here: str, there: str, day: int | None = None) -> str:
    """The quarantined settlement that stands between two places: one of theirs, when they are not in the same one;
    "" when none does (nor for a place in no settlement on both sides)."""
    shut = quarantined(simulation, day)
    if not shut:
        return ""
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _d(_sections.world_model_of(simulation))
    one, other = settlement_of(world, here), settlement_of(world, there)
    return "" if one == other else next((town for town in (one, other) if town in shut), "")


def _touched(simulation: Mapping[str, Any]) -> bool:
    return bool(S.policies(simulation)) or any(A.MARKET in _d(row) for row in S.authority(simulation).values())


# What a holder deals in while its place can't be used (building-and-places.md, 3.3): nothing sold or taken in, no
# wages, no costs of the day and nothing drawn; its stock and its coin wait.
_CLOSED = {"deals": [], "makes": "", "share": {}, "positions": 0, "wage": 0, "upkeep_day": 0, "shut": True}


def _with_closed(simulation: Mapping[str, Any], model: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import quotes
    from app.apps.rpg.rules.places.condition import closed_holders

    closed = closed_holders(simulation)
    if not closed:
        return model
    book = _d(_sections.world_economy_of(simulation))
    holders = dict(_d(model.get("holders")))
    for holder in sorted(closed):
        row = quotes.profile(model, book, holder) if holder in holders or holder in _d(book.get(_book.HOLDERS)) else {}
        if row:
            holders[holder] = {**row, **_CLOSED}
    return {**model, "holders": holders}


def effective_model(simulation: Mapping[str, Any], model: dict[str, Any], day: int | None = None) -> dict[str, Any]:
    """The economy's model with each settlement as it has grown (building-and-places.md, 10.5), the holders whose place
    can't be used closed, what the public works standing on ``day`` do to it (10.1), and today's laws over it all
    (section 8); ``model`` itself where nothing overlays it."""
    from app.apps.rpg.rules.economy.growth import with_growth
    from app.apps.rpg.rules.places.standing import with_public_works

    if not model:
        return model
    model = with_growth(_d(_sections.world_economy_of(simulation)), model)
    model = with_public_works(simulation, _with_closed(simulation, model), day)
    if not _touched(simulation):
        return model
    laws = effective_laws(simulation, model)
    places = {sid: {**_d(row), **laws.settlements.get(sid, {})} for sid, row in _d(model.get("settlements")).items()}
    return {**model, "laws": laws.laws, "settlements": places}


__all__ = ["EffectiveLaws", "GUARD_STEPS", "RULE_POLICIES", "TAX_STEPS", "curfew_at", "effective_laws",
           "effective_model", "quarantine_at", "quarantined", "shut_between", "watch_policy"]
