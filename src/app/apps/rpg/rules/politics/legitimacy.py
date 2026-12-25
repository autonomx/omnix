"""Legitimacy, and the region's stability target (politics.md, section 9). Pure.

**A day's causes are aggregated by kind, not by instance:** a kind's effect is its base times the kit's weight times
a breadth factor (one subject ×1, two ×1.5, three or more ×2), so ten short settlements are a crisis, not ten crises.
One crisis counts once: unrest whose source is a shortage replaces that market's ``scarcity``. A one-off cause counts
once per subject per 7 days. A day moves legitimacy by at most −6 and +4 in all.

The daily causes read the economy's day just run: a staple short in a settlement of its ground (``scarcity``),
unrest running there (``unrest``), and its treasury's obligations paid short or refused (``unpaid``). At the world
week's end, ``surplus`` if its treasury ended the week above where it began, and ``quiet`` (a point toward its resting
legitimacy) if the week had no negative cause. A sitting adds ``answered`` and ``defied`` (``sitting.py``).

**The region's stability stays the causal runtime's (Q-344):** politics only gives each governed region a target,
``0.5 × the sovereign's legitimacy + 30 − 15 if occupied − 5 for each running unrest (at most 3)``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy import events as _events
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.rules.politics.polities import RESTING_LEGITIMACY
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import region_holding
from app.apps.rpg.foundation.state.authorities import occupier_of, sovereign_of

BREADTH_K = (0, 1000, 1500, 2000)  # thousandths by subjects: none, one, two, three or more
DAY_FLOOR, DAY_CEILING = -6, 4
COOLDOWN_DAYS = 7
ONE_OFF = frozenset({"exposed", "defied", "battle", "defeat"})
UNREST_PENALTY, UNREST_MOST, OCCUPIED_PENALTY = 5, 3, 15


def _model(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.economy.markets import economy_of

    return _d(economy_of(_d(_sections.world_model_of(simulation))))


def resting(simulation: Mapping[str, Any]) -> int:
    """Where a quiet week draws legitimacy: 60, or 50 when the Politics setting is Turbulent (Q-362)."""
    from app.apps.rpg.rules.settings import amount

    return RESTING_LEGITIMACY - 10 if amount(simulation, "politics") > 100 else RESTING_LEGITIMACY


def ground_settlements(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """The economy's settlements whose sovereign is the polity, by id."""
    return [sid for sid in sorted(_d(_model(simulation).get("settlements"))) if sovereign_of(simulation, sid) == polity_id]


def _book_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_economy_of(simulation))


def unrest_at(simulation: Mapping[str, Any], day: int) -> dict[str, dict[str, Any]]:
    """The unrest running on ``day``, by event id."""
    return {key: row for key, row in _events.running(_d(_book_of(simulation).get(_book.EVENTS)), day).items()
            if _s(row.get("kind")) == "unrest"}


def short_staples(simulation: Mapping[str, Any], settlement: str) -> dict[str, int]:
    """Each staple short at the settlement's market, with its days short."""
    counters = _d(_d(_d(_book_of(simulation).get(_book.COUNTERS)).get(settlement)).get("shortage"))
    return {group: _int(days) for group, days in sorted(counters.items()) if group in F.STAPLES and _int(days) > 0}


def unpaid_today(simulation: Mapping[str, Any], polity_id: str, day: int) -> list[str]:
    """The polity's obligations paid short or refused today, by id."""
    rows = _d(_d(_book_of(simulation).get(_book.LEDGER)).get(_book.OBLIGATIONS))
    obligations = S.part(simulation, S.OBLIGATIONS)
    account = A.treasury_of_polity(polity_id)
    return sorted(_s(row.get("id")) for row in (_d(value) for value in rows.values())
                  if _int(row.get("day")) == day and _s(row.get("result")) in ("short", "refused")
                  and _s(_d(obligations.get(_s(row.get("id")))).get("payer")) == account)


def causes_today(simulation: Mapping[str, Any], polity_id: str, day: int) -> dict[str, list[str]]:
    """The day's causes, each kind with its subjects (one crisis counted once)."""
    places = ground_settlements(simulation, polity_id)
    unrest = unrest_at(simulation, day)
    from_shortage = {_s(row.get("place")) for row in unrest.values() if _s(row.get("source")) == "shortage"}
    unrest_places = sorted({_s(row.get("place")) for row in unrest.values()}
                           & (set(places) | {region_holding(_d(_sections.world_model_of(simulation)), sid) for sid in places}))
    battles = [_d(_d(row).get("last")) for row in S.part(simulation, S.WARS).values()
               if polity_id in (_s(_d(row).get("a")), _s(_d(row).get("b")))]
    found = {"scarcity": [sid for sid in places if short_staples(simulation, sid) and sid not in from_shortage],
             "unrest": unrest_places, "unpaid": unpaid_today(simulation, polity_id, day),
             # its ground held by another's force, each day (section 14)
             "occupied": [sid for sid in places if occupier_of(simulation, sid) not in ("", polity_id)],
             # yesterday's battles, as the war's day closes after the polities' (section 16)
             "battle": [_s(row.get("place")) for row in battles if _int(row.get("day"), -1) == day - 1
                        and _s(row.get("winner")) == polity_id],
             "defeat": [_s(row.get("place")) for row in battles if _int(row.get("day"), -1) == day - 1
                        and _s(row.get("winner")) not in ("", polity_id)],
             # an anathema against its ruler, heard at its seat (belief-and-culture.md, 10.2): a daily cause
             "anathema": _anathema(simulation, polity_id, day)[0]}
    return {kind: subjects for kind, subjects in found.items() if subjects}


