"""Games with people, for nothing or for coin (docs/rpg/design/leisure.md, sections 2.1 to 2.4 and 2.7). Pure.

``play`` is one sitting: an hour with somebody who is here, awake and free. A ``chance`` game is two dice each; a
``skill`` or ``body`` game is rounds of d20, the hero's with the ``lead``, until somebody has won two. The hero's edge
is one number from -3 to +3 (``lead``), and what may be staked is the least of five things (``most``), so that the best
player earns less at the table than at work. Coin only moves between the hero's purse and the account the other side is
paid from; ``give_back`` returns the last stake won while no time has passed.

Contests are ``rules/contests.py``.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _coins
from app.apps.rpg.foundation.state import leisure_book as B
from app.apps.rpg.foundation.state.changes import (
    GamePlayed,
    MemoryNoted,
    PurseChanged,
    RegardChanged,
    StakeReturned,
    StateChange,
)
from app.apps.rpg.rules.people_memory import GAME, IMPORTANCE

CHANCE, SKILL, BODY = "chance", "skill", "body"
KINDS = (CHANCE, SKILL, BODY)
DICE = {"id": "dice", "name": "dice", "kind": CHANCE}  # what a world that lists no games of its own has
SITTING = 60
SITTINGS_A_DAY = 3
ENEMY = -20  # below this regard nobody sits down with the hero
LEAD_MOST = 3
KNACK_MOST = 2
STAKE_HOURS, DAY_HOURS = 2, 4  # the highest stake, and the most to be ahead in a day, in hours of a day's pay
BROUGHT = (1, 3)  # what somebody brings to lose, in highest stakes
FIRST_REGARD, RETURNED_REGARD = 1, 2
RETURNED = "stake_returned"  # with GAME, the regard's reasons; neither is a gift of coin (economy/credit.py)
ROUNDS, TO_WIN = 3, 2
K = 1000


@dataclass(frozen=True)
class Played:
    """What an act of leisure came to. ``asks`` are the answers to a refusal, each a card's label, command and slots."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()
    asks: tuple[dict[str, Any], ...] = ()
    arrest: dict[str, Any] = field(default_factory=dict)  # from a cheat somebody saw (rules/crime/cheat.py)
    attacker: str = ""


class Most(NamedTuple):
    """The most that can be staked with somebody now, and what sets it, as the refusal says it."""

    amount: int
    why: str


class Edge(NamedTuple):
    """The lead on the hero's die and its reasons."""

    value: int
    why: str


def refused(line: str, asks: tuple[dict[str, Any], ...] = ()) -> Played:
    return Played(lines=[line], refused=True, asks=asks)


def world_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def part(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.leisure_of(simulation))


def now(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules import routines

    return routines.clock(simulation)


def today(simulation: Mapping[str, Any]) -> int:
    return now(simulation) // 1440


def name_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(world_of(simulation).get("npcs")).get(npc_id)).get("name")) or "They"


def seed(simulation: Mapping[str, Any], *parts: Any) -> str:
    return "|".join(str(one) for one in (_sections.rng_seed_of(simulation), "leisure", *parts))


def said(simulation: Mapping[str, Any], amount: int) -> str:
    from app.apps.rpg.rules.economy.wares import coins

    return coins(amount, simulation)


def capital(text: str) -> str:
    return text[:1].upper() + text[1:]


# --- the games -----------------------------------------------------------------------------------------------------

