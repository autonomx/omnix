"""Creature types the game master designs (docs/rpg/design/enemies.md, step 6): a type's words and closed choices,
its numbers made by code, kept to its region's land and band; a region's master designed with its lair; a region's
top-up cast ahead, with the player's wishes; and the author's switch."""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import AreaDetailed, InventionAdded
from app.apps.rpg.rules import designs, loot
from app.apps.rpg.rules.creature_kinds import numbers_at
from app.apps.rpg.rules.inventions import fold_area_entry, fold_invention
from tests.unit.rpg.test_enemy_habitats import DRIFTER, WOLF, _document, _sim

TYPE = {"kind": "beast", "archetype": "skirmisher", "group": "pack", "behaviour": "ambushes", "weight": "uncommon",
        "terrains": ["forest"], "levels": {"low": 0, "high": 9}, "traits": ["grey", "quick"], "weakness": "fire",
        "resists": ["silver"], "champion_names": ["Old Smoke"], "drop_names": {"pelt": "Ashen Hide"},
        "hp": 400, "damage_max": 90}  # numbers the model must not give: ignored
LAIR = {"name": "Mother's Den", "description": "A den under the roots.",
        "play": {"roads": [{"to": "loc:wood", "travel_time": "1 hour"}]},
        "site": {"theme": "a den under old roots", "rooms": [{"name": "The Mouth", "description": "Bones."}]}}
MASTER = {"kind": "master", "name": "The Grey Mother", "description": "The oldest of the wood's hounds.",
          "play": {**TYPE, "entrance": "The trees go quiet.", "signature": "Mother's Collar"}, "lair": LAIR}


def _vale(*creatures: dict) -> dict:
    document = _document(*creatures)
    world = _sim(document)["world_model"]
    world["region_play"] = {"region:north": {"danger": {"low": 5, "high": 7}},
                            "region:vale": {"danger": {"low": 1, "high": 3}}}
    world["items"] = [{"id": "item:sword", "name": "Silver Sword", "type": "weapon",
                       "equipment": {"slot": "main_hand", "material": "silver"}}]
    return document


def test_a_designed_type_takes_its_words_and_choices_and_code_makes_its_numbers() -> None:
    sim = _sim(_vale())
    definition, why = designs.designed_type(sim, "region:vale", "gm:x:ash-hound", "Ash Hound", "A grey hound.", TYPE)
    assert why == ""
    assert definition["levels"] == {"low": 1, "high": 3} and definition["level"] == 1  # kept inside the band
    assert definition["regions"] == ["region:vale"]
    plain = numbers_at({"level": 1}, 1)
    assert (definition["hp"], definition["damage_max"]) == (plain["hp"], plain["damage_max"])  # not 400 and 90
    # Met in a fight, its archetype is applied once: as a skirmisher's level-3 numbers, not twice over.
    shaped = numbers_at({"level": 3, "archetype": "skirmisher"}, 3)
    met = numbers_at(definition, 3)
    assert {key: met[key] for key in ("hp", "damage_max", "defense", "initiative_bonus")} == {
        key: shaped[key] for key in ("hp", "damage_max", "defense", "initiative_bonus")}
    assert (definition["encounter_weight"], definition["group"], definition["behaviour"]) == (3, "pack", "ambushes")
    assert definition["habitats"] == {"terrains": ["forest"], "site_kinds": []}
    assert definition["vulnerabilities"][0]["trigger_tag"] == "fire" and definition["resists"] == ["silver"]
    assert definition["champion_names"] == ["Old Smoke"]
    assert loot.drop_definitions("gm:x:ash-hound", definition)["item:drop:gm-x-ash-hound:pelt"]["name"] == "Ashen Hide"


@pytest.mark.parametrize(("change", "why"), [
    ({"kind": "demon"}, "its kind 'demon' is not one of the list's"),
    ({"group": "flock"}, "its group 'flock' is not one of the list's"),
    ({"terrains": ["sky"]}, "its habitat 'sky' is not one of the lists'"),
    ({"terrains": ["desert"]}, "its habitats name no terrain or site kind its region has"),
    ({"resists": ["mithril"]}, "it resists a material the world's weapons are not made of"),
    ({"weakness": "fire 2"}, "its words name a number: code makes every number"),
    ({"unique": True}, "only a region's master is one of a kind"),
    ({"levels": {"low": 8, "high": 9}}, "its levels miss its region's band (1 to 3)"),
    ({"weight": "everywhere"}, "how common it is ('everywhere') is not one of"),
])
def test_a_designed_type_is_refused_outside_the_lists_and_its_region(change: dict, why: str) -> None:
    _definition, found = designs.designed_type(_sim(_vale()), "region:vale", "gm:x:hound", "Ash Hound", "", {**TYPE, **change})
    assert found.startswith(why)


