"""Who would teach the hero their trade, and a lesson from them (docs/rpg/design/professions.md, section 3.4). Pure.

Between two people of the world ``rules/aspirations/lessons.will_teach`` decides; here the pupil is the hero, whose
standing with a person is their trust, and a keeper of a shop teaches for coin.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, bond, crafts_book as C
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules.aspirations import trades as P
from app.apps.rpg.rules.crafts import trades as T
from app.apps.rpg.rules.economy.livelihood import Outcome

LESSON_MINUTES = 120
LESSON_WAGES = 2  # times the place's hourly wage, for each hour
WARM = 4
ANYONE, FRIENDS, NOBODY = "anyone", "friends", "nobody"
_RANK = {"": 0, C.LEARNING: 1, C.ABLE: 2, C.MASTER: 3}


def person(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return world_view(simulation).person(npc_id).row


def name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return world_view(simulation).person(npc_id).called()


def here(simulation: Mapping[str, Any]) -> list[str]:
    """Who is with the hero and awake, those who know them before those who take them for somebody else."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.scene import awake_at
    from app.apps.rpg.rules.intrigue.gate import known_first

    minute = routines.clock(simulation) % routines.MINUTES_PER_DAY
    return [npc_id for npc_id in known_first(simulation, sorted(routines.present_now(simulation)[1]))
            if person(simulation, npc_id).get("dead") is not True and awake_at(simulation, npc_id, minute)]


def bond_of(simulation: Mapping[str, Any], npc_id: str) -> int:
    from app.apps.rpg.rules.dialogue.disposition import trust_of

    return trust_of(simulation, npc_id)


def is_friend(simulation: Mapping[str, Any], npc_id: str) -> bool:
    return bond.at_least(bond_of(simulation, npc_id), bond.FRIEND)


