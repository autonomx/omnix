"""War, deterministic, with the hero's part read from their acts (politics.md, sections 14 to 16; Q-346, Q-363). Pure.

Run once at each day's close, after the polities' own days (``day``), it returns ``WarMoved`` and the authority
changes of occupation and peace:

- **Declaring** (``declared``): a passed ``war`` decision on ``ambition`` (aim ``conquest`` of the target's nearest
  settlement) or ``security`` (aim ``punishment``). Both sides raise their levy at their seat: bands of ten from their
  ground's households (÷ 10, at least 1), or hired by a corporation, no more than the treasury keeps for ``LEVY_DAYS``
  (a ground at war owes ``WAR_BANDS`` all the same), ready after ``RAISE_DAYS``; upkeep a standing ``payroll`` to the
  seat's households, a meal a soldier a day. A ``levy`` decision raises one without a war, home after ``LEVY_DAYS``.
- **Forces:** quality by kit (2, a warlord's or an empire's 3), morale 60, supply 10. Supply refills at a market of
  its own or an ally's ground, else falls 1 a day (0: morale −15); upkeep paid short costs 10 morale; below 20 a
  band in five deserts each day. **Orders are code's:** the attacker marches on the aim's place and besieges it (a
  corporation holds it); the defender holds its seat, or marches to relieve a besieged place of its own with no
  fewer bands. Marches go market to market on the economy's routes, each route's days × the kit's march pace.
- **Battles,** at most 4 a day by place id: forces at war at one market. Power: bands × quality × morale ÷ 50, the
  holder of a walled place (a town or city, or a village with a palisade) +50%, +65% behind a wall it raised and
  nothing while its walls are broken (``_walled``), the commander's level +2% each (at most 20%), one seeded roll of
  ±15% (``war:battle:<place>:<day>``). The loser loses 20% to 50% of its bands (at least 1), the winner a third as
  many; the loser retreats to the nearest friendly market, or routs with none or below 20 morale. A losing
  commander is captured on a quarter of ``war:commander:<force>:<day>``.
- **Sieges** close every route into the place (``blockaded``, read by the economy's route conditions). The place
  surrenders when a staple has been out 5 days or no defender is left; the besieger assaults when its power is twice
  the place's watch (its guards in bands, quality 2, +50% or its walls' own level). A corporation's force holding a
  district 3 days takes it.
- **Occupation:** the occupier holds the law there, its watch row in place of the sovereign's; a resistance of the
  sovereign's loyalists keeps its influence from the sovereign's legitimacy when it fell. **A rising** is rolled
  weekly where that influence is 30 or more and the garrison is below half the bands that took it, or below a tenth
  of the influence (``war:rising:<place>:<week>``, at ``resistance.chance``): won, the place is liberated; lost, the
  influence halves. The sovereign pays the resistance a week at a time while its treasury can (``resistance.payments``).
- **Captives** of rank held more than 14 days leave their office vacant; the captor's sitting offers a ransom
  (``relations``), paid as an obligation.
- **Peace:** a side's score is 70% its share of the war's battles won and 30% its share of the contested places it
  occupies. Past the aim's need (60 for conquest, 40 else) peace is offered to the loser at its next sitting
  (``relations.answer``); after 60 days with neither side past half, a white peace ends it: occupations end and the
  forces go home.

**The hero's part** (``government``): a battle scene's bonus or cost to their side's power where they fought; the
tactic they ordered a host they command (a ruler of a kit that leads its host commands it, is never captured, and
fights at their level): ``hold`` +20% holding the place, ``charge`` +20% attacking with its own losses doubled,
``flank`` +25%, ``feint`` +15%; and a gate they opened, which gives the place to the besieger that night. Each counts
for the close of the day it was done (or the next). A new siege is a ``besieged`` event.

Deferred: hostile forces met on the road, partisans' encounters without the hero, a levy's lost output and a fallen person's death.
"""
from __future__ import annotations

import heapq
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import AuthorityChanged, StateChange, WarMoved
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import posts
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.reads import seed_of as _seed
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.settlements import region_holding, settlement_of
from app.apps.rpg.foundation.state.politics_book import watch_rows
from app.apps.rpg.foundation.state.authorities import (
    LAW, OCCUPIER, RESISTANCE, occupier_of, sovereign_of, sovereignty_set,
)

RAISE_DAYS, BAND, MORALE, SUPPLY = 3, 10, 60, 10
LEVY_DAYS = 14  # how long a treasury must keep the bands it raises, and how long a levy stands without a war
WAR_BANDS = 10  # what a ground owes its ruler in a war, paid or not
FORCES_A_POLITY, FORCES_A_WORLD, BATTLES_A_DAY = 3, 12, 4
SALLY_MORALE = 15  # what a sally that tells costs the besiegers' heart
SURRENDER_DAYS, HOLD_DAYS, CAPTIVE_DAYS, WHITE_PEACE_DAYS = 5, 3, 14, 60
WALL_K, RAISED_WALL_K = 1500, 1650  # what holding a walled place is worth: a town's own walls, and one it raised
BREACHED_DAYS = 30  # a stormed place's walls stay broken, where its wall is no place of its own to repair
NEED = {"conquest": 60}
NEED_ELSE = 40
HERO = "hero"


