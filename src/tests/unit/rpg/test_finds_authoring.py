"""What a world writes to be read and what happened in it long ago (docs/rpg/design/finds-and-old-stories.md, sections 3,
4 and 10): from its author's draft to a campaign, what a release refuses, and the version of the bundle."""
from __future__ import annotations

import copy
import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.find_checks import checked_world, uses_finds
from app.apps.rpg.genesis.worlds.play_section_authoring import _tree, _view
from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections)
from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon, with_what_was_found
from app.apps.rpg.genesis.worlds.published_finds import found_in_play
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model, spot_things
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.genesis.worlds.world_bundle import SUPPORTED_WORLD_BUNDLE_VERSIONS, WORLD_BUNDLE_VERSION, bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document

YARD, MILL, SEXTON = "place:yard", "place:mill", "npc:sexton"
LETTER = "item:letter"
STORY = "story:mended-boat"

ENTITIES: dict[str, dict[str, Any]] = {
    "region:town": {"kind": "region", "name": "Town"},
    SEXTON: {"kind": "npc", "name": "Pavel", "role": "Sexton", "location_id": YARD},
    YARD: {"kind": "location", "name": "The Churchyard", "region_id": "region:town",
           "spots": [{"id": "spot:well", "name": "the old well", "check_difficulty": 10,
                      "things": [{"item_id": LETTER, "name": "a folded letter"}]}],
           "inscriptions": [{"id": "inscription:stone", "name": "a small stone by the wall", "reads": "text:stone"}]},
    MILL: {"kind": "location", "name": "The Mill", "region_id": "region:town",
           "spots": [{"id": "spot:hearth", "name": "the cold hearth", "check_difficulty": 10}]},
    LETTER: {"kind": "equipment", "name": "a folded letter", "item_type": "misc", "short_summary": "Paper, much folded.",
             "reads": "text:letter"}}
TEXTS = {"text:letter": {"form": "letter", "text": "Marta, the boat is mended. Come on the ninth. Your Emil."},
         "text:stone": {"form": "inscription", "text": "Marta. Out of the river, the eleventh. Paid for by A.S."}}


def story(**more: Any) -> dict[str, Any]:
    return {"id": STORY, "name": "The boat that was mended", "about": [SEXTON, MILL],
            "truth": "Emil Varga waited nine winters at his mill for Marta Sorel, whose own brother sold the skiff she drowned in.",
            "pieces": [
                {"id": "letter", "log": "Emil asked Marta to come on the ninth.",
                 "sources": [{"kind": "thing", "id": "thing:letter"}]},
                {"id": "stone", "log": "Marta lies in the churchyard.",
                 "sources": [{"kind": "inscription", "id": "inscription:stone"}]},
                {"id": "hearth", "log": "Nine tally marks are cut over the hearth.",
                 "sources": [{"kind": "spot", "id": "spot:hearth", "line": "Nine cuts in the beam, the last one shallow."}]}],
            "enough": [["stone", "hearth"], ["letter", "stone"]],
            "told": "She did set out. The skiff went down at the bend, and nobody told him.", **more}


def _revision(**entities: Any) -> Any:
    lore = {key: {"id": key, **row} for key, row in copy.deepcopy({**ENTITIES, **entities}).items()}
    return compile_world_revision(
        world_id="world:x", revision=1, title="X", canon={"entities": lore}, entity_manifest={}, topology={
            "locations": [key for key, row in lore.items() if row["kind"] == "location"], "routes": [{"id": "road:1", "from": YARD, "to": MILL}]})


def _merged(stories: list[dict[str, Any]], texts: Any = TEXTS, *, effects: Any = (), **entities: Any) -> Any:
    revision = _revision(**entities)
    draft = {**play_sections_document(revision.canon), "texts": texts, "old_stories": stories, "fact_effects": list(effects)}
    saved = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: {"document": draft}}})
    return merge_authored_play_sections(revision, compile_world_release(revision, release=1), saved)[0]


def _found_there(finds: list[dict[str, Any]], stories: Any = (), texts: Any = TEXTS, **entities: Any) -> Any:
    """The world with what else can be searched and read in its places."""
    revision = _revision(**entities)
    draft = {**play_sections_document(revision.canon), "texts": texts, "old_stories": list(stories), "place_finds": finds}
    saved = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: {"document": draft}}})
    return merge_authored_play_sections(revision, compile_world_release(revision, release=1), saved)[0]


def _refused(stories: list[dict[str, Any]], texts: Any = TEXTS, **entities: Any) -> str:
    with pytest.raises(ValueError, match="world_play_sections_invalid:") as refused:
        _merged(stories, texts, **entities)
    return str(refused.value)


