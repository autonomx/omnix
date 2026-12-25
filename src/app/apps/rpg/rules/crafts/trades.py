"""The hero's trades (docs/rpg/design/professions.md, sections 3.1, 3.2, 3.3 and 3.5). Pure.

- **Which trade makes a thing** is a closed table by its kind (``TRADE_OF``); shots go by what fires them.
- **How well** the hero knows a trade: nothing, ``learning``, ``able`` or ``master``. A level adds to the check
  (``BONUS``) and opens rarities (``OPENS``). At most ``TRADES_MOST`` at once; none is lost by neglect.
- **Practice** (``practised``): points for what was done, at most ``DAY_MOST`` a day in a trade; ``ABLE_AT`` of them make
  one able; ``MASTER_AT``, the last of the trade and a masterpiece make a master, in whatever order they come.
- **Hours** (``minutes_left``): ``WORK_HOURS_A_DAY`` a day for the hero's own hands and for paid work together.

A world renames a trade by its ``trade_words``; it adds none.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.rules.interactions import gear

SMITHING, CARPENTRY, WEAVING, FINE_WORK = "smithing", "carpentry", "weaving", "fine_work"
HEALING, COOKING, MASONRY = "healing", "cooking", "masonry"
TRADES = (SMITHING, CARPENTRY, WEAVING, FINE_WORK, HEALING, COOKING, MASONRY)
WORDS = {SMITHING: "smithing", CARPENTRY: "carpentry", WEAVING: "weaving", FINE_WORK: "fine work", HEALING: "healing",
         COOKING: "cooking", MASONRY: "masonry"}
TRADE_OF: dict[str, str] = {
    **dict.fromkeys(("knife", "blade", "heavy", "blunt", "polearm", "pistol", "rifle", "medium_armour", "heavy_armour",
                     "shield", "helm", "lockpicks", "rope", "light"), SMITHING),
    **dict.fromkeys(("bow", "crossbow", "thrown", "instrument"), CARPENTRY),
    **dict.fromkeys(("light_armour", "cloak"), WEAVING),
    **dict.fromkeys(("ring", "amulet", "spyglass", "compass", "focus", "book"), FINE_WORK),
    **dict.fromkeys(("potion", "herb", "remedy", "bomb", "healer_kit"), HEALING),
    **dict.fromkeys(("food", "drink"), COOKING),
}
LEVELS = ("", C.LEARNING, C.ABLE, C.MASTER)
LEVEL_WORDS = {"": "no trade", C.LEARNING: "learning", C.ABLE: "able", C.MASTER: "a master"}
BONUS = {"": 0, C.LEARNING: 1, C.ABLE: 2, C.MASTER: 4}
# The highest rarity a level opens; a unique thing is never made again.
OPENS = {"": "common", C.LEARNING: "uncommon", C.ABLE: "rare", C.MASTER: "legendary"}
NEEDS = {"common": "", "uncommon": C.LEARNING, "rare": C.ABLE, "epic": C.MASTER, "legendary": C.MASTER}
FIRST_POINTS = {"common": 2, "uncommon": 3, "rare": 4, "epic": 5, "legendary": 5}
REPEATS = 5  # the first five of a definition count in themselves; after them the day's first
DAY_MOST = 5
LESSON_POINTS, APART_POINTS, MASONRY_POINTS = 2, 1, 1
MASONRY_HOURS = 4  # the full hours of one go at a building that give a point of masonry
ABLE_AT, MASTER_AT, ALONE_AT = 40, 200, 300
ALONE = "alone"  # the last of a trade, learned by practice alone
HOUR = 60


class Progress(NamedTuple):
    """What a turn's practice comes to: the change, whether it brought a point, and what the hero is told."""

    change: Any | None
    points: int
    lines: list[str]


def rank(rarity: str) -> int:
    return gear.RARITIES.index(rarity) if rarity in gear.RARITIES else 0


def part(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.crafts_of(simulation))


