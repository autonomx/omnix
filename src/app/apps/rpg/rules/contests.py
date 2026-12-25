"""A festival's contest (docs/rpg/design/leisure.md, section 2.6). Pure.

A festival may name one contest from the world's games. It is announced to a hero in the settlement from the morning,
entered at the fair until noon, and decided in one turn that begins between twenty to twelve and half past twelve, if
the hero takes part or watches; if they do neither, nothing is rolled and nothing is kept. ``others`` is who else takes
part: a draw seeded by the contest's id, the same however often it is asked, from what is true of people now.
``held_at`` keeps them at the fair from noon (``routines.whereabouts``), so nothing here may ask ``whereabouts``.
``expected_at`` and ``window_open`` stop waits, sleep and time away for an entered hero.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, NamedTuple

from app.apps.rpg.foundation.core.d20 import deterministic_roll, roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import leisure_book as B
from app.apps.rpg.foundation.state.changes import (
    ContestBout,
    ContestEntered,
    ContestResolved,
    MemoryNoted,
    PurseChanged,
    StateChange,
)
from app.apps.rpg.rules import leisure as L
from app.apps.rpg.rules.people_memory import GAME, IMPORTANCE
from app.apps.rpg.foundation.state.settlements import land_of, settlement_at
from app.apps.rpg.foundation.state.place_condition import any_hurt, out_of_use

HERO = "hero"
DAY = 1440
MORNING, OPENS, NOON, SHUTS, OVER = 6 * 60, 11 * 60 + 40, 12 * 60, 12 * 60 + 30, 13 * 60
LONG = 60  # it ends an hour after noon, or an hour after the hero turned up when that is later
ENTERING = 10
SIZES = (8, 4)
MOST_THROWS = 40
ACTIVITY = "at the contest"
ORDINAL = ("first", "second", "third")
NUMBER = {4: "Four", 8: "Eight"}


class Contest(NamedTuple):
    """What a festival holds on one day in one settlement."""

    id: str
    settlement: str
    market: str
    day: int
    festival: str
    game: dict[str, Any]
    fair: str
    prize: str  # the author's thing, "" for none or one that can't be given again
    shut: bool = False  # its place can't be used any more, and the hero had entered: called off, the fee theirs

    @property
    def name(self) -> str:
        return _s(self.game.get("name"))


class Terms(NamedTuple):
    """What it costs and what it pays, for so many entrants; all 0 where no coin is played for."""

    fee: int
    first: int
    second: int


class Held(NamedTuple):
    location_id: str
    activity: str
    contest_id: str


# --- the day's contest ---------------------------------------------------------------------------------------------

def _market_at(simulation: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.economy import market_trade

    if not market_trade.active(simulation):
        return ""
    return _s(land_of(_d(_d(L.world_of(simulation).get("locations")).get(place))).get("settlement"))


def _prize(simulation: Mapping[str, Any], thing: str) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition, unmade

    return thing if thing and unmade(simulation, thing) and definition(simulation, thing) else ""


def contest_of(simulation: Mapping[str, Any], settlement: str, day: int) -> Contest | None:
    """The contest a settlement's festival holds on ``day``, whether or not enough people are there for it."""
    from app.apps.rpg.rules.belief import days

    kept = days.festival_here(simulation, settlement, day) if settlement else {}
    row = _d(kept.get("contest"))
    game = L.game_by_id(simulation, _s(row.get("game"))) if row else {}
    if game.get("kind") not in (L.SKILL, L.BODY):
        return None
    fair, contest_id = days.fair_place(simulation, settlement), f"contest:{settlement}:{day}"
    shut = any_hurt(simulation) and out_of_use(simulation, fair)
    if shut and record_of(simulation, contest_id).get("entered") is not True:
        return None
    return Contest(contest_id, settlement, _market_at(simulation, fair), day, _s(kept.get("name")), game,
                   fair, _prize(simulation, _s(row.get("prize"))), shut)


