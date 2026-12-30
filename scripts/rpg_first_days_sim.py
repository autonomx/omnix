"""A poor hero's first ten days (docs/rpg/improvements-after-vesper-9.md, 3): whether paid work alone keeps one fed.

A hero who starts with no coin and no food only works: they take on hands' work while someone wants them, eat what the
game feeds them, buying the cheapest food for its worth where it has none, and in the evening pay for the cheapest bed there is once food is paid for, or
sleep rough. Each day is played on the turn pipeline's own rules in memory, as ``rpg_balance_sim`` plays a campaign, at
the prices the campaign has (``normal``) or with every market as short of goods and the roads as choked as they get
(``high``, held so for the whole run). ``played`` gives the days of one run and ``missed`` what a run fails of.

    python scripts/rpg_first_days_sim.py <launched session.json> [...] [--runs 10] [--output days.json]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Iterator, Mapping
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from typing import Any
from unittest.mock import patch

if __name__ == "__main__":
    sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]

import rpg_balance_sim as sim
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.settlements import land_of

DAYS = 10
HUNGRY = 60  # the game's own hunger warning
# How far the last three days' average hunger may stand above that of days two to four: what one coarse ration more or
# less in three days moves it by, since four last three days and the two spans fall anywhere in that round.
CREEP = 10
# The game feeds the hero by itself, out of the pack or for coin, before this (after-hollowmere-plan.md, 3): they buy food
# by hand only when it had none for them. Bought by hand at 32, a short purse went on snacks, twice the price of a ration.
EATS_AT, DRINKS_AT = 60, 40
WAKES, WORKS_UNTIL, BED = 6, 19, 21  # hours of the day
DAY, HOUR, NIGHT = 1_440, 60, 480
TURNS_A_DAY = 60  # more than any day needs: a run that passes it is stuck


@contextmanager
def prices(level: str) -> Iterator[None]:
    """``high``: every market's goods at the most their price rises to for want of them, and the roads choked."""
    if level != "high":
        yield
        return
    from app.apps.rpg.rules.economy import quotes, wares
    from app.apps.rpg.rules import economy_figures as figures

    with patch.object(quotes, "factor", lambda *_, **__: figures.STALL_FACTOR_CAP_K), \
            patch.object(wares, "choked", lambda *_, **__: True):
        yield


def penniless(session: Mapping[str, Any], run: int) -> dict[str, Any]:
    """The campaign as it opens, its hero without coin or food; ``run`` names its dice."""
    from app.apps.rpg.rules.player.player_progression_state import ensure_player_progression_state
    from app.apps.rpg.rules.survival import nourishment
    from app.apps.rpg.session.public_state_bridge import hydrate_simulation_player

    document = hydrate_simulation_player(deepcopy(dict(session)))
    simulation = document["simulation_state"]
    hero = simulation["player_state"] = ensure_player_progression_state(simulation["player_state"])
    ledger = _d(_d(simulation.get("world_economy")).get("ledger"))
    ledger["base"] = int(ledger.get("base") or 0) - sim._purse(document)  # the world's own coin still adds up
    store = hero["inventory_state"]
    hero["currency"], store["currency"] = {"copper": 0}, {"copper": 0}
    store["items"] = [row for row in _l(store.get("items")) if nourishment(simulation, _d(row)).get("need") != "hunger"]
    state = document["state"]
    state["turn_count"] = int(state.get("turn_count") or 0) + 1_000 * run
    return document


def _simulation(document: Mapping[str, Any]) -> dict[str, Any]:
    return _d(document.get("simulation_state"))