def held(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The hero's trades, in the list's order."""
    rows = _d(part(simulation).get(C.TRADES))
    return {trade: _d(rows[trade]) for trade in TRADES if trade in rows}


def level(simulation: Mapping[str, Any], trade: str) -> str:
    return _s(held(simulation).get(trade, {}).get("level"))


def practice(simulation: Mapping[str, Any], trade: str) -> int:
    return _i(held(simulation).get(trade, {}).get("practice"))


def word(simulation: Mapping[str, Any], trade: str) -> str:
    """What this world calls a trade."""
    renamed = _d(_d(_d(_sections.world_model_of(simulation)).get("professions")).get("trade_words"))
    return _s(renamed.get(trade)) or WORDS.get(trade, trade)


def free(simulation: Mapping[str, Any], trade: str) -> bool:
    """Whether the hero has the trade or room to begin it."""
    rows = held(simulation)
    return trade in rows or len(rows) < C.TRADES_MOST


def three_already(simulation: Mapping[str, Any], trade: str) -> str:
    """What refuses a fourth trade."""
    names = [word(simulation, one) for one in held(simulation)]
    return (f"You have {len(names)} trades already: {', '.join(names[:-1])} and {names[-1]}. "
            f"To begin {word(simulation, trade)} you would have to give one of them up first.")


def trade_of_kind(kind: str) -> str:
    return TRADE_OF.get(kind, "")


def trade_of(simulation: Mapping[str, Any], definition_id: str, row: Mapping[str, Any] | None = None) -> str:
    """The trade that makes a definition; "" for what nobody makes."""
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import definition

    row = _d(row if row is not None else definition(simulation, definition_id))
    made = _d(row.get("gear"))
    if _s(made.get("kind")) == ammunition.KIND:
        shots = ammunition.types_of(simulation).get(_s(row.get("ammunition")).casefold()
                                                    or ammunition.named_type(simulation, row))
        return shots_trade(simulation, shots) if shots else ""
    return "" if made.get("unique") is True else trade_of_kind(_s(made.get("kind")))


def fired_by(simulation: Mapping[str, Any], type_id: str) -> set[str]:
    """The kinds of the world's weapons that fire a type of shots."""
    from app.apps.rpg.rules.interactions import ammunition, gear_items

    world = _d(_sections.world_model_of(simulation))
    rows = [*map(_d, _l(world.get("items"))), *map(_d, _d(world.get("item_definitions")).values())]
    ids = sorted({_s(row.get("id")) for row in rows if _s(_d(row.get("gear")).get("kind")) in ammunition.SHOOTING})
    found = [gear_items.definition(simulation, one) for one in ids]
    return {_s(_d(row.get("gear")).get("kind")) for row in found if ammunition.resolve(simulation, row) == type_id}


def shots_trade(simulation: Mapping[str, Any], shots: Any) -> str:
    """Who makes a type of shots: rounds for a pistol or a rifle a smith, everything else a carpenter."""
    if shots.id == "stone":  # a sling is a pistol by kind only
        return CARPENTRY
    return SMITHING if {"pistol", "rifle"} & (set(shots.kinds) or fired_by(simulation, shots.id)) else CARPENTRY


def opens(at: str, rarity: str) -> bool:
    """Whether a level opens a rarity."""
    return rank(rarity) <= rank(OPENS[at if at in OPENS else ""])


def today(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation) // 1440


def minutes_left(simulation: Mapping[str, Any]) -> int:
    """What is left of the day's ten hours of work, for hire or for oneself (3.5)."""
    from app.apps.rpg.rules import economy_figures as F
    from app.apps.rpg.rules.economy.livelihood import worked_today

    hours = _d(part(simulation).get(C.HOURS))
    own = _i(hours.get("minutes")) if hours and _i(hours.get("day"), -1) == today(simulation) else 0
    return max(0, F.WORK_HOURS_A_DAY * HOUR - own - sum(worked_today(simulation).values()) * HOUR)


def hours_told(minutes: int) -> str:
    """Hours in words: "four", "half an hour", "one and a half"."""
    numbers = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
    whole, rest = divmod(max(0, minutes), HOUR)
    if rest and not whole:
        return "half an" if rest == 30 else f"{rest} minutes of an"
    said = numbers[whole] if whole < len(numbers) else str(whole)
    return f"{said} and a half" if rest == 30 else f"{said} and {rest} minutes" if rest else said


def too_long(simulation: Mapping[str, Any], minutes: int) -> str:
    """Why the hero can't begin so much work today; "" when they can."""
    left = minutes_left(simulation)
    if minutes <= left:
        return ""
    work = "an hour's" if minutes == HOUR else "half an hour's" if minutes == 30 else f"{hours_told(minutes)} hours'"
    if left < 30:
        return f"That is {work} work, and you have done all you can today. Rest, and go on tomorrow."
    return f"That is {work} work, and you have {hours_told(left)} left in you today."


def spent(simulation: Mapping[str, Any], minutes: int) -> Any:
    """The hours a try takes, counted whole on the day it is begun."""
    from app.apps.rpg.foundation.state.changes import HandsUsed

    return HandsUsed(day=today(simulation), minutes=max(1, minutes))


def day_points(simulation: Mapping[str, Any], trade: str) -> int:
    row = _d(_d(part(simulation).get(C.DAYS)).get(trade))
    return _i(row.get("points")) if row and _i(row.get("day"), -1) == today(simulation) else 0


def repeated_today(simulation: Mapping[str, Any], trade: str) -> bool:
    row = _d(_d(part(simulation).get(C.DAYS)).get(trade))
    return row.get("repeat_day") is not None and _i(row.get("repeat_day"), -1) == today(simulation)


def made_count(simulation: Mapping[str, Any], definition_id: str) -> int:
    return _i(_d(part(simulation).get(C.MADE)).get(definition_id))


def piece_points(simulation: Mapping[str, Any], trade: str, definition_id: str, rarity: str, *,
                 nothing_finer: bool = False) -> tuple[int, bool]:
    """What making a thing teaches (3.3): (points, whether they are the day's repeat). ``nothing_finer`` says that
    nothing above common of the trade can be made again and again, so that common work still teaches one who is able."""
    count = made_count(simulation, definition_id)
    if rarity == "common" and level(simulation, trade) in (C.ABLE, C.MASTER):
        return (1, True) if nothing_finer and not repeated_today(simulation, trade) else (0, False)
    if count == 0:
        return FIRST_POINTS.get(rarity, 2), False
    if count < REPEATS:
        return 1, False
    return (0, False) if repeated_today(simulation, trade) else (1, True)


def is_master(points: int, master_met: str, masterpiece: str) -> bool:
    return points >= MASTER_AT and bool(master_met) and bool(masterpiece)


def practised(simulation: Mapping[str, Any], trade: str, points: int, *, repeat: bool = False, lesson: bool = False,
              master_met: str = "", masterpiece: str = "", teacher: str = "") -> Progress:
    """The trade after ``points`` of practice, within the day's limit, and what it brought: a trade begun, a level, the
    last of a trade learned alone. No change where nothing was gained and the trade had begun."""
    from app.apps.rpg.foundation.state.changes import TradeChanged

    row = held(simulation).get(trade)
    if row is None and not free(simulation, trade):
        return Progress(None, 0, [])
    before, had = _d(row), _s(_d(row).get("level"))
    gained = max(0, min(points, DAY_MOST - day_points(simulation, trade)))
    total = _i(before.get("practice")) + gained
    met = master_met if master_met and not before.get("master_met") else ""
    if trade != MASONRY and total >= ALONE_AT and not (before.get("master_met") or met):
        met = ALONE
    piece = masterpiece if masterpiece and not before.get("masterpiece") else ""
    if row is not None and not (gained or repeat or lesson or met or piece):
        return Progress(None, 0, [])
    at = had or C.LEARNING
    if at == C.LEARNING and total >= ABLE_AT:
        at = C.ABLE
    if at == C.ABLE and trade != MASONRY and is_master(total, _s(before.get("master_met")) or met,
                                                       _s(before.get("masterpiece")) or piece):
        at = C.MASTER
    day = today(simulation)
    change = TradeChanged(trade=trade, level=at, practice=total, day=day,
                          day_points=day_points(simulation, trade) + gained, repeat_day=day if repeat else None,
                          lesson_day=day if lesson else None, master_met=met, masterpiece=piece, teacher=teacher,
                          reached=at if at != had and at in (C.ABLE, C.MASTER) else "")
    named, lines = word(simulation, trade), []
    if row is None:
        lines.append(f"You have begun to learn {named}.")
    if met == ALONE:
        lines.append(f"You have learned the last of {named} by your own work, without a master.")
    if at != had and at == C.ABLE:
        lines.append(f"You are able in {named} now.")
    if at != had and at == C.MASTER:
        lines.append(f"You are a master of {named} now.")
    return Progress(change, gained, lines)


# -- the hands of a building work (3.2, and building-and-places.md, 6.6) ------------------------------------------------
def builders_term(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero's masonry or carpentry adds to a day's work on a building: the better of the two, as a term."""
    best = max((MASONRY, CARPENTRY), key=lambda trade: BONUS.get(level(simulation, trade), 0))
    bonus = BONUS.get(level(simulation, best), 0)
    return [{"label": word(simulation, best).capitalize(), "value": bonus}] if bonus else []


def built(simulation: Mapping[str, Any], hours: int) -> Progress:
    """What one go of ``hours`` at a building teaches of masonry: a point for every four full ones. They begin the trade,
    unless the hero has three already or has given masonry up: then they are only paid work."""
    points = hours // MASONRY_HOURS * MASONRY_POINTS
    if points < 1 or MASONRY not in held(simulation) and (MASONRY in left(simulation) or not free(simulation, MASONRY)):
        return Progress(None, 0, [])
    return practised(simulation, MASONRY, points)


def next_step(simulation: Mapping[str, Any], trade: str) -> str:
    """What the next level of a trade asks, in one line for the page."""
    row = held(simulation).get(trade)
    if row is None:
        return ""
    at, points = _s(row.get("level")), _i(row.get("practice"))
    if at == C.MASTER:
        return "A master: there is nothing more to be taught."
    if at == C.LEARNING:
        return f"{max(0, ABLE_AT - points)} more practice makes you able."
    if trade == MASONRY:
        return "Able: masonry goes no further for one who doesn't live by it."
    lacks = [f"{MASTER_AT - points} more practice"] if points < MASTER_AT else []
    if not row.get("master_met"):
        lacks.append("the last of the trade (from a master, from a named work, or by your own work alone)")
    if not row.get("masterpiece"):
        lacks.append("a masterpiece")
    return f"To be a master you need {', '.join(lacks[:-1]) + ' and ' if len(lacks) > 1 else ''}{lacks[-1]}."


def definitions_of(simulation: Mapping[str, Any], trade: str) -> list[str]:
    """The definitions of a trade that ``made`` or ``apart`` keeps a row for: what giving it up sets back."""
    from app.apps.rpg.rules.crafts.recipes import named

    book = part(simulation)
    return sorted(one for one in {*_d(book.get(C.MADE)), *_d(book.get(C.APART))}
                  if (_s(named(simulation, one).get("trade")) or trade_of(simulation, one)) == trade)


def patterns(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(key): _d(row) for key, row in _d(part(simulation).get(C.PATTERNS)).items()}


def left(simulation: Mapping[str, Any]) -> list[str]:
    return [_s(one) for one in _l(part(simulation).get(C.LEFT))]


__all__ = ["ABLE_AT", "ALONE", "ALONE_AT", "APART_POINTS", "BONUS", "CARPENTRY", "COOKING", "DAY_MOST", "FINE_WORK",
           "HEALING", "HOUR", "LESSON_POINTS", "LEVELS", "LEVEL_WORDS", "MASONRY", "MASONRY_HOURS", "MASONRY_POINTS", "MASTER_AT",
           "NEEDS", "OPENS", "Progress", "SMITHING", "TRADES", "TRADE_OF", "WEAVING", "WORDS", "builders_term", "built",
           "day_points",
           "definitions_of", "fired_by", "free", "held", "hours_told", "is_master", "left", "level", "made_count", "minutes_left",
           "next_step", "opens", "part", "patterns", "piece_points", "practice", "practised", "rank",
           "repeated_today", "shots_trade", "spent", "three_already", "today", "too_long", "trade_of",
           "trade_of_kind", "word"]
