"""Making, taking apart, learning (docs/rpg/design/professions.md, sections 3 to 6)."""
from __future__ import annotations

from collections import Counter

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crafts import acts, apart, knowing, patterns, recipes, teachers, trades as T
from app.apps.rpg.rules.interactions.gear_items import definition_id_of
from tests.unit.rpg.crafts_world import (CITY, FINE, GRAND, KNIFE, ONE, SMITH, SWORD, balanced, forge_city, give, goods, next_day,
                                         pattern, trade)

PLENTY = {"metal": 40, "timber": 40}


def _make(doc: dict, definition_id: str, key: str = "t", number: int = 0):
    """A thing made after its question was agreed to."""
    simulation = doc["simulation_state"]
    asked = acts.act(simulation, acts.MAKE, target_id=definition_id, number=number, turn_key=key, now=600)
    if not asked.asks:
        return asked
    (card,) = asked.asks
    assert asked.refused and not asked.changes and not asked.rolls
    return acts.act(simulation, acts.MAKE, target_id=card["target"], number=card["quantity"], turn_key=key, now=600,
                    agreed=card["agreed"])


def _packed(doc: dict) -> Counter:
    found: Counter = Counter()
    for row in doc["simulation_state"]["player_state"]["inventory_state"]["items"]:
        found[definition_id_of(row)] += row.get("qty", 1)
    return found


def test_a_common_thing_is_made_without_a_trade_and_begins_one() -> None:
    doc = goods(forge_city(), **PLENTY)
    done = _make(doc, KNIFE)
    assert not done.refused, done.lines
    after, _ = reduce(doc, done.changes)
    assert balanced(after)
    row = after["simulation_state"]["crafts"]["trades"]["smithing"]
    assert row == {"level": "learning", "practice": 2}
    assert any("begun to learn smithing" in line for line in done.lines)
    assert _packed(after)[KNIFE] == 1
    # the hours are whole and of the day the try was begun on
    assert after["simulation_state"]["crafts"]["hours"]["minutes"] == 240


def test_a_finer_thing_asks_for_a_pattern_and_a_level_before_anything_is_spent() -> None:
    doc = goods(forge_city(), **PLENTY)
    for line in ("don't know how Keen Sword is made",):
        refused = _make(doc, SWORD)
        assert refused.refused and not refused.changes and line in refused.lines[0], refused.lines
    pattern(doc, SWORD)
    refused = _make(doc, SWORD)
    assert refused.refused and "haven't begun to learn" in refused.lines[0]
    trade(doc)
    assert not _make(doc, SWORD).refused
    pattern(doc, FINE)
    refused = _make(doc, FINE)
    assert refused.refused and refused.lines[0].startswith("You'd only spoil good metal.")


def test_a_pattern_known_from_before_needs_no_level() -> None:
    doc = goods(forge_city(), **PLENTY)
    pattern(doc, FINE, how="before")
    assert not _make(doc, FINE).refused


def test_a_unique_thing_is_never_made_or_taken_apart() -> None:
    doc = goods(forge_city(), **PLENTY)
    assert _make(doc, ONE).refused
    held = give(doc, ONE)
    refused = acts.act(doc["simulation_state"], acts.TAKE_APART, target_id=held, turn_key="t", now=0)
    assert refused.refused and "only one" in refused.lines[0]


def test_a_learner_never_makes_a_rare_thing_and_the_step_goes_into_the_work_instead() -> None:
    doc = goods(forge_city(), **PLENTY)
    trade(doc)
    pattern(doc, SWORD)
    out = Counter()
    for key in range(60):
        piece = next(change for change in _make(doc, SWORD, key=f"k{key}").changes if change.type == "item_added").gear
        out[(piece["rarity"], piece.get("tiers", 0) or 0)] += 1
    assert {rarity for rarity, _ in out} == {"common", "uncommon"}
    assert out[("uncommon", 1)] and out[("uncommon", 0)] and out[("common", 0)]
    trade(doc, level="able", practice=50)
    rare = {(piece["rarity"], piece.get("tiers", 0) or 0) for key in range(60)
            for piece in [next(one for one in _make(doc, SWORD, key=f"k{key}").changes if one.type == "item_added").gear]}
    assert ("rare", 1) in rare and ("rare", 0) not in rare  # it gets its first improvement with it