def _settlement_here(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules import routines

    return settlement_at(simulation, routines.hero_location(simulation))


def here(simulation: Mapping[str, Any], day: int | None = None) -> Contest | None:
    """The contest of the hero's settlement on ``day`` (today by default)."""
    return contest_of(simulation, _settlement_here(simulation), L.today(simulation) if day is None else day)


def record_of(simulation: Mapping[str, Any], contest_id: str) -> dict[str, Any]:
    return _d(_d(L.part(simulation).get(B.CONTESTS)).get(contest_id))


# --- who else takes part -------------------------------------------------------------------------------------------

def _elsewhere(simulation: Mapping[str, Any], day: int) -> set[str]:
    """Those something else has at noon: what ``routines.whereabouts`` puts above a contest, and who isn't chosen."""
    from app.apps.rpg.foundation.state import law_book
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.aspirations import lessons
    from app.apps.rpg.rules.social import meetings
    from app.apps.rpg.rules.undertakings import steps

    noon, law = day * DAY + NOON, _d(_sections.law_of(simulation))
    return (meetings.unavailable(simulation, day) | set(meetings.held_at(simulation, noon)) | set(lessons.held_at(simulation, noon))
            | set(steps.reserved_at(simulation, noon)) | set(routines.waiting(simulation))
            | set(_d(law.get(law_book.DELIVERED))) | {_s(_d(law.get(law_book.ESCORT)).get("npc_id"))})


def drawn(simulation: Mapping[str, Any], contest: Contest) -> list[str]:
    """Up to eight of the settlement's grown people, down one seeded order: the first who pass."""
    from app.apps.rpg.rules.belief import days
    from app.apps.rpg.rules.undertakings.people import residents

    people = _d(L.world_of(simulation).get("npcs"))
    out_of_it = _elsewhere(simulation, contest.day)
    services = days.services_now(simulation, contest.day * DAY + NOON)
    living = [who for who in residents(simulation).get(contest.settlement, ())
              if _s(_d(people.get(who)).get("name")) and not _d(people.get(who)).get("stranger")
              and _d(people.get(who)).get("roams") is not True]
    order = sorted(living, key=lambda who: (deterministic_roll(L.seed(simulation, contest.id, "draw", who), 1, 1_000_000), who))
    found: list[str] = []
    for who in order:
        if who not in out_of_it and not (services and days.at_service(simulation, who, services)):
            found.append(who)
            if len(found) == SIZES[0]:
                break
    return found


def others(simulation: Mapping[str, Any], contest: Contest, *, with_hero: bool) -> list[str]:
    """Who takes part beside the hero, or without them: enough for eight in all, else for four, else nobody."""
    if contest.shut:
        return []
    found, own = drawn(simulation, contest), 1 if with_hero else 0
    return next((found[:size - own] for size in SIZES if len(found) >= size - own), [])


def announced(simulation: Mapping[str, Any]) -> Contest | None:
    """Today's contest here, from the morning, when enough people are there for it."""
    contest = here(simulation)
    if contest is None or L.now(simulation) % DAY < MORNING:
        return None
    if record_of(simulation, contest.id) or others(simulation, contest, with_hero=True):
        return contest
    return None


def held_at(simulation: Mapping[str, Any], minute: int) -> dict[str, Held]:
    """Who a contest in the hero's settlement keeps at the fair at ``minute``. Once it is decided, that is those who
    took part in it, until it ended."""
    day, at = divmod(int(minute), DAY)
    contest = here(simulation, day) if at >= NOON else None  # the calendar is only asked of an afternoon
    if contest is None or contest.shut:
        return {}
    record = record_of(simulation, contest.id)
    if record.get("result") == "cancelled":
        return {}
    if record.get("result"):
        until, people = _i(record.get("minute")), [who for who in map(_s, record.get("entrants") or ()) if who != HERO]
    else:
        until = day * DAY + OVER
        people = (others(simulation, contest, with_hero=record.get("entered") is True) if minute < until else [])
    return {who: Held(contest.fair, ACTIVITY, contest.id) for who in people} if minute < until else {}


# --- coin ----------------------------------------------------------------------------------------------------------

def _account(simulation: Mapping[str, Any], contest: Contest) -> str:
    """The settlement's households, who take the fees and pay the prizes."""
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy import market_trade

    account = coin_book.households_of(contest.market) if contest.market else ""
    return account if account and coin_book.part_of(market_trade.book_of(simulation), account) else ""


def prizes(simulation: Mapping[str, Any], contest: Contest, fee: int, entrants: int) -> Terms:
    """The pot shared: a quarter to the second, the rest to the winner up to the day's limit and the fee, and the
    winner always ahead of the second."""
    if fee <= 0:
        return Terms(0, 0, 0)
    pot = fee * entrants
    second = pot // 4
    first = min(pot - second, L.day_limit(simulation, contest.market) + fee)
    return Terms(fee, first, max(0, min(second, first - 1)))


def fee_of(simulation: Mapping[str, Any], contest: Contest, entrants: int) -> int:
    """Half an hour's pay, at least one coin; 0 where nobody plays for coin or the households can't cover the pot."""
    from app.apps.rpg.rules import economy_figures as F
    from app.apps.rpg.rules.economy.livelihood import hourly_k
    from app.apps.rpg.rules.settings import coin_wagers

    account = _account(simulation, contest)
    if not account or not coin_wagers(simulation):
        return 0
    fee = max(1, F.half_up(hourly_k(simulation, contest.market), 2 * L.K))
    return fee if L.cash_of(simulation, account) >= fee * entrants else 0


def terms(simulation: Mapping[str, Any], contest: Contest) -> Terms:
    """What the hero would pay now and play for, or did pay."""
    record, count = record_of(simulation, contest.id), len(others(simulation, contest, with_hero=True)) + 1
    return prizes(simulation, contest, _i(record.get("fee")) if record.get("entered") is True
                  else fee_of(simulation, contest, count), count)


def thing_name(simulation: Mapping[str, Any], thing: str) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition
    from app.apps.rpg.rules.wording import in_sentence

    name = in_sentence(_s(_d(definition(simulation, thing)).get("name"))) if thing else ""
    return name if not name or name.split(" ")[0].casefold() in {"a", "an", "the"} else f"the {name}"


# --- when ----------------------------------------------------------------------------------------------------------

def _undecided(simulation: Mapping[str, Any], now: int) -> bool:
    """Whether the hero is entered in a contest today that hasn't been decided or called off, and can still be held."""
    day = now // DAY
    for row in map(_d, _d(L.part(simulation).get(B.CONTESTS)).values()):
        if _i(row.get("day"), -1) == day and row.get("entered") is True and not row.get("result"):
            contest = contest_of(simulation, _s(row.get("settlement")), day)
            if contest is not None and not contest.shut:
                return True
    return False


def expected_at(simulation: Mapping[str, Any], now: int) -> int | None:
    """Noon of an entered contest that is still to come: a wait, sleep and time away stop for it."""
    return now // DAY * DAY + NOON if now % DAY < NOON and _undecided(simulation, now) else None


def window_open(simulation: Mapping[str, Any], now: int) -> bool:
    """Whether an entered hero can take part now: time away doesn't pass this."""
    return OPENS <= now % DAY <= SHUTS and _undecided(simulation, now)


def stage_of(simulation: Mapping[str, Any], contest: Contest) -> str:
    """Where the contest stands for the hero: ``enter`` (until noon), ``entered``, ``open`` (to take part in),
    ``watch``, ``decided``, ``cancelled``, ``forfeited``, ``shut`` (its place can't be used: the fee is still to be
    had back), or ``past`` for one they had no part in."""
    record, at = record_of(simulation, contest.id), L.now(simulation) % DAY
    if record.get("result"):
        return _s(record.get("result"))
    if record.get("entered") is True:
        if contest.shut:  # at any hour: the hour it shut isn't written down, and nobody forfeits what was never held
            return "shut"
        return "entered" if at < OPENS else "open" if at <= SHUTS else "forfeited"
    return "enter" if at < NOON else "watch" if at <= SHUTS else "past"


# --- the hero's acts -----------------------------------------------------------------------------------------------

def _ask(act: str, label: str, contest: Contest) -> dict[str, Any]:
    named = the(contest.name)
    command = {"enter": f"I enter {named}.", "take_part": f"I take my place in {named}.", "watch": f"I watch {named}."}[act]
    return {"label": label, "command": command, "target": "", "play": act, "game": _s(contest.game.get("id"))}


def the(name: str) -> str:
    """A game as something that is held: "the archery", "a hand of crowns" as it is."""
    return name if name.split(" ")[0].casefold() in {"a", "an", "the"} else f"the {name}"


def _found(simulation: Mapping[str, Any], game_words: str) -> Contest | L.Played:
    """Today's contest, with the hero at its fair; else why not."""
    from app.apps.rpg.rules import routines

    contest = announced(simulation)
    if contest is None:
        return L.refused("There is no contest here today.")
    named = L.game_named(simulation, game_words) if game_words else {}
    if named and _s(named.get("id")) != _s(contest.game.get("id")):
        return L.refused(f"The contest today is {the(contest.name)}.")
    if routines.hero_location(simulation) != contest.fair and not contest.shut:
        place = _s(_d(_d(L.world_of(simulation).get("locations")).get(contest.fair)).get("name")) or "the fair"
        return L.refused(f"{L.capital(the(contest.name))} is held at {place}, at noon.")
    return contest


def _fee_back(contest: Contest) -> dict[str, Any]:
    return {**_ask("take_part", "Get your fee back", contest), "command": f"I ask for my fee for {the(contest.name)} back."}


def _shut(simulation: Mapping[str, Any], contest: Contest) -> L.Played:
    owed = _i(record_of(simulation, contest.id).get("fee"))
    return L.refused(f"{L.capital(the(contest.name))} is called off: its place can't be used.", (_fee_back(contest),) if owed else ())


def enter(simulation: Mapping[str, Any], game_words: str = "") -> L.Played:
    """The hero's name put down for the contest, and the fee paid."""
    contest = _found(simulation, game_words)
    if isinstance(contest, L.Played):
        return contest
    stage, named = stage_of(simulation, contest), the(contest.name)
    if stage == "shut":
        return _shut(simulation, contest)
    if stage in {"entered", "open"}:
        return L.refused(f"You are entered for {named} already: it begins at noon.",
                         (_ask("take_part", "Take part", contest),) if stage == "open" else ())
    if stage != "enter":
        return L.refused(f"Names for {named} were taken until noon." if stage == "watch" else f"{L.capital(named)} is over.",
                         (_ask("watch", "Watch", contest),) if stage == "watch" else ())
    asked = terms(simulation, contest)
    if asked.fee > L.purse_of(simulation):
        return L.refused(f"It costs {L.said(simulation, asked.fee)} to enter, and you haven't got it.")
    changes: list[StateChange] = [ContestEntered(
        contest_id=contest.id, settlement=contest.settlement, market=contest.market, day=contest.day, festival=contest.festival,
        game=_s(contest.game.get("id")), name=contest.name, fee=asked.fee)]
    if asked.fee:
        changes.append(PurseChanged(delta_copper=-asked.fee, reason=f"entered {named}", counterparty=_account(simulation, contest)))
    paid = f" for {L.said(simulation, asked.fee)}" if asked.fee else ""
    return L.Played(changes, [f"You enter {named}{paid}. It begins at noon, here at the fair. {_offered(simulation, contest, asked)}".rstrip()],
                    ENTERING)


def _offered(simulation: Mapping[str, Any], contest: Contest, asked: Terms) -> str:
    """The prizes, in a sentence; "" where there are none."""
    won = [one for one in (L.said(simulation, asked.first) if asked.first else "", thing_name(simulation, contest.prize)) if one]
    if not won:
        return "It is played for the name of it."
    return f"The winner gets {' and '.join(won)}" + (f", the second {L.said(simulation, asked.second)}." if asked.second else ".")


def take_part(simulation: Mapping[str, Any], game_words: str = "") -> L.Played:
    contest = _found(simulation, game_words)
    if isinstance(contest, L.Played):
        return contest
    stage, named = stage_of(simulation, contest), the(contest.name)
    if stage == "shut":
        return _called_off(simulation, contest)
    if stage == "enter":
        return L.refused(f"You haven't put your name down for {named}.", (_ask("enter", "Enter", contest),))
    if stage == "watch":
        return L.refused(f"Names for {named} were taken until noon. You can watch.", (_ask("watch", "Watch", contest),))
    if stage == "entered":
        return L.refused(f"{L.capital(named)} begins at noon. Take your place from twenty to twelve.")
    if stage == "forfeited":
        return L.refused(f"You came too late for {named}: your place is forfeited"
                         f"{', and the fee with it' if _i(record_of(simulation, contest.id).get('fee')) else ''}.")
    if stage != "open":
        return L.refused(f"{L.capital(named)} is over.")
    rivals = others(simulation, contest, with_hero=True)
    if not rivals:
        return _called_off(simulation, contest)
    return _decided(simulation, contest, [HERO, *rivals], _i(record_of(simulation, contest.id).get("fee")))


def watch(simulation: Mapping[str, Any], game_words: str = "") -> L.Played:
    contest = _found(simulation, game_words)
    if isinstance(contest, L.Played):
        return contest
    stage, named, at = stage_of(simulation, contest), the(contest.name), L.now(simulation) % DAY
    if stage == "shut":
        return _shut(simulation, contest)
    if stage in {"entered", "open"}:
        return L.refused(f"You are entered for {named} yourself.", (_ask("take_part", "Take part", contest),) if stage == "open" else ())
    if stage == "enter" and at < OPENS:
        return L.refused(f"{L.capital(named)} begins at noon.", (_ask("enter", "Enter", contest),))
    if stage not in {"enter", "watch"}:
        return L.refused(f"{L.capital(named)} is over.")
    entrants = others(simulation, contest, with_hero=False)
    if not entrants:
        return L.refused(f"Too few have come for {named} without you.", (_ask("enter", "Enter", contest),) if stage == "enter" else ())
    return _decided(simulation, contest, entrants, fee_of(simulation, contest, len(entrants)))


def cards(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero can do about today's contest, where they stand now: at its fair, or nothing. A fee for one that
    can't be held is had back anywhere in the settlement."""
    from app.apps.rpg.rules import routines

    contest = announced(simulation)
    if contest is not None and contest.shut:
        owed = stage_of(simulation, contest) == "shut" and _i(record_of(simulation, contest.id).get("fee"))
        return [_fee_back(contest)] if owed else []
    if contest is None or routines.hero_location(simulation) != contest.fair:
        return []
    stage, on = stage_of(simulation, contest), OPENS <= L.now(simulation) % DAY <= SHUTS
    offered = [_ask("enter", f"Enter {the(contest.name)}", contest)] if stage == "enter" else []
    if stage == "open":
        offered.append(_ask("take_part", f"Take part in {the(contest.name)}", contest))
    if stage in {"enter", "watch"} and on and others(simulation, contest, with_hero=False):
        offered.append(_ask("watch", f"Watch {the(contest.name)}", contest))
    return offered


# --- how it goes ---------------------------------------------------------------------------------------------------

def _called_off(simulation: Mapping[str, Any], contest: Contest) -> L.Played:
    """Too few came, or its place can't be used: the fee goes back."""
    fee, named = _i(record_of(simulation, contest.id).get("fee")), the(contest.name)
    account = _account(simulation, contest)
    paid = min(fee, L.cash_of(simulation, account)) if account else 0
    changes: list[StateChange] = [_resolution(contest, L.now(simulation) + ENTERING, cancelled=True, paid=paid)]
    if paid:
        changes.append(PurseChanged(delta_copper=paid, reason=f"{named} called off", counterparty=account))
    why = f"The place of {named} can't be used" if contest.shut else f"Too few have come for {named}"
    return L.Played(changes, [f"{why}, and it is called off."
                              + (f" You get your {L.said(simulation, paid)} back." if paid else "")], ENTERING)


def _resolution(contest: Contest, minute: int, **more: Any) -> ContestResolved:
    return ContestResolved(contest_id=contest.id, settlement=contest.settlement, market=contest.market, day=contest.day,
                           festival=contest.festival, game=_s(contest.game.get("id")), name=contest.name, minute=minute, **more)


def _bout(simulation: Mapping[str, Any], contest: Contest, turn: int, first: str, second: str) -> ContestBout:
    """One d20 each with the lead on the first one's, thrown again on a tie. The hero is always the first."""
    if second == HERO:
        first, second = second, first
    edge = (L.lead(simulation, second, contest.game).value if first == HERO
            else L.clamp(L.side_of(simulation, first, contest.game) - L.side_of(simulation, second, contest.game)))
    rolls: list[tuple[int, int]] = []
    while len(rolls) < MOST_THROWS:
        rolls.append((_die(simulation, contest, turn, first, len(rolls)), _die(simulation, contest, turn, second, len(rolls))))
        if rolls[-1][0] + edge != rolls[-1][1]:
            break
    own, other = rolls[-1]
    return ContestBout(round=turn, first=first, second=second, lead=edge, rolls=rolls, winner=first if own + edge >= other else second)


def _die(simulation: Mapping[str, Any], contest: Contest, turn: int, who: str, again: int) -> int:
    return roll_d20(L.seed(simulation, contest.id, turn, who, again)).natural


def bracket(simulation: Mapping[str, Any], contest: Contest, entrants: list[str]) -> list[ContestBout]:
    """Every bout of it, the final last: one bracket, seeded by the contest."""
    left = sorted(entrants, key=lambda who: (deterministic_roll(L.seed(simulation, contest.id, "bracket", who), 1, 1_000_000), who))
    bouts: list[ContestBout] = []
    turn = 0
    while len(left) > 1:
        turn += 1
        played = [_bout(simulation, contest, turn, left[at], left[at + 1]) for at in range(0, len(left) - 1, 2)]
        bouts += played
        left = [bout.winner for bout in played]
    return bouts


def _decided(simulation: Mapping[str, Any], contest: Contest, entrants: list[str], fee: int) -> L.Played:
    from app.apps.rpg.rules.interactions.gear_items import make

    start = L.now(simulation)
    minutes = max(contest.day * DAY + NOON + LONG, start + LONG) - start
    bouts = bracket(simulation, contest, entrants)
    final = bouts[-1]
    winner, second = final.winner, final.second if final.winner == final.first else final.first
    pays = prizes(simulation, contest, fee, len(entrants))
    owed = pays.first if winner == HERO else pays.second if second == HERO else 0
    account = _account(simulation, contest)
    paid = min(owed, L.cash_of(simulation, account)) if account else 0
    thing = make(simulation, contest.prize) if winner == HERO and contest.prize else None
    changes: list[StateChange] = [_resolution(
        contest, start + minutes, entrants=entrants, bouts=bouts, winner=winner, second=second, first_prize=pays.first,
        second_prize=pays.second, paid=paid, short=paid < owed, thing=contest.prize if thing is not None else "")]
    if paid:
        changes.append(PurseChanged(delta_copper=paid, reason=f"a prize at {the(contest.name)}", counterparty=account))
    if thing is not None:
        changes.append(thing)
    changes += _remembered(simulation, contest, HERO in entrants, winner == HERO)
    return L.Played(changes, _lines(simulation, contest, entrants, bouts, winner, second, paid, paid < owed, thing is not None),
                    minutes, rolls=_dice(simulation, contest, bouts))


def _remembered(simulation: Mapping[str, Any], contest: Contest, took_part: bool, won: bool) -> list[StateChange]:
    """The party was there, and remembers it."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.settings import memory_per_person

    named = the(contest.name)
    text = f"The hero won {named} while I watched." if won else f"I watched the hero take part in {named}." if took_part \
        else f"The hero and I watched {named}."
    people = _d(L.world_of(simulation).get("npcs"))
    return [MemoryNoted(npc_id=who, memory_id=f"memory:contest:{who}:{contest.day}"[:200], day=contest.day + 1, kind="did",
                        subject=HERO, event=GAME, text=text[:160], importance=IMPORTANCE[GAME], keep=memory_per_person(simulation))
            for who in routines.companions(simulation) if who in people]


def _score(bout: ContestBout, who: str) -> str:
    """A bout's deciding throw, ``who``'s first: "15 to 9"."""
    own, other = bout.rolls[-1][0] + bout.lead, bout.rolls[-1][1]
    return f"{own} to {other}" if who == bout.first else f"{other} to {own}"


def loser_of(bout: ContestBout) -> str:
    return bout.second if bout.winner == bout.first else bout.first


def _lines(simulation: Mapping[str, Any], contest: Contest, entrants: list[str], bouts: list[ContestBout], winner: str,
           second: str, paid: int, short: bool, thing: bool) -> list[str]:
    def called(who: str) -> str:
        return "you" if who == HERO else L.name_of(simulation, who)

    names, named = [called(who) for who in entrants], the(contest.name)
    lines = [f"{NUMBER[len(entrants)]} take part in {named} at {contest.festival}: {', '.join(names[:-1])} and {names[-1]}."]
    for bout in bouts:
        if HERO not in (bout.first, bout.second):
            continue
        which = "the final" if bout is bouts[-1] else f"the {ORDINAL[bout.round - 1]} round"
        again = ", after a draw" if len(bout.rolls) > 1 else ""
        lines.append(f"You beat {called(bout.second)} in {which}, {_score(bout, HERO)}{again}." if bout.winner == HERO
                     else f"{called(bout.second)} beats you in {which}, {_score(bout, bout.second)}{again}.")
    coin = L.said(simulation, paid) if paid else ""
    late = " It is less than was promised: there is no more in the box." if short else ""
    if winner == HERO:
        got = " and ".join(one for one in (coin, thing_name(simulation, contest.prize) if thing else "") if one)
        lines.append(f"You win {named}{f', and with it {got}' if got else ''}.{late}")
    elif second == HERO:
        lines.append(f"{called(winner)} wins {named}. You come second{f', and get {coin}' if coin else ''}.{late}")
    elif HERO in entrants:
        lines.append(f"You are out. {called(winner)} beats {called(second)} in the final, {_score(bouts[-1], winner)}, and wins {named}.")
    else:
        lines.append(f"{L.capital(named)} goes to {called(winner)}, who beats {called(second)} in the final, {_score(bouts[-1], winner)}.")
    return lines


def _dice(simulation: Mapping[str, Any], contest: Contest, bouts: list[ContestBout]) -> tuple[dict[str, Any], ...]:
    """The hero's deciding throw of each bout."""
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.rolls import term

    rows = []
    for bout in bouts:
        if bout.first != HERO:
            continue
        name = L.name_of(simulation, bout.second)
        which = "the final" if bout is bouts[-1] else f"round {bout.round}"
        why = L.lead(simulation, bout.second, contest.game).why
        rows.append(die(f"{L.capital(contest.name)} · {name}, {which}", bout.rolls[-1][0], bonus=bout.lead, against=bout.rolls[-1][1],
                        against_label=name, chosen=not rows, contested=True, result="success" if bout.winner == HERO else "failure",
                        terms=[term(why or "The two of you", bout.lead)]))
    return tuple(rows)


# --- what is said of it --------------------------------------------------------------------------------------------

def morning(simulation: Mapping[str, Any], day: int) -> str:
    """What the day's own line adds, as the day begins: the contest, the hour and the place."""
    contest = here(simulation, day)
    if contest is None or not others(simulation, contest, with_hero=True):
        return ""
    return f" {L.capital(the(contest.name))} is at noon, at the fair: names are taken until then."


def to_come(simulation: Mapping[str, Any]) -> str:
    """What small talk of the day adds before noon."""
    contest = announced(simulation) if L.now(simulation) % DAY < NOON else None
    if contest is None or stage_of(simulation, contest) in {"shut", "cancelled"}:
        return ""
    return f", with {the(contest.name)} at noon"


def told(simulation: Mapping[str, Any]) -> list[str]:
    """What the narrator and people here know of today's contest: that it is on, and how it went when the hero saw it.
    One the hero had no part in has no winner here, so none can be named."""
    contest = announced(simulation)
    if contest is None:
        return []
    record, stage, named = record_of(simulation, contest.id), stage_of(simulation, contest), the(contest.name)
    head = f"{contest.festival}: there is a contest at the fair today, {named}"
    if stage == "decided":
        return [f"{contest.festival}: {named} at the fair is over; "
                f"{'the hero' if record.get('winner') == HERO else L.name_of(simulation, _s(record.get('winner')))} won it."]
    if stage in {"shut", "cancelled"}:
        return [f"{contest.festival}: {named} at the fair is called off."]
    if stage in {"past", "forfeited"}:
        return [f"{contest.festival}: {named} at the fair is over; the hero wasn't there, and who won isn't known here."]
    return [f"{head}, at noon." + (" The hero is entered." if stage in {"entered", "open"} else "")]


__all__ = ["ACTIVITY", "HERO", "NOON", "OPENS", "SHUTS", "Contest", "Held", "Terms", "announced", "bracket", "cards", "contest_of", "drawn",
           "enter", "expected_at", "fee_of", "held_at", "here", "loser_of", "morning", "others", "prizes", "record_of", "stage_of",
           "take_part", "terms", "the", "thing_name", "to_come", "told", "watch", "window_open"]