def _pieces(*pieces: dict[str, Any]) -> list[dict[str, Any]]:
    rows = story()["pieces"]
    return [*pieces, *rows[len(pieces):]]


def test_what_an_author_writes_is_what_the_campaign_plays() -> None:
    merged = _merged([story()])
    assert list(play_section_release_findings(merged)) == []
    world = session_world_model(merged, SimpleNamespace(starting_location_id=YARD))
    assert world["texts"] == TEXTS
    held = world["old_stories"][0]
    assert held["pieces"][0]["sources"] == [{"kind": "thing", "id": "thing:letter", "reads": "text:letter"}]
    assert held["pieces"][1]["sources"][0]["reads"] == "text:stone"
    place = world["locations"][YARD]
    assert place["inscriptions"] == [{"id": "inscription:stone", "name": "a small stone by the wall", "reads": "text:stone"}]
    assert next(row for row in world["items"] if row["id"] == LETTER)["reads"] == "text:letter"


def test_no_projection_of_the_canon_holds_the_words_or_the_story() -> None:
    merged = _merged([story()])
    shown = json.dumps(project_published_canon(merged.canon, campaign_id="c", canon_revision=1, topology=merged.topology))
    for hidden in ("Come on the ninth", "Paid for by A.S.", "nine winters", "The skiff went down", "Nine cuts", "old_stories"):
        assert hidden not in shown, hidden


LADDER = {"kind": "quest", "name": "Where the ladder comes out", "title": "Where the ladder comes out",
          "objective": "Find the man who climbed out of the shaft.", "giver_id": SEXTON}


def test_what_only_a_story_leads_to_is_in_no_lore_before_it() -> None:
    merged = _merged([story(comes_of_it=[{"kind": "fact", "fact": "boat_known"}])], **{"quest:ladder": LADDER},
                     effects=[{"when": {"boat_known": True}, "quest": {"opens": "quest:ladder"}}])
    lore_world = {**dict(merged.canon), "documents": [
        {"document_id": "doc:quest", "title": LADDER["name"], "full_text": LADDER["objective"], "entities": ["quest:ladder"]},
        {"document_id": "doc:town", "title": "The town", "full_text": "Quiet.", "entities": [YARD]}]}
    for canon in (merged.canon, lore_world):
        shown = project_published_canon(canon, campaign_id="c", canon_revision=1, topology=merged.topology)
        for hidden in ("ladder", "climbed out", LETTER, "folded letter"):
            assert hidden not in json.dumps(shown), hidden
        assert YARD in shown["entities"]
    model = session_world_model(merged, SimpleNamespace(starting_location_id=YARD))

    def world_lore(**state: Any) -> dict[str, Any]:
        return with_what_was_found(shown, {"simulation_state": {"world_model": model, **state}})

    def lore(**state: Any) -> dict[str, Any]:
        return world_lore(**state)["entities"]
    assert "quest:ladder" not in lore() and LETTER not in lore()
    opened = lore(world_facts={"boat_known": {"value": True}})
    assert (opened["quest:ladder"]["kind"], opened["quest:ladder"]["description"]) == ("quest", LADDER["objective"])
    after = world_lore(world_facts={"boat_known": {"value": True}})  # with its page, as any other quest has one
    page = next(row for row in after["documents"] if row.get("entity_refs") == ["quest:ladder"])
    assert LADDER["objective"] in json.dumps(page) and after["discovery_state"]["pages"][page["document_id"]] == "learned"
    assert "climbed out" not in json.dumps(world_lore())
    held = lore(player_state={"inventory_state": {"items": [{"item_id": LETTER, "name": "a folded letter", "qty": 1, "reads": "text:letter"}]}})
    assert held[LETTER]["name"] == "a folded letter" and "quest:ladder" not in held


def test_the_market_roads_old_sword_is_in_no_lore_before_it_is_found() -> None:
    """It is hers alone: nobody else in the world has one or sells one."""
    items = [{"id": "item:sword", "name": "Notched Old Sword"}]
    lies = {"spots": [{"things": [{"item_id": "item:sword", "name": "a notched old sword", "clue": "thing:sword"}]}]}
    stories = {"old_stories": [{"comes_of_it": [{"kind": "recognized", "thing": "thing:sword"}]}]}
    assert found_in_play([], items, [lies], stories) == {"item:sword"}