def test_what_practice_a_piece_brings() -> None:
    doc = forge_city()
    simulation = doc["simulation_state"]
    points = lambda rarity: T.piece_points(simulation, "smithing", SWORD, rarity)  # noqa: E731
    trade(doc)
    assert [points(one)[0] for one in ("common", "uncommon", "rare", "epic", "legendary")] == [2, 3, 4, 5, 5]
    simulation["crafts"]["made"] = {SWORD: 4}
    assert points("uncommon") == (1, False)
    simulation["crafts"]["made"] = {SWORD: 5}
    assert points("uncommon") == (1, True)
    trade(doc, level="able", practice=60)
    assert points("common") == (0, False)


def test_no_more_than_five_points_a_day() -> None:
    doc = forge_city()
    trade(doc)
    first = T.practised(doc["simulation_state"], "smithing", 4)
    doc, _ = reduce(doc, [first.change])
    second = T.practised(doc["simulation_state"], "smithing", 4)
    assert (first.points, second.points) == (4, 1)
    doc, _ = reduce(doc, [second.change])
    assert T.practised(doc["simulation_state"], "smithing", 4).change is None
    assert T.practised(next_day(doc)["simulation_state"], "smithing", 4).points == 4


def test_forty_points_make_able_and_a_fourth_trade_is_not_begun_by_making() -> None:
    doc = goods(forge_city(), **PLENTY)
    trade(doc, practice=39)
    done = _make(doc, KNIFE)
    assert any("You are able in smithing now" in line for line in done.lines)
    full = goods(forge_city(), **PLENTY)
    for name in ("carpentry", "weaving", "healing"):
        trade(full, name)
    made = _make(full, KNIFE)
    assert not made.refused and "smithing" not in reduce(full, made.changes)[0]["simulation_state"]["crafts"]["trades"]


def test_a_day_has_ten_hours_of_work_in_it() -> None:
    doc = goods(forge_city(), **PLENTY)
    for _ in range(2):
        doc, _notes = reduce(doc, _make(doc, KNIFE).changes)
    refused = _make(doc, KNIFE)
    assert refused.refused and "you have two left in you today" in refused.lines[0], refused.lines


def test_a_question_that_was_not_the_one_asked_is_asked_again() -> None:
    doc = goods(forge_city(), **PLENTY)
    simulation = doc["simulation_state"]
    asked = acts.act(simulation, acts.MAKE, target_id=KNIFE, turn_key="t", now=0, agreed=("plan:item:other:1",))
    assert asked.refused and asked.asks[0]["agreed"][-1] == f"plan:{KNIFE}:1"


# -- taking apart -----------------------------------------------------------------------------------------------------

def _apart(doc: dict, item_id: str, key: str = "t"):
    simulation = doc["simulation_state"]
    asked = acts.act(simulation, acts.TAKE_APART, target_id=item_id, turn_key=key, now=0)
    if not asked.asks:
        return asked
    return acts.act(simulation, acts.TAKE_APART, target_id=item_id, turn_key=key, now=0, agreed=asked.asks[0]["agreed"])


def test_a_piece_taken_apart_shows_its_pattern_on_a_check_and_surely_the_second_time() -> None:
    doc = forge_city()
    trade(doc)
    held = give(doc, SWORD, 2)
    seen = {bool([one for one in _apart(doc, held, f"k{key}").changes if one.type == "pattern_learned"])
            for key in range(30)}
    assert seen == {True, False}
    key = next(f"k{one}" for one in range(30)
               if not [row for row in _apart(doc, held, f"k{one}").changes if row.type == "pattern_learned"])
    doc, _ = reduce(doc, _apart(doc, held, key).changes)
    assert balanced(doc) and _packed(doc)[SWORD] == 1
    again = _apart(doc, held, key)
    assert not again.rolls and [one for one in again.changes if one.type == "pattern_learned"]


def test_taking_apart_gives_back_less_than_went_in() -> None:
    doc = forge_city()
    simulation = doc["simulation_state"]
    made = recipes.recipe(simulation, FINE)
    held = give(doc, FINE)
    item = next(row for row in simulation["player_state"]["inventory_state"]["items"] if row["item_id"] == held)
    back = apart.comes_back(simulation, item, made)
    worth = sum(made["bases"][group] * count for group, count in back.items())
    assert 0 < worth <= item["gear"]["value"] * 3 // 10
    assert all(count <= made["units"][group] for group, count in back.items())


