"""The trades where two rules meet (docs/rpg/design/professions.md, section 14): a day's hours and a book, two teachers of
one pattern, what the hero has on, a thing counted twice, a counter somebody else keeps, goods where there is little
room."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.trades_view import trades_view

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import people_memory as PM
from app.apps.rpg.rules.crafts import acts, making, materials as M, patterns, recipes, repute, stands, trades as T
from app.apps.rpg.rules.crime import law as L, steal
from app.apps.rpg.rules.economy import carrying, market_trade, property as holdings, trade as shops
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.interactions.items import equip_item, use_item
from tests.unit.rpg.crafts_world import (CITY, FINE, KNIFE, SMITH, SWORD, forge_city, give, goods, next_day, pattern,
                                         trade)
from tests.unit.rpg.test_crafts_orders import _able as shop_with_coin
from tests.unit.rpg.test_crafts_stands import WILD, go, light, natural, taken, wild

ORE, NOTES = "item:t:moon-ore", "item:t:notes"
SECOND = "npc:tova"


def _sim(doc: dict[str, Any]) -> dict[str, Any]:
    return doc["simulation_state"]


def _able(doc: dict[str, Any] | None = None, *known: str) -> dict[str, Any]:
    doc = goods(doc or forge_city(), metal=60, timber=60)
    trade(doc, level="able", practice=60)
    for one in known:
        pattern(doc, one)
    return doc


def _make(doc: dict[str, Any], definition_id: str, key: str = "t", **more: Any) -> Any:
    asked = making.craft(_sim(doc), definition_id, turn_key=key, **more)
    return making.craft(_sim(doc), definition_id, turn_key=key, agreed=asked.asks[0]["agreed"], **more) if asked.asks else asked


def _of(done: Any, kind: str) -> list[Any]:
    return [change for change in done.changes if change.type == kind]


def _recipe(doc: dict[str, Any], **row: Any) -> None:
    world = _sim(doc)["world_model"]
    if not any(one["id"] == ORE for one in world["items"]):
        world["items"].append({"id": ORE, "name": "Moon Ore", "type": "material", "price": {"copper": 45}})
    world.setdefault("professions", {}).setdefault("recipes", []).append(
        {"goods": [{"group": "metal", "share": 1000}], **row, "makes": {"item_id": row["makes"]}})


# --- the day's hours --------------------------------------------------------------------------------------------------

def test_a_book_of_making_takes_an_hour_of_the_days_ten() -> None:
    doc = _able()
    _sim(doc)["world_model"]["items"].append({"id": NOTES, "name": "Smith's Notes", "type": "book", "teaches_patterns": [FINE]})
    _sim(doc)["player_state"]["level"] = 10
    held = give(doc, NOTES)
    read = use_item(_sim(doc), held)
    assert [change.minutes for change in _of(read, "hands_used")] == [60]
    full = reduce(doc, [T.spent(_sim(doc), T.minutes_left(_sim(doc)) - 30)])[0]
    late = use_item(_sim(full), held)
    assert late.refused and not late.changes
    assert late.lines == [T.too_long(_sim(full), 60)]


# --- who teaches --------------------------------------------------------------------------------------------------------

def _two_smiths() -> dict[str, Any]:
    doc = _able()
    world = _sim(doc)["world_model"]
    world["npcs"][SMITH]["teaches_patterns"] = [{"item_id": SWORD, "price": 90, "hours": 3}]
    world["npcs"][SECOND] = {"name": "Tova", "role": "smith", "location_id": CITY, "teaches": "anyone",
                             "trades": [{"trade": "smithing", "level": "master"}],
                             "teaches_patterns": [{"item_id": SWORD, "price": 0}]}
    _sim(doc)["present_npc_state"]["present_npc_ids"].append(SECOND)
    return doc


def test_two_who_teach_a_pattern_are_asked_between() -> None:
    doc = _two_smiths()
    asked = acts.act(_sim(doc), acts.PATTERN, target_id=SWORD, turn_key="t", now=0)
    assert asked.refused and not asked.changes
    assert "Brenna in 3 hours" in asked.lines[0] and "Tova in" in asked.lines[0] and "for nothing" in asked.lines[0]
    assert {card["second"] for card in asked.asks} == {SMITH, SECOND}
    for card in asked.asks:
        done = acts.act(_sim(doc), card["craft"], target_id=card["target"], second_id=card["second"], turn_key="t", now=0,
                        agreed=card["agreed"])
        (learned,) = _of(done, "pattern_learned")
        assert learned.source == card["second"]
        assert bool(_of(done, "purse_changed")) is (card["second"] == SMITH)


def test_only_those_who_can_teach_it_today_are_offered(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.intrigue import gate

    doc = _two_smiths()

    def asked(of: dict[str, Any], **more: Any) -> Any:
        return acts.act(_sim(of), acts.PATTERN, target_id=SWORD, turn_key="t", now=0, **more)

    tired = reduce(doc, [T.spent(_sim(doc), T.minutes_left(_sim(doc)) - 120)])[0]  # Brenna's three hours don't fit
    (learned,) = _of(asked(tired), "pattern_learned")
    assert learned.source == SECOND
    spent = reduce(doc, [T.spent(_sim(doc), T.minutes_left(_sim(doc)))])[0]
    late = asked(spent)
    assert late.refused and not late.asks and "Who shall" not in late.lines[0]
    novice = _two_smiths()
    _sim(novice)["crafts"]["trades"].clear()
    early = asked(novice)
    assert early.refused and not early.asks and "spoil good metal" in early.lines[0]
    # one who takes the hero for somebody else offers them nothing, and one who isn't here is said not to be
    monkeypatch.setattr(gate, "only_knows", lambda _simulation, npc_id: "They don't know you." if npc_id == SMITH else "")
    (learned,) = _of(asked(doc), "pattern_learned")
    assert learned.source == SECOND
    _sim(doc)["present_npc_state"]["present_npc_ids"].remove(SECOND)
    _sim(doc)["world_model"]["npcs"][SECOND]["location_id"] = WILD
    assert asked(doc, second_id=SECOND).lines == ["Tova isn't here, or is asleep."]


def test_a_favour_isnt_spent_on_what_costs_nothing() -> None:
    doc = _two_smiths()
    _sim(doc).setdefault("quest_state", {}).setdefault("quests", []).append(
        {"quest_id": "quest:t", "status": "completed", "giver_id": SECOND, "giver_npc_id": SECOND})
    assert patterns.favour(_sim(doc), SECOND)[0]
    (learned,) = _of(patterns.learn(_sim(doc), SECOND, SWORD, now=0), "pattern_learned")
    assert not learned.quest
    after = reduce(doc, [learned])[0]
    assert patterns.favour(_sim(after), SECOND)[0]


def test_nobody_is_taught_more_hours_than_a_day_has() -> None:
    doc = _two_smiths()
    _sim(doc)["world_model"]["npcs"][SMITH]["teaches_patterns"][0]["hours"] = 40
    (row,) = [one for one in patterns.teaches(_sim(doc), SMITH) if one["definition_id"] == SWORD]
    assert row["hours"] == patterns.HOURS_MOST == T.minutes_left(_sim(forge_city())) // T.HOUR


def test_one_who_teaches_nobody_is_no_way_to_a_pattern_on_the_page() -> None:
    doc = _two_smiths()
    world = _sim(doc)["world_model"]
    del world["npcs"][SECOND]
    _sim(doc)["present_npc_state"]["present_npc_ids"].remove(SECOND)
    assert "Brenna" in str(trades_view(doc))
    world["npcs"][SMITH]["teaches"] = "nobody"
    assert "Brenna teaches" not in str(trades_view(doc)["trades"])


# --- what goes in -------------------------------------------------------------------------------------------------------

def test_a_pattern_from_before_makes_nothing_finer_than_the_thing() -> None:
    doc = _able()
    for how, most in (("before", {"common", "uncommon"}), ("taught", {"common", "uncommon", "rare"})):
        pattern(doc, SWORD, how)
        came = {_of(_make(doc, SWORD, f"k{number}"), "item_added")[0].gear["rarity"] for number in range(80)}
        assert came <= most and ("rare" in came) is (how == "taught"), (how, came)


def test_what_the_hero_has_on_goes_into_nothing() -> None:
    doc = _able(None, SWORD)
    _recipe(doc, makes=SWORD, items=[{"item_id": KNIFE, "quantity": 1}])
    held = give(doc, KNIFE)
    doc = reduce(doc, equip_item(_sim(doc), held).changes)[0]
    assert M.has_on(_sim(doc), KNIFE) and not M.carried_of(_sim(doc), KNIFE)
    refused = _make(doc, SWORD)
    assert refused.refused and "The Plain Knife you have on isn't counted: put it away first." in refused.lines[0]
    _sim(doc)["world_model"]["professions"].setdefault("materials", []).append(
        {"item_id": KNIFE, "group": "metal", "units": 1, "gives": "material:silver", "on": ["blade"]})
    assert "The Plain Knife you have on isn't counted" in _make(doc, SWORD, things=(KNIFE,)).lines[0]
    del _sim(doc)["world_model"]["professions"]["materials"]
    # one like it beside it, in the same row of the pack: that one goes, and the one in hand stays
    next(row for row in M.pack(_sim(doc)) if M.item_id(row) == held)["qty"] = 2
    done = _make(doc, SWORD)
    assert [change.quantity for change in _of(done, "item_removed") if change.item_id == held] == [1], done.lines
    after = reduce(doc, done.changes)[0]
    assert M.has_on(_sim(after), KNIFE) and not M.carried_of(_sim(after), KNIFE)


def test_an_exact_thing_a_quest_asks_for_is_asked_about() -> None:
    doc = _able(None, SWORD)
    _recipe(doc, makes=SWORD, items=[{"item_id": ORE, "quantity": 1}])
    give(doc, ORE)
    assert f"part:{ORE}" not in making.craft(_sim(doc), SWORD, turn_key="t").asks[0]["agreed"]
    _sim(doc).setdefault("quest_state", {}).setdefault("quests", []).append(
        {"quest_id": "quest:ore", "status": "active", "objectives": [{"goal": {"kind": "bring", "give": ORE}}]})
    asked = making.craft(_sim(doc), SWORD, turn_key="t")
    assert f"part:{ORE}" in asked.asks[0]["agreed"], asked.lines
    assert making.craft(_sim(doc), SWORD, turn_key="t", agreed=[f"plan:{SWORD}:1"]).refused


def test_a_unit_goes_into_a_piece_once() -> None:
    """A thing made of a group's goods and of one of those goods by name needs both."""
    doc = forge_city()
    trade(doc, level="able", practice=60)
    pattern(doc, SWORD)
    metal = "goods:metal"
    _sim(doc)["world_model"].setdefault("item_definitions", {}).setdefault(metal, {"id": metal, "name": "Metal"})
    _recipe(doc, makes=SWORD, items=[{"item_id": metal, "quantity": 2}])
    made = recipes.recipe(_sim(doc), SWORD)
    units, wanted = made["units"], sum(made["units"].values()) + 2
    few = goods(doc, metal=wanted - 1)
    assert M.have(_sim(few), units, {metal: 2})["metal"] == units["metal"] - 1
    assert _make(few, SWORD).refused
    enough = goods(doc, metal=wanted)
    assert sum(change.quantity for change in M.taken(_sim(enough), units, {metal: 2})) == wanted
    done = _make(enough, SWORD)
    assert not done.refused, done.lines
    after = reduce(enough, done.changes)[0]
    assert not M.carried_of(_sim(after), metal)