def test_an_area_fills_in_a_designed_type_for_its_own_region() -> None:
    document = _vale(WOLF)
    folded = fold_area_entry(document, {"area_id": "region:vale", "entry": {
        "kind": "creature", "name": "Ash Hound", "description": "A grey hound.", "play": TYPE, "master": True}})
    assert not folded.refused, folded.refused
    document, _ = reduce(document, folded.changes)
    added = next(change for change in folded.changes if isinstance(change, InventionAdded))
    definition = _sim(document)["campaign_mechanics"]["creatures"][added.entry_id]
    assert definition["regions"] == ["region:vale"] and definition.get("unique") is None  # no master by the model's say
    assert definition["hp"] != 400
    assert any(key.endswith(":pelt") for key in _sim(document)["world_model"]["item_definitions"])


def test_an_invention_asked_for_where_the_hero_stands_is_a_type_too() -> None:
    folded = fold_invention(_vale(WOLF), {"family": "creature", "name": "Glass Moth", "description": "A moth.",
                                          "play": {"kind": "vermin", "terrains": ["forest"], "hp": 400}})
    assert not folded.refused, folded.refused
    combat = next(change for change in folded.changes if isinstance(change, InventionAdded)).play["combat"]
    assert combat["regions"] == ["region:vale"] and combat["hp"] < 400  # the hero's region; code's numbers


def test_a_regions_master_is_designed_with_its_lair_and_named_by_the_region() -> None:
    document = _vale(WOLF)
    folded = fold_area_entry(document, {"area_id": "region:vale", "entry": MASTER})
    assert not folded.refused, folded.refused
    document, _ = reduce(document, folded.changes)
    master, lair = [change.entry_id for change in folded.changes if isinstance(change, InventionAdded)]
    world = _sim(document)["world_model"]
    assert world["region_play"]["region:vale"]["master"] == {"creature": master, "lair": lair}
    assert world["region_play"]["region:vale"]["danger"] == {"low": 1, "high": 3}  # its band kept
    definition = _sim(document)["campaign_mechanics"]["creatures"][master]
    assert (definition["unique"], definition["rank"], definition["level"]) == (True, "boss", 5)  # band's top + 2
    assert definition["levels"] == {"low": 5, "high": 5} and definition["entrance"] == "The trees go quiet."
    signature = world["item_definitions"][definition["signature"]]
    assert (signature["name"], signature["rarity"], signature["unique"]) == ("Mother's Collar", "legendary", True)
    assert world["locations"][lair]["hidden"] is True
    site = next(change for change in folded.changes if isinstance(change, InventionAdded) and change.entry_id == lair)
    assert site.play["site"]["kind"] == "lair"
    ending = site.play["site"]["rooms"][-1]["encounter"]["members"][0]  # the lair ends with its master
    assert (ending["definition_id"], ending["level"], ending["rank"]) == (master, 5, "boss")
    assert [change.kind for change in folded.changes if isinstance(change, AreaDetailed)] == ["creature", "site"]
    again = fold_area_entry(document, {"area_id": "region:vale", "entry": {**MASTER, "name": "Another Mother",
                                                                           "lair": {**LAIR, "name": "Another Den"}}})
    assert again.refused == "region:vale has its master, or no master is designed there"


def test_a_master_needs_its_lair_in_its_own_region() -> None:
    document = _vale(WOLF)
    assert fold_area_entry(document, {"area_id": "region:vale", "entry": {**MASTER, "lair": {}}}).refused \
        == "a master comes with its lair"
    away = {**LAIR, "play": {"roads": [{"to": "loc:waste", "travel_time": "1 hour"}]}}
    assert fold_area_entry(document, {"area_id": "region:vale", "entry": {**MASTER, "lair": away}}).refused \
        == "a master's lair is in its own region"


def test_a_region_wants_a_top_up_when_few_kinds_live_at_its_band_or_a_place_is_quiet() -> None:
    sim = _sim(_vale(WOLF))
    assert designs.kinds_at_band(sim, "region:vale") == ["creature:wolf"]
    assert "loc:road" in designs.quiet_places(sim, "region:vale")  # nothing lives on the road
    assert designs.wants_top_up(sim, "region:vale")
    sim["world_model"]["gm_guide"] = {"creatures": False}  # the author keeps the bestiary their own
    assert not designs.wants_top_up(sim, "region:vale") and not designs.wants_master(sim, "region:vale")
    full = _sim(_vale(*({**DRIFTER, "definition_id": f"creature:drifter-{index}", "name": f"Drifter {index}"}
                        for index in range(designs.MAX_REGION_KINDS))))
    assert designs.room_for(full, "region:vale") == 0 and not designs.wants_top_up(full, "region:vale")


def test_a_top_up_is_refused_when_its_region_keeps_all_the_kinds_it_may() -> None:
    document = _vale(*({**DRIFTER, "definition_id": f"creature:drifter-{index}", "name": f"Drifter {index}"}
                       for index in range(designs.MAX_REGION_KINDS)))
    folded = fold_area_entry(document, {"area_id": "region:vale", "top_up": True, "entry": {
        "kind": "creature", "name": "Ash Hound", "play": TYPE}})
    assert folded.refused == "region:vale keeps all the kinds it may"


