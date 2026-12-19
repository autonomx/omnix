"""What the game master invents (evolution roadmap EV-0, part 2): the checks before an invention is played, the
effective world model it joins, the lore layer that keeps it, and its world's review (question 15, the canon id it
is published under)."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy.trade import copper
from app.apps.rpg.rules.inventions import fold_invention, inventions
from app.apps.rpg.session import lore_review
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
VILLAGE, GROVE = "location:aurelia:starfall-village", "location:aurelia:arrival-grove"
SECRET = "she hears the Meridian Gate whisper the protagonist's true Earth name"


def _document() -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    document["simulation_state"]["world_model"]["npcs"]["npc:liora-fen"]["secrets"] = [SECRET]
    return document


def _played(document: dict, payload: dict) -> tuple[dict, list]:
    folded = fold_invention(document, payload)
    assert not folded.refused, folded.refused
    after, _ = reduce(document, folded.changes)
    return after, folded.changes


def test_an_invented_person_lives_in_the_world_and_keeps_their_day() -> None:
    document, made = _played(_document(), {
        "family": "person", "name": "Tamsin Reed", "description": "A ferrywoman who carries word between villages.",
        "play": {"location_id": VILLAGE, "role": "ferrywoman",
                 "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": VILLAGE, "activity": "mending nets"}],
                 "knowledge": [{"text": "The river runs high this season.", "topics": ["river"]}]},
        "reason": "the village needs a messenger"})
    entry_id = made[0].entry_id
    assert entry_id == "gm:rpg_JLsRpC3rYtUWXQa5:tamsin-reed"
    simulation = document["simulation_state"]
    assert simulation["world_model"]["npcs"][entry_id]["name"] == "Tamsin Reed"
    assert routines.whereabouts(simulation, routines.clock(simulation))[entry_id].activity == "mending nets"
    layer = inventions(simulation)[entry_id]
    assert layer["family"] == "person" and layer["provenance"]["reason"] == "the village needs a messenger"


def test_a_step_written_on_past_midnight_ends_the_morning_after() -> None:
    """The act writer (Sonnet 5.5, 2026-12-09) wrote a night as 22 to 30: it is read as 22 to 6, which wraps."""
    night = [{"from_hour": 6, "to_hour": 22, "location_id": VILLAGE, "activity": "keeping the toll"},
             {"from_hour": 22, "to_hour": 30, "location_id": VILLAGE, "activity": "sleeping by the fire"}]
    document, made = _played(_document(), {
        "family": "person", "name": "Pell Marrow", "description": "A toll keeper at the ford.",
        "play": {"location_id": VILLAGE, "role": "toll keeper", "schedule": night}, "reason": "the ford needs a keeper"})
    schedule = inventions(document["simulation_state"])[made[0].entry_id]["play"]["schedule"]
    assert [(step["from_hour"], step["to_hour"]) for step in schedule] == [(6, 22), (22, 6)]
    for start, end in ((22, 48), (2, 30)):  # past the next day, and longer than a day (2 to 30 is not 2 to 6)
        refused = fold_invention(_document(), {
            "family": "person", "name": "Pell Marrow", "description": "A toll keeper at the ford.",
            "play": {"location_id": VILLAGE, "schedule": [{"from_hour": start, "to_hour": end, "location_id": VILLAGE}]},
            "reason": "the ford needs a keeper"})
        assert "hour range" in refused.refused, (start, end)


def test_an_invented_item_can_lie_somewhere_or_be_sold_within_the_levels_budget() -> None:
    blade = {"family": "item", "name": "Ashen Fang", "description": "A short blade gone grey with old fire.",
             "play": {"type": "weapon", "equipment": {"slot": "main_hand", "stats": {"damage_min": 1, "damage_max": 3}},
                      "points": 3, "location_id": GROVE}}
    document, made = _played(_document(), blade)
    ground = document["simulation_state"]["world_items"]["by_location"][GROVE]
    # An instance of the invented definition, made at the hero's level (gear-and-items.md section 3).
    assert any(stack["definition_id"] == made[0].entry_id and stack["gear"]["slot"] == "main_hand" for stack in ground)
    assert next(stack for stack in ground if stack["definition_id"] == made[0].entry_id)["gear"]["points"] == 3
    # Whoever designs a weapon or a thing to use says what it costs in a fight (action-points.md, 3).
    play = {key: value for key, value in blade["play"].items() if key != "points"}
    assert fold_invention(_document(), {**blade, "play": play}).refused.startswith("it names no price in points (2 to 8)")
    assert fold_invention(_document(), {**blade, "play": {**play, "points": 11}}).refused \
        == "its points are a whole number from 2 to 8"
    draught = {**blade, "name": "Rivermoss Draught", "play": {"type": "potion", "location_id": GROVE}}
    assert fold_invention(_document(), draught).refused.startswith("it names no price in points")
    too_strong = {**blade, "name": "Sunsplitter", "play": {**blade["play"], "equipment": {
        "slot": "main_hand", "stats": {"damage_max": 40}}}}
    assert fold_invention(_document(), too_strong).refused.startswith("its damage is outside the level's budget")
    sold = {**blade, "name": "Lantern Charm", "play": {"type": "trinket", "seller_id": "npc:brindle-gearwing",
                                                       "price_copper": 64}}
    document, made = _played(_document(), sold)
    offers = document["simulation_state"]["world_model"]["offers"]["npc:brindle-gearwing"]
    charm = next(offer for offer in offers if offer["label"] == "Lantern Charm")
    # As coins, 10 copper a silver: a silver once counted 100 here, so 150 copper was written as 1 silver 50 (worth 60).
    assert charm["price"] == {"gold": 0, "silver": 6, "copper": 4} and copper(charm["price"]) == 64


def test_an_invention_is_refused_when_it_clashes_names_a_secret_or_joins_no_road() -> None:
    document = _document()
    assert fold_invention(document, {"family": "person", "name": "Liora Fen", "play": {"location_id": VILLAGE}}).refused \
        == "'Liora Fen' clashes with an entry the world has"
    secret = {"family": "person", "name": "Mara Vell", "description": f"She knows that {SECRET}.",
              "play": {"location_id": VILLAGE}}
    assert fold_invention(document, secret).refused == "it names a secret"
    assert fold_invention(document, {"family": "place", "name": "Nowhere Hollow", "play": {"roads": []}}).refused \
        .startswith("a place joins the roads")
    # A creature is a type: its choices from the closed lists, its numbers code's (enemies.md, 13).
    odd = {"family": "creature", "name": "Glass Moth", "play": {"kind": "leviathan", "hp": 400}}
    assert fold_invention(document, odd).refused == "its kind 'leviathan' is not one of the list's"
    rich = {"family": "quest", "name": "The Lost Ledger", "play": {"giver_id": "npc:orik-stonewake", "steps": [
        {"summary": "Find it", "conditions": [{"kind": "reach", "subject": VILLAGE}]}], "reward": {"xp": 99999}}}
    assert fold_invention(document, rich).refused.startswith("its reward is outside the level's budget")


def test_an_invented_place_joins_the_roads_both_ways() -> None:
    document, made = _played(_document(), {"family": "place", "name": "Reedmere Ford", "description": "A shallow ford.",
                                           "play": {"roads": [{"to": VILLAGE, "travel_time": "40 minutes"}]}})
    world = document["simulation_state"]["world_model"]
    assert world["locations"][VILLAGE]["exits"]["reedmere ford"] == made[0].entry_id
    assert any(route["from"] == made[0].entry_id and route["to"] == VILLAGE for route in world["routes"])


def test_drafts_go_where_question_15_says_and_an_approved_one_is_published_under_its_canon_id() -> None:
    assert lore_review.files_drafts({"metadata": {}}, guest=False)
    assert not lore_review.files_drafts({"metadata": {}}, guest=True)
    assert not lore_review.files_drafts({"metadata": {"world_bundle_import": {}}}, guest=False)
    assert lore_review.files_drafts({"metadata": {"world_bundle_import": {}, "lore_drafts": True}}, guest=False)
    assert lore_review.group_key("The Ashen Fang!") == lore_review.group_key("ashen fang") == "ashen fang"
    assert lore_review.canon_id("item", "Ashen Fang", {"item:ashen-fang"}) == "item:ashen-fang-2"
    approved = {"npc:tamsin-reed": {"entry_id": "gm:c:tamsin-reed", "family": "person", "name": "Tamsin Reed",
                                    "row": {"name": "Tamsin Reed", "location_id": VILLAGE},
                                    "play": {"schedule": [{"from_hour": 0, "to_hour": 24, "location_id": VILLAGE}]}},
                "quest:ferry-word": {"entry_id": "gm:c:ferry-word", "family": "quest", "name": "Ferry Word",
                                     "row": {"giver_id": "gm:c:tamsin-reed", "steps": []}, "play": {}}}
    canon, topology = lore_review.with_approved_inventions({"entities": []}, {}, approved)
    entities = {row["id"]: row for row in canon["entities"]}
    assert entities["npc:tamsin-reed"]["kind"] == "character" and entities["quest:ferry-word"]["giver_id"] == "npc:tamsin-reed"
    assert canon["routines"] == [{"npc_id": "npc:tamsin-reed", "schedule": approved["npc:tamsin-reed"]["play"]["schedule"]}]


def test_version_15_brings_an_empty_lore_layer() -> None:
    assert _document()["simulation_state"]["lore_layer"] == {"entries": {}}
    assert c.InventionAdded(entry_id="gm:c:x", family="item", name="X").type == "invention_added"


def test_every_number_of_an_invented_item_sits_inside_its_slots_budget() -> None:
    """Review: a ring that hit for 60, or a blade whose least damage passed its most, folded in."""
    def item(slot: str, stats: dict) -> str:
        return fold_invention(_document(), {"family": "item", "name": f"Odd {slot}", "play": {
            "type": "gear", "equipment": {"slot": slot, "stats": stats}, "location_id": GROVE}}).refused
    assert item("ring", {"damage_min": 40, "damage_max": 60}) == "what is worn as ring does no damage"
    assert item("main_hand", {"damage_min": 50, "damage_max": 4}) == "its least damage is more than its most"
    assert item("main_hand", {"damage_max": 4, "accuracy_bonus": 30}).startswith("its bonus is outside")
    assert item("ring", {"armor": 3}).startswith("its armor is outside")


def test_an_inventions_places_are_places_and_its_quest_can_be_done() -> None:
    """Review: a road to a person made a location of them; an invented quest's steps were in no shape the quest rule
    reads."""
    from app.apps.rpg.rules.quest.progress import step_ways

    road = {"family": "place", "name": "Odd Lane", "play": {"roads": [{"to": "npc:orik-stonewake"}]}}
    assert fold_invention(_document(), road).refused.startswith("a place joins the roads")
    quest = {"family": "quest", "name": "The Lost Ledger", "play": {"giver_id": "npc:orik-stonewake", "steps": [
        {"summary": "Find it", "conditions": [{"kind": "reach", "subject": VILLAGE}]}], "reward": {"xp": 60, "copper": 100}}}
    document, made = _played(_document(), quest)
    step = document["simulation_state"]["world_model"]["quests"][made[0].entry_id]["steps"][0]
    assert step_ways(step)[0][0] == [{"reach": VILLAGE}]


def test_a_game_master_never_sets_an_authored_outcome_or_a_fact_again() -> None:
    from app.apps.rpg.rules.consequences import fold_fact

    document = _document()
    document["simulation_state"]["world_model"]["fact_effects"] = [
        {"when": {"engine_fate": "guild"}, "place": {"location": VILLAGE, "line": "Guild banners hang."}}]
    assert fold_fact(document, {"fact": "engine_fate", "value": "guild"}).refused.endswith("left to the hero")
