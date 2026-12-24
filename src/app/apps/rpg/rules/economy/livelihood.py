"""The hero's livelihood (docs/rpg/design/world-economy.md, section 13): work for an employer here, gathering at a
site, and bounties paid from a treasury. Pure.

- **Work** (the ``work`` mechanic): every maker of the market where the hero stands takes on a hand for up to
  ``OPENING_HOURS`` a day, and so does its treasury where it keeps a watch (repairs), each while its cash covers the
  wage. The wage is the market's: a position's daily wage (by the market's class, section 16) over a working day of
  ``WORK_DAY_HOURS``, at most the level's quest band over ``QUEST_HOURS``. How the work goes (a d20 and the hero's
  better of Strength and Dexterity against a moderate difficulty) raises it by half or lowers it by a quarter. At
  most ``WORK_HOURS_A_DAY`` of paid work a day; the hours pass on the clock, and needs rise as on any day.
- **Gathering** (a ``provision`` kind): at a mine or in a forest, a Wisdom check finds raw materials (the market good
  of the ``materials`` group), once a day a site.
- **Bounties:** a pressure's quest is paid from the treasury of the settlement where it is offered; a treasury that
  can't pay its reward offers none (``bounty_payer``).
"""
from __future__ import annotations

import re

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules import rolls
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.markets import MAKER

# What a maker of a group is called, as a place to work.
WORKPLACES = {"food": "growers", "drink": "brewers", "fuel": "fuel makers", "cloth": "weavers", "metal": "metalworkers",
              "timber": "woodcutters", "stone": "quarrymen", "tools": "toolmakers", "arms": "weaponsmiths",
              "armour": "armourers", "medicine": "medicine makers", "luxury": "craftsmen", "livestock": "herders",
              "materials": "diggers"}
COUNCIL = "council"  # the treasury's work: repairs
_WORKPLACE_SAID = {group: re.compile(rf"\b{name.removesuffix('s')}", re.I) for group, name in WORKPLACES.items()} | {
    "medicine": re.compile(r"\bmedicines?\b", re.I), "fuel": re.compile(r"\bfuel\b", re.I),
    "drink": re.compile(r"\bbrewe(?:r|ry)", re.I), "cloth": re.compile(r"\bweav(?:er|ing)", re.I),
    "stone": re.compile(r"\bquarr(?:y|ies)", re.I), "luxury": re.compile(r"\bcraftsm[ae]n\b", re.I),
    COUNCIL: re.compile(r"\bcouncil\b|\brepairs\b", re.I)}
GATHERED_GROUP = "materials"  # what a site yields (enemies.md: drops' materials are this group too)
GATHER_SITES = (*F.MINE_SITES, *F.FOREST_SITES)


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


@dataclass(frozen=True)
class Outcome:
    changes: list[Any] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()
    cards: tuple[Any, ...] = ()  # answers to what a refusal asks (``places/dealings.Card``)


def hourly_k(simulation: Mapping[str, Any], market: str) -> int:
    """The market's hourly wage in thousandths of the smallest coin, within the level's band (section 13)."""
    place = _d(_d(market_trade.model_of(simulation).get("settlements")).get(market))
    return within_band(simulation, _int(place.get("wage_k")))