def keeps_shop(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether somebody keeps a shop or a station: a provider of the world is them."""
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    return npc_id in providers or any(_s(_d(row).get("npc_id")) == npc_id for row in providers.values())


def would_teach(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether somebody would teach the hero, as far as the hero can tell: without the grudge they keep to themself, and
    never one who takes the hero for somebody else. What a page shows."""
    from app.apps.rpg.rules.intrigue.esteem import shown_trust
    from app.apps.rpg.rules.intrigue.gate import only_knows

    return not only_knows(simulation, npc_id) and will_teach(simulation, npc_id, shown_trust(simulation, npc_id))


def teaches_nobody(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether its author wrote that somebody never teaches, whoever asks."""
    return _s(person(simulation, npc_id).get("teaches")) == NOBODY


def will_teach(simulation: Mapping[str, Any], npc_id: str, trust: int | None = None) -> bool:
    """Whether somebody would teach the hero what they know (3.4); ``trust``: theirs in the hero, when not all of it."""
    from app.apps.rpg.foundation.state import kinship
    from app.apps.rpg.rules.aspirations.nature import aspiration_of
    from app.apps.rpg.rules.undertakings.bent import character_of

    trust = bond_of(simulation, npc_id) if trust is None else trust
    if trust < 0 or kinship.is_minor(simulation, npc_id):
        return False
    if teaches_nobody(simulation, npc_id):
        return False
    written = _s(person(simulation, npc_id).get("teaches"))
    if written == ANYONE:
        return True
    at_ease = bond.at_least(trust, bond.AT_EASE)
    if written == FRIENDS:
        return at_ease
    return (at_ease or _s(aspiration_of(simulation, npc_id).get("wants")) == "pass_it_on"
            or character_of(simulation, npc_id).trait("warmth") >= WARM or keeps_shop(simulation, npc_id))


def why_not(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why somebody won't teach the hero; "" when they will."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if stranger := only_knows(simulation, npc_id):
        return stranger
    if will_teach(simulation, npc_id):
        return ""
    who = name(simulation, npc_id)
    if bond_of(simulation, npc_id) < 0:
        return f"{who} has no wish to teach you anything, as things stand between you."
    if teaches_nobody(simulation, npc_id):
        return f"{who} teaches nobody."
    return f"{who} doesn't know you well enough to teach you."


def trades_taught(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """The hero's kinds of trade somebody is able in, with their level."""
    return {trade: level for trade, level in P.levels(simulation, npc_id).items()
            if trade in T.TRADES and level in (C.ABLE, C.MASTER)}


def above(simulation: Mapping[str, Any], npc_id: str, trade: str) -> bool:
    """Whether a teacher's level in a trade is above the hero's."""
    return _RANK.get(P.levels(simulation, npc_id).get(trade, ""), 0) > _RANK.get(T.level(simulation, trade), 0)


def had_lesson_today(simulation: Mapping[str, Any]) -> bool:
    day = T.part(simulation).get(C.LESSON_DAY)
    return day is not None and _i(day) == T.today(simulation)


def price(simulation: Mapping[str, Any], npc_id: str) -> int:
    """What a lesson costs: twice the place's hourly wage for each of its hours; nothing from a friend."""
    from app.apps.rpg.rules.economy import figures as F, market_trade
    from app.apps.rpg.rules.economy.livelihood import hourly_k

    if is_friend(simulation, npc_id):
        return 0
    market = market_trade.market_here(simulation)
    hours = LESSON_MINUTES // 60
    if not market or not market_trade.active(simulation):
        return hours * LESSON_WAGES
    return max(1, F.half_up(hourly_k(simulation, market) * hours * LESSON_WAGES, F.K))


def teaches_something(simulation: Mapping[str, Any], npc_id: str, trade: str) -> str:
    """Why a lesson in a trade from somebody would teach the hero nothing; "" when it would."""
    who, word = name(simulation, npc_id), T.word(simulation, trade)
    level = P.levels(simulation, npc_id).get(trade, "")
    if level not in (C.ABLE, C.MASTER):
        return f"{who} doesn't know {word} well enough to teach it."
    if trade == T.MASONRY and T.level(simulation, trade) == C.ABLE:
        return f"{who} has no more to teach you: {word} goes no further for one who doesn't live by it."
    if not above(simulation, npc_id, trade):
        return (f"You are a master of {word}; there is nothing more to be taught."
                if T.level(simulation, trade) == C.MASTER else
                f"{who} knows no more of {word} than you do. It takes a master to teach you more.")
    return ""


def lesson(simulation: Mapping[str, Any], npc_id: str, trade: str) -> Outcome:
    """Two hours with somebody here who is able in a trade (3.4): their price, one lesson a day, two points."""
    from app.apps.rpg.foundation.state.changes import PurseChanged
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins, purse

    def no(line: str) -> Outcome:
        return Outcome(lines=[line], refused=True)

    if npc_id not in here(simulation):
        return no("There is nobody here who could give you a lesson." if not person(simulation, npc_id) else
                  f"{name(simulation, npc_id)} isn't here, or is asleep.")
    known = trades_taught(simulation, npc_id)
    who = name(simulation, npc_id)
    if not trade:
        if len(known) > 1:
            return no(f"{who} could teach you {' or '.join(T.word(simulation, one) for one in known)}. Which?")
        if not known:
            return no(f"{who} has no trade to teach you.")
        trade = next(iter(known))
    if refused := why_not(simulation, npc_id) or teaches_something(simulation, npc_id, trade):
        return no(refused)
    if not T.free(simulation, trade):
        return no(T.three_already(simulation, trade))
    if had_lesson_today(simulation):
        return no("You have had a lesson today already; there is only so much one can take in. Come again tomorrow.")
    if late := T.too_long(simulation, LESSON_MINUTES):
        return no(late)
    cost = price(simulation, npc_id)
    if purse(simulation) < cost:
        return no(f"{who} asks {coins(cost, simulation)} for a lesson; you have {coins(purse(simulation), simulation)}.")
    met = npc_id if P.master(simulation, npc_id, trade) and trade != T.MASONRY else ""
    after = T.practised(simulation, trade, T.LESSON_POINTS, lesson=True, master_met=met, teacher=npc_id)
    word = T.word(simulation, trade)
    changes: list[Any] = [PurseChanged(delta_copper=-cost, reason=f"a lesson in {word}",
                                       counterparty=market_trade.payee(simulation, npc_id, "sink:service"))] if cost else []
    changes += [T.spent(simulation, LESSON_MINUTES), *([after.change] if after.change else [])]
    paid = f" for {coins(cost, simulation)}" if cost else ", and wants nothing for it"
    lines = [f"{who} gives you two hours' lesson in {word}{paid}."]
    if met and not _d(T.held(simulation).get(trade)).get("master_met"):
        lines.append(f"What a master knows of {word} that can't be found out alone, {who} has shown you.")
    return Outcome(changes, [*lines, *after.lines], minutes=LESSON_MINUTES)


def teachers_known(simulation: Mapping[str, Any], people: Any) -> list[dict[str, Any]]:
    """Who of ``people`` could give the hero a lesson that teaches something: for the page and the last's question."""
    out: list[dict[str, Any]] = []
    for npc_id in sorted(people):
        if person(simulation, npc_id).get("dead") is True:
            continue
        for trade, level in trades_taught(simulation, npc_id).items():
            if above(simulation, npc_id, trade):
                out.append({"npc_id": npc_id, "trade": trade, "level": level,
                            "willing": would_teach(simulation, npc_id)})
    return out


__all__ = ["LESSON_MINUTES", "above", "bond_of", "had_lesson_today", "here", "is_friend", "keeps_shop", "lesson", "name",
           "person", "price", "teachers_known", "teaches_nobody", "teaches_something", "trades_taught", "why_not", "will_teach",
           "would_teach"]
