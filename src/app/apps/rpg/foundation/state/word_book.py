"""The ``word`` section's keys and readers (news-and-reputation.md, section 13). Pure."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

RECORDS, WORDS, HELD, DUE, HEARD, TRIED, EXPOSED = "records", "words", "held", "due", "heard", "tried", "exposed"
CHALLENGED = "challenged"  # the days a famous hero's challengers were met (section 7, Q-418)
# Word brought by caravans (living-world.md, section 3): the last day word read the caravans, and each caravan's
# cargo taken at its departure; both made when first needed, as ``challenged`` is.
BROUGHT_THROUGH, CARGO = "brought_through", "cargo"
KEYS = (RECORDS, WORDS, HELD, DUE, HEARD, TRIED, EXPOSED, CHALLENGED)
HERO = "hero"
BANDS = ("here", "near", "far", "distant")  # best first


def section(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.word_of(simulation))


def part(simulation: Mapping[str, Any], key: str) -> dict[str, Any]:
    return _d(section(simulation).get(key))


def words(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {key: _d(row) for key, row in part(simulation, WORDS).items()}


def word(simulation: Mapping[str, Any], word_id: str) -> dict[str, Any]:
    return _d(part(simulation, WORDS).get(word_id))


def transmissions(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(item) for item in _l(row.get("transmissions")) if isinstance(item, Mapping)]


def records(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return part(simulation, RECORDS)


def heard(simulation: Mapping[str, Any], word_id: str) -> dict[str, Any]:
    return _d(part(simulation, HEARD).get(word_id))


def tried(simulation: Mapping[str, Any], word_id: str) -> list[str]:
    return [_s(place) for place in _l(part(simulation, TRIED).get(word_id))]


def exposed(simulation: Mapping[str, Any], lie_id: str) -> dict[str, int]:
    return {_s(place): int(day) for place, day in _d(part(simulation, EXPOSED).get(lie_id)).items()
            if isinstance(day, int) and not isinstance(day, bool)}


def about_hero(row: Mapping[str, Any]) -> bool:
    return _s(row.get("actor")) == HERO


def empty() -> dict[str, Any]:
    """A campaign begun with word: its records complete from the start (section 7)."""
    return {RECORDS: {"upgraded": False, "day": 0, "people_before": [], "dead_before": []}, WORDS: {}, HELD: {},
            DUE: {}, HEARD: {}, TRIED: {}, EXPOSED: {}}  # ``challenged`` made on the first one met


__all__ = ["BANDS", "BROUGHT_THROUGH", "CARGO", "CHALLENGED", "DUE", "EXPOSED", "HEARD", "HELD", "HERO", "KEYS", "RECORDS", "TRIED", "WORDS", "about_hero",
           "empty", "exposed", "heard", "part", "records", "section", "transmissions", "tried", "word", "words"]