def within_band(simulation: Mapping[str, Any], wage_k: int) -> int:
    """An hour of a day's wage ``wage_k``, at most what the hero's level earns an hour."""
    from app.apps.rpg.rules.budgets import budget
    from app.apps.rpg.rules.interactions.gear_items import hero_level

    band = budget(simulation, hero_level(simulation)).quest_reward.copper.high * F.K // F.QUEST_HOURS
    return max(1, min(wage_k // F.WORK_DAY_HOURS, band))


def worked_today(simulation: Mapping[str, Any]) -> dict[str, int]:
    """The hours the hero has worked today, by employer."""
    record = _d(market_trade.book_of(simulation).get(_book.WORK))
    if _int(record.get("day")) != market_trade.today(simulation):
        return {}
    return {_s(key): _int(value) for key, value in _d(record.get("hours")).items()}


def _name(model: Mapping[str, Any], holder: str) -> str:
    if holder.startswith(_book.TREASURY_PREFIX):
        return "the council's repairs"
    row = _d(_d(model.get("holders")).get(holder))
    group = _s(_d(_d(model.get("goods")).get(_s(row.get("makes")))).get("group"))
    return f"the {WORKPLACES.get(group, 'workshops')}"


NO_WORK_HERE = "There is no work to be had here; it is found in a town or a village."
NO_HANDS_WANTED = "No one here is taking on hands today."


def workplace_said(text: str) -> str:
    """The workplace a line about paid work names ("four hours for the brewers"): its group, ``COUNCIL``, or ""."""
    return next((group for group, said in _WORKPLACE_SAID.items() if said.search(text)), "")


def _group(simulation: Mapping[str, Any], employer: str) -> str:
    if employer.startswith(_book.TREASURY_PREFIX):
        return COUNCIL
    model = market_trade.model_of(simulation)
    row = _d(_d(model.get("holders")).get(employer))
    return _s(_d(_d(model.get("goods")).get(_s(row.get("makes")))).get("group"))


def openings(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Today's openings where the hero stands: each employer, what it is, the hours left and the hourly wage."""
    market = market_trade.market_here(simulation)
    if not market or not market_trade.active(simulation):
        return []
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    place = _d(_d(model.get("settlements")).get(market))
    wage = hourly_k(simulation, market)
    done = worked_today(simulation)
    employers = [holder for holder, row in sorted(_d(model.get("holders")).items())
                 if _s(_d(row).get("kind")) == MAKER and _s(_d(row).get("settlement")) == market
                 and _int(_d(row).get("positions")) > 0]
    if _int(place.get("guards")) > 0:
        employers.append(_book.treasury_of(market))
    out = []
    for employer in employers:
        left = F.OPENING_HOURS - done.get(employer, 0)
        affordable = _book.cash_of(book, employer) * F.K // max(1, wage)
        hours = min(left, affordable)
        if hours > 0:
            out.append({"employer": employer, "name": _name(model, employer), "hours": hours, "hourly_k": wage})
    return out


def hands_wanted(simulation: Mapping[str, Any]) -> tuple[str, ...]:
    """Today's openings in words: who takes on hands, how long, at what wage; those with the same terms in one line."""
    from app.apps.rpg.rules.wording import listed
    from app.apps.rpg.rules.economy.trade import coins

    terms: dict[tuple[int, int], list[str]] = {}
    for row in sorted(openings(simulation), key=lambda row: (-row["hours"], row["employer"])):
        terms.setdefault((row["hours"], row["hourly_k"]), []).append(row["name"])
    return tuple(f"Hands are wanted today for {listed(names)}: {'an hour' if hours == 1 else f'{hours} hours'} of work"
                 f"{' each' if len(names) > 1 else ''}, for about {coins(max(1, F.half_up(hourly * hours, F.K)), simulation)}."
                 for (hours, hourly), names in terms.items())


def told(simulation: Mapping[str, Any]) -> list[str]:
    """What paid work there is where the hero stands, for one who asks (``hands_wanted``), or why there is none."""
    if not market_trade.market_here(simulation):
        return [NO_WORK_HERE]
    lines = list(hands_wanted(simulation)) or [NO_HANDS_WANTED]
    if hours_left_today(simulation) <= 0:
        lines.append(f"You have already worked {F.WORK_HOURS_A_DAY} hours today; the work will have to wait for tomorrow.")
    return lines


def hours_left_today(simulation: Mapping[str, Any]) -> int:
    return F.WORK_HOURS_A_DAY - sum(worked_today(simulation).values())


def worn_out() -> Outcome:
    return Outcome(lines=[f"You have worked {F.WORK_HOURS_A_DAY} hours today; no one takes on a hand who can "
                          "barely stand. Rest, and look for work tomorrow."], refused=True)


def went(simulation: Mapping[str, Any], employer: str, turn_key: str) -> tuple[int, str, dict[str, Any]]:
    """How a stretch of work for ``employer`` goes: its rate in thousandths, the roll in words and as its die."""
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.settings import check_shift

    target = DIFFICULTIES["moderate"] + check_shift(simulation)
    natural = rolls.d20(f"work.{employer}|{turn_key}").natural
    terms = [rolls.attribute_term(simulation, "strength", "dexterity")]
    bonus = rolls.total(terms)
    total = natural + bonus
    rate = (F.WORK_WELL_K if total >= target + 5 or natural == 20 else
            F.WORK_POORLY_K if total < target - 5 or natural == 1 else F.K)
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    return rate, roll, die("Work", natural, bonus=bonus, against=target, result="success" if rate >= F.K else "failure",
                           chosen=True, terms=terms)


def work(simulation: Mapping[str, Any], hours: int | None, *, turn_key: str, workplace: str = "") -> Outcome:
    """A stretch of paid work at the opening here with the most hours left (equal ones by employer id), or with the
    ``workplace`` the hero names (``workplace_said``)."""
    from app.apps.rpg.foundation.state.changes import PurseChanged, WorkDone
    from app.apps.rpg.rules.economy.trade import coins

    if not market_trade.market_here(simulation):
        return Outcome(lines=[NO_WORK_HERE], refused=True)
    left_today = hours_left_today(simulation)
    if left_today <= 0:
        return worn_out()
    found = sorted(openings(simulation), key=lambda row: (-row["hours"], row["employer"]))
    if not found:
        return Outcome(lines=[NO_HANDS_WANTED], refused=True)
    if workplace:
        named = [row for row in found if _group(simulation, row["employer"]) == workplace]
        if not named:
            asked = "the council" if workplace == COUNCIL else f"the {WORKPLACES[workplace]}"
            return Outcome(lines=[f"{asked[0].upper()}{asked[1:]} take on no hands here today.", *hands_wanted(simulation)],
                           refused=True)
        found = named
    opening = found[0]
    span = max(1, min(hours or opening["hours"], opening["hours"], left_today))
    rate, roll, rolled = went(simulation, opening["employer"], turn_key)
    book = market_trade.book_of(simulation)
    pay = min(_book.cash_of(book, opening["employer"]),
              max(1, F.half_up(opening["hourly_k"] * span * rate, F.K * F.K)))
    how = {F.WORK_WELL_K: "the work goes well, and you are paid more",
           F.WORK_POORLY_K: "the work goes badly, and you are paid less"}.get(rate, "")
    lines = [f"You work {span} hour{'s' if span != 1 else ''} for {opening['name']} ({roll})"
             + (f"; {how}" if how else "") + f". You earn {coins(pay, simulation)}."]
    if span < (hours or 0):
        lines.append("That is all the work they have for you today." if span == opening["hours"]
                     else "That is all the work you can do today.")
    return Outcome(
        changes=[WorkDone(employer_id=opening["employer"], hours=span, day=market_trade.today(simulation)),
                 PurseChanged(delta_copper=pay, reason=f"worked for {opening['name']}",
                              counterparty=opening["employer"])],
        lines=lines, minutes=span * 60, rolls=(rolled,))


def gather(simulation: Mapping[str, Any], *, turn_key: str, now: int) -> Outcome:
    """Raw materials gathered at a mine or in a forest (section 13): a Wisdom check, two hours, once a day a site."""
    from app.apps.rpg.foundation.state.changes import Foraged
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.economy.markets import GOODS_PREFIX, derived_good
    from app.apps.rpg.rules.interactions.gear_items import make
    from app.apps.rpg.rules.settings import check_shift
    from app.apps.rpg.rules.survival import body_of, land_of
    from app.apps.rpg.foundation.state import access as _sections

    here = routines.hero_location(simulation)
    world = _d(_sections.world_model_of(simulation))
    site = _s(land_of(_d(_d(world.get("locations")).get(here))).get("site"))
    if site not in GATHER_SITES:
        return Outcome(lines=["There is nothing here to gather but what you could forage; materials are dug at a "
                              "mine or cut in a forest."], refused=True)
    day = now // routines.MINUTES_PER_DAY
    searched = _d(body_of(simulation)["foraged"].get(here))
    if _int(searched.get("day")) == day and _int(searched.get(GATHERED_GROUP)) >= 1:
        return Outcome(lines=["You have gathered here already today; there is no more to take until tomorrow."],
                       refused=True)
    target = DIFFICULTIES["moderate"] + check_shift(simulation)
    natural = rolls.d20(f"gather.{here}|{turn_key}").natural
    terms = [rolls.attribute_term(simulation, "wisdom")]
    bonus = rolls.total(terms)
    total = natural + bonus
    found = total >= target or natural == 20
    units = (F.GATHER_UNITS + 1 if total >= target + 5 or natural == 20 else F.GATHER_UNITS) if found else 0
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    changes: list[Any] = [Foraged(location_id=here, day=day, kind=GATHERED_GROUP)]
    shown = (die("Gather", natural, bonus=bonus, against=target, result="success" if found else "failure",
                 chosen=True, terms=terms),)
    if not found:
        return Outcome(changes, [f"You search for materials worth carrying ({roll}) and find none."],
                       minutes=F.GATHER_MINUTES, rolls=shown)
    model = market_trade.model_of(simulation)
    definition = next((key for key, row in sorted(_d(model.get("goods")).items())
                       if _s(_d(row).get("group")) == GATHERED_GROUP), f"{GOODS_PREFIX}{GATHERED_GROUP}")
    added = make(simulation, definition, quantity=units, fallback={**derived_good(GATHERED_GROUP), "type": "goods"})
    changes += [added] if added is not None else []
    name = added.name if added is not None else "materials"
    return Outcome(changes, [f"You gather {units} × {name} ({roll})."], minutes=F.GATHER_MINUTES, rolls=shown)


def bounty_payer(simulation: Mapping[str, Any], giver: str, amount: int) -> tuple[str, bool]:
    """Who pays a pressure's bounty offered by ``giver``, and whether it holds the reward (no cash, no bounty): the
    treasury of their settlement, else the richest that can pay of the settlements in its region or a road away (a
    village keeps no tax: its market town's council pays for the creatures on its roads), else, for a settlement that
    levies no tax and so is never broke, the world's. ("", True) where the campaign keeps no
    economy or the giver is in no settlement: the reward is the world's, as before."""
    from app.apps.rpg.foundation.state import access as _sections

    if not market_trade.active(simulation):
        return "", True
    world = _d(_sections.world_model_of(simulation))
    location = _s(_d(_d(world.get("npcs")).get(giver)).get("location_id")) or _s(
        _d(_sections.player_state_of(simulation)).get("location_id"))
    return payer_for_place(simulation, location, amount)


def payer_for_place(simulation: Mapping[str, Any], location: str, amount: int) -> tuple[str, bool]:
    """``bounty_payer``'s rule for a place rather than a giver (crime-and-law.md, 0c): who pays or keeps ``amount``
    for something at ``location``, and whether it holds it."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.survival import land_of

    if not market_trade.active(simulation):
        return "", True
    world = _d(_sections.world_model_of(simulation))
    settlement = _s(land_of(_d(_d(world.get("locations")).get(location))).get("settlement"))
    treasury = _book.treasury_of(settlement) if settlement else ""
    book = market_trade.book_of(simulation)
    if not treasury or not _book.part_of(book, treasury):
        return "", True
    if _book.cash_of(book, treasury) >= amount:
        return treasury, True
    from app.apps.rpg.rules.economy.routes import neighbours

    model = market_trade.model_of(simulation)
    places = _d(model.get("settlements"))
    region = _s(_d(places.get(settlement)).get("region"))
    near = {sid for sid, row in places.items() if region and _s(_d(row).get("region")) == region}
    near |= set(neighbours(_d(model.get("routes")), settlement))
    nearby = sorted((_book.treasury_of(sid) for sid in near - {settlement}
                     if _book.part_of(book, _book.treasury_of(sid))),
                    key=lambda account: (-_book.cash_of(book, account), account))
    for account in nearby:
        if _book.cash_of(book, account) >= amount:
            return account, True
    if not _int(_d(places.get(settlement)).get("tax_k")):  # a council that raises nothing is never broke: the world's
        return "", True
    return treasury, False


__all__ = ["GATHERED_GROUP", "GATHER_SITES", "Outcome", "WORKPLACES", "bounty_payer", "gather", "hands_wanted", "hourly_k",
           "hours_left_today", "openings", "payer_for_place", "told", "went", "within_band", "work", "worked_today", "worn_out"]
