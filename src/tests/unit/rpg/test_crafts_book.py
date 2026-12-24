"""The ``crafts`` part's own arithmetic (professions.md, section 10)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import crafts_book as C


def _trade(trade: str = "smithing", **fields) -> c.TradeChanged:
    return c.TradeChanged(**{"trade": trade, "level": "learning", "practice": 2, "day": 3, "day_points": 2, **fields})


def test_a_trade_begins_grows_and_no_fourth_is_begun():
    part = C.apply({}, _trade())
    part = C.apply(part, _trade(practice=5, day_points=5, repeat_day=3, master_met="npc:hesta"))
    assert part["trades"]["smithing"] == {"level": "learning", "practice": 5, "master_met": "npc:hesta"}
    assert part["days"]["smithing"] == {"day": 3, "points": 5, "repeat_day": 3}
    for trade in ("cooking", "healing"):
        part = C.apply(part, _trade(trade))
    with pytest.raises(C.CraftsRefused):
        C.apply(part, _trade("weaving"))
    with pytest.raises(C.CraftsRefused):  # the last of a trade is learned once
        C.apply(part, _trade(master_met="alone"))


def test_a_trade_given_up_loses_its_practice_and_keeps_the_days_count_and_the_patterns():
    part = C.apply({}, _trade(day_points=4, repeat_day=3))
    part = C.apply(part, c.PatternLearned(definition_id="item:sword", how="taught", source="npc:hesta", at=5))
    part = C.apply(part, c.PieceMade(definition_id="item:sword", counted=True))
    part = C.apply(part, c.PieceTakenApart(definition_id="item:sword"))
    part = C.apply(part, c.TradeLeft(trade="smithing", definitions=("item:sword",)))
    assert "trades" not in part and part["left"] == ["smithing"]
    assert part["days"]["smithing"] == {"day": 3, "points": 4, "repeat_day": 3}
    assert part["made"] == {"item:sword": 0} and "apart" not in part and "item:sword" in part["patterns"]
    assert "left" not in C.apply(part, _trade())  # begun again


def test_the_days_hours_add_up_and_a_new_day_starts_from_nothing():
    part = C.apply(C.apply({}, c.HandsUsed(day=1, minutes=120)), c.HandsUsed(day=1, minutes=60))
    assert part["hours"] == {"day": 1, "minutes": 180}
    assert C.apply(part, c.HandsUsed(day=2, minutes=30))["hours"] == {"day": 2, "minutes": 30}


def test_a_piece_that_gave_nothing_leaves_a_row_with_nought_and_five_is_the_most():
    part = C.apply({}, c.PieceMade(definition_id="item:pie", counted=False))
    assert part["made"] == {"item:pie": 0}
    for _ in range(7):
        part = C.apply(part, c.PieceMade(definition_id="item:pie", counted=True))
    assert part["made"] == {"item:pie": 5}


def test_a_pattern_is_learned_once_and_one_favour_is_given_for_each_person():
    part = C.apply({}, c.PatternLearned(definition_id="item:a", how="favour", source="npc:hesta", quest="quest:1", at=1))
    assert part["favours"] == {"npc:hesta": "quest:1"}
    with pytest.raises(C.CraftsRefused):
        C.apply(part, c.PatternLearned(definition_id="item:a", how="apart", at=2))
    with pytest.raises(C.CraftsRefused):
        C.apply(part, c.PatternLearned(definition_id="item:b", how="favour", source="npc:hesta", at=2))


def test_a_stand_keeps_what_is_left_and_what_is_found_once():
    change = c.StandWorked(place_id="loc:quarry", good="stone", left=90, day=4, found="material:star-iron")
    part = C.apply({}, change)
    assert part["stands"] == {"loc:quarry": {"stone": {"left": 90, "day": 4}}} and part["finds"] == ["material:star-iron"]
    with pytest.raises(C.CraftsRefused):
        C.apply(part, change)


def test_what_changed_is_told_once():
    assert C.apply({"untold": True}, c.TradesTold()) == {}