def test_what_its_author_wrote_of_a_making_is_said_when_it_is_made() -> None:
    doc = _able(None, SWORD)
    _recipe(doc, makes=SWORD, note="Quenched in oil.")
    assert "Quenched in oil." in _make(doc, SWORD).lines


def test_a_named_trade_and_a_nameless_input() -> None:
    doc = forge_city()
    _recipe(doc, makes=SWORD, trade="carpentry", items=[{"item_id": "", "quantity": 1}])
    assert recipes.exact_items(recipes.named(_sim(doc), SWORD)) == {}
    _sim(doc)["crafts"]["made"] = {SWORD: 0}
    assert SWORD in T.definitions_of(_sim(doc), "carpentry") and SWORD not in T.definitions_of(_sim(doc), "smithing")


def test_a_person_named_beside_a_making_is_no_material() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn import plan_action
    from app.apps.rpg.session.turn.resolution import resolve_turn

    doc = _able(None, SWORD)
    reading = IntentCandidate(family="craft", target_id=SWORD, target_kind="item", second_target_id=SMITH, confidence=1.0,
                              slots=ReadingSlots())
    asked = resolve_turn(plan_action(reading), doc, "I make Brenna a keen sword")
    assert asked.choices and asked.choices[0].action["agreed"] == [f"plan:{SWORD}:1"], asked


