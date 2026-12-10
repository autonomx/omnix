"""A world's money: what it calls its coins, said and read (world-economy.md, section 3).

Inside, money is one integer of internal units, stored as ``{gold, silver, copper}`` at 100/10/1 whatever the world
calls it (``Purse``). A world names one to three units of its own (``world_model.currency.units``), each worth a
whole number of internal units, the smallest worth 1; a world that names none counts in gold, silver and copper.
This module is the one place that turns a total into the world's words and the world's words back into a total.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

from app.caching.bounded_cache import bounded_lru_cache
from app.apps.rpg.foundation.safe_values import safe_dict as _safe_dict

Currency = dict[str, int]

MOST_UNITS = 3


@dataclass(frozen=True)
class Unit:
    """One of a world's coins: its id, its name and plural, and its worth in internal units."""

    id: str
    name: str
    plural: str
    worth: int

    def said(self, amount: int) -> str:
        return f"{amount} {self.name if amount == 1 else self.plural}"


MEDIEVAL: tuple[Unit, ...] = (
    Unit("gold", "gold", "gold", 100),
    Unit("silver", "silver", "silver", 10),
    Unit("copper", "copper", "copper", 1),
)


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def normalize_currency(value: Any) -> Currency:
    value = _safe_dict(value)
    return {
        "gold": max(0, _safe_int(value.get("gold"), 0)),
        "silver": max(0, _safe_int(value.get("silver"), 0)),
        "copper": max(0, _safe_int(value.get("copper"), 0)),
    }


def _word(value: Any) -> str:
    return " ".join(value.split()).casefold() if isinstance(value, str) else ""


_WORD = re.compile(r"[a-z][a-z' -]*")


def parse_units(currency: Any) -> tuple[Unit, ...] | None:
    """A world's ``currency`` as its units, largest first, or None when it is not a valid set: one to three units with
    distinct ids and words, positive whole worths all different, the smallest worth 1."""
    rows = currency.get("units") if isinstance(currency, Mapping) else None
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= MOST_UNITS:
        return None
    found: list[Unit] = []
    for row in rows:
        if not isinstance(row, Mapping):
            return None
        unit_id, name = _word(row.get("id")), _word(row.get("name"))
        plural = _word(row.get("plural")) or name
        worth = row.get("worth")
        if not unit_id or isinstance(worth, bool) or not isinstance(worth, int) or worth < 1:
            return None
        if not _WORD.fullmatch(name) or not _WORD.fullmatch(plural):
            return None
        found.append(Unit(unit_id, name, plural, worth))
    found.sort(key=lambda unit: -unit.worth)
    spoken = [word for unit in found for word in dict.fromkeys((unit.name, unit.plural))]
    if (len({unit.id for unit in found}) != len(found) or len({unit.worth for unit in found}) != len(found)
            or found[-1].worth != 1 or len(set(spoken)) != len(spoken)):
        return None
    return tuple(found)


def units(world_model: Any) -> tuple[Unit, ...]:
    """The world's coins, largest first: its own when it names a valid set, else gold, silver and copper."""
    currency = world_model.get("currency") if isinstance(world_model, Mapping) else None
    return parse_units(currency) or MEDIEVAL


def say(world_model: Any, total: int) -> str:
    """``total`` internal units in the world's words, largest coin first: "1 gold, 5 silver", "150 credits";
    "nothing" for none."""
    return say_in(units(world_model), total)


def say_in(coins: tuple[Unit, ...], total: int) -> str:
    left, parts = max(0, int(total)), []
    for unit in coins:
        amount, left = divmod(left, unit.worth)
        if amount:
            parts.append(unit.said(amount))
    return ", ".join(parts) or "nothing"


def words(world_model: Any) -> tuple[str, ...]:
    """Every word the world's coins are called by, singular and plural, for prompts and claim checks."""
    return words_in(units(world_model))


def words_in(coins: tuple[Unit, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(word for unit in coins for word in (unit.name, unit.plural)))


def told(world_model: Any) -> str:
    """The world's money as a prompt is told it: its coins' words and worths, and that amounts use only them."""
    rows = [f"{unit.plural} (worth {unit.worth})" for unit in units(world_model)]
    return "the world's money is counted in " + ", ".join(rows) + "; say amounts in these words only"


_NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                 "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
                 "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
                 "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
                 "hundred": 100, "thousand": 1000}
