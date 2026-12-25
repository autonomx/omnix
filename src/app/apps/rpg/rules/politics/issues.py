"""Issues, the agenda and proposal selection (politics.md, sections 8 and 11). Pure.

**Each issue's pressure, 0 to 100,** from the world's own signals in the polity's ground:

- ``scarcity``: 10 × the days the worst staple has been short, + 20 for each further settlement short;
- ``crime``: 20 for each running pressure there of the economy's ``unrest`` kind (crime, bandits, raids), at most 60;
- ``beasts``: the highest creature pressure's severity there;
- ``treasury``: 100 × (1 − cash ÷ four weeks of its standing obligations), 0 with none;
- ``trade``: 60 for an embargo against it (a world's law, or a neighbour's policy);
- ``security``, ``ambition`` and ``loyalty``: between polities (``relations.signals``), each with its target;
- ``order``: 50 for each running unrest there;
- ``sickness``: 20 × the severity of the worst outbreak open in a settlement whose law it keeps and under no
  quarantine yet (disease-and-medicine.md, 7), 0 with Sickness Off.

An issue counts where the polity holds the policy authority of one of its proposals (section 4); only those are
eligible. **The matter** is the highest issue at 30 or more (ties by the list's order). **Selection is code's**
(Q-374): a proposal the polity can't fund for its first week is never brought; the rest rank by effect, the kit's
preference and the legitimacy it would win back. The best is brought, the second is the alternative.

A **diplomatic** proposal names the matter's target and is brought only where its kit allows it and its own
condition holds (``relations.bringable``). The proposals of later build steps (``import``, ``bounty``, ``pardon``,
``sell``, ``replace``) wait for the hero's-government step.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import relations as R
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.settlements import region_holding
from app.apps.rpg.foundation.state.politics_book import watch_rows
from app.apps.rpg.foundation.state.authorities import (
    CUSTOMS, LAW, MARKET, SOVEREIGN, law_authority_of, market_authority_of, sovereign_of,
)

ISSUES = ("scarcity", "crime", "beasts", "treasury", "trade", "security", "ambition", "loyalty", "order", "faith",
          "sickness")
_EXCOMMUNICATING = tuple(sorted(kit.id for kit in K.KITS.values() if "excommunicate" in kit.moves))
MATTER_AT = 30
ANNOUNCE_DAYS = 3
RELIEF_DAYS = 7
RELIEF_MEAL_K = 250  # a quarter of a meal a household a day


@dataclass(frozen=True)
class Proposal:
    name: str
    authority: str  # the policy authority it needs (section 4)
    effects: Mapping[str, int]  # issue -> how much it answers it, 0 to 3
    policies: Mapping[str, Any]  # what it sets at each settlement of the ground: {policy: value}
    funds_itself: bool = False
    relief: bool = False  # a week's relief paid from the treasury to the households
    diplomatic: bool = False  # aimed at the matter's target polity (relations.carried)
    kits: tuple[str, ...] = ()  # the kits that may bring it; every kit when empty


PROPOSALS: dict[str, Proposal] = {row.name: row for row in (
    # a source of power forbidden, or allowed again (powers.md, section 9): first, which settles ties their way
    Proposal("forbid_power", LAW, {"order": 2}, {"forbidden_power": True}),
    Proposal("allow_power", LAW, {"order": 2}, {"forbidden_power": False}),
    Proposal("relief", SOVEREIGN, {"scarcity": 3, "order": 2}, {}, relief=True),
    Proposal("tax_cut", MARKET, {"scarcity": 1}, {"tax": "light"}),
    Proposal("export_ban", MARKET, {"scarcity": 2}, {"export_ban": "staples"}),
    Proposal("emergency_levy", MARKET, {"scarcity": 2}, {"tax": "heavy"}, funds_itself=True, relief=True),
    Proposal("watch_up", SOVEREIGN, {"crime": 2, "order": 2}, {"guards": "up"}),
    Proposal("crackdown", LAW, {"crime": 3, "order": 3}, {"strictness": "up", "curfew": True}),
    Proposal("ignore", SOVEREIGN, {"beasts": 0}, {}),
    Proposal("tax_up", MARKET, {"treasury": 3}, {"tax": "heavy"}, funds_itself=True),
    Proposal("watch_down", SOVEREIGN, {"treasury": 2}, {"guards": "down"}, funds_itself=True),
    Proposal("customs_up", CUSTOMS, {"treasury": 2}, {"customs": "heavy"}, funds_itself=True),
    Proposal("customs_down", CUSTOMS, {"trade": 2}, {"customs": "light"}),
    Proposal("embargo", MARKET, {"trade": 2}, {}, diplomatic=True),
    Proposal("lift", MARKET, {"trade": 3}, {}, diplomatic=True),
    Proposal("alliance", SOVEREIGN, {"security": 2}, {}, diplomatic=True),
    Proposal("tribute", SOVEREIGN, {"security": 2}, {}, diplomatic=True),
    Proposal("demand_tribute", SOVEREIGN, {"ambition": 2}, {}, diplomatic=True,
             kits=("warlord", "clan", "feudal", "imperial")),
    Proposal("vassalage", SOVEREIGN, {"ambition": 3}, {}, diplomatic=True,
             kits=("feudal", "imperial", "warlord", "clan")),
    Proposal("sovereignty_sale", SOVEREIGN, {"ambition": 2}, {}, diplomatic=True,
             kits=("feudal", "imperial", "republic", "corporate", "civic")),
    Proposal("revoke", SOVEREIGN, {"loyalty": 2}, {}, diplomatic=True, kits=("feudal", "imperial")),
    Proposal("appease", SOVEREIGN, {"loyalty": 2}, {}, diplomatic=True),
    Proposal("war", SOVEREIGN, {"ambition": 3, "security": 3}, {}, diplomatic=True),
    Proposal("levy", SOVEREIGN, {"security": 2, "beasts": 1}, {}, diplomatic=True),
    # an anathema declared or lifted (belief-and-culture.md, 10.2; rules/politics/anathema.py)
    Proposal("excommunicate", SOVEREIGN, {"faith": 3}, {}, kits=_EXCOMMUNICATING),
    Proposal("pardon", SOVEREIGN, {"faith": 3}, {}, kits=_EXCOMMUNICATING),
    # a settlement's gates shut while its outbreak lasts (disease-and-medicine.md, 7; ``effective.quarantine_at``)
    Proposal("quarantine", LAW, {"sickness": 3}, {"quarantine": True}),
    # a public work, a matter of its own once a season (building-and-places.md, 10.2; ``works_matter``)
    Proposal("works", MARKET, {}, {}),
)}
ORDER = tuple(PROPOSALS)
# The kit's preference, −1 to +1 (engine data): a corporation prefers cutting tax to feeding households.
PREFERENCE: dict[str, dict[str, int]] = {
    "corporate": {"tax_cut": 1, "relief": -1, "watch_up": 1, "emergency_levy": -1},
    "civic": {"relief": 1, "crackdown": -1},
    "republic": {"tax_cut": 1, "export_ban": 1},
    "theocratic": {"relief": 1, "tax_up": -1},
    "warlord": {"crackdown": 1, "relief": -1, "tax_up": 1},
    "syndicate": {"crackdown": -1, "watch_down": 1},
    "feudal": {"tax_up": 1, "crackdown": 1},
    "imperial": {"crackdown": 1, "export_ban": 1},
}
OF_POWER = ("forbid_power", "allow_power")  # brought only by a polity whose author wrote which source it distrusts
ISSUE_CAUSE = {"scarcity": "scarcity", "order": "unrest", "treasury": "unpaid"}


def _regions(simulation: Mapping[str, Any], places: list[str]) -> set[str]:
    world = _world(simulation)
    return {region_holding(world, sid) for sid in places} - {""}


def relief_daily(simulation: Mapping[str, Any], places: list[str]) -> dict[str, int]:
    """A day's relief for each settlement's households, in copper."""
    from app.apps.rpg.rules.economy.markets import economy_of
    from app.apps.rpg.rules.pricing import median_meal

    settlements = _d(economy_of(_world(simulation)).get("settlements"))
    meal = max(1, median_meal(_world(simulation)))
    return {sid: max(1, _int(_d(settlements.get(sid)).get("households")) * meal * RELIEF_MEAL_K // F.K) for sid in places}


def weekly_obligations(simulation: Mapping[str, Any], polity_id: str) -> int:
    """What the polity's standing obligations cost it a week."""
    account = A.treasury_of_polity(polity_id)
    total = 0
    for row in (_d(value) for value in S.part(simulation, S.OBLIGATIONS).values()):
        if _s(row.get("payer")) == account and row.get("standing"):
            total += _int(row.get("amount")) * 7 // max(1, _int(row.get("every"), 1))
    return total