def test_apart_without_the_level_teaches_no_pattern_and_says_so() -> None:
    doc = forge_city()
    held = give(doc, FINE)
    asked = acts.act(doc["simulation_state"], acts.TAKE_APART, target_id=held, turn_key="t", now=0)
    assert "wouldn't learn its pattern" in asked.lines[0]
    done = _apart(doc, held)
    assert not done.rolls and not [one for one in done.changes if one.type == "pattern_learned"]


# -- lessons, patterns, favours ----------------------------------------------------------------------------------------

def test_a_lesson_costs_two_hours_and_coin_and_there_is_one_a_day() -> None:
    doc = forge_city()
    done = acts.act(doc["simulation_state"], acts.LESSON, target_id=SMITH, turn_key="t", now=0)
    assert not done.refused and done.minutes == 120, done.lines
    paid = next(one for one in done.changes if one.type == "purse_changed")
    assert paid.delta_copper == -teachers.price(doc["simulation_state"], SMITH) < 0
    after, _ = reduce(doc, done.changes)
    assert balanced(after)
    row = after["simulation_state"]["crafts"]["trades"]["smithing"]
    assert row["practice"] == 2 and row["master_met"] == SMITH
    again = acts.act(after["simulation_state"], acts.LESSON, target_id=SMITH, turn_key="t", now=0)
    assert again.refused and "a lesson today" in again.lines[0]


def test_one_who_is_only_able_teaches_nothing_to_one_who_is_able() -> None:
    doc = forge_city(level="able")
    trade(doc, level="able", practice=60)
    refused = acts.act(doc["simulation_state"], acts.LESSON, target_id=SMITH, turn_key="t", now=0)
    assert refused.refused and "It takes a master" in refused.lines[0]


def test_a_smith_teaches_what_they_sell_and_only_when_the_hero_is_ready() -> None:
    doc = forge_city(sells=(SWORD, GRAND, KNIFE))
    simulation = doc["simulation_state"]
    assert {row["definition_id"] for row in patterns.teaches(simulation, SMITH)} == {SWORD, GRAND}
    refused = acts.act(simulation, acts.PATTERN, target_id=SWORD, turn_key="t", now=0)
    assert refused.refused and "haven't begun" in refused.lines[0]
    trade(doc)
    done = acts.act(simulation, acts.PATTERN, target_id=SWORD, turn_key="t", now=0)
    assert not done.refused, done.lines
    price = -next(one for one in done.changes if one.type == "purse_changed").delta_copper
    assert price == recipes.item_worth(simulation, SWORD) // 4
    after, _ = reduce(doc, done.changes)
    assert after["simulation_state"]["crafts"]["patterns"][SWORD]["how"] == "taught"
    known = acts.act(after["simulation_state"], acts.PATTERN, target_id=SWORD, turn_key="t", now=0)
    assert known.refused and "already" in known.lines[0]


def test_a_finished_quest_earns_one_pattern_for_nothing() -> None:
    doc = forge_city()
    trade(doc)
    simulation = doc["simulation_state"]
    simulation.setdefault("quest_state", {}).setdefault("quests", []).append(
        {"quest_id": "quest:t", "id": "quest:t", "status": "completed", "giver_npc_id": SMITH, "giver_id": SMITH})
    done = acts.act(simulation, acts.PATTERN, target_id=SWORD, turn_key="t", now=0)
    assert not [one for one in done.changes if one.type == "purse_changed"], done.lines
    after, _ = reduce(doc, done.changes)
    assert patterns.favour(after["simulation_state"], SMITH)[0] is False


def test_one_who_sees_nobody_teaches_only_who_they_like() -> None:
    doc = forge_city()
    simulation = doc["simulation_state"]
    simulation["world_model"]["npcs"][SMITH]["teaches"] = "nobody"
    refused = acts.act(simulation, acts.LESSON, target_id=SMITH, turn_key="t", now=0)
    assert refused.refused and "teaches nobody" in refused.lines[0]


# -- masters ----------------------------------------------------------------------------------------------------------