def test_a_stolen_piece_taken_apart_leaves_the_theft_as_it_was() -> None:
    """Scenario 24."""
    doc = forge_city()  # with room for what comes out
    trade(doc, level="able", practice=60)
    law, act = L.law_at(_sim(doc), CITY), "act:9:0"
    held = give(doc, FINE)
    row = next(one for one in M.pack(_sim(doc)) if M.item_id(one) == held)
    row.update({"stolen_from": CITY, "stolen_owner": SMITH, "act_id": act})
    doc = reduce(doc, [c.ActCommitted(act_id=act, law_id=law, kind="theft", place_id=CITY, victim_id=SMITH, value=300,
                                      taken=[{"item_id": held, "source": "stall", "place_id": CITY}], outcome="done")])[0]
    before = _sim(doc)["law"]
    asked = acts.act(_sim(doc), acts.TAKE_APART, target_id=held, turn_key="t", now=0)
    done = acts.act(_sim(doc), acts.TAKE_APART, target_id=held, turn_key="t", now=0, agreed=asked.asks[0]["agreed"])
    assert _of(done, "item_added")
    after = reduce(doc, done.changes)[0]
    assert not [one for one in M.pack(_sim(after)) if one.get("stolen_owner") or one.get("act_id")]
    assert _sim(after)["law"] == before