class _Gateway:
    def __init__(self, reply: dict) -> None:
        self.reply, self.prompts = json.dumps(reply), []

    def generate(self, prompt: str, **_kwargs) -> str:
        self.prompts.append(prompt)
        return self.reply


def _model(monkeypatch, reply: dict) -> tuple[_Gateway, list]:
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.foundation.persistence import rpg_proposal_repository

    gateway, stored = _Gateway(reply), []
    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: gateway)
    monkeypatch.setattr(rpg_proposal_repository, "record_proposals",
                        lambda session_id, proposals: stored.extend(proposals) or len(proposals))
    return gateway, stored


def test_a_top_up_asks_for_types_with_the_wishes_and_stores_only_those_that_pass(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master.creature_call import regions_wanting, top_up

    document = _vale(WOLF)
    sim = _sim(document)
    assert regions_wanting(document) == []  # an area not yet filled in is the area call's
    sim["area_detail"] = {"region:vale": {"entries": [{"entry_id": "lore:region:vale:1", "kind": "lore"}]}}
    sim["direction"] = {"directions": [{"id": "dir-1", "text": "something huge in the woods", "status": "waiting"}]}
    assert regions_wanting(document) == ["region:vale"]
    sim["world_model"]["gm_guide"] = {"creatures": False}  # the author forbids designs: no call, wish or not
    assert regions_wanting(document) == []
    del sim["world_model"]["gm_guide"]
    gateway, stored = _model(monkeypatch, {"entries": [
        {"kind": "creature", "name": "Ash Hound", "description": "A grey hound.", "play": TYPE},
        {"kind": "creature", "name": "Sky Whale", "play": {**TYPE, "kind": "leviathan"}},
        {"kind": "person", "name": "Old Tam"}]})
    report = top_up("session-1", document, "region:vale", revision=4)
    assert report["proposed"] == 1 and report["dropped"] == ["creature: its kind 'leviathan' is not one of the list's"]
    assert stored[0].payload == {"area_id": "region:vale", "top_up": True, "entry": {
        "kind": "creature", "name": "Ash Hound", "description": "A grey hound.", "play": TYPE}}
    assert "something huge in the woods" in gateway.prompts[0] and '"LISTS"' in gateway.prompts[0]
    assert "rpg.game_master" not in gateway.prompts[0]


def test_the_area_call_checks_designed_types_and_one_master(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master.area_call import checked

    document = _vale(WOLF)
    rows = [{"kind": "creature", "name": "Ash Hound", "play": TYPE},
            {"kind": "creature", "name": "Bad Hound", "play": {**TYPE, "terrains": ["desert"]}},
            {"kind": "master", "name": "The Lone Mother", "play": TYPE},
            MASTER, {**MASTER, "name": "The Other Mother", "lair": {**LAIR, "name": "Other Den"}}]
    kept, dropped = checked(document, "region:vale", rows)
    assert [row["name"] for row in kept] == ["Ash Hound", "The Grey Mother"]
    assert dropped == ["creature: its habitats name no terrain or site kind its region has",
                       "master: a master comes with its lair", "master: no kind the area still wants"]


def test_top_ups_are_queued_once_a_stretch_and_at_once_for_a_wish(monkeypatch) -> None:
    from app.apps.rpg.session.jobs import game_master_job

    document = _vale(WOLF)
    _sim(document)["area_detail"] = {"region:vale": {"entries": [{"entry_id": "lore:1", "kind": "lore"}]}}
    keys: list[str] = []
    monkeypatch.setattr(game_master_job, "enqueue_game_master",
                        lambda session_id, revision, why, *, key, priority: keys.append(f"{why}|{key}"))
    game_master_job.queue_top_ups("s", document, 9)
    game_master_job.queue_top_ups("s", document, 9, wish="dir-2")
    assert keys == ["topup:region:vale|rpg.game_master:topup:s:region:vale:0",
                    "topup:region:vale|rpg.game_master:topup:s:region:vale:wish:dir-2"]


def test_every_designed_type_keeps_the_authors_switch_the_regions_limit_and_the_heros_region() -> None:
    moth = {"family": "creature", "name": "Glass Moth", "description": "A moth.",
            "play": {"kind": "vermin", "terrains": ["forest"], "region_id": "region:north"}}
    folded = fold_invention(_vale(WOLF), moth)  # a direction's type is the hero's region's, whatever the model says
    combat = next(change for change in folded.changes if isinstance(change, InventionAdded)).play["combat"]
    assert combat["regions"] == ["region:vale"]
    closed = _vale(WOLF)
    _sim(closed)["world_model"]["gm_guide"] = {"creatures": False}
    assert fold_invention(closed, moth).refused == "the world's author keeps its creatures their own: none is designed"
    assert fold_area_entry(closed, {"area_id": "region:vale", "entry": {"kind": "creature", "name": "Ash Hound",
                                                                        "play": TYPE}}).refused
    full = _vale(*({**DRIFTER, "definition_id": f"creature:drifter-{index}", "name": f"Drifter {index}"}
                   for index in range(designs.MAX_REGION_KINDS)))
    assert fold_invention(full, moth).refused == "region:vale keeps all the kinds it may"