def test_an_ordinary_thing_stays_in_the_lore_though_one_copy_of_it_is_a_piece_of_a_story() -> None:
    """The second review: one lying copy with a mark took the item, and every other copy of it, out of the lore."""
    lamp = {"kind": "equipment", "name": "a lantern", "item_type": "misc", "short_summary": "Tin and horn."}
    marked = {"item_id": "item:lamp", "name": "a lantern", "clue": "thing:lamp-of-hers", "reads": "text:letter"}

    def named(*lying: dict[str, Any], **item: Any) -> bool:
        merged = _merged([story()], **{"item:lamp": {**lamp, **item}, MILL: {
            **ENTITIES[MILL], "spots": [{**ENTITIES[MILL]["spots"][0], "things": list(lying)}]}})
        return "item:lamp" in project_published_canon(merged.canon, campaign_id="c", canon_revision=1,
                                                      topology=merged.topology)["entities"]

    assert named({"item_id": "item:lamp", "name": "a lantern"}, marked)  # another lies there, and it's any lantern
    sold = {"economy": {"providers": [{"sells": [{"item_id": "item:lamp"}]}]}}
    lies = [{"spots": [{"things": [marked]}]}]
    assert found_in_play([], [{"id": "item:lamp", **lamp}], lies, sold) == set()  # anybody can buy one
    assert not named(marked) and not named(marked, name="Lantern")  # the only one there is, however it is written
    # The third review: under a plain name of its own lay "Emil's last letter to Marta", and the lore told of that.
    assert not named({**marked, "name": "a folded letter"}, name="Emil's last letter to Marta")
    assert not named({"item_id": "item:lamp", "name": "a lantern"}, reads="text:letter")  # the item itself is read


@pytest.mark.parametrize(("more", "problem"), [
    ({"enough": [["letter", "stone"]], "pieces": _pieces(
        {"id": "letter", "log": "Emil asked Marta to come on the ninth.",
         "sources": [{"kind": "thing", "id": "thing:letter"}]}), "about": ["npc:nobody"]}, "it is about npc:nobody"),
    ({"enough": [["letter", "hearth"]]}, "it could be lost for good"),
    ({"enough": [["stone"]]}, "stone alone would be enough"),
    ({"enough": [["stone", "roof"]]}, "roof is enough of it, which is no piece"),
    ({"pieces": _pieces({"id": "letter", "log": "He asked.", "sources": [{"kind": "spot", "id": "spot:attic"}]})},
     "it comes from spot spot:attic, which isn't there"),
    ({"pieces": _pieces({"id": "letter", "log": "He asked.",
                         "sources": [{"kind": "person", "id": SEXTON, "fact": "fact:nothing"}]})}, "npc:sexton doesn't know"),
    ({"pieces": _pieces({"id": "letter", "log": story()["truth"], "sources": [{"kind": "spot", "id": "spot:well",
                                                                              "line": "A shoe."}]})},
     "it says the whole truth by itself"),
    ({"comes_of_it": [{"kind": "tell", "npc": "npc:ghost", "line": "Oh."}]}, "npc:ghost is to be told of it, who is nobody"),
    ({"comes_of_it": [{"kind": "fact", "fact": "mill_known"}]}, "it sets mill_known, which nothing in the world reads"),
])
def test_a_story_that_cannot_be_found_as_written_is_refused(more: dict[str, Any], problem: str) -> None:
    assert problem in _refused([story(**more)])


def test_a_text_nobody_wrote_and_a_name_that_tells_it_are_refused() -> None:
    assert "it reads text:stone, which is no text" in _refused([], {"text:letter": TEXTS["text:letter"]})
    told = {**ENTITIES[LETTER], "short_summary": "It says: Marta, the boat is mended. Come on the ninth."}
    assert "its effect tells what is written in it" in _refused([story()], **{LETTER: told})
    assert "too_long" in _refused([], {**TEXTS, "text:letter": {"form": "letter", "text": "x" * 601}}).lower() \
        or "600" in _refused([], {**TEXTS, "text:letter": {"form": "letter", "text": "x" * 601}})


def test_the_editor_reads_and_keeps_both_sections() -> None:
    merged = _merged([story()])
    draft = play_sections_document(merged.canon)
    assert draft["texts"] == TEXTS and draft["old_stories"][0]["id"] == STORY
    view = _view({"id": "world:x", "metadata": {PLAY_SECTIONS_KEY: {"document": draft}}}, merged)
    assert not [note for note in view["notes"] if "old_stories" in note or "texts" in note]
    assert _tree({}) is not None


LEDGER = {"id": "item:forge-ledger", "name": "a swollen ledger", "reads": "text:ledger"}
ATTIC = {"id": MILL, "spots": [{"id": "spot:attic", "name": "the attic boards", "check_difficulty": 12, "things": [LEDGER]}],
         "inscriptions": [{"id": "inscription:lintel", "name": "the lintel", "reads": "text:stone"}]}
MORE_TEXTS = {**TEXTS, "text:ledger": {"form": "ledger", "text": "Tar, two barrels. New ribs, paid."}}


