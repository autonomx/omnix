"""What the tables and the contests pay (docs/rpg/design/leisure.md, scenario 17): 60 days beside an hour's work.

``rpg_economy_sim.py`` runs it with its other bands on every fixture campaign, and ``pays`` is what the shipped worlds'
own test calls. In every market, by the rules' own figures and throws (``leisure.highest_stake``, ``day_limit``,
``rounds``, ``contests.bracket``, ``prizes``):

- **stays**: a hero with the best lead there is, who plays for the most each time, against as many as a town has, until
  the day's limit or the day's ten hours are out, and enters every contest that falls in the days;
- **moves**: the same, a day in each of two markets with a road between them, the road's hours counted;
- **cheats**: the same with a cheat in every game, one a day with each person, at two bonuses to the check, in the
  fullest public place of the town in the evening: with the fines, as if every report were made and paid, and how many
  people a hundred tries leave who saw it and play no more.

Many heroes play each market, so that a figure is the rule's and not one hero's luck. The band: honest play earns less
an hour than the market's work, the lower of the two where the hero moves. What a cheat earns is reported and held to
nothing (Q-1076).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.rules import contests as K
from app.apps.rpg.rules import leisure as L
from app.apps.rpg.rules.fight_core import deterministic_roll
from app.apps.rpg.rules.crime import cheat, law, notice as N, record, steal
from app.apps.rpg.rules.economy import livelihood, market_trade
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.foundation.state.settlements import settlement_at

DAYS = 60
HEROES = 40
OPPONENTS = 12  # more than ten hours have room for
TABLE_HOURS = 10  # a day at the table, as long as a day of paid work
STAND_IN = {"id": "a-game-of-skill", "name": "a game of skill", "kind": L.SKILL}  # for a world that has dice alone
BONUSES = (3, 6)
CHEATS = 60  # tries with each person present
EVENING = 19 * 60
REPORTED = frozenset({"arrest", "call", "report_later"})


def _strong(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The campaign with a hero nobody has less than the best lead against."""
    player = dict(simulation.get("player_state") or {})
    return {**simulation, "leisure": {}, "player_state": {**player, "stats": {
        **(player.get("stats") or {}), **dict.fromkeys(("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"), 20)}}}


