"""The page of the hero's trades (professions.md, section 10.3): what it holds, what it never lets out, and that its
cards are played as they are."""
from __future__ import annotations

import json

from app.apps.rpg.edge.api.feature_routes.rpg_trades_routes import RpgTradesResponse
from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.edge.api.payloads.trades_view import trades_view
from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.crafts import teachers
from tests.unit.rpg.crafts_world import (CITY, FINE, GRAND, KNIFE, ONE, SMITH, SWORD, forge_city, give, goods, pattern,
                                         thing, trade)
from tests.unit.rpg.test_intrigue_law import _hooded


def _page(doc: dict) -> dict:
    page = trades_view(doc)
    RpgTradesResponse(ok=True, **json.loads(json.dumps(page)))
    return page


def test_a_hero_without_a_trade_sees_the_plain_things_and_who_teaches() -> None:
    doc = goods(forge_city(sells=(KNIFE, SWORD)), metal=20, timber=20)
    page = _page(doc)
    assert page["trades"] == [] and page["hours_left"] == 10
    knife = next(row for row in page["makes"] if row["definition_id"] == KNIFE)
    assert knife["make"]["why_not"] == "" and knife["station"] == "forge" and knife["stations"] == ["Valecourt"]
    assert knife["rent"] and all(row["have"] >= row["need"] > 0 for row in knife["inputs"])
    assert sum(knife["odds"].values()) == 100
    assert knife["make"]["card"] == {"family": "craft", "target_id": KNIFE, "slots": {"craft": "make"},
                                     "agreed": [f"plan:{KNIFE}:1"], "offered_turn": A.turn_count_of(doc)}
    sword = next(row for row in page["known_of"] if row["definition_id"] == SWORD)
    assert sword["sources"] == ["Brenna teaches it"] and sword["level_word"] == "learning"
    lesson = next(row for row in page["lessons"] if row["kind"] == "lesson")
    assert (lesson["who"], lesson["hours"], lesson["take"]["why_not"]) == ("Brenna", 2, "")
    taught = next(row for row in page["lessons"] if row["kind"] == "pattern")
    assert "haven't begun" in taught["take"]["why_not"]
    assert taught["take"]["card"]["second_target_id"] == SMITH


def test_a_trade_shows_its_next_step_and_the_ways_to_the_last_of_it() -> None:
    doc = forge_city()
    trade(doc, level="able", practice=210)
    work = give(doc, ONE)
    held = _page(doc)["trades"][0]
    assert held["word"] == "smithing" and "masterpiece" in held["next_step"]
    texts = [way["text"] for way in held["ways"]]
    assert texts[0] == "Brenna is a master of it." and "90 more practice" in texts[-1]
    study = next(way["action"] for way in held["ways"] if way["action"])
    assert study["card"]["target_id"] == work and study["card"]["slots"] == {"craft": "study"}
    assert held["leave"]["card"]["slots"] == {"craft": "leave", "trade": "smithing"}
    assert held["leave"]["card"]["agreed"] == []


def test_what_the_hero_never_heard_of_is_in_no_part_of_the_page() -> None:
    doc = forge_city()
    trade(doc, level="able", practice=210)
    world = doc["simulation_state"]["world_model"]
    world["locations"]["location:t:far"] = {"name": "Farhold", "parent_id": ""}
    world["items"] += [thing("item:t:hidden", "Hidden Blade", "rare"), thing("item:t:lying", "Fallen Blade", "rare")]
    world["npcs"]["npc:t:far"] = {"name": "Oswin Farr", "role": "smith", "location_id": "location:t:far",
                                  "trades": [{"trade": "smithing", "level": "master"}],
                                  "teaches_patterns": ["item:t:hidden"]}
    world["providers"]["npc:t:far"] = {"provider_id": "npc:t:far", "provider_name": "Oswin Farr",
                                       "location_id": "location:t:far", "service_kinds": ["repair", "upgrade"]}
    text = json.dumps(_page(doc))
    assert not any(word in text for word in ("Hidden Blade", "Fallen Blade", "Oswin Farr", "Farhold", "Grand Sword"))
    # a thing nobody the hero knows can tell them of: no line says there is one, only that they know of nothing
    assert CITY in world["locations"]


def test_a_closed_way_is_said_as_far_as_the_hero_knows() -> None:
    doc = forge_city(sells=())
    trade(doc, level="able", practice=210)
    assert _page(doc)["trades"][0]["closed"] == "You know of nothing finer to be made in this trade."


def test_a_pack_thing_can_be_taken_apart_by_its_own_card_and_not_in_a_fight() -> None:
    doc = forge_city()
    give(doc, FINE)
    alone = give(doc, ONE)
    doc["state"].setdefault("player", {})["inventory"] = [
        dict(row) for row in A.inventory_state_of(A.player_state_of(doc["simulation_state"]))["items"]]
    rows = {row["name"]: row for row in player_session_view(doc)["state"]["player"]["inventory"]}
    fine = rows["Bright Sword"]
    assert "take_apart" in fine["actions"] and "take_apart" not in rows["Lone Sword"]["actions"] and alone
    assert fine["turn_cards"]["take_apart"]["card"]["slots"] == {"craft": "take_apart"}
    assert fine["turn_cards"]["take_apart"]["card"]["target_id"] == fine["item_id"]
    assert "turn_cards" not in rows["Lone Sword"]
    doc["simulation_state"]["combat_state"] = {"active": True}
    rows = {row["name"]: row for row in player_session_view(doc)["state"]["player"]["inventory"]}
    assert "turn_cards" not in rows["Bright Sword"]


def test_a_finer_piece_shows_why_it_cannot_be_made_yet() -> None:
    doc = forge_city()
    trade(doc, level="learning", practice=5)
    pattern(doc, GRAND)
    row = next(one for one in _page(doc)["makes"] if one["definition_id"] == GRAND)
    assert "a master in smithing" in row["make"]["why_not"]


def test_who_keeps_a_grudge_to_themself_is_not_given_away_and_one_who_is_fooled_teaches_nobody() -> None:
    doc = forge_city()
    offered = [row["kind"] for row in _page(doc)["lessons"]]
    doc["simulation_state"].setdefault("intrigue", {})["held"] = {SMITH: -40}
    assert not teachers.will_teach(doc["simulation_state"], SMITH)
    assert [row["kind"] for row in _page(doc)["lessons"]] == offered != []
    masked = _hooded(forge_city(), seen=B.FOOLED, who=(SMITH,))
    assert teachers.why_not(masked["simulation_state"], SMITH) and _page(masked)["lessons"] == []
