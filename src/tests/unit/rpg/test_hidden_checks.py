"""What a release refuses of a hidden place, and of a story against the world's own records
(docs/rpg/design/finds-and-old-stories.md, sections 4.4, 6 and 10)."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.hidden_checks import (
    hidden_findings, started_early_findings, starts_hidden, told_early_findings,
)
from app.apps.rpg.genesis.worlds.play_section_authoring import _view
from app.apps.rpg.genesis.worlds.play_section_publication import PLAY_SECTIONS_KEY
from app.apps.rpg.genesis.worlds.published_world_setup import published_locations
from app.apps.rpg.genesis.worlds.semantic_validation import find_release_notes, play_section_release_findings
from app.apps.rpg.genesis.worlds.story_checks import World, _history_problems
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document
from tests.unit.rpg.test_finds_authoring import (
    ENTITIES, MILL, SEXTON, YARD, _merged, _refused, _revision, story)
from tests.unit.rpg.test_hidden_places import CRYPT, CRYPT_ROW, NICHE, NICHE_ROW

INSIDE = f"{CRYPT}:interior"


def _found(*, canon: dict[str, Any] | None = None, topology: dict[str, Any] | None = None, blueprints: Any = (),
           **entities: Any) -> list[str]:
    revision = _revision(**{CRYPT: CRYPT_ROW, **entities})
    written, roads = {**dict(revision.canon), **(canon or {})}, {**dict(revision.topology), **(topology or {})}
    return hidden_findings(written, roads, published_locations(written, roads, ()), blueprints=blueprints)


def _crypt(**more: Any) -> dict[str, Any]:
    return {CRYPT: {key: value for key, value in {**CRYPT_ROW, **more}.items() if value is not None}}


def test_a_hidden_place_that_can_be_found_is_let_through() -> None:
    assert _found() == [] and _found(**{NICHE: NICHE_ROW}) == []
    assert list(play_section_release_findings(_merged([story()], **{CRYPT: CRYPT_ROW, NICHE: NICHE_ROW}))) == []


@pytest.mark.parametrize(("more", "problem"), [
    ({"name": None}, "it has no name"),
    ({"description": None}, "nothing says what it looks like"),
    ({"roads": None}, "it has no roads: nobody could find it"),
    ({"roads": [{"to": "place:nowhere"}]}, "its road leads to place:nowhere, which isn't there"),
    ({"roads": [{"to": NICHE}, {"to": YARD}]}, "that must be its only road"),
    ({"roads": [{"to": NICHE}]}, "its roads lead only from one hidden place to another"),
    ({"region_id": "region:moor"}, "its region has no place that anybody can enter"),
    ({"tags": ["village"]}, "it is a town or offers services"),
    ({"services": ["inn"]}, "it is a town or offers services"),
    ({"difficulty": 30}, "its difficulty is 30: a whole number from 1 to 20"),
    ({"difficulty": -3}, "its difficulty is -3"),
    ({"difficulty": "hard"}, "its difficulty is hard"),
])
def test_one_that_nobody_could_find_or_that_is_a_town_is_refused(more: dict[str, Any], problem: str) -> None:
    moor = {"region:moor": {"kind": "region", "name": "The Moor"}}
    found = _found(**{**_crypt(**more), **moor, NICHE: NICHE_ROW})
    assert any(line.startswith("play_section_bad_hidden_place:locations:place:crypt") and problem in line for line in found), found


def test_a_secret_in_its_name_and_a_description_that_is_nothing_else_are_refused() -> None:
    keeper = {"kind": "npc", "name": "Ada", "location_id": YARD, "hidden_truth": "Marta lies under the yard."}
    found = _found(**_crypt(name="Marta lies under the yard", description="Marta lies under the yard."), **{"npc:ada": keeper})
    assert any("its name tells a secret" in line for line in found) and any("nothing says what it looks like" in line for line in found)


def test_an_inside_that_is_not_marked_and_a_town_by_its_map_are_refused() -> None:
    room = {"kind": "location", "name": "The Vault", "region_id": "region:town", "description": "Dark."}
    assert any("isn't marked as hidden" in line for line in _found(**{INSIDE: room}))
    assert any("it is a town" in line for line in _found(blueprints=[{"location_id": CRYPT, "level": "city"}]))
    assert _found(blueprints=[{"location_id": CRYPT, "level": "site"}]) == []


@pytest.mark.parametrize(("canon", "where"), [
    ({"watch": [{"id": "watch:1", "routine": [{"at": CRYPT}]}]}, "watch"),
    ({"fairs": [{"id": "fair:1", "location_id": CRYPT}]}, "fairs"),
    ({"place_works": {"places": {CRYPT: {"state": "ruined"}}}}, "place_works"),
    ({"quests": [{"id": "quest:1", "steps": [{"id": "s", "condition": f"reach:{CRYPT}"}]}]}, "quests"),
    ({"quests": [{"id": "quest:1", "clues": [{"spot": "spot:shelf"}]}]}, "quests"),
])
def test_whatever_sends_somebody_there_is_refused(canon: dict[str, Any], where: str) -> None:
    found = _found(canon=canon)
    assert any(f": {where}" in line and line.endswith("names it") for line in found), found


def test_a_road_and_a_home_there_are_refused() -> None:
    routes = [{"id": "road:1", "from": YARD, "to": MILL}, {"id": "road:2", "from": MILL, "to": CRYPT}]
    assert any("the world has a road to it" in line for line in _found(topology={"routes": routes}))
    assert any("names it" in line for line in _found(**{SEXTON: {**ENTITIES[SEXTON], "location_id": CRYPT}}))


def test_its_name_in_words_anybody_reads_is_refused_and_in_the_authors_own_is_not() -> None:
    told = {**ENTITIES[MILL], "description": "Past the wall, they say, lies the Sorel crypt."}
    assert any("says its name" in line for line in _found(**{MILL: told}))
    for kept in ({"hidden_truth": "The Sorel Crypt is dry."}, {"gm_guide": "The Sorel Crypt is dry."}):
        assert _found(**{MILL: {**ENTITIES[MILL], **kept}}) == [], kept
    longer = {**ENTITIES[MILL], "description": "The Sorel Crypts Company ground here."}
    assert _found(**{MILL: longer}) == []  # another word


def test_a_page_about_others_too_that_tells_a_quest_only_a_story_opens_is_refused() -> None:
    """The review of the build: the projection drops a page about the quest alone; one about the sexton as well stays."""
    quest = {"id": "quest:ladder", "title": "Where the Ladder Comes Out", "objective": "Find who climbed out."}
    canon = {"quests": [quest], "old_stories": [{"id": "story:shaft", "comes_of_it": [{"kind": "fact", "fact": "ladder.known"}]}],
             "fact_effects": [{"when": {"ladder.known": True}, "quest": {"opens": "quest:ladder"}}]}

    def found(about: list[str], words: str, **more: Any) -> list[str]:
        page = {"document_id": "page:quests", "title": "Errands", "body": words, "entities": about}
        return told_early_findings({**canon, "documents": [page], **more}, {})

    both = ["quest:ladder", SEXTON]
    assert found(both, "The sexton pays. Find who climbed out.") == [
        "play_section_told_early:quests:quest:ladder: the lore of Errands tells it, and only an old story opens it"]
    assert found(both, "Where the ladder comes out, nobody asks.") and not found(both, "The sexton pays.")
    assert found(["quest:ladder"], "Find who climbed out.") == []  # it isn't shown at all
    assert found(both, "Find who climbed out.", fact_effects=[]) == []  # it is open from the first day
    # The third review: a person's own description said it, in a world written as rows and without a page of its own.
    sexton = {"kind": "npc", "name": "Pavel", "description": "He'll ask you to find who climbed out."}
    assert any("the lore of Pavel" in line for line in found(both, "Quiet.", entities={SEXTON: sexton}))
    pavel = {"id": SEXTON, "name": "Pavel", "description": sexton["description"]}
    assert any("the lore of Pavel" in line for line in told_early_findings({**canon, "characters": [pavel]}, {}))


def test_a_common_title_is_looked_for_only_where_the_quest_is_named() -> None:
    """The third review: a quest called "The Ferry" refused every world with a ferry in it."""
    def found(title: str, words: str, entities: list[str]) -> list[str]:
        return told_early_findings({
            "quests": [{"id": "quest:q", "title": title, "objective": "Find who sank it."}],
            "old_stories": [{"id": "s", "comes_of_it": [{"kind": "fact", "fact": "k"}]}],
            "fact_effects": [{"when": {"k": True}, "quest": {"opens": "quest:q"}}],
            "documents": [{"document_id": "page:x", "title": "P", "body": words, "entities": entities}]}, {})

    assert found("The Ferry", "People cross by the ferry at dawn.", ["quest:q", MILL]) == []  # one word, article aside
    assert found("Old Debts", "They argue about old debts.", [SEXTON]) == []
    assert found("Old Debts", "They argue about old debts.", ["quest:q", SEXTON])


def test_one_sentence_of_what_a_quest_asks_tells_it() -> None:
    """The fifth review: only the whole of it, to the letter, was looked for, and its first sentence is the secret."""
    def found(words: str, objective: str = "Ned's father climbed out of the quarry. Ask at the pass. Who hid the ladder?") -> list[str]:
        return told_early_findings({
            "quests": [{"id": "quest:q", "title": "Q", "objective": objective}],
            "old_stories": [{"id": "s", "comes_of_it": [{"kind": "fact", "fact": "k"}]}],
            "fact_effects": [{"when": {"k": True}, "quest": {"opens": "quest:q"}}],
            "documents": [{"document_id": "page:x", "title": "P", "body": words}]}, {})

    assert found("They say Ned's father climbed out of the quarry, years ago.")
    assert found("They say Ned\u2019s father climbed\nout of the quarry.")
    assert found("Nobody asks who hid the ladder now.", "Who hid the ladder?")  # the whole of it, however it ends
    assert found("Ask at the pass for a guide.") == []  # a short sentence may be said of anything
    assert found("The quarry is shut.") == []


def test_whoever_a_page_of_the_quest_is_about_does_not_name_it() -> None:
    """The fourth review: a page naming the quest and its sexton had the title looked for in all said of the sexton."""
    def found(page: dict[str, Any]) -> list[str]:
        return told_early_findings({
            "quests": [{"id": "quest:q", "title": "Old Debts", "objective": "Find who sank it."}],
            "old_stories": [{"id": "s", "comes_of_it": [{"kind": "fact", "fact": "k"}]}],
            "fact_effects": [{"when": {"k": True}, "quest": {"opens": "quest:q"}}],
            "npcs": [{"npc_id": SEXTON, "name": "Tam", "description": "They argue about old debts."}],
            "documents": [{"document_id": "page:x", "title": "P", "entity_refs": ["quest:q", SEXTON], **page}]}, {})

    assert found({"body": "A quiet page."}) == []
    assert found({"body": "They still tell of the old debts."})


def test_a_new_campaign_cannot_start_with_a_quest_that_waits_for_an_old_story() -> None:
    """The third review: the first log took it as an opening quest of the place, a seed's, or the main story's."""
    from app.apps.rpg.genesis.worlds.author_main_story import story_canon

    def canon(**quest: Any) -> dict[str, Any]:
        return {"quests": [{"id": "quest:q", "title": "Q", "objective": "Ask.", "locations": [YARD], **quest}],
                "old_stories": [{"id": "s", "comes_of_it": [{"kind": "fact", "fact": "k"}]}],
                "fact_effects": [{"when": {"k": True}, "quest": {"opens": "quest:q"}}]}

    refused = ["play_section_told_early:quests:quest:q: a new campaign can start with it, and only an old story opens it"]
    assert started_early_findings(canon(tier="intro"), ()) == refused
    assert started_early_findings(canon(), ({"id": "seed:1", "quest_id": "quest:q"},)) == refused
    assert started_early_findings(canon(), ({"id": "seed:1", "quest_id": "quest:other"},)) == []
    assert started_early_findings({**canon(tier="intro"), "old_stories": []}, ()) == []
    assert story_canon(canon())["stopped"] == {"quest:q": "only an old story opens it"}  # no main story begins with it


def test_a_letter_a_person_and_a_key_may_name_it() -> None:
    texts = {"text:letter": {"form": "letter", "text": "Marta, come to the Sorel Crypt on the ninth."},
             "text:stone": {"form": "inscription", "text": "Marta."}}
    key = {"kind": "equipment", "name": "an iron key", "item_type": "misc", "short_summary": "Cold.", "opens": CRYPT}
    known = {"knowledge": [{"npc_id": SEXTON, "facts": ["There is a vault under the yard."], "place": CRYPT}]}
    assert _found(canon={"texts": texts, **known}, **{"item:key": key}) == []


def test_a_story_may_make_a_hidden_place_known_unless_it_lies_behind_another() -> None:
    def told(place: str) -> list[str]:
        return _found(canon={"old_stories": [story(comes_of_it=[{"kind": "knows", "entry": place}])]}, **{NICHE: NICHE_ROW})

    assert told(CRYPT) == []
    assert any("it lies behind another hidden place" in line for line in told(NICHE))


def test_an_opening_there_is_known() -> None:
    revision = _merged([story()], **{CRYPT: CRYPT_ROW})
    assert starts_hidden(revision.topology, revision.canon, CRYPT) and starts_hidden(revision.topology, revision.canon, INSIDE)
    assert not starts_hidden(revision.topology, revision.canon, YARD)
    draft = play_sections_document(revision.canon)
    world = {"id": "world:x", "metadata": {PLAY_SECTIONS_KEY: {"document": draft}}}
    assert any("an opening starts there" in line for line in _view(
        world, revision, [SimpleNamespace(starting_location_id=CRYPT)])["findings"])  # type: ignore[list-item]


def test_a_room_somebody_left_to_nobody_is_reported() -> None:
    left = {**ENTITIES[MILL], "left_by": "Emil Varga"}
    assert find_release_notes(_merged([story()], **{MILL: left}), {}) == ("play_section_left_to_nobody:locations:place:mill",)
    owned = {**left, "owner_id": SEXTON}
    assert find_release_notes(_revision(**{MILL: owned}), {}) == ()
    hidden = _revision(**_crypt(left_by="Emil Varga"))
    assert find_release_notes(hidden, {}) == ("play_section_left_to_nobody:locations:place:crypt",)
    assert find_release_notes(_revision(), {}) == ()


def test_a_story_against_the_worlds_records_is_refused() -> None:
    assert "it says Pavel died" in _refused([story(told="She set out late. Pavel died that winter.")])
    world = World(family={"Emil Varga": {"dead": True, "wed": False, "parent": False}})
    assert _history_problems(story(told="She drowned. Emil Varga is still alive."), [], world) == [
        "it says Emil Varga is alive, who is dead"]
    assert _history_problems(story(told="She set out late. Emil Varga died that winter."), [], world) == []


def test_a_wedding_is_refused_only_where_there_is_a_record_to_be_against() -> None:
    told = story(told="She set out late. Pavel married in the spring.")
    _merged([told])
    kin = {SEXTON: {**ENTITIES[SEXTON], "kin": [{"id": "tie:1", "tie": "sibling", "with": "npc:ada"}]},
           "npc:ada": {"kind": "npc", "name": "Ada", "location_id": YARD}}
    assert "it says Pavel wed" in _refused([told], **kin)


def test_a_dead_relative_may_share_a_surname() -> None:
    pieces = [{**piece, "log": f"{piece['log']} It is signed for old Emil Varga."} for piece in story()["pieces"]]
    _merged([story(pieces=pieces, told="She set out late. Then old Emil Varga died.")],
            **{"npc:ilse": {"kind": "npc", "name": "Ilse Varga", "location_id": YARD}})


def test_a_piece_in_somebodys_private_house_is_no_way_that_stands() -> None:
    private = {**ENTITIES[MILL], "access": "private", "owner_id": SEXTON}
    assert "it is said to belong to npc:nobody, who is nobody" in _refused([], **{MILL: {**private, "owner_id": "npc:nobody"}})
    assert "it could be lost for good" in _refused([story(enough=[["letter", "hearth"], ["stone", "hearth"]])], **{MILL: private})




def test_a_piece_in_a_hidden_room_reached_only_through_somebodys_house_is_no_way_that_stands() -> None:
    lying = {"inscriptions": [{"id": "inscription:crypt", "name": "a scratched wall", "reads": "text:stone"}]}
    pieces = [{**piece, "sources": [{"kind": "inscription", "id": "inscription:crypt"}]} if piece["id"] == "stone" else piece
              for piece in story()["pieces"]]
    told = [story(pieces=pieces, enough=[["letter", "hearth"], ["stone", "hearth"]])]
    private = {**ENTITIES[MILL], "access": "private", "owner_id": SEXTON}
    for row in ({"access": "private", "owner_id": SEXTON}, {"roads": [{"to": MILL}]}):
        assert "it could be lost for good" in _refused(told, **{MILL: private, **_crypt(**lying, **row)}), row