def _game(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return next((row for row in L.games(simulation) if row["kind"] != L.CHANCE), STAND_IN)


def _evening(simulation: Mapping[str, Any], market: str, game: Mapping[str, Any], key: tuple[Any, ...], hours: int
             ) -> tuple[int, int]:
    """One day at the table: (coin, hours)."""
    top, limit = L.highest_stake(simulation, market), L.day_limit(simulation, market)
    net = played = 0
    for who in range(OPPONENTS):
        left = top * deterministic_roll(f"sim:brought:{key}:{who}", *L.BROUGHT)
        for again in range(L.SITTINGS_A_DAY):
            stake = min(top, left, limit - net)
            if stake <= 0 or played >= hours:
                break
            _thrown, result = L.rounds(simulation, ("sim", *key, who, again), game, L.LEAD_MOST)
            moved = {"won": stake, "lost": -stake}.get(result, 0)
            net, left, played = net + moved, left - max(0, moved), played + 1
    return net, played


def _first_day(simulation: Mapping[str, Any], town: str) -> int:
    """The day the count begins: so that the town's next contest falls in the middle of it."""
    today = L.today(simulation)
    return max(today, next((day for day in range(today, today + 366) if K.contest_of(simulation, town, day)), 0) - DAYS // 2)


def _contest(simulation: Mapping[str, Any], town: str, market: str, day: int, hero: int) -> tuple[int, int] | None:
    """(coin, hours) of the town's contest that day, with eight in it; ``None`` where there is none."""
    held = K.contest_of(simulation, town, day)
    if held is None:
        return None
    rivals = [*K.drawn(simulation, held), *(f"sim:{at}" for at in range(K.SIZES[0]))][: K.SIZES[0] - 1]
    fee = max(1, F.half_up(livelihood.hourly_k(simulation, market), 2 * F.K))
    pays = K.prizes(simulation, held._replace(market=market), fee, K.SIZES[0])
    final = K.bracket(simulation, held._replace(id=f"{held.id}:sim:{hero}"), [K.HERO, *rivals])[-1]
    won = pays.first if final.winner == K.HERO else pays.second if K.HERO in (final.first, final.second) else 0
    return won - fee, 1


def _stays(simulation: Mapping[str, Any], market: str) -> dict[str, Any]:
    game, first = _game(simulation), _first_day(simulation, market)
    coin = hours = contests = prizes = 0
    for hero in range(HEROES):
        for day in range(first, first + DAYS):
            entered = _contest(simulation, market, market, day, hero)
            if entered:
                coin, hours, contests, prizes = coin + entered[0], hours + entered[1], contests + 1, prizes + entered[0]
            won, played = _evening(simulation, market, game, (market, hero, day), TABLE_HOURS - (1 if entered else 0))
            coin, hours = coin + won, hours + played
    return {"coin_k": round(1000 * coin / hours), "a_day": round(coin / HEROES / DAYS, 2),
            "hours_a_day": round(hours / HEROES / DAYS, 1), **({"contest": round(prizes / contests, 2)} if contests else {})}


def _moves(simulation: Mapping[str, Any], first: str, second: str, days: int) -> int:
    """Coin an hour, in thousandths, a day in each of two markets and the road between them each time."""
    game, coin, hours = _game(simulation), 0, 0
    for hero in range(HEROES):
        for turn in range(DAYS // (1 + days)):
            market = (first, second)[turn % 2]
            won, played = _evening(simulation, market, game, (first, second, hero, turn), TABLE_HOURS)
            coin, hours = coin + won, hours + played + days * TABLE_HOURS
    return round(1000 * coin / hours)


def _at_the_fullest(simulation: Mapping[str, Any], town: str) -> tuple[dict[str, Any], list[str]]:
    """The hero in the place of a town with the most people to play with in the evening, and those people."""
    from app.apps.rpg.rules import routines

    best: tuple[dict[str, Any], list[str]] = ({}, [])
    minute = L.today(simulation) * K.DAY + EVENING
    evening = {**simulation, "environment": {**(simulation.get("environment") or {}), "absolute_minutes": minute}}
    where = routines.whereabouts({**evening, "present_npc_state": {}}, minute, hero_at="nowhere")
    for place in sorted(L.world_of(simulation).get("locations") or {}):
        if settlement_at(simulation, place) != town:
            continue
        present = sorted(who for who, at in where.items() if at.location_id == place)
        there = {**evening, "present_npc_state": {"location_id": place, "present_npc_ids": present}, "player_state": {
            **simulation["player_state"], "location_id": place, "current_location_id": place}}
        people = [who for who in routines.present_now(there)[1] if not L.not_with(there, who) and not L.for_nothing(there, who)]
        if len(people) > len(best[1]):
            best = there, people
    return best


def _cheats(simulation: Mapping[str, Any], market: str, bonus: int) -> dict[str, Any]:
    """Coin an hour in thousandths before and after the fines, and the tables closed in a hundred tries."""
    there, people = _at_the_fullest(simulation, market)
    if not people:
        return {}
    stake, game, law_id = (L.highest_stake(there, market), _game(there),
                           law.law_at(there, there["player_state"]["location_id"]))
    own = {**there, "player_state": {**there["player_state"], "stats": {}, "attributes": {}}}
    coin = fines = minutes = closed = tries = 0
    for who in people:
        present = N.present(there, who)
        level = steal.difficulty(there, present, pocket=True, covered=False) - bonus
        for again in range(CHEATS):
            key, tries = f"sim:{market}:{who}:{again}", tries + 1
            band = steal._check(own, who, turn_key=key, level=level)[0]
            scene = N.hero_scene(there, present, law_id=law_id)
            noticed = N.notices_in(there, scene, band=band, kind=cheat.KIND, turn_key=key)
            caught, won = who in noticed, 0
            if not caught:
                result = "won" if band in cheat.WINS else L.rounds(there, ("sim", key), game, L.LEAD_MOST)[1]
                coin += {"won": stake, "lost": -stake}.get(result, 0)
                won = stake if band in cheat.WINS else 0
            minutes += cheat.BROKEN_OFF if caught else L.SITTING
            closed += len(noticed)
            decided = N.decisions_in(there, scene, noticed, took=bool(won))
            if any(row["decision"] in REPORTED for row in decided):
                fines += record.fine_of(there, law_id, cheat.KIND, won)[0]
    return {"coin_k": round(60_000 * coin / minutes), "after_fines_k": round(60_000 * (coin - fines) / minutes),
            "people": len(people), "closed_in_100": round(100 * closed / tries)}


def pays(name: str, simulation: Mapping[str, Any]) -> dict[str, Any]:
    """One world's tables and contests, held to the band."""
    broken: list[str] = []
    markets: dict[str, Any] = {}
    roads: dict[str, Any] = {}
    if market_trade.active(simulation):
        strong, model = _strong(simulation), market_trade.model_of(simulation)
        for market in sorted(model["settlements"]):
            work = livelihood.hourly_k(simulation, market)
            honest = _stays(strong, market)
            markets[market] = {"work_k": work, "honest": honest,
                               **{f"cheat +{bonus}": found for bonus in BONUSES if (found := _cheats(strong, market, bonus))}}
            if honest["coin_k"] >= work:
                broken.append(f"{name}: an honest hero makes {honest['coin_k']} an hour in {market}, work {work}")
        for row in (model.get("routes") or {}).values():
            first, second, days = row["a"], row["b"], max(1, int(row.get("days") or 1))
            moved = _moves(strong, first, second, days)
            roads[f"{first} - {second}"] = moved
            if moved >= min(livelihood.hourly_k(simulation, one) for one in (first, second)):
                broken.append(f"{name}: an honest hero makes {moved} an hour between {first} and {second}")
    return {"name": f"leisure {name}", "markets": markets, "roads": roads, "broken": broken}


__all__ = ["pays"]