# --- who saw it ---------------------------------------------------------------------------------------------------------

def test_whoever_keeps_the_counter_now_remembers_what_was_sold_there(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.foundation.state import kinship
    from app.apps.rpg.rules import occupation

    doc = _able()
    simulation = _sim(doc)
    assert repute._keeper(simulation, SMITH) == SMITH
    monkeypatch.setattr(occupation, "handed", lambda _simulation, _keeper: SECOND)
    assert repute._keeper(simulation, SMITH) == SECOND
    monkeypatch.setattr(kinship, "kept_stall", lambda _simulation, _keeper: {"heir": "npc:child", "runner": "npc:aunt"})
    assert repute._keeper(simulation, SMITH) == "npc:aunt"
    simulation["crafts"]["made"] = {SWORD: 0}
    changes = list(shops.sell(simulation, give(doc, SWORD), SMITH).changes)
    monkeypatch.setattr(kinship, "kept_stall", lambda _simulation, _keeper: {"heir": "npc:child", "runner": ""})
    assert not [one for one in PM.witnessed(simulation, changes, revision=9) if one.event.startswith(repute.EVENT)]


def test_a_smith_sold_a_rare_blade_that_gave_no_practice_still_knows_who_made_it() -> None:
    """Scenario 41."""
    doc = shop_with_coin(sells=(SWORD, FINE))
    pattern(doc, FINE)
    doc = reduce(doc, [T.practised(_sim(doc), "smithing", 5).change])[0]
    key, done = next((number, one) for number in range(60)
                     if (one := _make(doc, FINE, f"k{number}")) and _of(one, "item_added")[0].gear["rarity"] == "rare")
    points = _sim(doc)["crafts"]["trades"]["smithing"]["practice"]
    after = reduce(doc, done.changes)[0]
    assert _sim(after)["crafts"]["trades"]["smithing"]["practice"] == points and FINE in _sim(after)["crafts"]["made"]
    piece = _of(done, "item_added")[0].item_id
    sold = shops.sell(_sim(after), piece, SMITH)
    assert _of(sold, "trade_remembered"), sold.lines
    told = [one for one in PM.witnessed(_sim(after), list(sold.changes), revision=9) if one.event == "craft:smithing"]
    assert [one.npc_id for one in told] == [SMITH]
    tomorrow = goods(next_day(reduce(after, sold.changes)[0]), metal=60, timber=60)
    grown = reduce(tomorrow, _make(tomorrow, FINE, f"k{key}").changes)[0]
    assert _sim(grown)["crafts"]["trades"]["smithing"]["practice"] == points + 4


# --- the ground and the goods -------------------------------------------------------------------------------------------

def test_a_room_of_a_site_is_the_sites_own_ground(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(F, "HAND_BULK", 1000)
    doc = light(wild("mine"))
    places = _sim(doc)["world_model"]["locations"]
    room = f"{WILD}:room:1"
    places[room] = {**places[WILD], "site_id": WILD, "land": dict(places[WILD]["land"])}
    whole = stands.stands(_sim(doc), WILD)
    assert whole and stands.stands(_sim(doc), room) == whole
    inside = reduce(doc, [c.LocationChanged(location_id=room, location_name="A gallery")])[0]
    _sim(inside)["environment"]["absolute_minutes"] = _sim(doc)["environment"]["absolute_minutes"]
    worked = reduce(inside, go(inside, "metal", taken).changes)[0]
    left = stands.stands(_sim(worked), room)
    assert left["metal"] < whole["metal"] and stands.stands(_sim(worked), WILD) == left
    places = _sim(worked)["world_model"]["locations"]
    places[room]["land"] = {**places[room]["land"], "site": "forest"}  # a ground of its own has its own stand
    assert "metal" not in stands.stands(_sim(worked), room)


def test_a_room_bears_and_hides_what_the_author_wrote_for_its_site() -> None:
    doc = light(wild("mine"))
    world = _sim(doc)["world_model"]
    room = f"{WILD}:room:1"
    world["locations"][room] = {**world["locations"][WILD], "site_id": WILD, "land": dict(world["locations"][WILD]["land"])}
    world["professions"] = {"yields": [{"place": WILD, "goods": [{"good": "luxury", "rich": "rich"}]}],
                            "finds": [{"place": WILD, "things": [{"item_id": SWORD, "once": True}]}]}
    assert stands.stands(_sim(doc), room) == stands.stands(_sim(doc), WILD) == {"luxury": 2}
    assert stands.to_be_found(_sim(doc), room) == [SWORD]
    assert stands._listed(_sim(doc), room)[0] == WILD  # noted as the site's, so found once it is gone from both


def test_a_gem_mine_gives_one_stone_and_the_next_in_thirty_days(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario 21."""
    monkeypatch.setattr(F, "HAND_BULK", 1000)
    doc = light(wild("mine"))
    _sim(doc)["world_model"]["professions"] = {"yields": [{"place": WILD, "goods": [{"good": "luxury", "rich": "rich"}]}]}
    assert stands.stands(_sim(doc), WILD) == {"luxury": 2}
    for left in (1, 0):
        found = go(doc, "luxury", natural(19))
        assert sum(taken(found).values()) == 1, found.lines
        doc = reduce(doc, found.changes)[0]
        assert stands.stands(_sim(doc), WILD) == {"luxury": left}
        doc = next_day(doc, 0)
    after = {days: stands.stands(_sim(next_day(doc, days * 1440)), WILD)["luxury"] for days in (29, 30, 60)}
    assert after[29] == 0 and after[30] == 1 and after[60] == 2


def _floor(doc: dict[str, Any], place: str, **units: int) -> dict[str, str]:
    """Goods lying at a place: {group: item id}."""
    found = {}
    for group, count in units.items():
        definition_id, _good = M.good_for(_sim(doc), group)[:2]
        found[group] = f"{definition_id}!{group}"
        _sim(doc).setdefault("world_items", {}).setdefault("by_location", {}).setdefault(place, []).append(
            {"item_id": found[group], "definition_id": definition_id, "name": group.title(), "qty": count})
    return found


def _room_for(doc: dict[str, Any], monkeypatch: pytest.MonkeyPatch, bulk: int) -> None:
    monkeypatch.setattr(F, "HAND_BULK", F.HAND_BULK - carrying.room(_sim(doc), 0) + bulk)
    assert carrying.room(_sim(doc), 0) == bulk


def test_what_there_is_room_for_is_fetched_from_a_house(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario 45, its first half; the houses here are asked one after another."""
    doc = forge_city()
    goods_of = _sim(doc)["world_model"]["economy"]["goods"]
    market = market_trade.market_here(_sim(doc))
    held = {"kind": holdings.HOUSE, "settlement": market, "state": holdings.HELD, "tenure": "own", "price": 100}
    _sim(doc)["world_economy"].setdefault("holdings", {}).update({"holding:a": dict(held), "holding:b": dict(held)})
    ids = _floor(doc, "holding:a", metal=6, timber=4)
    for group, bulk in (("metal", 2), ("timber", 3)):
        goods_of[ids[group].split("!")[0]]["bulk"] = bulk
    _room_for(doc, monkeypatch, 15)
    fetched = holdings.act(_sim(doc), "fetch")
    assert {change.item_id: change.quantity for change in fetched.changes} == {ids["metal"]: 6, ids["timber"]: 1}
    assert "3 × Timber" in fetched.lines[-1]
    # nothing in the first house fits, and what is in the second does
    _room_for(doc, monkeypatch, 1)
    _sim(doc)["world_items"]["by_location"]["holding:b"] = [{"item_id": "item:rope", "name": "Rope", "qty": 1}]
    other = holdings.act(_sim(doc), "fetch")
    assert [change.item_id for change in other.changes] == ["item:rope"], other.lines
    del _sim(doc)["world_items"]["by_location"]["holding:b"]
    none = holdings.act(_sim(doc), "fetch")
    assert none.refused and "You have no room for" in none.lines[0]


def test_a_thief_answers_for_the_goods_they_had_room_for(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario 45, its second half."""
    from app.apps.rpg.rules import spots

    doc = forge_city()
    monkeypatch.setattr(spots, "owner_of_thing", lambda *_args: SMITH)
    ids = _floor(doc, CITY, metal=5)
    good = carrying.good_of(_sim(doc), ids["metal"].split("!")[0])
    _room_for(doc, monkeypatch, 2 * max(1, good["bulk"]))
    took = next(done for number in range(60)
                if _of(done := steal.floor(_sim(doc), ids["metal"], turn_key=str(number)), "item_picked_up"))
    assert _of(took, "item_picked_up")[0].quantity == 2
    assert _of(took, "act_committed")[0].value == 2 * good["base"] > 0


# --- a fight --------------------------------------------------------------------------------------------------------------

def test_the_page_offers_nothing_in_a_fight() -> None:
    doc = _able(None, SWORD)
    give(doc, SWORD)
    _sim(doc).setdefault("combat_state", {})["active"] = True

    def reasons(part: Any) -> list[str]:
        if isinstance(part, dict):
            own = [part["why_not"]] if "why_not" in part and "command" in part else []
            return own + [one for value in part.values() for one in reasons(value)]
        return [one for value in part for one in reasons(value)] if isinstance(part, list) else []

    found = reasons(trades_view(doc))
    assert found and set(found) == {"Not in the middle of a fight."}


