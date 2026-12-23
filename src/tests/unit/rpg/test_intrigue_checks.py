"""What a world says of disguises, held against the world (stealth-and-intrigue.md, section 17): each row of the checks with
a world that breaks it and one that doesn't, the bundle's version, and what a player's page keeps back."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.contracts import WorldRevisionDocument
from app.apps.rpg.genesis.worlds.intrigue_checks import (
    intrigue_findings, intrigue_notes, is_a_trade, uses_intrigue, watch_notes)
from app.apps.rpg.genesis.worlds.published_canon_projection import _without_guised_ways
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import (
    draft_findings, parse_play_sections, play_sections_document, with_play_sections)

ODA, WATCH, COAT = "npc:oda", "faction:watch", {"id": "item:coat", "name": "Watch Coat", "passes_for": "faction:watch"}
ASK = {"guise": WATCH, "target": ODA}
NOTHING_SHARED = "play_section_nothing_shared:knowledge:world"


def _world(*items: dict[str, Any], ask: dict[str, Any] | None = None, **place: Any) -> tuple[dict, list[dict]]:
    canon = {"characters": [{"id": ODA, "name": "Oda", "role": "Night Porter", "location_id": "loc:hall"}],
             "factions": [{"id": WATCH, "name": "The Watch", "kind": "faction"}], "items": list(items),
             "quests": [{"id": "quest:q", "title": "The Roll", "giver_id": ODA,
                         "steps": [{"id": "s", "summary": "Hear the roll", "all_of": [ask]}]}] if ask else []}
    return canon, [{"id": "loc:hall", "name": "The Hall", "region_id": "region:town", **place}]


def _found(*items: dict[str, Any], ask: dict[str, Any] | None = None, **place: Any) -> list[str]:
    canon, places = _world(*items, ask=ask, **place)
    sections, wrong = parse_play_sections(canon)
    assert not wrong
    found = intrigue_findings(canon, sections, places)
    document = WorldRevisionDocument(world_id="world:x", revision=1, title="X", canon=canon, entity_manifest={},
                                     topology={"locations": places, "routes": []})
    assert set(found) <= set(play_section_release_findings(document))
    return [row.removeprefix("play_section_") for row in found]


@pytest.mark.parametrize(("item", "why"), [
    (COAT, []), ({**COAT, "passes_for": "porter"}, []), ({**COAT, "passes_for": "baker"}, []),
    ({**COAT, "passes_for": "faction:none"}, ["unknown_group:items:faction:none"]),
    ({**COAT, "passes_for": "lamplighter"}, ["unknown_trade:items:lamplighter"]),
])
def test_a_coat_passes_for_somebody_the_world_has(item: dict[str, Any], why: list[str]) -> None:
    assert _found(item) == why


def test_a_place_s_callers_are_a_trade_or_a_coat_s() -> None:
    assert _found(callers=["porter"]) == []
    assert _found(callers=["lamplighter"]) == ["unknown_trade:places:lamplighter"]
    assert _found({**COAT, "passes_for": "lamplighter"}, callers=["lamplighter"]) == []  # each says the other's is one
    assert not is_a_trade({"characters": [{"id": ODA, "role": "Reporter"}]}, "porter")  # whole words


@pytest.mark.parametrize(("items", "ask", "why"), [
    ((COAT,), ASK, []), ((), ASK, [f"no_guise_for:quests:{WATCH}"]),
    ((COAT,), {**ASK, "guise": "faction:none"}, ["unknown_group:quests:faction:none"]),
    ((COAT,), {**ASK, "target": "npc:none"}, ["unknown_person:quests:npc:none"]),
])
def test_a_quest_that_asks_for_a_guise_can_be_done(items: tuple, ask: dict[str, Any], why: list[str]) -> None:
    assert _found(*items, ask=ask) == why


def _notes(canon: dict[str, Any], places: list[dict]) -> list[str]:
    """What an author is told, but for this small world having nothing two people share."""
    return [note for note in intrigue_notes(canon, parse_play_sections(canon)[0], places) if note != NOTHING_SHARED]


def _court(**row: Any) -> tuple[dict[str, Any], list[dict]]:
    """A world whose watch hears cases, with a judge who is no guard of it."""
    canon, places = _world()
    canon["characters"] += [{"id": "npc:ives", "name": "Ives", "role": "Judge", "location_id": "loc:hall"},
                            {"id": "npc:gone", "name": "Gone", "role": "Judge", "location_id": "loc:hall", "dead": True}]
    canon["factions"][0]["polity"] = {"kit": "civic", "form": "council", "offices": {
        "office:bench": {"kind": "officer", "title": "the bench", "holder": "npc:ives"},
        "office:porter": {"kind": "officer", "title": "the porter", "holder": ODA}}}
    canon["watch"] = [{"location_id": "loc:hall", "npc_ids": [ODA], "group_id": WATCH, "jail_id": "loc:hall",
                       "court_id": "loc:hall", **row}]
    return canon, places


@pytest.mark.parametrize(("row", "why"), [
    ({"judge_id": "npc:ives"}, []), ({"judge_office": "office:bench"}, []),
    ({"judge_id": "npc:ives", "jail_id": ""}, ["court_without_jail:watch:loc:hall"]),
    ({"judge_id": "npc:none"}, ["unknown_person:watch:npc:none"]),
    ({"judge_office": "office:none"}, ["unknown_office:watch:office:none"]),
    ({"judge_id": ODA}, [f"judge_is_a_guard:watch:{ODA}"]),
    ({"judge_office": "office:porter"}, [f"judge_is_a_guard:watch:{ODA}"]),
    ({"judge_id": "npc:gone"}, ["judge_is_dead:watch:npc:gone"]),
    ({"judge_id": "npc:ives", "court_id": "loc:none"}, ["unknown_place:watch:loc:none"]),
])
def test_a_court_has_cells_and_a_judge_who_can_sit(row: dict[str, Any], why: list[str]) -> None:
    canon, places = _court(**row)
    document = WorldRevisionDocument(world_id="world:x", revision=1, title="X", canon=canon, entity_manifest={},
                                     topology={"locations": places, "routes": []})
    found = [one.removeprefix("play_section_") for one in play_section_release_findings(document) if ":watch:" in one]
    assert found == why


def test_an_author_is_told_of_cells_with_no_court_and_of_a_court_elsewhere() -> None:
    assert _notes(*_court(judge_id="npc:ives")) == []
    for row in ({"court_id": ""}, {}):  # a court nobody judges in is none
        assert _notes(*_court(**row)) == [f"play_section_no_court:watch:{WATCH}"]
    canon, places = _court(judge_id="npc:ives")
    places.append({"id": "loc:far", "name": "The Far Court", "region_id": "region:far"})
    document = WorldRevisionDocument(world_id="world:x", revision=1, title="X", canon=canon, entity_manifest={},
                                     topology={"locations": places, "routes": [
                                         {"id": "r", "from": "loc:hall", "to": "loc:far", "travel_time": "2 days"}]})
    assert watch_notes({}, document, canon) == []
    canon["watch"][0].update(court_id="loc:far", jail_id="loc:far")
    assert watch_notes({}, document, canon) == ["play_section_court_outside_its_law:watch:loc:far",
                                                "play_section_jail_outside_its_law:watch:loc:far"]


def test_an_author_is_told_what_nobody_will_ever_overhear() -> None:
    def notes(*rows: tuple[str, str]) -> list[str]:
        canon, places = _world()
        canon["knowledge"] = [{"npc_id": npc, "facts": [{"fact_id": "roll", "text": "The roll is false.", "shares": how}]}
                              for npc, how in rows]
        return intrigue_notes(canon, parse_play_sections(canon)[0], places)

    assert notes() == [NOTHING_SHARED] == notes((ODA, "when_trusted")) == notes((ODA, "freely"), ("npc:pell", "freely"))
    assert notes((ODA, "never")) == ["play_section_never_heard:knowledge:roll", NOTHING_SHARED]
    assert notes((ODA, "never"), ("npc:pell", "never")) == []


def test_an_author_is_told_of_a_door_no_coat_opens() -> None:
    for items, told in (((), ["play_section_no_dress_for:places:loc:hall"]), ((COAT,), [])):
        canon, places = _world(*items, access="restricted", group_id=WATCH)
        assert _notes(canon, places) == told
    canon, places = _world(access="restricted")  # nobody's in particular: its keepers are who works there
    assert _notes(canon, places) == []


def test_the_condition_goes_through_the_editor_whole() -> None:
    canon, _ = _world(COAT, ask=ASK)
    document = play_sections_document(canon)
    [row] = document["quests"][0]["steps"][0]["ways"][0]["conditions"]
    assert (row["kind"], row["subject"], row["target"]) == ("guise", WATCH, ODA)
    draft, wrong = draft_findings(document)
    assert not wrong
    assert with_play_sections(canon, draft)["quests"][0]["steps"][0]["all_of"] == [ASK]
    assert uses_intrigue({"drafts": document})


def test_only_a_world_with_any_of_it_needs_the_newest_install() -> None:
    for canon in (_world(COAT)[0], _world({"id": "item:hood", "kind": "item", "covers": True})[0],
                  _world({"id": "item:kit", "disguise_kit": 3})[0], _world(ask=ASK)[0], _court()[0]):
        assert bundle_version({"canon": canon}) == 5
    assert bundle_version({"topology": {"locations": [{"id": "loc:hall", "callers": ["porter"]}]}}) == 5
    plain, places = _world({"id": "item:rug", "description": "It covers the floor."},
                           ask={"talk": ODA})
    assert bundle_version({"canon": plain, "topology": {"locations": places}}) == 2
    assert bundle_version({"canon": {"regions": [{"id": "region:x", "covers": True, "callers": ["a gull"]}]}}) == 2


def test_a_player_s_page_never_says_what_coat_opens_a_door() -> None:
    talk = {"id": "talk", "all_of": [{"talk": ODA}]}
    quest = {"id": "quest:q", "steps": [{"id": "s", "summary": "Hear the roll", "all_of": [ASK]},
                                        {"id": "t", "summary": "Or ask", "any_of": [talk, {"id": "g", "all_of": [ASK]}]}]}
    shown = _without_guised_ways(copy.deepcopy(quest))
    assert shown["steps"] == [{"id": "s", "summary": "Hear the roll"}, {"id": "t", "summary": "Or ask", "any_of": [talk]}]