def _model(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.economy.markets import economy_of

    return economy_of(_world(simulation))


def _kit(simulation: Mapping[str, Any], polity_id: str) -> K.Kit:
    return K.KITS.get(_s(S.polity(simulation, polity_id).get("kit"))) or K.kit_of({}, "")


def _rng(simulation: Mapping[str, Any], day: int, purpose: str, subject: str):
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    return rng_for(_seed(simulation), day, purpose, stable_sub_index(subject))


def wars(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {wid: _d(row) for wid, row in S.part(simulation, S.WARS).items() if _s(_d(row).get("state")) == "on"}


def forces(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {fid: _d(row) for fid, row in S.part(simulation, S.FORCES).items()}


def enemies(simulation: Mapping[str, Any], a: str, b: str) -> bool:
    return any({_s(row.get("a")), _s(row.get("b"))} == {a, b} for row in wars(simulation).values())


def _friendly(simulation: Mapping[str, Any], polity_id: str, place: str) -> bool:
    from app.apps.rpg.rules.politics.relations import ALLY, state_of

    holder = occupier_of(simulation, place) or sovereign_of(simulation, place)
    return holder == polity_id or (bool(holder) and state_of(simulation, polity_id, holder) == ALLY)


# -- the route graph ----------------------------------------------------------------------------------------------


def _routes(simulation: Mapping[str, Any]) -> dict[str, list[tuple[int, str, str]]]:
    graph: dict[str, list[tuple[int, str, str]]] = {}
    for rid, row in sorted(_d(_model(simulation).get("routes")).items()):
        row = _d(row)
        a, b, days = _s(row.get("a")), _s(row.get("b")), max(1, _int(row.get("days"), 1))
        graph.setdefault(a, []).append((days, b, rid))
        graph.setdefault(b, []).append((days, a, rid))
    return graph


def _path(simulation: Mapping[str, Any], start: str, goal: str) -> list[tuple[str, int]]:
    """The markets on the shortest way from ``start`` to ``goal`` (each with its route's days), ties by id."""
    graph = _routes(simulation)
    queue: list[tuple[int, str, tuple[tuple[str, int], ...]]] = [(0, start, ())]
    seen: set[str] = set()
    while queue:
        days, here, path = heapq.heappop(queue)
        if here == goal:
            return list(path)
        if here in seen:
            continue
        seen.add(here)
        for cost, nxt, _ in sorted(graph.get(here, ())):
            if nxt not in seen:
                heapq.heappush(queue, (days + cost, nxt, (*path, (nxt, cost))))
    return []


def _nearest_friendly(simulation: Mapping[str, Any], polity_id: str, start: str) -> str:
    graph = _routes(simulation)
    queue: list[tuple[int, str]] = [(0, start)]
    seen: set[str] = set()
    while queue:
        days, here = heapq.heappop(queue)
        if here in seen:
            continue
        seen.add(here)
        if here != start and _friendly(simulation, polity_id, here) and not _hostile_at(simulation, polity_id, here):
            return here
        for cost, nxt, _ in sorted(graph.get(here, ())):
            heapq.heappush(queue, (days + cost, nxt))
    return ""


def _hostile_at(simulation: Mapping[str, Any], polity_id: str, place: str) -> bool:
    return any(_s(row.get("at")) == place and enemies(simulation, polity_id, _s(row.get("polity")))
               for row in forces(simulation).values())


def blockaded(simulation: Mapping[str, Any]) -> set[str]:
    """The markets under siege: every route into them is closed to caravans (the economy's route conditions)."""
    return {_s(_d(row).get("place")) for row in S.part(simulation, S.SIEGES).values()} - {""}


# -- raising -----------------------------------------------------------------------------------------------------


def _band_upkeep(simulation: Mapping[str, Any]) -> int:
    """A band's day: a meal a soldier, in copper."""
    from app.apps.rpg.rules.pricing import median_meal

    return BAND * max(1, median_meal(_world(simulation)))


def levy_bands(simulation: Mapping[str, Any], polity_id: str, *, at_war: bool = False) -> int:
    """The bands a levy raises: a band for every ten households of its ground, or a corporation's hired ones, and no
    more than its treasury keeps for ``LEVY_DAYS``; in a war its ground owes ``WAR_BANDS`` whatever the treasury holds.
    At least one."""
    settlements = _d(_model(simulation).get("settlements"))
    households = sum(_int(_d(settlements.get(sid)).get("households")) for sid in G.ground_settlements(simulation, polity_id))
    cash = _book.cash_of(_d(_sections.world_economy_of(simulation)), A.treasury_of_polity(polity_id))
    kept = cash // (LEVY_DAYS * _band_upkeep(simulation))
    if _kit(simulation, polity_id).id == "corporate":
        return max(1, kept)
    return max(1, min(households // BAND, max(kept, WAR_BANDS) if at_war else kept))


def seat_of(simulation: Mapping[str, Any], polity_id: str) -> str:
    row = S.polity(simulation, polity_id)
    ground = G.ground_settlements(simulation, polity_id)
    seat = settlement_of(_world(simulation), _s(row.get("seat"))) or _s(row.get("seat"))
    return seat if seat in ground else (ground[0] if ground else "")


def _commander(simulation: Mapping[str, Any], polity_id: str) -> str:
    if not posts.leads_its_host(S.polity(simulation, polity_id)):
        return ""
    ruler = next((S.acting(_d(office)) for _, office in sorted(_d(S.polity(simulation, polity_id).get("offices")).items())
                  if _s(_d(office).get("kind")) == "ruler"), "")
    return ruler  # the hero commands their own host (section 16)


def raised(simulation: Mapping[str, Any], polity_id: str, day: int, war_id: str = "") -> WarMoved | None:
    """A levy at the polity's seat, ready after ``RAISE_DAYS``, with its upkeep; None at the caps or with no seat."""
    seat = seat_of(simulation, polity_id)
    mine = [row for row in forces(simulation).values() if _s(row.get("polity")) == polity_id]
    if not seat or len(mine) >= FORCES_A_POLITY or len(forces(simulation)) >= FORCES_A_WORLD:
        return None
    bands = levy_bands(simulation, polity_id, at_war=bool(war_id))
    force_id = f"force:{polity_id}:{day}" + (f":{war_id}" if war_id else "")  # one a day, and one for each war
    kit = _kit(simulation, polity_id)
    upkeep = bands * _band_upkeep(simulation)
    return WarMoved(polity_id=polity_id, day=day, forces={force_id: {
        "polity": polity_id, "war": war_id, "strength": bands, "raised": bands,
        "quality": 3 if kit.id in ("warlord", "imperial") else 2, "morale": MORALE, "supply": SUPPLY,
        "commander": _commander(simulation, polity_id), "at": seat, "ready": day + RAISE_DAYS,
        "orders": {"kind": "hold", "target": seat, "objective": "defend"}}},
        obligations={f"upkeep:{force_id}": {
            "kind": "payroll", "payer": A.treasury_of_polity(polity_id), "payee": _book.households_of(seat),
            "amount": upkeep, "day": day + 1, "standing": True, "every": 1, "polity": polity_id, "why": "upkeep",
            "force": force_id}})


def declared(simulation: Mapping[str, Any], polity_id: str, target: str, issue: str, day: int) -> list[StateChange]:
    """A war declared on ``target``: the war, the relation, and both sides' levies."""
    from app.apps.rpg.rules.politics.relations import WAR, key

    world = _world(simulation)
    mine = {region_holding(world, sid) for sid in G.ground_settlements(simulation, polity_id)}
    theirs = G.ground_settlements(simulation, target)
    place = next((sid for sid in theirs if region_holding(world, sid) in mine), theirs[0] if theirs else "")
    aim = "conquest" if issue == "ambition" and place else "punishment"
    war_id = f"war:{polity_id}:{target}:{day}"
    out: list[StateChange] = [WarMoved(
        polity_id=polity_id, day=day,
        wars={war_id: {"a": polity_id, "b": target, "aim": aim, "place": place, "since": day, "state": "on",
                       "won": {polity_id: 0, target: 0}}},
        relations={key(polity_id, target): {"state": WAR, "since": day, "why": war_id}})]
    for side in (polity_id, target):
        levy = raised(simulation, side, day, war_id)
        if levy is not None:
            force_id, force = next(iter(levy.forces.items()))
            if side == polity_id and place:
                force["orders"] = {"kind": "besiege" if _kit(simulation, side).besieges else "hold", "target": place,
                                   "objective": "capture"}
            out.append(levy.model_copy(update={"forces": {force_id: force}}))
    return out


# -- the day -----------------------------------------------------------------------------------------------------


def _level(simulation: Mapping[str, Any], commander: str) -> int:
    if commander == HERO:
        from app.apps.rpg.rules.ecology import hero_level

        return hero_level(simulation)
    return _int(_d(_d(_world(simulation).get("npcs")).get(commander)).get("level"))


def tactic_of(force: Mapping[str, Any], day: int) -> str:
    """The tactic the hero ordered a force they command, for the battle the day it was ordered closes."""
    return _s(force.get("tactic")) if _int(force.get("tactic_day"), -9) >= day - 1 else ""


def _power(simulation: Mapping[str, Any], force: Mapping[str, Any], place: str, *, walled_k: int = 1000,
           holding: bool = False, day: int = -9) -> int:
    from app.apps.rpg.rules.politics.government import TACTICS

    level = _level(simulation, _s(force.get("commander")))
    total = _int(force.get("strength")) * _int(force.get("quality"), 2) * _int(force.get("morale"), MORALE) * 1000 // 50
    total = total * (1000 + min(200, 20 * level)) // 1000
    tactic = tactic_of(force, day)
    if tactic and (tactic != "hold" or holding) and (tactic != "charge" or not holding):
        total = total * (1000 + TACTICS[tactic]) // 1000
    return total * walled_k // 1000


def hero_at(simulation: Mapping[str, Any], what: str, place: str, day: int) -> dict[str, Any]:
    """The hero's part in the day's war at ``place`` (``battle``: their side and its bonus; ``gate``: whom they opened
    it to), recorded the day the close runs or the day before; {} when none."""
    row = _d(S.part(simulation, S.HERO).get(what))
    return row if _s(row.get("place")) == place and _int(row.get("day"), -9) >= day - 1 else {}


def _walled(simulation: Mapping[str, Any], place: str, day: int) -> int:
    """How much a place's walls add to whoever holds it, in thousandths (building-and-places.md, 10.1 and 11): 1500 for
    a town, 1650 for any place that raised a wall of its own, 1000 for a village and for whatever has its walls broken
    (its wall's place shut or ruined; with no such place, 30 days after it was stormed)."""
    from app.apps.rpg.rules import economy_figures as F
    from app.apps.rpg.rules.places import standing

    raised = [work for work in standing.all_here(simulation, place, day) if work.kind == standing.WALL]
    town = _s(_d(_d(_model(simulation).get("settlements")).get(place)).get("size")) in F.TOWNS
    if any(not work.in_use for work in raised) or (
            not any(work.place_id for work in raised) and _stormed_lately(simulation, place, day)):
        return 1000
    return RAISED_WALL_K if raised else WALL_K if town else 1000


def _stormed_lately(simulation: Mapping[str, Any], place: str, day: int) -> bool:
    """Whether a place was stormed within ``BREACHED_DAYS``, whoever has held it since."""
    return any(0 <= day - _int(_d(_d(war).get("stormed")).get(place), -999) < BREACHED_DAYS
               for war in S.part(simulation, S.WARS).values())


def _watch_walls(simulation: Mapping[str, Any], place: str, day: int) -> int:
    """What a storming reckons a place's own watch behind: a town's walls as they are, anywhere else never less than
    a town's, as before there were palisades."""
    from app.apps.rpg.rules import economy_figures as F

    level = _walled(simulation, place, day)
    town = _s(_d(_d(_model(simulation).get("settlements")).get(place)).get("size")) in F.TOWNS
    return level if town else max(WALL_K, level)


def _losses(bands: int, k: int) -> int:
    return max(1, -(-bands * k // 1000))


class _Day:
    """The day's working copy of the war's parts, patched as it goes."""

    def __init__(self, simulation: Mapping[str, Any], day: int) -> None:
        self.simulation, self.day = simulation, day
        self.forces = {fid: dict(row) for fid, row in forces(simulation).items()}
        self.sieges = {sid: dict(_d(row)) for sid, row in S.part(simulation, S.SIEGES).items()}
        self.wars = {wid: dict(_d(row)) for wid, row in S.part(simulation, S.WARS).items()}
        self.captives = {cid: dict(_d(row)) for cid, row in S.part(simulation, S.CAPTIVES).items()}
        self.overlay = dict(S.watch_overlay(simulation))
        self.patch: dict[str, dict[str, Any]] = {"forces": {}, "sieges": {}, "wars": {}, "captives": {},
                                                 "watch_overlay": {}}
        self.authority: list[StateChange] = []
        self.events: list[dict[str, str]] = []
        self.requests: dict[str, dict[str, Any]] = {}  # obligations of the resistance's weeks, begun and over
        self.requests_over: list[str] = []

    def set(self, part: str, key: str, row: dict[str, Any] | None) -> None:
        table = getattr(self, "overlay" if part == "watch_overlay" else part)
        if row is None:
            table.pop(key, None)
        else:
            table[key] = row
        self.patch[part][key] = row

    def war_of(self, a: str, b: str) -> str:
        return next((wid for wid, row in sorted(self.wars.items()) if _s(row.get("state")) == "on"
                     and {_s(row.get("a")), _s(row.get("b"))} == {a, b}), "")

    def at_war(self, a: str, b: str) -> bool:
        return bool(self.war_of(a, b))


def _upkeep_short(simulation: Mapping[str, Any], force_id: str, day: int) -> bool:
    rows = _d(_d(_d(_sections.world_economy_of(simulation)).get(_book.LEDGER)).get(_book.OBLIGATIONS))
    return _s(_d(rows.get(f"{day}:upkeep:{force_id}")).get("result")) in ("short", "refused")


def _sustain(run: _Day) -> None:
    fighting = {_s(war.get(side)) for war in run.wars.values() if _s(war.get("state")) == "on" for side in ("a", "b")}
    for fid, force in sorted(run.forces.items()):
        force = dict(force)
        if not _s(force.get("war")) and _s(force.get("polity")) not in fighting \
                and run.day >= _int(force.get("ready")) + LEVY_DAYS:
            run.set("forces", fid, None)  # a levy raised without a war goes home when its days are served
            continue
        morale, supply = _int(force.get("morale"), MORALE), _int(force.get("supply"), SUPPLY)
        if _upkeep_short(run.simulation, fid, run.day):
            morale -= 10
        here = _s(force.get("at"))
        if _friendly(run.simulation, _s(force.get("polity")), here) and here in _d(_model(run.simulation).get("settlements")):
            supply = SUPPLY
        elif _s(_d(force.get("orders")).get("objective")) != "forage":
            supply = max(0, supply - 1)
        if supply == 0:
            morale -= 15
        strength = _int(force.get("strength"))
        if morale < 20:
            strength -= max(1, strength // 5)
        force.update(morale=max(0, min(100, morale)), supply=supply, strength=max(0, strength))
        if strength <= 0:
            run.set("forces", fid, None)
        elif force != run.forces[fid]:
            run.set("forces", fid, force)


def _orders(run: _Day) -> None:
    """The defenders' orders by code: relieve a besieged place of their own, else hold the seat."""
    for fid, force in sorted(run.forces.items()):
        polity = _s(force.get("polity"))
        if _s(_d(force.get("orders")).get("objective")) == "capture":
            continue
        besieged = [row for row in run.sieges.values() if sovereign_of(run.simulation, _s(row.get("place"))) == polity]
        target = next((_s(row.get("place")) for row in sorted(besieged, key=lambda row: _s(row.get("place")))
                       if _int(_d(run.forces.get(_s(row.get("by")))).get("strength")) <= _int(force.get("strength"))), "")
        if target and _d(force.get("orders")).get("target") != target:
            run.set("forces", fid, {**force, "orders": {"kind": "march", "target": target, "objective": "relieve"}})


def _march(run: _Day) -> None:
    for fid, force in sorted(run.forces.items()):
        if _int(force.get("ready")) > run.day:
            continue
        target, here = _s(_d(force.get("orders")).get("target")), _s(force.get("at"))
        if not target or target == here or run.day < _int(force.get("arrives"), 0):
            continue
        if _s(force.get("to")):  # arriving today
            run.set("forces", fid, {**{k: v for k, v in force.items() if k not in ("to", "arrives")},
                                    "at": _s(force["to"])})
            continue
        path = _path(run.simulation, here, target)
        if not path:
            continue
        nxt, days = path[0]
        pace = days * _kit(run.simulation, _s(force.get("polity"))).march_pace
        run.set("forces", fid, {**force, "at": "", "to": nxt, "arrives": run.day + pace, "from": here})


def _battle(run: _Day, place: str, sides: dict[str, list[str]]) -> None:
    """One battle at ``place`` between two polities' forces there."""
    first, second = sorted(sides)
    holder = occupier_of(run.simulation, place) or sovereign_of(run.simulation, place)
    rng = _rng(run.simulation, run.day, "war:battle", place)
    walls = _walled(run.simulation, place, run.day)
    power = {side: sum(_power(run.simulation, run.forces[fid], place, walled_k=walls if side == holder else 1000,
                              holding=side == holder, day=run.day)
                       for fid in sides[side]) for side in (first, second)}
    fought = hero_at(run.simulation, "battle", place, run.day)
    if _s(fought.get("side")) in power:  # the hero's battle scene (section 16)
        side = _s(fought["side"])
        power[side] = max(0, power[side] * (1000 + _int(fought.get("bonus_k"))) // 1000)
    power[first] = power[first] * (850 + rng.randrange(301)) // 1000
    winner, loser = (first, second) if power[first] >= power[second] else (second, first)
    lost = _losses(sum(_int(run.forces[fid].get("strength")) for fid in sides[loser]), 200 + rng.randrange(301))
    charged = any(tactic_of(run.forces[fid], run.day) == "charge" for fid in sides[loser])
    _spread(run, sides[loser], min(lost * (2 if charged else 1), sum(_int(run.forces[fid].get("strength"))
                                                                     for fid in sides[loser])))
    if lost // 3:  # the winner loses a third as many bands, rounded down; a charge doubles its own losses
        doubled = any(tactic_of(run.forces[fid], run.day) == "charge" for fid in sides[winner])
        _spread(run, sides[winner], min(lost // 3 * (2 if doubled else 1),
                                        sum(_int(run.forces[fid].get("strength")) for fid in sides[winner])))
    war_id = run.war_of(first, second)
    if war_id:
        war = dict(run.wars[war_id])
        won = {**_d(war.get("won"))}
        won[winner] = _int(won.get(winner)) + 1
        run.set("wars", war_id, {**war, "won": won, "last": {"day": run.day, "place": place, "winner": winner}})
    for fid in sides[loser]:
        force = run.forces.get(fid)
        if force is None:
            continue
        commander = _s(force.get("commander"))
        if commander and commander != HERO and _rng(run.simulation, run.day, "war:commander", fid).randrange(4) == 0:
            run.set("captives", commander, {"captor": winner, "polity": loser, "since": run.day, "held_at": place,
                                            "rank": "commander"})
            force = {**force, "commander": ""}
        retreat = _nearest_friendly(run.simulation, loser, place)
        if not retreat or _int(force.get("morale")) < 20:
            run.set("forces", fid, None)
        else:
            run.set("forces", fid, {**force, "at": retreat, "orders": {"kind": "hold", "target": retreat,
                                                                       "objective": "defend"}})
    run.events.append({"kind": "battle", "place": place, "winner": winner, "loser": loser})


def _spread(run: _Day, force_ids: list[str], losses: int) -> None:
    """A side's losses split among its forces by strength, the remainder to the largest (ties by id)."""
    bands = {fid: _int(run.forces[fid].get("strength")) for fid in force_ids}
    total = sum(bands.values()) or 1
    taken = {fid: losses * count // total for fid, count in bands.items()}
    rest = losses - sum(taken.values())
    largest = max(sorted(bands), key=lambda fid: bands[fid])
    taken[largest] += rest
    for fid in force_ids:
        left = bands[fid] - taken[fid]
        run.set("forces", fid, {**run.forces[fid], "strength": left} if left > 0 else None)


def _battles(run: _Day) -> None:
    places: dict[str, dict[str, list[str]]] = {}
    for fid, force in sorted(run.forces.items()):
        if _s(force.get("at")):
            places.setdefault(_s(force["at"]), {}).setdefault(_s(force.get("polity")), []).append(fid)
    fought = 0
    for place, sides in sorted(places.items()):
        hostile = sorted({(a, b) for a in sides for b in sides if a < b and run.at_war(a, b)})
        if not hostile or fought >= BATTLES_A_DAY:
            continue
        a, b = hostile[0]
        _battle(run, place, {a: sides[a], b: sides[b]})
        fought += 1


def _occupy(run: _Day, place: str, by: str, force_id: str, how: str) -> None:
    """``how`` the town fell: ``gate``, ``held``, ``starved`` or ``stormed``, the only one that breaks its buildings
    (building-and-places.md, 4)."""
    sovereign = sovereign_of(run.simulation, place)
    rows = [row for row in watch_rows(run.simulation) if settlement_of(_world(run.simulation),
                                                                          _s(_d(row).get("location_id"))) == place
            or _s(_d(row).get("location_id")) == place]
    for row in rows:
        location = _s(_d(row).get("location_id"))
        run.set("watch_overlay", location, {**_d(row), "group_id": by, "npc_ids": [], "occupied_by": by})
    legitimacy = _int(S.polity(run.simulation, sovereign).get("legitimacy"), 60)
    force = run.forces.get(force_id) or {}
    run.authority.append(AuthorityChanged(scope=place, authority={OCCUPIER: by, LAW: by, RESISTANCE: sovereign}))
    war_id = run.war_of(by, sovereign)
    if war_id:
        war = dict(run.wars[war_id])
        held = {**_d(war.get("occupied")), place: {"by": by, "since": run.day, "took": _int(force.get("strength")),
                                                    "resistance": legitimacy, "garrison": force_id, "how": how}}
        breached = {"stormed": {**_d(war.get("stormed")), place: run.day}} if how == "stormed" else {}
        run.set("wars", war_id, {**war, "occupied": held, **breached})
    if force:
        run.set("forces", force_id, {**force, "orders": {"kind": "garrison", "target": place, "objective": "defend"}})
    run.events.append({"kind": "occupied", "place": place, "by": by, "how": how})


def _watch_bands(simulation: Mapping[str, Any], place: str) -> int:
    from app.apps.rpg.rules.politics.effective import effective_laws

    guards = _int(_d(effective_laws(simulation, _model(simulation)).settlements.get(place)).get("guards"))
    return guards // BAND + 1


def _lifted(run: _Day) -> None:
    """A siege ends when its force is gone or has left the place, or its polity is no longer at war with the place's
    sovereign."""
    for siege_id, siege in sorted(run.sieges.items()):
        place, force = _s(siege.get("place")), run.forces.get(_s(siege.get("by"))) or {}
        polity, sovereign = _s(force.get("polity")), sovereign_of(run.simulation, place)
        if not force or _s(force.get("at")) != place or polity == sovereign or not run.at_war(polity, sovereign):
            run.set("sieges", siege_id, None)


def _sieges(run: _Day) -> None:
    _lifted(run)
    for fid, force in sorted(run.forces.items()):
        orders = _d(force.get("orders"))
        place, polity = _s(orders.get("target")), _s(force.get("polity"))
        if _s(force.get("at")) != place or _s(orders.get("objective")) != "capture" or not place:
            continue
        sovereign = sovereign_of(run.simulation, place)
        if occupier_of(run.simulation, place) == polity or sovereign == polity or not run.at_war(polity, sovereign):
            continue
        defenders = [other for other, row in run.forces.items() if _s(row.get("at")) == place
                     and run.at_war(polity, _s(row.get("polity")))]
        if defenders:
            continue
        siege_id = f"siege:{place}"
        siege = run.sieges.get(siege_id) or {"place": place, "by": fid, "since": run.day}
        if siege_id not in run.sieges:
            run.set("sieges", siege_id, siege)
            run.events.append({"kind": "besieged", "place": place, "by": polity})
        if _s(hero_at(run.simulation, "gate", place, run.day).get("for")) == polity:  # the hero opened a gate
            run.set("sieges", siege_id, None)
            _occupy(run, place, polity, fid, "gate")
            continue
        if not (siege := _sallied(run, siege_id, siege, fid, sovereign)):
            continue
        days = run.day - _int(siege.get("since"))
        if _s(orders.get("kind")) == "hold":  # a corporation holds a district until it's theirs
            if days >= HOLD_DAYS:
                run.set("sieges", siege_id, None)
                _occupy(run, place, polity, fid, "held")
            continue
        short = max(G.short_staples(run.simulation, place).values(), default=0)
        watch = _watch_bands(run.simulation, place) * 2 * 1000 * MORALE // 50 * _watch_walls(run.simulation, place, run.day) // 1000
        if short >= SURRENDER_DAYS or _power(run.simulation, force, place) >= 2 * watch:
            run.set("sieges", siege_id, None)
            _occupy(run, place, polity, fid, "starved" if short >= SURRENDER_DAYS else "stormed")


def _sallied(run: _Day, siege_id: str, siege: dict[str, Any], fid: str, sovereign: str) -> dict[str, Any] | None:
    """The siege after the hero's sally of the day (section 16): one that told costs the besiegers bands, heart and a
    day of the siege; spent or without heart, they give the place up (None). A siege stands only where no defending
    force does, so no battle would read the hero's part."""
    sally = hero_at(run.simulation, "battle", _s(siege.get("place")), run.day)
    fought, bonus = _int(sally.get("day"), -9), _int(sally.get("bonus_k"))
    if _s(sally.get("side")) != sovereign or bonus <= 0 or _int(siege.get("sallied"), -9) == fought:
        return siege
    force = run.forces[fid]
    left = _int(force.get("strength")) - _losses(_int(force.get("strength")), bonus)
    morale = max(0, _int(force.get("morale"), MORALE) - SALLY_MORALE)
    place, polity = _s(siege.get("place")), _s(force.get("polity"))
    run.events.append({"kind": "sallied", "place": place, "by": polity})
    if left > 0 and morale >= 20:
        run.set("forces", fid, {**force, "strength": left, "morale": morale})
        siege = {**siege, "sallied": fought, "since": min(run.day, _int(siege.get("since")) + 1)}
        run.set("sieges", siege_id, siege)
        return siege
    home = _nearest_friendly(run.simulation, polity, place) if left > 0 else ""
    run.set("forces", fid, {**force, "strength": left, "morale": morale, "at": home,
                            "orders": {**_d(force.get("orders")), "kind": "hold", "target": home, "objective": "defend"}}
            if home else None)
    run.set("sieges", siege_id, None)
    run.events.append({"kind": "lifted", "place": place, "by": polity})
    return None


def _liberated(run: _Day, war_id: str, place: str) -> None:
    war = dict(run.wars[war_id])
    held = {key: value for key, value in _d(war.get("occupied")).items() if key != place}
    run.set("wars", war_id, {**war, "occupied": held})
    sovereign = sovereign_of(run.simulation, place)  # a sovereign that won the place has its law back (section 4)
    law = sovereign if sovereignty_set(run.simulation, place) and LAW in _kit(run.simulation, sovereign).takes \
        else None
    run.authority.append(AuthorityChanged(scope=place, authority={OCCUPIER: None, LAW: law, RESISTANCE: None}))
    restored = A.watch_taken(run.simulation, place, sovereign) if law else {}
    for location, row in sorted(run.overlay.items()):
        if _s(_d(row).get("occupied_by")) and (location == place or settlement_of(_world(run.simulation), location) == place):
            run.set("watch_overlay", location, restored.get(location))


def _abandoned(run: _Day) -> None:
    """An occupation ends when no force of its occupier stands at the place: its garrison beaten, routed or gone
    (section 14)."""
    for war_id, war in sorted(run.wars.items()):
        for place, row in sorted(_d(war.get("occupied")).items()):
            by = _s(_d(row).get("by"))
            if not any(_s(force.get("polity")) == by and _s(force.get("at")) == place for force in run.forces.values()):
                _liberated(run, war_id, place)
                run.events.append({"kind": "left", "place": place})


def _held(run: _Day) -> dict[str, tuple[str, dict[str, Any]]]:
    return {place: (war_id, _d(row)) for war_id, war in sorted(run.wars.items())
            for place, row in sorted(_d(war.get("occupied")).items())}


def _keep(run: _Day, war_id: str, place: str, row: dict[str, Any]) -> None:
    run.set("wars", war_id, {**run.wars[war_id], "occupied": {**_d(run.wars[war_id].get("occupied")), place: row}})


def _supported(run: _Day) -> None:
    """The weeks the sovereigns paid the resistance, settled today (section 14)."""
    from app.apps.rpg.rules.politics import resistance

    over, paid = resistance.paid_today(run.simulation, run.day)
    run.requests_over += over
    held = _held(run)
    for place in paid:
        if place in held:
            war_id, row = held[place]
            _keep(run, war_id, place, {**row, "paid": _int(row.get("paid")) + 1})


def _risings(run: _Day, week: int, hero_at: str | None = None) -> list[StateChange]:
    """The week's risings, and the end of the hero's promise to fight in one."""
    from app.apps.rpg.rules.politics import resistance
    from app.apps.rpg.rules.settings import amount

    now, setting = run.day // max(1, week), amount(run.simulation, "politics")
    over, promised = resistance.promise_over(run.simulation, now)
    if promised not in _held(run):
        promised = ""  # freed since by other means: there is nothing left to rise against
    came = bool(promised) and resistance.hero_counts(run.simulation, promised, now, hero_at)
    if promised and not came:
        run.events.append({"kind": "rising_missed", "place": promised})
    rolled = set()
    for war_id, war in sorted(run.wars.items()):
        for place, row in sorted(_d(war.get("occupied")).items()):
            row = _d(row)
            garrison = run.forces.get(_s(row.get("garrison"))) or {}
            hero = came and place == promised
            chance = resistance.chance(setting, hero=hero, paid=_int(row.get("paid")))
            if not chance or not resistance.possible(row, _int(garrison.get("strength"))):
                continue
            rolled.add(place)
            theirs = {"hero": "yes"} if hero else {}
            if _rng(run.simulation, now, "war:rising", place).randrange(1000) < chance:
                if garrison:
                    run.set("forces", _s(row.get("garrison")), None)
                _liberated(run, war_id, place)
                run.events.append({"kind": "liberated", "place": place, **theirs})
            else:
                _keep(run, war_id, place, {**{key: value for key, value in row.items() if key != "paid"},
                                           "resistance": _int(row.get("resistance")) // 2})
                run.events.append({"kind": "rising_failed", "place": place, "by": _s(row.get("by")), **theirs})
    if came and promised not in rolled:
        run.events.append({"kind": "rising_off", "place": promised})
    upkeep = _band_upkeep(run.simulation) * max(1, week)
    run.requests = resistance.payments(run.simulation, list(_held(run)), day=run.day, upkeep=upkeep)
    return over


def score(war: Mapping[str, Any], side: str) -> int:
    """A side's war score, 0 to 100: 70% its share of the battles won, 30% its share of the contested places held."""
    won = _d(war.get("won"))
    battles = sum(_int(value) for value in won.values())
    held = _d(war.get("occupied"))
    places = len(held) or 0
    share_won = 100 * _int(won.get(side)) // battles if battles else 0
    share_held = 100 * sum(1 for row in held.values() if _s(_d(row).get("by")) == side) // places if places else 0
    return (70 * share_won + 30 * share_held) // 100


def _peace(run: _Day) -> list[StateChange]:
    from app.apps.rpg.foundation.state.changes import DiplomacyMoved

    out: list[StateChange] = []
    offers = S.part(run.simulation, S.OFFERS)
    for war_id, war in sorted(run.wars.items()):
        if _s(war.get("state")) != "on":
            continue
        a, b, aim = _s(war.get("a")), _s(war.get("b")), _s(war.get("aim"))
        need = NEED.get(aim, NEED_ELSE)
        for winner, loser in ((a, b), (b, a)):
            offer_id = f"offer:peace:{war_id}"
            standing = _d(offers.get(offer_id))
            fresh = not standing or (_s(standing.get("state")) == "refused" and run.day - _int(standing.get("day")) >= 7)
            if score(war, winner) >= need and fresh:
                terms = {"aim": aim if winner == a else "punishment", "war": war_id,
                         "place": _s(war.get("place")) if winner == a else ""}
                out.append(DiplomacyMoved(polity_id=winner, day=run.day, offers={offer_id: {
                    "kind": "peace", "from": winner, "to": loser, "day": run.day, **terms}}))
                break
        else:
            if run.day - _int(war.get("since")) >= WHITE_PEACE_DAYS and max(score(war, a), score(war, b)) < 50:
                out += ended(run.simulation, war_id, run.day, run=run)
    return out


def ended(simulation: Mapping[str, Any], war_id: str, day: int, *, ceded: str = "", to: str = "",
          run: _Day | None = None) -> list[StateChange]:
    """A war ended: every occupation of it ended (a ceded place's sovereignty to ``to``), its forces home and
    disbanded, its captives released, the relation back to peace."""
    from app.apps.rpg.rules.politics.relations import key

    inside = run is not None  # within the day's run, whose own change carries the patch and authority
    run = run or _Day(simulation, day)
    war = dict(run.wars.get(war_id) or {})
    a, b = _s(war.get("a")), _s(war.get("b"))
    for place in sorted(_d(war.get("occupied"))):
        _liberated(run, war_id, place)
    if ceded:
        takes = _kit(simulation, to).takes
        run.authority.append(AuthorityChanged(scope=ceded, authority={
            LAW: None, **A.taken(takes, to), OCCUPIER: None, RESISTANCE: None}))
        for location, row in sorted((A.watch_taken(simulation, ceded, to) if LAW in takes else {}).items()):
            run.set("watch_overlay", location, row)
    for siege_id, siege in sorted(run.sieges.items()):  # its sieges lifted
        force = run.forces.get(_s(siege.get("by"))) or {}
        sides = {_s(force.get("polity")), sovereign_of(run.simulation, _s(siege.get("place")))}
        if not force or _s(force.get("war")) == war_id or sides == {a, b}:
            run.set("sieges", siege_id, None)
    for fid, force in sorted(run.forces.items()):
        if _s(force.get("war")) == war_id:
            run.set("forces", fid, None)
    for person, row in sorted(run.captives.items()):
        if {_s(row.get("captor")), _s(row.get("polity"))} == {a, b}:
            run.set("captives", person, None)
    run.set("wars", war_id, {**dict(run.wars.get(war_id) or war), "state": "ended", "ended": day})
    if inside:
        return [WarMoved(polity_id=a or b, day=day, relations={key(a, b): None})]
    return [WarMoved(polity_id=a or b, day=day, relations={key(a, b): None}, obligations_ended=_ended_upkeep(run),
                     **{part: dict(rows) for part, rows in run.patch.items() if rows}), *run.authority]


def _ended_upkeep(run: _Day) -> list[str]:
    """The upkeep of the forces gone today: it ends with them."""
    kept = S.part(run.simulation, S.OBLIGATIONS)
    return sorted(f"upkeep:{fid}" for fid, row in run.patch["forces"].items()
                  if row is None and f"upkeep:{fid}" in kept)


def captive_vacant(simulation: Mapping[str, Any], person: str, day: int) -> bool:
    """A captive of rank held more than 14 days: their office stands vacant (section 6)."""
    row = _d(S.part(simulation, S.CAPTIVES).get(person))
    return bool(row) and day - _int(row.get("since")) > CAPTIVE_DAYS


def day(simulation: Mapping[str, Any], *, day: int, week: int, week_end: bool, hero_at: str | None = None
        ) -> tuple[list[StateChange], list[dict[str, str]]]:
    """The day's war, after every polity's day: upkeep and supply, orders, marches, battles, sieges and occupation,
    risings at the week's end, and peace offered or a white peace. ``hero_at``: ``""`` while the hero is on the road."""
    if not S.part(simulation, S.WARS) and not S.part(simulation, S.FORCES):
        return [], []
    run = _Day(simulation, day)
    _sustain(run)
    _lifted(run)  # before the defenders' orders, which march to relieve a siege
    _orders(run)
    _march(run)
    _battles(run)
    _abandoned(run)
    _sieges(run)
    _supported(run)
    over = _risings(run, week, hero_at) if week_end else []
    peace = _peace(run)
    first = next(iter(sorted(S.polities(simulation))), "")
    patch = {part: dict(rows) for part, rows in run.patch.items() if rows}
    out: list[StateChange] = ([WarMoved(polity_id=first, day=day, obligations=run.requests,
                                        obligations_ended=[*_ended_upkeep(run), *run.requests_over], **patch)]
                              if (patch or run.requests or run.requests_over) and first else [])
    return [*out, *run.authority, *peace, *over], run.events


__all__ = ["BAND", "RAISE_DAYS", "blockaded", "captive_vacant", "day", "declared", "ended", "enemies", "forces",
           "levy_bands", "raised", "score", "seat_of", "wars"]