def _anathema(simulation: Mapping[str, Any], polity_id: str, day: int) -> tuple[list[str], int | None]:
    from app.apps.rpg.rules.politics.anathema import cause

    return cause(simulation, polity_id, day)


def effect(kit: K.Kit, kind: str, subjects: int, base: int | None = None) -> int:
    """A kind's effect: base × the kit's weight × breadth, rounded half away from zero."""
    base = K.CAUSES[kind] if base is None else base
    total = base * kit.weight(kind) * BREADTH_K[min(3, max(0, subjects))]
    return (abs(total) + 500) // 1000 * (1 if total >= 0 else -1)


def moved(simulation: Mapping[str, Any], polity_id: str, day: int, *, extra: Mapping[str, list[str]] | None = None,
          week_end: bool = False) -> tuple[int, dict[str, Any]]:
    """The polity's legitimacy after ``day`` and its ``causes`` record (the day's kinds, its one-off cooldowns, the
    last day of a negative cause, its treasury's cash at the week's start)."""
    row = S.polity(simulation, polity_id)
    kit = K.KITS.get(_s(row.get("kit"))) or K.kit_of({}, "")
    record = _d(row.get("causes"))
    cooled = {key: _int(value) for key, value in _d(record.get("cooled")).items() if day - _int(value) < COOLDOWN_DAYS}
    kinds = {kind: list(subjects) for kind, subjects in causes_today(simulation, polity_id, day).items()}
    for kind, subjects in (extra or {}).items():
        kinds.setdefault(kind, []).extend(subjects)
    for kind in sorted(ONE_OFF & set(kinds)):  # a one-off counts once per subject per 7 days
        fresh = [subject for subject in kinds[kind] if f"{kind}:{subject}" not in cooled]
        cooled.update({f"{kind}:{subject}": day for subject in fresh})
        kinds[kind] = fresh
    effects = {kind: effect(kit, kind, len(subjects), base=_anathema(simulation, polity_id, day)[1]
                            if kind == "anathema" else None)
               for kind, subjects in sorted(kinds.items()) if subjects}
    cash = _book.cash_of(_book_of(simulation), A.treasury_of_polity(polity_id))
    last_negative = day if any(value < 0 for value in effects.values()) else _int(record.get("last_negative"), -1)
    week_cash = _int(record.get("week_cash"), cash)
    legitimacy = _int(row.get("legitimacy"), RESTING_LEGITIMACY)
    if week_end:
        if cash > week_cash:
            effects["surplus"] = effect(kit, "surplus", 1)
        rest = resting(simulation)
        if day - last_negative >= 7 and legitimacy != rest:
            effects["quiet"] = 1 if legitimacy < rest else -1
        week_cash = cash
    negative = max(DAY_FLOOR, sum(value for value in effects.values() if value < 0))
    positive = min(DAY_CEILING, sum(value for value in effects.values() if value > 0))
    record = {"day": day, "kinds": {kind: value for kind, value in sorted(effects.items()) if value},
              "cooled": dict(sorted(cooled.items())), "last_negative": last_negative, "week_cash": week_cash}
    return max(0, min(100, legitimacy + negative + positive)), record


def stability_targets(simulation: Mapping[str, Any]) -> dict[str, float]:
    """Each governed region's political stability target (section 9); {} without politics."""
    if not S.has_politics(simulation):
        return {}
    world = _d(_sections.world_model_of(simulation))
    regions = sorted({_s(_d(row).get("region_id")) for row in _d(world.get("locations")).values()} - {""})
    day = _int(_book_of(simulation).get(_book.LAST_DAY))
    unrest = unrest_at(simulation, day)
    targets: dict[str, float] = {}
    for region in regions:
        sovereign = sovereign_of(simulation, region)
        if not sovereign:
            continue
        legitimacy = _int(S.polity(simulation, sovereign).get("legitimacy"), RESTING_LEGITIMACY)
        running = sum(1 for row in unrest.values()
                      if _s(row.get("place")) == region or region_holding(world, _s(row.get("place"))) == region)
        targets[region] = (0.5 * legitimacy + 0.5 * RESTING_LEGITIMACY  # the section's 0.5 × 60
                           - (OCCUPIED_PENALTY if occupier_of(simulation, region) else 0)
                           - UNREST_PENALTY * min(UNREST_MOST, running))
    return targets


__all__ = ["BREADTH_K", "COOLDOWN_DAYS", "DAY_CEILING", "DAY_FLOOR", "causes_today", "effect", "ground_settlements",
           "moved", "resting", "short_staples", "stability_targets", "unpaid_today", "unrest_at"]