def test_the_masterpiece_is_the_last_step_to_master() -> None:
    doc = goods(forge_city(sells=(SWORD, FINE)), **PLENTY)
    trade(doc, level="able", practice=210, master_met=SMITH)
    pattern(doc, FINE)
    simulation = doc["simulation_state"]
    assert knowing.masterpiece_rarity(simulation, "smithing") == "rare"
    done = next(one for one in (_make(doc, FINE, f"k{key}") for key in range(40))
                if any("masterpiece" in line for line in one.lines))
    assert any("You are a master of smithing now" in line for line in done.lines)
    after, _ = reduce(doc, done.changes)
    assert after["simulation_state"]["crafts"]["trades"]["smithing"]["masterpiece"] == FINE
    rough = next(one for one in (_make(doc, FINE, f"r{key}") for key in range(80)) if "rougher" in one.lines[0])
    assert not any("masterpiece" in line for line in rough.lines)


def test_three_hundred_points_teach_the_last_alone_and_a_named_work_teaches_it_in_two_hours() -> None:
    doc = forge_city()
    trade(doc, level="able", practice=299)
    assert "own work" in T.practised(doc["simulation_state"], "smithing", 1).lines[0]
    held = give(doc, ONE)
    trade(doc, level="able", practice=100)
    done = acts.act(doc["simulation_state"], acts.STUDY, target_id=held, turn_key="t", now=0)
    assert not done.refused and done.minutes == 120, done.lines
    after, _ = reduce(doc, done.changes)
    assert after["simulation_state"]["crafts"]["trades"]["smithing"]["master_met"] == ONE


def test_giving_up_a_trade_is_asked_and_keeps_the_patterns() -> None:
    doc = forge_city()
    trade(doc, practice=30)
    pattern(doc, SWORD)
    simulation = doc["simulation_state"]
    asked = acts.act(simulation, acts.LEAVE, turn_key="t", now=0)
    assert asked.refused and asked.asks[0]["agreed"] == ["leave:smithing"]
    done = acts.act(simulation, acts.LEAVE, trade="smithing", turn_key="t", now=0, agreed=("leave:smithing",))
    after, _ = reduce(doc, done.changes)
    crafts = after["simulation_state"]["crafts"]
    assert not crafts.get("trades") and SWORD in crafts["patterns"] and crafts["left"] == ["smithing"]


@pytest.mark.parametrize("stealing", [True, False])
def test_the_last_piece_a_masterpiece_would_need_is_asked_about(stealing: bool) -> None:
    doc = forge_city(sells=(FINE,) if stealing else ())
    simulation = doc["simulation_state"]
    trade(doc, level="able", practice=100)
    seen = knowing.known(simulation)
    asked = knowing.last_of_its_kind(simulation, seen, {FINE: 1}, "smithing")
    assert isinstance(asked, list)


def test_what_a_ruined_shop_sold_is_no_longer_to_be_had() -> None:
    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state.reducer import reduce

    doc = forge_city(sells=(SWORD,))
    world = doc["simulation_state"]["world_model"]
    world["locations"]["loc:t:forge"] = {"name": "Brenna's Forge", "exits": [CITY], "services": [],
                                         "land": {"kind": "building", "settlement": CITY}}
    world["providers"][SMITH]["location_id"] = "loc:t:forge"

    def sold(condition: str) -> bool:
        ruin = reduce(doc, [c.PlaceConditionChanged(place_id="loc:t:forge", condition=condition, cause="fire", day=3)])[0]
        return SWORD in knowing.known(ruin["simulation_state"], everything=True).elsewhere

    assert sold("shut") and not sold("ruined")


def test_a_thing_a_quest_promises_by_kind_is_known_to_be_had() -> None:
    """after-hollowmere-plan.md, 5: the promise names the thing; its words needn't."""
    doc = forge_city(sells=())
    quests = [{"quest_id": "quest:t", "id": "quest:t", "status": "active", "rewards": ["the smith's thanks"],
               "promises": [{"line": "the smith's thanks", "kind": "item", "item": FINE}]}]
    doc["simulation_state"]["quest_state"] = {"quests": quests}
    assert "quest:quest:t" in knowing.known(doc["simulation_state"]).elsewhere[FINE]