# The metal, not the coin: "two silver rings".
_THINGS = (r"rings?|chains?|lockets?|bracelets?|necklaces?|earrings?|brooch(?:es)?|cups?|goblets?|spoons?|plates?|"
           r"buttons?|bells?|threads?|mirrors?|wires?|pins?|teeth|tooth|bars?|ingots?|nuggets?|pots?|kettles?|"
           r"statues?|stars?|leaf|lining|plating|tongues?|thimbles?|candlesticks?")
# A number in words, as a grammar, so neighbouring words never add up ("a five gold fee" is 5, "five and ten" is 10):
# units, teens, tens with a unit; a hundred or N hundred, then "and" and the rest; the same with thousand.
_UNITS = "one|two|three|four|five|six|seven|eight|nine"
_TEENS = "ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
_TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_BELOW_100 = rf"(?:(?:{_TENS})(?:[\s-]+(?:{_UNITS}))?|{_TEENS}|{_UNITS})"
_BELOW_1000 = rf"(?:(?:(?:an?|{_BELOW_100})[\s-]+)?hundred(?:\s+(?:and\s+)?{_BELOW_100})?|{_BELOW_100})"
_SPOKEN = rf"(?:(?:(?:an?|{_BELOW_1000})[\s-]+)?thousand(?:\s+(?:and\s+)?{_BELOW_1000})?|{_BELOW_1000}|an?)"
# What joins the coins of one amount: "1 silver, 8 copper", "one silver and eight copper".
JOINED = re.compile(r"\s*[,;]?\s*(?:(?:and|plus|&)\s+)?$", re.IGNORECASE)


@bounded_lru_cache(max_entries=64, ttl_seconds=3600.0)
def _amount_pattern(coins: tuple[Unit, ...]) -> tuple[re.Pattern[str], dict[str, int]]:
    worth = {word: unit.worth for unit in coins for word in (unit.name, unit.plural)}
    alternation = "|".join(re.escape(word) for word in sorted(worth, key=lambda word: (-len(word), word)))
    spoken = _SPOKEN  # "1,000", "1200"; "twenty-five", "two hundred and fifty", "a thousand"
    pattern = re.compile(rf"\b(\d{{1,3}}(?:,\d{{3}})+|\d+|{spoken})\s+({alternation})s?\b(?!\s+(?:{_THINGS}))",
                         re.IGNORECASE)
    return pattern, worth


def _number(text: str) -> int:
    """A number written in digits ("1,000") or words ("two hundred and fifty", "twenty-five")."""
    digits = text.replace(",", "")
    if digits.isdigit():
        return int(digits)
    total = current = 0
    for word in re.split(r"[\s-]+", text.casefold()):
        if word == "and":
            continue
        if word == "hundred":
            current = max(current, 1) * 100
        elif word == "thousand":
            total += max(current, 1) * 1000
            current = 0
        else:
            current += _NUMBER_WORDS[word]
    return total + current


def runs_in(coins: tuple[Unit, ...], text: str) -> list[tuple[int, int, int]]:
    """Each amount ``text`` names in these coins, with where it starts and ends, in internal units. Coins named one
    after another are one amount ("1 silver, 8 copper" is 18, never 8 on its own)."""
    pattern, worth = _amount_pattern(coins)
    runs: list[tuple[int, int, int]] = []
    text = text or ""
    for found in pattern.finditer(text):
        number, word = found.group(1).casefold(), found.group(2).casefold()
        value = _number(number) * worth[word]
        if runs and JOINED.match(text[runs[-1][1]:found.start()]):
            start, _, total = runs[-1]
            runs[-1] = (start, found.end(), total + value)
        else:
            runs.append((found.start(), found.end(), value))
    return runs


def read(world_model: Any, text: str) -> list[int]:
    """Every coin amount ``text`` names in the world's words, in internal units, each whole: "1 gold, 2 silver" is
    120; "fifty credits" is 50. The metal ("a silver ring") is no amount."""
    return [total for _, _, total in runs_in(units(world_model), text)]


def coin_words_pattern(world_model: Any) -> str:
    """A regex alternation of the world's coin words, longest first, for claim checks."""
    return "|".join(re.escape(word) for word in sorted(words(world_model), key=lambda word: (-len(word), word)))


__all__ = ["JOINED", "MEDIEVAL", "MOST_UNITS", "Unit", "coin_words_pattern", "normalize_currency", "parse_units",
           "read", "runs_in", "say", "say_in", "told", "units", "words", "words_in"]