def signals(simulation: Mapping[str, Any], polity_id: str, day: int) -> dict[str, int]:
    """Each issue's pressure, 0 to 100, in the polity's ground."""
    from app.apps.rpg.rules.economy.events import pressures_of
    from app.apps.rpg.rules.economy.markets import economy_of
    from app.apps.rpg.rules.economy.routes import _creature_pressures

    places = G.ground_settlements(simulation, polity_id)
    regions = _regions(simulation, places)
    short = {sid: max(G.short_staples(simulation, sid).values(), default=0) for sid in places}
    short = {sid: days for sid, days in short.items() if days}
    scarcity = 10 * max(short.values(), default=0) + 20 * max(0, len(short) - 1)
    pressures = [row for row in pressures_of(simulation) if row["region"] in regions]
    crime = min(60, 20 * sum(1 for row in pressures if row["kind"] == "unrest"))
    beasts = max((severity for region, severity in _creature_pressures(simulation, _world(simulation)).items()
                  if region in regions), default=0)
    weekly = weekly_obligations(simulation, polity_id)
    cash = _book.cash_of(_d(_sections.world_economy_of(simulation)), A.treasury_of_polity(polity_id))
    treasury = 0 if not weekly else max(0, 100 - 100 * cash // max(1, 4 * weekly))
    laws = _l(economy_of(_world(simulation)).get("laws"))
    embargoed = any(_s(_d(row).get("kind")) == "embargo" and _s(_d(row).get("faction")) == polity_id for row in laws)
    trade = 60 if embargoed or "trade" in R.signals(simulation, polity_id)[1] else 0
    unrest = G.unrest_at(simulation, day)
    order = 50 * sum(1 for row in unrest.values() if _s(row.get("place")) in set(places) | regions)
    from app.apps.rpg.rules.politics.anathema import signal as faith_signal

    found = {"scarcity": scarcity, "crime": crime, "beasts": beasts, "treasury": treasury, "trade": trade,
             "order": order, "faith": faith_signal(simulation, polity_id, day)[0],
             "sickness": sickness(simulation, polity_id, day), **R.signals(simulation, polity_id)[0]}
    return {issue: max(0, min(100, int(value))) for issue, value in found.items()}


def settlement_signals(simulation: Mapping[str, Any], settlement: str, day: int) -> dict[str, int]:
    """Scarcity, crime, beasts and order for one settlement, 0 to 100, by ``signals``' formulas: what its council
    raises a public work about (building-and-places.md, 10.2)."""
    from app.apps.rpg.rules.economy.events import pressures_of
    from app.apps.rpg.rules.economy.routes import _creature_pressures

    regions = _regions(simulation, [settlement])
    found = {"scarcity": 10 * max(G.short_staples(simulation, settlement).values(), default=0),
             "crime": min(60, 20 * sum(1 for row in pressures_of(simulation)
                                       if row["region"] in regions and row["kind"] == "unrest")),
             "beasts": max((severity for region, severity in _creature_pressures(simulation, _world(simulation)).items()
                            if region in regions), default=0),
             "order": 50 * sum(1 for row in G.unrest_at(simulation, day).values()
                               if _s(row.get("place")) in {settlement} | regions)}
    return {issue: max(0, min(100, int(value))) for issue, value in found.items()}


def sickness(simulation: Mapping[str, Any], polity_id: str, day: int) -> int:
    """20 × the severity of the worst outbreak open where the polity keeps the law and no quarantine holds yet."""
    from app.apps.rpg.rules import settings
    from app.apps.rpg.rules.health import outbreaks
    from app.apps.rpg.rules.politics.effective import quarantined

    rows = list(outbreaks.running(simulation, day).values())
    if not rows or settings.amount(simulation, "sickness") <= 0:
        return 0
    kept = set(law_settlements(simulation, polity_id)) - quarantined(simulation, day)
    return 20 * max((_int(row.get("severity")) for row in rows if row.get("settlement") in kept), default=0)


def law_settlements(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """The settlements whose law it keeps, by id (a place in none stands for itself)."""
    from app.apps.rpg.rules.word.travel import unit

    world = _world(simulation)
    return sorted({unit(world, place) for place in law_places(simulation, polity_id)})


def law_places(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """The places of its ground whose law it keeps: its watch rows' places (the law's policies are set there)."""
    places = {_s(_d(row).get("location_id")) for row in watch_rows(simulation)} - {""}
    return sorted(place for place in places if sovereign_of(simulation, place) == polity_id
                  and law_authority_of(simulation, place) == polity_id)


def may_bring(simulation: Mapping[str, Any], polity_id: str, proposal: Proposal) -> bool:
    """The polity holds the proposal's policy authority at one settlement of its ground, or for the law's policies
    one place whose law it keeps (section 4)."""
    if proposal.authority == LAW:
        return bool(law_places(simulation, polity_id))
    for sid in G.ground_settlements(simulation, polity_id):
        if proposal.authority == CUSTOMS:
            holder = A.customs_authority_of(simulation, region_holding(_world(simulation), sid))
        else:
            holder = {SOVEREIGN: sovereign_of, MARKET: market_authority_of,
                      LAW: law_authority_of}[proposal.authority](simulation, sid)
        if holder == polity_id:
            return True
    return False


def affordable(simulation: Mapping[str, Any], polity_id: str, proposal: Proposal) -> bool:
    """It funds itself, or the treasury covers its first week."""
    if proposal.funds_itself or not proposal.relief:
        return True
    cash = _book.cash_of(_d(_sections.world_economy_of(simulation)), A.treasury_of_polity(polity_id))
    return cash >= 7 * sum(relief_daily(simulation, G.ground_settlements(simulation, polity_id)).values())


def distrusted(simulation: Mapping[str, Any], polity_id: str) -> str:
    """The one source of power a polity distrusts, by its author's word; "" for one the world doesn't use, or one written
    before a source said how it is come by (a campaign that began then gains no such law)."""
    from app.apps.rpg.rules.powers import contract, world

    source = _s(S.polity(simulation, polity_id).get("distrusts"))
    row = world.source(simulation, source) if source else {}
    return source if any(key in row for key in contract.SOURCE_FIELDS) else ""


def power_places(simulation: Mapping[str, Any], polity_id: str, proposal: str) -> list[str]:
    """Where ``forbid_power`` or ``allow_power`` would change what the law forbids now: of the places whose law it keeps."""
    from app.apps.rpg.rules.crime import forbidden

    source = distrusted(simulation, polity_id)
    return [place for place in law_places(simulation, polity_id)
            if (source in forbidden.forbids(simulation, place)) == (proposal == "allow_power")] if source else []


def _powers_open(simulation: Mapping[str, Any], polity_id: str, proposal: str) -> bool:
    """They don't take turns: neither is brought while one that passed is still among the decisions kept (60 days)."""
    if any(_s(row.get("polity")) == polity_id and _s(row.get("outcome")) == "passed" and _s(row.get("proposal")) in OF_POWER
           for row in map(_d, S.part(simulation, S.DECISIONS).values())):
        return False
    return bool(power_places(simulation, polity_id, proposal))


def available(simulation: Mapping[str, Any], polity_id: str, proposal: Proposal, target: str = "") -> bool:
    """It may be brought: its authority held, its kit allowed, and a diplomatic one's condition on its target."""
    if proposal.kits and _s(S.polity(simulation, polity_id).get("kit")) not in proposal.kits:
        return False
    if not may_bring(simulation, polity_id, proposal):
        return False
    if proposal.name in OF_POWER and not _powers_open(simulation, polity_id, proposal.name):
        return False
    return not proposal.diplomatic or R.bringable(simulation, polity_id, proposal.name, target)


def ranked(simulation: Mapping[str, Any], polity_id: str, issue: str, target: str = "") -> list[str]:
    """The proposals the polity may bring on ``issue``, available and best first (Q-374): effect, the kit's preference,
    and the legitimacy it would win back, ties by the list's order."""
    kit = K.KITS.get(_s(S.polity(simulation, polity_id).get("kit"))) or K.kit_of({}, "")
    preference = PREFERENCE.get(kit.id) or PREFERENCE.get(kit.nearest, {})
    cause = ISSUE_CAUSE.get(issue, "")
    scored = []
    for index, name in enumerate(ORDER):
        proposal = PROPOSALS[name]
        if issue not in proposal.effects or not available(simulation, polity_id, proposal, target):
            continue
        if not affordable(simulation, polity_id, proposal):
            continue
        expected = abs(K.CAUSES[cause]) * kit.weight(cause) * F.K // 5 if cause and proposal.effects[issue] else 0
        score = proposal.effects[issue] * F.K + (1 if name in OF_POWER else preference.get(name, 0)) * F.K + expected
        scored.append((-score, index, name))
    return [name for _, _, name in sorted(scored)]


def eligible(simulation: Mapping[str, Any], polity_id: str, issue: str, target: str = "") -> bool:
    return any(issue in PROPOSALS[name].effects and available(simulation, polity_id, PROPOSALS[name], target)
               for name in ORDER)


PETITION_PRESSURE = 20
PEOPLE_PETITION_LEAST = 3  # people's own petition: three at least, half a hero's petition a person (Q-729)


def matter(simulation: Mapping[str, Any], polity_id: str, day: int) -> dict[str, Any]:
    """The matter of the polity's next sitting: the highest eligible issue at 30 or more, the proposal brought and the
    alternative ("" for none available: "no means to answer"); {} when nothing presses."""
    pressing = signals(simulation, polity_id, day)
    petition = _d(S.polity(simulation, polity_id).get("petition"))  # a petition heard: +20 on its issue (section 13)
    if _s(petition.get("issue")) in ISSUES:
        pressing[_s(petition["issue"])] = min(100, pressing.get(_s(petition["issue"]), 0) + PETITION_PRESSURE)
    people = _d(S.polity(simulation, polity_id).get("people_petition"))
    joined = len(set(people.get("who") or ()))
    if _s(people.get("issue")) in ISSUES and joined >= PEOPLE_PETITION_LEAST:
        pressing[_s(people["issue"])] = min(100, pressing.get(_s(people["issue"]), 0)
                                            + joined * PETITION_PRESSURE // 2)
    targets = R.signals(simulation, polity_id)[1]
    best = max((issue for issue in ISSUES if issue in pressing and pressing[issue] >= MATTER_AT
                and eligible(simulation, polity_id, issue, targets.get(issue, ""))),
               key=lambda issue: (pressing[issue], -ISSUES.index(issue)), default="")
    from app.apps.rpg.rules.politics import works_matter

    if works := works_matter.matter(simulation, polity_id, day, best):
        return works
    if not best:
        return {}
    names = ranked(simulation, polity_id, best, targets.get(best, ""))
    if best == "faith":  # the faith matter brings the one proposal its signal names, aimed at its subject
        from app.apps.rpg.rules.politics.anathema import signal as faith_signal

        _, proposal, subject = faith_signal(simulation, polity_id, day)
        names = [name for name in names if name == proposal]
        targets = {**targets, "faith": subject}
    return {"issue": best, "pressure": pressing[best], "proposal": names[0] if names else "",
            "alternative": names[1] if len(names) > 1 else "",
            **({"target": targets[best]} if targets.get(best) else {})}


__all__ = ["ANNOUNCE_DAYS", "ISSUES", "MATTER_AT", "ORDER", "PETITION_PRESSURE", "PREFERENCE", "PROPOSALS", "Proposal", "RELIEF_DAYS",
           "affordable", "available", "distrusted", "eligible", "law_places", "matter", "may_bring", "power_places", "ranked", "relief_daily",
           "settlement_signals", "signals",
           "weekly_obligations"]