def test_a_place_has_what_its_entry_says_and_what_the_finds_put_there() -> None:
    pieces = [{"id": "ledger", "log": "Somebody paid for new ribs.", "sources": [{"kind": "thing", "id": "thing:forge-ledger"}]},
              *story()["pieces"][1:]]
    merged = _found_there([ATTIC], [story(pieces=pieces, enough=[["stone", "hearth"], ["ledger", "stone"]])], MORE_TEXTS)
    world = session_world_model(merged, SimpleNamespace(starting_location_id=YARD))
    mill = world["locations"][MILL]
    assert [spot["id"] for spot in mill["spots"]] == ["spot:hearth", "spot:attic"]
    assert mill["inscriptions"] == ATTIC["inscriptions"]
    (lying,) = spot_things(merged)[MILL]
    assert {key: lying[key] for key in ("item_id", "name", "reads", "clue", "spot", "qty")} == {
        "item_id": LEDGER["id"], "name": LEDGER["name"], "reads": "text:ledger", "clue": "thing:forge-ledger",
        "spot": "spot:attic", "qty": 1}
    assert play_sections_document(merged.canon)["place_finds"][0]["id"] == MILL
    shown = json.dumps(project_published_canon(merged.canon, campaign_id="c", canon_revision=1, topology=merged.topology))
    assert "place_finds" not in shown and "swollen ledger" not in shown and "attic" not in shown


@pytest.mark.parametrize(("finds", "problem"), [
    ({**ATTIC, "id": "place:nowhere"}, "place:nowhere: there is no such place"),
    ({"id": MILL, "spots": [{"id": "spot:well", "name": "a second well"}]}, "spot:well: something else has that id"),
    ({"id": MILL, "inscriptions": [{"id": "spot:hearth", "name": "a scratch", "reads": "text:stone"}]}, "spot:hearth: something else"),
    ({"id": MILL, "spots": [{"id": "Spot!", "name": "a place"}]}, "'Spot!' is no id"),
    ({"id": MILL, "inscriptions": [{"id": "inscription:x", "name": "a scratch", "reads": "text:none"}]}, "it reads text:none"),
])
def test_finds_that_no_place_can_have_are_refused(finds: dict[str, Any], problem: str) -> None:
    with pytest.raises(ValueError, match="world_play_sections_invalid:") as refused:
        _found_there([finds], texts=MORE_TEXTS)
    assert problem in str(refused.value)


def test_the_editor_chooses_the_ways_to_find_a_piece_from_the_world() -> None:
    refs = _view({"id": "world:x", "metadata": {}}, _merged([story()]))["references"]
    assert refs["spots"] == [{"id": "spot:hearth", "name": "the cold hearth (The Mill)"},
                             {"id": "spot:well", "name": "the old well (The Churchyard)"}]
    assert refs["inscriptions"] == [{"id": "inscription:stone", "name": "a small stone by the wall (The Churchyard)"}]
    assert refs["things"] == [{"id": "thing:letter", "name": "a folded letter (The Churchyard)"}]
    assert _view({"id": "world:x", "metadata": {}}, None)["references"]["spots"] == []


def test_a_fact_a_quest_requires_opens_that_quest() -> None:
    def quests(*requires: dict[str, Any]) -> Any:
        rows = [{"id": f"quest:{number}", "title": f"Q{number}", "requires": facts} for number, facts in enumerate(requires, 1)]
        sections = SimpleNamespace(fact_effects=(), quests=[SimpleNamespace(**row) for row in rows], texts={}, knowledge=(), old_stories=())
        return checked_world({}, sections, []).opens
    assert quests({"boat_known": True}, {"boat_known": True, "mill_known": True}) == {
        "boat_known": {"quest:1", "quest:2"}, "mill_known": {"quest:2"}}
    assert quests({"boat_known": False}) == {}


def test_a_bundle_with_any_of_it_is_version_8_or_later() -> None:
    assert WORLD_BUNDLE_VERSION >= 8 and set(range(1, 9)) <= SUPPORTED_WORLD_BUNDLE_VERSIONS
    for data in ({"texts": TEXTS}, {"old_stories": [story()]}, {"place_finds": [ATTIC]}, {"items": [{"id": LETTER, "reads": "text:letter"}]},
                 {"locations": [{"id": YARD, "inscriptions": ENTITIES[YARD]["inscriptions"]}]},
                 {"locations": [{"id": YARD, "left_by": SEXTON}]}, {"locations": [{"id": YARD, "hidden": True}]}):
        assert bundle_version(data) == 8, data
    assert not uses_finds({"texts": {}, "old_stories": [], "lore": {"texts": "Old books.", "hidden": True, "reads": "much"},
                           "locations": [{"id": YARD, "roads": [MILL]}], "items": [{"id": LETTER, "clue": "clue:letter"}]})