def _now(document: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(_simulation(document))


def _need(document: Mapping[str, Any], name: str) -> int:
    return int(_d(_simulation(document).get("survival")).get(name) or 0)


def _food_carried(document: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.survival import nourishment

    return next((_d(row) for row in _l(_d(sim._player(document).get("inventory_state")).get("items"))
                 if nourishment(_simulation(document), _d(row)).get("need") == "hunger"), {})


def _offers(document: Mapping[str, Any], kinds: set[str]) -> list[tuple[int, dict[str, Any], dict[str, Any]]]:
    """What is let or sold of these kinds in the hero's settlement: (its price today, the offer, its seller)."""
    from app.apps.rpg.rules.economy.market_trade import market_here
    from app.apps.rpg.rules.economy.trade import offers_of, price_of

    simulation, world = _simulation(document), sim._world(document)
    market, places = market_here(simulation), _d(world.get("locations"))
    found = []
    for provider in map(_d, _d(world.get("providers")).values()):
        place = _d(places.get(_s(provider.get("location_id"))))
        if market and _s(land_of(place).get("settlement")) == market:
            for offer in offers_of(simulation, provider):
                if _s(offer.get("service_kind")) in kinds:
                    found.append((price_of(simulation, provider, offer)[0], offer, provider))
    return found


def _food(document: Mapping[str, Any]) -> tuple[int, dict[str, Any], dict[str, Any]] | None:
    """The food that stills the most hunger for its coin here, of what the purse runs to."""
    from app.apps.rpg.rules.survival import QUALITY_RELIEF

    best, most = None, 0.0
    for price, offer, provider in _offers(document, {"staples", "meal", "food", "drink_meal"}):
        added = [_d(row) for row in _l(_d(offer.get("effects")).get("items_added"))]
        kcal = int(offer.get("kcal") or (added[0].get("kcal") if added else 0) or 0)
        worth = kcal * QUALITY_RELIEF.get(_s(offer.get("quality")) or "plain", 100) / max(1, price)
        if kcal and price <= sim._purse(document) and worth > most:
            best, most = (price, offer, provider), worth
    return best


def _towns(document: Mapping[str, Any]) -> set[str]:
    """Where there is work and a bed is let: the places a hero without either makes for."""
    from app.apps.rpg.rules.economy.trade import offers_of

    simulation, world = _simulation(document), sim._world(document)
    let = {_s(provider.get("location_id")) for provider in map(_d, _d(world.get("providers")).values())
           if any(_s(offer.get("service_kind")) == "lodging" for offer in offers_of(simulation, provider))}
    return {place for place in let if _s(land_of(_d(_d(world.get("locations")).get(place))).get("settlement"))}


def _to(document: Mapping[str, Any], places: set[str]) -> tuple[str, dict[str, Any]] | None:
    step = sim._path_to(document, places)
    return (f"go to {sim._name(document, step)}", {}) if step else None


def _bought(document: Mapping[str, Any], offer: Mapping[str, Any], provider: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    """The line that buys an offer where its seller stands, or that goes there first."""
    place = _s(provider.get("location_id"))
    if place != sim._here(document) and (walk := _to(document, {place})):
        return walk
    return (f"I buy {_s(offer.get('label'))} from {_s(provider.get('provider_name'))}.",
            {"family": "buy", "target_id": _s(offer.get("offer_id")), "target_kind": "offer", "confidence": 1.0})


def _asleep(document: Mapping[str, Any], kind: str) -> tuple[str, dict[str, Any]]:
    """Until six, or a night's length from an hour too late for that."""
    late = (WAKES * HOUR - _now(document)) % DAY < NIGHT
    return "I sleep until six." if not late else "I sleep.", {
        "family": "rest", "confidence": 1.0, "slots": {"rest": kind, **({} if late else {"until_hour": WAKES})}}


def _night(document: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    """To bed: the one paid for, else the cheapest the purse runs to, else rough."""
    simulation = _simulation(document)
    for service in map(_d, _l(simulation.get("active_services"))):
        if service.get("service_kind") == "lodging" and service.get("status") == "active":
            place = _s(_d(_d(sim._world(document).get("providers")).get(_s(service.get("provider_id")))).get("location_id"))
            return _to(document, {place}) if place != sim._here(document) and _to(document, {place}) else _asleep(document, "sleep")
    beds = sorted(((price, _s(offer.get("offer_id")), offer, provider)
                   for price, offer, provider in _offers(document, {"lodging"}) if price <= sim._purse(document)),
                  key=lambda row: row[:2])
    return _bought(document, beds[0][2], beds[0][3]) if beds else _asleep(document, "camp")


def _next(document: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    """What a hero who only works does next, and what it is read as ({}: read as the scripted model reads it)."""
    from app.apps.rpg.rules import survival
    from app.apps.rpg.rules.economy import livelihood
    from app.apps.rpg.rules.economy.market_trade import market_here

    simulation = _simulation(document)
    if _d(simulation.get("combat_state")).get("active") is True:
        return sim._command(document, 1), {}
    if _need(document, "thirst") >= DRINKS_AT:
        if int(_d(_d(simulation.get("survival")).get("waterskin")).get("draughts") or 0) > 0:
            return "I drink from my Waterskin.", {}
        if survival.waterskins(simulation) and survival.fills_freely(simulation, sim._here(document)):
            return "I fill my waterskin.", {}
    if _need(document, "hunger") >= EATS_AT:
        carried = _food_carried(document)
        if carried:
            return f"I eat the {_s(carried.get('name'))}.", {"family": "use_item", "target_id": _s(carried.get("item_id")),
                                                             "target_kind": "item", "confidence": 1.0}
        if food := _food(document):
            return _bought(document, food[1], food[2])
    if not market_here(simulation) and (walk := _to(document, _towns(document))):
        return walk
    hour = _now(document) % DAY // HOUR
    if WAKES <= hour < WORKS_UNTIL and livelihood.hours_left_today(simulation) > 0 and livelihood.openings(simulation):
        return "I look for work and do it.", {"family": "work", "confidence": 1.0}
    if WAKES <= hour < BED:
        return "I let the hours go by.", {"family": "wait", "confidence": 1.0, "slots": {"until_hour": BED}}
    return _night(document)


def played(session: Mapping[str, Any], *, run: int = 0, level: str = "normal", days: int = DAYS) -> list[dict[str, Any]]:
    """One run's days: hunger (its average over the hours and its most), what was eaten, earned and spent, the purse
    at the day's end and how the night was slept (``bed``, ``rough``)."""
    document = penniless(session, run)
    start = _now(document) // DAY
    rows = [{"day": number + 1, "most_hunger": 0, "eaten": [], "earned": 0, "food": 0, "bed": 0, "slept": "",
             "purse": 0, "lines": []} for number in range(days)]
    hunger: list[list[tuple[int, float]]] = [[] for _ in rows]
    with prices(level):
        for _ in range(days * TURNS_A_DAY):
            began = _now(document)
            day = max(0, began // DAY - start - (began % DAY < WAKES * HOUR))  # past midnight is still the evening's
            if day >= days:
                break
            row, (text, reading) = rows[day], _next(document)
            before, purse, asleep = _need(document, "hunger"), sim._purse(document), text.startswith("I sleep")
            food = _food_carried(document) if text.startswith("I eat") else {}
            bed = asleep and _d(reading.get("slots")).get("rest") == "sleep"
            document, went = sim._turn(document, text, reading or None)
            if not went:
                raise RuntimeError(f"no rule plays {text!r} on day {day + 1}")
            minutes, after = _now(document) - began, _need(document, "hunger")
            hunger[day].append((minutes, (before + after) / 2))
            row["most_hunger"] = max(row["most_hunger"], after)
            coin = sim._purse(document) - purse
            row["earned"] += max(0, coin)
            row["bed" if _let(session, reading) else "food"] += max(0, -coin)
            if food:
                row["eaten"].append(_s(food.get("name")))
            if asleep and minutes >= 4 * HOUR:
                row["slept"] = "bed" if bed else "rough"
            row["purse"] = sim._purse(document)
            row["lines"].append(text)
        else:
            raise RuntimeError("the days did not pass")
    for row, parts in zip(rows, hunger):
        spent = sum(minutes for minutes, _ in parts)
        row["hunger"] = round(sum(minutes * value for minutes, value in parts) / spent, 1) if spent else 0.0
    return rows


def _let(session: Mapping[str, Any], reading: Mapping[str, Any]) -> bool:
    """Whether a reading buys a bed."""
    return any(_s(_d(offer).get("offer_id")) == _s(reading.get("target_id")) and _s(_d(offer).get("service_kind")) == "lodging"
               for offers in _d(sim._world(session).get("offers")).values() for offer in _l(offers))


def missed(rows: list[dict[str, Any]], level: str = "normal") -> list[str]:
    """What a run fails of, from the day after its first pay: hungry to the warning, a night without a paid bed (at
    normal prices), hunger creeping up."""
    first = next((index for index, row in enumerate(rows) if row["earned"]), None)
    if first is None:
        return ["no work was found"]
    after = rows[first + 1:]
    found = [f"day {row['day']}: hunger {row['most_hunger']}" for row in after if row["most_hunger"] >= HUNGRY]
    if level == "normal":
        found += [f"day {row['day']}: slept {row['slept'] or 'nowhere'}" for row in after if row["slept"] != "bed"]
    early, late = ([row["hunger"] for row in part] for part in (rows[1:4], rows[-3:]))
    if sum(late) / len(late) - sum(early) / len(early) > CREEP:
        found.append(f"hunger creeps from {sum(early) / len(early):.0f} to {sum(late) / len(late):.0f}")
    return found


def judged(session: Mapping[str, Any], level: str = "normal", runs: int = 10) -> dict[str, Any]:
    """``runs`` runs of one opening: how many pass, what the others fail of, and every day of each."""
    all_rows = [played(session, run=run, level=level) for run in range(runs)]
    fails = {run: lines for run, rows in enumerate(all_rows) if (lines := missed(rows, level))}
    return {"level": level, "runs": runs, "passed": runs - len(fails), "missed": fails, "days": all_rows}


def _judged_file(path: Path, level: str, runs: int) -> dict[str, Any]:
    logging.disable(logging.CRITICAL)  # no database here: what the maps lack of it is no matter
    return judged(json.loads(path.read_text(encoding="utf-8")), level, runs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sessions", nargs="+", type=Path)
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    jobs = [(path, level) for path in args.sessions for level in ("normal", "high")]
    report = {}
    with ProcessPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for (path, level), result in zip(jobs, pool.map(_judged_file, *zip(*jobs), [args.runs] * len(jobs))):
            report[f"{path.stem} {level}"] = result
            print(path.stem, level, f"{result['passed']}/{result['runs']}", result["missed"] or "", flush=True)
            for row in result["days"][0]:
                print("  ", {key: value for key, value in row.items() if key != "lines"})
    if args.output:
        args.output.write_text(json.dumps({"days": DAYS, "openings": {
            name: {**result, "days": [[{key: value for key, value in row.items() if key != "lines"} for row in rows]
                                      for rows in result["days"]]} for name, result in report.items()}},
            separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