def games(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's games, in its author's order; dice where it lists none."""
    rows = [_d(row) for row in _l(world_of(simulation).get("games"))]
    return [row for row in rows if _s(row.get("id")) and _s(row.get("name")) and row.get("kind") in KINDS] or [DICE]


def game_by_id(simulation: Mapping[str, Any], game_id: str) -> dict[str, Any]:
    return next((row for row in games(simulation) if _s(row.get("id")) == game_id), {})


def games_at(simulation: Mapping[str, Any], place_id: str) -> list[dict[str, Any]]:
    """The games that can be played at a place: those of everywhere, and its own."""
    return [row for row in games(simulation) if not _l(row.get("places")) or place_id in _l(row.get("places"))]


_FILLER = frozenset({"a", "an", "the", "of", "game", "games", "round", "at", "some", "play", "hand", "with", "for"})


def _words(text: str) -> set[str]:
    return {word[:5] for word in re.findall(r"[a-z0-9]+", _s(text).casefold().replace("_", " ")) if word not in _FILLER}


def game_named(simulation: Mapping[str, Any], text: str) -> dict[str, Any]:
    """The world's game a line's words name ("a hand of cards", "arm-wrestle"), else {}: its id or its name, else the
    one that shares most of its words with them."""
    plain = _s(text).casefold().strip()
    for row in games(simulation):
        if plain and plain in (_s(row.get("id")).casefold(), _s(row.get("name")).casefold()):
            return row
    asked = _words(plain)
    scored = [(len(asked & (_words(_s(row.get("name"))) | _words(_s(row.get("id"))))), -at, row)
              for at, row in enumerate(games(simulation))]
    best = max(scored, key=lambda one: one[:2], default=(0, 0, {}))
    return best[2] if best[0] else {}


# --- the two sides -------------------------------------------------------------------------------------------------

def _weapon_hit(simulation: Mapping[str, Any], weapon: str) -> int:
    """The ``hit`` of the hero's best skill whose own words name the game's weapon; 0 without such a skill, whatever
    else they fight with."""
    from app.apps.rpg.rules.combat.fighters import skills_of
    from app.apps.rpg.rules.player.tree import hero_effects

    named = set(re.findall(r"[a-z]+", weapon.casefold()))
    return max((hero_effects(row).get("hit", 0) for row in (_d(one) for one in skills_of(simulation).values())
                if _s(row.get("role")) == "weapon"
                and named & {_s(word).casefold() for word in _l(row.get("words"))}), default=0)


def knack(simulation: Mapping[str, Any], who: str, game: Mapping[str, Any]) -> int:
    """How good somebody is at one game, always the same."""
    return deterministic_roll(seed(simulation, "knack", who, _s(game.get("id"))), 0, KNACK_MOST)


def side_of(simulation: Mapping[str, Any], who: str, game: Mapping[str, Any]) -> int:
    """What somebody other than the hero brings to a ``skill`` or ``body`` game (section 2.2)."""
    from app.apps.rpg.rules.combat.fighters import calling_numbers
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    if game.get("kind") == BODY:
        level = _i(calling_numbers(_d(_d(world_of(simulation).get("npcs")).get(who))).get("level"), 1)
        own = {3: 3, 2: 2}.get(level, 0)
    else:
        caution = profile_of(simulation, who).trait("caution")
        own = 1 + (caution >= 4) - (caution <= 2)
    return own + knack(simulation, who, game)


def hero_side(simulation: Mapping[str, Any], game: Mapping[str, Any]) -> tuple[int, int]:
    """The hero's: the attribute the game names, and their skill with its weapon."""
    from app.apps.rpg.rules.rolls import attribute_term

    attribute = _s(game.get("attribute"))
    return (_i(attribute_term(simulation, attribute).get("value")) if attribute else 0,
            _weapon_hit(simulation, _s(game.get("weapon"))) if _s(game.get("weapon")) else 0)


def clamp(value: int) -> int:
    return max(-LEAD_MOST, min(LEAD_MOST, value))


def lead(simulation: Mapping[str, Any], who: str, game: Mapping[str, Any]) -> Edge:
    """Both sides' difference as one number on the hero's die, with its reasons."""
    if game.get("kind") == CHANCE:
        return Edge(0, "")
    own, armed = hero_side(simulation, game)
    theirs, name = side_of(simulation, who, game), name_of(simulation, who)
    value = clamp(own + armed - theirs)
    attribute, weapon = _s(game.get("attribute")), _s(game.get("weapon"))
    if value > 0:
        why = [*([f"your {attribute}"] if own > 0 else []), *([f"your skill with a {weapon}"] if armed > 0 else []),
               *([f"{name} is slow at it"] if theirs <= 0 else [])]
    elif value < 0:
        why = [*([f"{name} is good at it"] if theirs > 0 else []), *([f"your {attribute} is no help"] if own < 0 else [])]
    else:
        why = []
    return Edge(value, ", and ".join(why))


# --- stakes --------------------------------------------------------------------------------------------------------

def highest_stake(simulation: Mapping[str, Any], market: str) -> int:
    from app.apps.rpg.rules.economy.livelihood import hourly_k

    return max(1, STAKE_HOURS * hourly_k(simulation, market) // K)


def day_limit(simulation: Mapping[str, Any], market: str) -> int:
    from app.apps.rpg.rules.economy import figures as F
    from app.apps.rpg.rules.economy.livelihood import hourly_k

    return max(1, F.half_up(DAY_HOURS * hourly_k(simulation, market), K))


def market_here(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.economy import market_trade

    return market_trade.market_here(simulation) if market_trade.active(simulation) else ""


def account_of(simulation: Mapping[str, Any], who: str) -> str:
    """The account of the world's economy somebody plays from, "" for one who has none."""
    from app.apps.rpg.rules.economy import market_trade

    account = market_trade.household_of_person(simulation, who, "")
    return account if account and _coins.part_of(market_trade.book_of(simulation), account) else ""


def cash_of(simulation: Mapping[str, Any], account: str) -> int:
    from app.apps.rpg.rules.economy import market_trade

    return _coins.cash_of(market_trade.book_of(simulation), account) if account else 0


def purse_of(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.economy.trade import purse

    return purse(simulation)


def for_nothing(simulation: Mapping[str, Any], who: str) -> str:
    """Why somebody plays for nothing alone, "" when they would play for coin."""
    from app.apps.rpg.foundation.state.kinship import is_minor
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.settings import coin_wagers

    name = name_of(simulation, who)
    if not coin_wagers(simulation):
        return "Nobody plays for coin in this campaign."
    if is_minor(simulation, who):
        return f"{name} is too young to play for coin."
    if who in routines.companions(simulation):
        return f"{name} travels with you, and plays with you for nothing."
    if not market_here(simulation):
        return "Nobody plays for coin out here."
    if not account_of(simulation, who):
        return f"{name} has no coin to play for."
    return ""


def brought(simulation: Mapping[str, Any], who: str, market: str) -> tuple[int, int]:
    """What somebody came with to lose today, and what is left of it: the day's row, else what it would be."""
    day = today(simulation)
    row = B.of_day(part(simulation).get(B.PURSES), who, day)
    if row:
        return _i(row.get("had")), _i(row.get("left"))
    times = deterministic_roll(seed(simulation, "brought", who, day), *BROUGHT)
    came = min(times * highest_stake(simulation, market), cash_of(simulation, account_of(simulation, who)))
    return max(0, came), max(0, came)


def most(simulation: Mapping[str, Any], who: str) -> Most:
    """The most that can be staked with ``who`` now: the least of five, the first of them on a tie."""
    nothing = for_nothing(simulation, who)
    if nothing:
        return Most(0, nothing)
    market, name = market_here(simulation), name_of(simulation, who)
    ahead = day_limit(simulation, market) - B.net(part(simulation), market, today(simulation))
    if ahead <= 0:
        return Most(0, "You've had your luck out of us today.")
    top, left = highest_stake(simulation, market), brought(simulation, who, market)[1]
    cash, own = cash_of(simulation, account_of(simulation, who)), purse_of(simulation)
    five = (
        Most(top, "Nobody here plays for more than that a game."),
        Most(ahead, "You have been winning, and they will lose no more than that to you here today."),
        Most(left, f"{name} has {'that much' if left else 'nothing'} left to lose today."),
        Most(cash, f"{name}'s household has no more than that." if cash else f"{name}'s household has no coin."),
        Most(own, "It is all the coin you have." if own else "You have no coin."),
    )
    return min(five, key=lambda one: one.amount)


# --- who, where and when -------------------------------------------------------------------------------------------

def _place_is_open(simulation: Mapping[str, Any], who: str, here: str) -> bool:
    """A public place that is open, or a home that is the hero's or theirs."""
    from app.apps.rpg.rules import meeting_places
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.economy.property import home_place

    world = world_of(simulation)
    if here and (here == home_place(simulation) or who in P.household(world, here)):
        return True
    return P.access(world, here) == "public" and meeting_places.open_for(simulation, here, now(simulation))


def not_with(simulation: Mapping[str, Any], who: str) -> str:
    """Why ``who``, who is here, doesn't sit down to a game with the hero now; "" when they do."""
    from app.apps.rpg.rules import meeting_places, routines
    from app.apps.rpg.rules.crime.notice import asleep
    from app.apps.rpg.rules.dialogue.disposition import trust_met
    from app.apps.rpg.rules.occupation import work_of

    name, minute, day = name_of(simulation, who), now(simulation), today(simulation)
    here, own = routines.hero_location(simulation), who in routines.with_hero(simulation)
    if not own and who not in routines.present_now(simulation)[1]:
        return f"{name} isn't here."
    if asleep(world_of(simulation), who, minute):
        return f"{name} is asleep."
    if day < _i(_d(part(simulation).get(B.BARRED)).get(who)):
        return f"{name} caught you cheating, and won't play with you."
    if trust_met(simulation, who) < ENEMY:
        return f"{name} wants nothing to do with you, and least of all a game."
    if _i(B.of_day(part(simulation).get(B.SITTINGS), who, day).get("count")) >= SITTINGS_A_DAY:
        return f"{name} has played enough with you for one day."
    if not meeting_places.settlement_of(simulation, here) or routines.is_wild(simulation, here):
        return "" if own else "Out here you can play with those who travel with you."
    if not own:
        work = work_of(simulation, who)
        if work is not None and work.covers((minute % 1440) / 60):
            return f"{name} is at work now."
    if not _place_is_open(simulation, who, here):
        return "This is no place to sit down to a game now."
    return ""


# --- a sitting -----------------------------------------------------------------------------------------------------

def _ask(simulation: Mapping[str, Any], who: str, game: Mapping[str, Any], stake: int, *, cheat: bool = False
         ) -> dict[str, Any]:
    """The answer to a refusal that a card gives: this game with them, for ``stake`` or for nothing."""
    name, called = _s(game.get("name")), name_of(simulation, who)
    coin = said(simulation, stake) if stake else ""
    return {"label": capital(f"{name} for {coin}" if stake else f"{name} for nothing") + (", cheating" if cheat else ""),
            "command": f"I play {name} with {called} for {coin or 'nothing'}{', and I cheat' if cheat else ''}.",
            "target": who, "play": "play", "game": _s(game.get("id")), "money": coin, **({"cheat": True} if cheat else {})}


def which_game(simulation: Mapping[str, Any], who: str, text: str, stake: int = 0, *, cheat: bool = False
               ) -> dict[str, Any] | Played:
    """The game a line means: the one it names, else the only one played here; else it is asked, for
    the same stake."""
    from app.apps.rpg.rules import routines

    here = games_at(simulation, routines.hero_location(simulation))
    names = [_s(row.get("name")) for row in here]
    listed = f"{', '.join(names[:-1])} or {names[-1]}" if len(names) > 1 else "".join(names)
    asks = tuple(_ask(simulation, who, row, stake, cheat=cheat) for row in here[:4])
    if _s(text):
        game = game_named(simulation, text)
        if game and game not in here:
            return refused(f"{capital(_s(game.get('name')))} isn't played here."
                           + (f" You could play {listed}." if listed else ""), asks)
        return game or refused(f"Nobody here plays that. You could play {listed}." if listed
                               else "Nobody here plays that.", asks)
    if len(here) == 1:
        return here[0]
    return refused(f"What do you want to play: {listed}?" if listed else "There is nothing to play here.", asks)


def stake_named(simulation: Mapping[str, Any], money: str) -> int | None:
    """The stake a line names, 0 for none; ``None`` for coin with no sum in it ("a few coins")."""
    from app.apps.rpg.rules.economy import currency

    text = _s(money).strip()
    if not text or text.casefold() in {"nothing", "for nothing", "0", "none", "no coin", "fun", "for fun"}:
        return 0
    named = currency.read(world_of(simulation), text)
    return named[0] if named else None


def _throw(simulation: Mapping[str, Any], key: tuple[Any, ...], game: Mapping[str, Any], turn: int, side: str) -> int:
    if game.get("kind") == CHANCE:
        return sum(deterministic_roll(seed(simulation, *key, turn, side, die), 1, 6) for die in (1, 2))
    return deterministic_roll(seed(simulation, *key, turn, side), 1, 20)


def rounds(simulation: Mapping[str, Any], key: tuple[Any, ...], game: Mapping[str, Any], edge: int
           ) -> tuple[list[tuple[int, int]], str]:
    """The sitting's throws, the hero's first and without the lead, and its result for the hero."""
    thrown: list[tuple[int, int]] = []
    own = theirs = 0
    for turn in range(1 if game.get("kind") == CHANCE else ROUNDS):
        mine, other = (_throw(simulation, key, game, turn, side) for side in ("hero", "other"))
        thrown.append((mine, other))
        own, theirs = own + (mine + edge > other), theirs + (mine + edge < other)
        if max(own, theirs) == TO_WIN:
            break
    return thrown, "tie" if own == theirs else "won" if own > theirs else "lost"


def dice_of(name: str, game: Mapping[str, Any], thrown: list[tuple[int, int]], edge: Edge) -> tuple[dict[str, Any], ...]:
    """The hero's throws as the screen shows them. ``contested``: the other side's throw is shown with the hero's, not
    before it."""
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.rolls import term

    chance = game.get("kind") == CHANCE
    label = capital(_s(game.get("name")))
    return tuple(die(f"{label} · {name}" if len(thrown) == 1 else f"{label} · {name}, round {at + 1}", mine,
                     bonus=edge.value, against=other, against_label=name, low=2 if chance else 1,
                     high=12 if chance else 20, chosen=at == 0, contested=True,
                     result="" if mine + edge.value == other else "success" if mine + edge.value > other else "failure",
                     terms=[term(edge.why or "The two of you", edge.value)])
                 for at, (mine, other) in enumerate(thrown))


def score(thrown: list[tuple[int, int]], edge: int, name: str) -> str:
    """The throws as the result line says them: "you 9, Orik 6"."""
    return "; ".join(f"you {mine + edge}, {name} {other}" for mine, other in thrown)


def goodwill_left(simulation: Mapping[str, Any], who: str, day: int) -> tuple[int, bool]:
    """How much regard somebody can still give these seven days, and whether a new week begins with ``day``."""
    row = _d(_d(part(simulation).get(B.GOODWILL)).get(who))
    if not row or day >= _i(row.get("since")) + B.WEEK:
        return B.GOODWILL_MOST, True
    return max(0, B.GOODWILL_MOST - _i(row.get("given"))), False


def _afterwards(simulation: Mapping[str, Any], who: str, game: Mapping[str, Any], day: int) -> tuple[int, list[StateChange]]:
    """The regard and the memory of the first sitting in seven days (section 2.7)."""
    from app.apps.rpg.rules.settings import memory_per_person

    left, new_week = goodwill_left(simulation, who, day)
    if not new_week:
        return 0, []
    given = min(FIRST_REGARD, left)
    return given, [
        RegardChanged(npc_id=who, name=name_of(simulation, who), delta=given, reason=GAME),
        MemoryNoted(npc_id=who, memory_id=f"memory:game:{who}:{day}"[:200], day=day + 1, kind="did", subject="hero",
                    event=GAME, text=f"The hero and I sat down to a game of {_s(game.get('name'))}."[:160], importance=IMPORTANCE[GAME],
                    keep=memory_per_person(simulation))]


def _moved(simulation: Mapping[str, Any], who: str, stake: int, result: str, game: Mapping[str, Any]) -> list[StateChange]:
    if not stake or result not in {"won", "lost"}:
        return []
    return [PurseChanged(delta_copper=stake if result == "won" else -stake,
                         reason=f"{'won' if result == 'won' else 'lost'} at {_s(game.get('name'))}",
                         counterparty=account_of(simulation, who))]


def _told(simulation: Mapping[str, Any], name: str, stake: int, result: str) -> str:
    coin = said(simulation, stake) if stake else ""
    if result == "tie":
        return f"Nobody wins{', and both stakes go back' if stake else ''}."
    if result == "won":
        return f"You win{f', and {coin} from {name}' if stake else ''}."
    return f"{name} wins{f', and {coin} from you' if stake else ''}."


KIND_TOLD = {CHANCE: "a game of chance", SKILL: "a game of skill", BODY: "a trial of the body"}


def cheated_today(simulation: Mapping[str, Any], who: str) -> bool:
    return bool(B.of_day(part(simulation).get(B.SITTINGS), who, today(simulation)).get("cheated"))


def _may_cheat(simulation: Mapping[str, Any], who: str, game: Mapping[str, Any], stake: int) -> Played | None:
    """Why the hero can't cheat in this game, if they can't: once a day with each person, and only for coin."""
    if cheated_today(simulation, who):
        return refused(f"You have already tried to cheat {name_of(simulation, who)} today.",
                       (_ask(simulation, who, game, stake),))
    if stake:
        return None
    limit = most(simulation, who)
    return refused("There is nothing to win by cheating in a game for nothing."
                   + ("" if limit.amount else f" {limit.why}"),
                   (*((_ask(simulation, who, game, limit.amount, cheat=True),) if limit.amount else ()),
                    _ask(simulation, who, game, 0)))


def play(simulation: Mapping[str, Any], who: str, *, game_words: str = "", money: str = "", cheat: bool = False,
         turn_key: str = "") -> Played:
    """One sitting with ``who``, who is here: an hour, the throws, and what comes of it. ``cheat``: the hero cheats
    (section 2.5), which may win it, break it off or come to nothing."""
    kept_off = not_with(simulation, who)
    if kept_off:
        return refused(kept_off)
    stake = stake_named(simulation, money)
    game = which_game(simulation, who, game_words, stake or 0, cheat=cheat)
    if isinstance(game, Played):
        return game
    name = name_of(simulation, who)
    if cheat and (kept := _may_cheat(simulation, who, game, 1 if stake is None else stake)):
        return kept
    if stake is None or stake > 0:
        limit = most(simulation, who)
        if stake is None or stake > limit.amount:
            free = _ask(simulation, who, game, 0)
            if not limit.amount:
                return refused(f"{limit.why} You can play for nothing.", (free,))
            opening = "For how much?" if stake is None else "That is too high a stake."
            return refused(f"{opening} The most you can stake with {name} now is {said(simulation, limit.amount)}. {limit.why}",
                           (_ask(simulation, who, game, limit.amount, cheat=cheat), free))
    start, day = now(simulation), today(simulation)
    count = _i(B.of_day(part(simulation).get(B.SITTINGS), who, day).get("count"))
    edge = lead(simulation, who, game)
    tried = _cheat(simulation, who, day) if cheat else None
    thrown, result = (([], "void") if tried.caught else ([], "won")) if tried and (tried.caught or tried.wins) else rounds(
        simulation, ("game", day, who, count), game, edge.value)
    minutes = tried.breaks_off if tried and tried.caught else SITTING
    given, after = _afterwards(simulation, who, game, day) if result != "void" else (0, [])
    market = market_here(simulation)
    paid_for = not for_nothing(simulation, who)
    title = _s(game.get("name"))
    changes: list[StateChange] = [
        GamePlayed(game=_s(game.get("id")), name=title, who=who, market=market, day=day, minute=start + minutes, stake=stake,
                   lead=edge.value, rolls=thrown, result=result, goodwill=given,
                   brought=brought(simulation, who, market)[0] if paid_for else None, **(tried.kept(day) if tried else {})),
        *_moved(simulation, who, stake, result, game), *after]
    at_stake = f"for {said(simulation, stake)}" if stake else "for nothing"
    lines = [f"You play {title} with {name}, {KIND_TOLD[game['kind']]}, {at_stake}."]
    thrown_line = f"{capital(title)}: {score(thrown, edge.value, name)}. " if thrown else ""
    ended = [] if result == "void" else [f"{thrown_line}{_told(simulation, name, stake, result)}"]
    dice = dice_of(name, game, thrown, edge)
    if tried is None:
        return Played(changes, [*lines, *ended], minutes, rolls=dice)
    law = tried.answered(simulation, won=stake if tried.wins else 0, ended=start + minutes, turn_key=turn_key)
    return Played([*tried.changes, *changes, *law.changes],
                  [*lines, *tried.lines, tried.told(name), *ended, *law.lines], minutes, rolls=(*tried.rolls, *dice),
                  arrest=law.arrest, attacker=law.attacker)


def _cheat(simulation: Mapping[str, Any], who: str, day: int) -> Any:
    """The one try of the day with ``who``. Its rolls are the day's, as the throws are: a turn taken back and asked again
    goes the same way."""
    from app.apps.rpg.rules.crime.cheat import attempt

    return attempt(simulation, who, turn_key=seed(simulation, "cheat", day, who))


# --- the stake given back -----------------------------------------------------------------------------------------

def returnable(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The stake the hero won with the turn that has just ended, which they can still give back; {} once any time has
    passed."""
    last = _d(part(simulation).get(B.LAST_WIN))
    return last if last and _i(last.get("minute"), -1) == now(simulation) else {}


def give_back(simulation: Mapping[str, Any]) -> Played:
    """The stake just won goes back to whoever lost it (section 2.7)."""
    last = returnable(simulation)
    if not last:
        return refused("There is no stake to give back now.")
    who, amount, day = _s(last.get("who")), _i(last.get("amount")), _i(last.get("day"))
    if purse_of(simulation) < amount:
        return refused("You no longer have the coin.")
    name = name_of(simulation, who)
    given = min(RETURNED_REGARD, goodwill_left(simulation, who, day)[0])
    return Played([StakeReturned(who=who, amount=amount, goodwill=given),
                   PurseChanged(delta_copper=-amount, reason="a stake given back", counterparty=account_of(simulation, who)),
                   *([RegardChanged(npc_id=who, name=name, delta=given, reason=RETURNED)] if given else [])],
                  [f"You give {name} back the {said(simulation, amount)} you won."])


__all__ = ["BODY", "CHANCE", "DICE", "GAME", "KINDS", "RETURNED", "SITTING", "SKILL", "Edge", "Most", "Played", "account_of",
           "brought", "capital", "cash_of", "cheated_today", "clamp", "day_limit", "dice_of", "for_nothing", "game_by_id", "game_named",
           "games", "games_at", "give_back", "hero_side", "highest_stake", "knack", "lead", "market_here", "most",
           "name_of", "not_with", "now", "part", "play", "purse_of", "refused", "returnable", "rounds", "said", "seed",
           "side_of", "stake_named", "today", "which_game", "world_of"]
