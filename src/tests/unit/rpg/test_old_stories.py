"""Old stories (docs/rpg/design/finds-and-old-stories.md, section 4): what is enough, and what comes of knowing one."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import finds
from app.apps.rpg.rules.exploration import hidden_here
from app.apps.rpg.rules.powers.finding import _hidden
from app.apps.rpg.rules.quest import spots
from app.apps.rpg.rules.unfound import still_hidden
from app.apps.rpg.session.turn.consequences import turn_consequences
from app.apps.rpg.foundation.state.reducer import reduce
from tests.unit.rpg.deep_quest_world import HERE, QUEST, WITNESS, of, play, quest_of
from tests.unit.rpg.finds_world import LETTER_KEY, STORY, TOLD, TRUTH, finds_world, old_story

HOUSE = "location:t:varga-house"
SAID = "fact:orik-heard-the-boat"


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _found(*pieces: str) -> list[c.StateChange]:
    return [c.PieceFound(story_id=STORY, piece_id=piece, source="t") for piece in pieces]


def _with_house(document: dict[str, Any]) -> dict[str, Any]:
    model = _sim(document)["world_model"]
    model["unfound"] = {HOUSE: {"id": HOUSE, "location_id": HOUSE, "name": "the Varga house", "hidden": True,
                                 "description": "A house with two cups on the table.", "exits": [], "difficulty": 14,
                                 "region_id": model["locations"][HERE].get("region_id", ""),
                                 "roads": [{"to": HERE, "travel_time": "6 minutes"}]}}
    return document


def test_a_story_is_known_once_enough_is_held_and_is_told_and_paid_once() -> None:
    document, came, lines = play(finds_world(), *_found("shoe"))
    assert not of(came, c.StoryKnown) and TOLD not in lines
    xp = int(A.player_state_of(_sim(document)).get("xp") or 0)
    document, came, lines = play(document, *_found("wall"))
    assert [change.story_id for change in of(came, c.StoryKnown)] == [STORY]
    assert lines.count(TOLD) == 1
    assert int(A.player_state_of(_sim(document)).get("xp") or 0) == xp + finds.KNOWN_XP
    _, came, lines = play(document, *_found("letter"))
    assert not of(came, c.StoryKnown) and TOLD not in lines


def test_what_a_person_let_the_hero_know_is_a_piece_and_adds_no_words() -> None:
    story = old_story()
    story["pieces"][0]["sources"].append({"kind": "person", "id": WITNESS, "fact": SAID})
    document = finds_world(pieces=story["pieces"])
    document = play(document)[0]
    document, came, lines = play(document, c.KnowledgeShared(npc_id=WITNESS, fact_id=SAID))
    assert [(change.piece_id, change.source) for change in of(came, c.PieceFound)] == [("letter", WITNESS)]
    assert lines == []
    assert not of(play(document)[1], c.PieceFound)
    _, came, lines = play(document, *_found("shoe"))
    assert of(came, c.StoryKnown) and TOLD in lines


def test_what_came_of_a_turn_outside_the_scene_is_recorded_at_the_next_one() -> None:
    story = old_story()
    story["pieces"][2]["sources"].append({"kind": "person", "id": WITNESS, "fact": SAID})
    document = finds_world(pieces=story["pieces"], enough=[["shoe"]])
    said = c.KnowledgeShared(npc_id=WITNESS, fact_id=SAID)
    after, _ = reduce(document, [said])
    document, came, _ = turn_consequences(after, [said], player=False)
    assert not of(came, c.PieceFound)
    _, came, _ = play(document)
    assert of(came, c.PieceFound) and of(came, c.StoryKnown)


def test_an_entry_it_names_is_heard_of_and_a_hidden_place_is_found_with_the_story() -> None:
    document = _with_house(finds_world(comes_of_it=[{"kind": "knows", "entry": HOUSE}]))
    assert still_hidden(_sim(document), HOUSE)
    document, came, lines = play(document, *_found("shoe", "wall"))
    found = of(came, c.SiteFound)
    assert [change.location_id for change in found] == [HOUSE] and not found[0].told
    assert not still_hidden(_sim(document), HOUSE)
    assert A.hero_knowledge_of(_sim(document))["entries"][HOUSE]["kind"] == "heard_of"
    assert "the varga house" in _sim(document)["world_model"]["locations"][HERE]["exits"]
    assert A.exploration_of(_sim(document))["found"] == [HOUSE]
    assert not of(play(document)[1], c.SiteFound) and TOLD in lines


def test_two_stories_known_in_one_turn_find_the_same_hidden_place_once() -> None:
    document = _with_house(finds_world(comes_of_it=[{"kind": "knows", "entry": HOUSE}]))
    rows = _sim(document)["world_model"]["old_stories"]
    rows.append({**rows[0], "id": "story:t:other"})
    both = [c.PieceFound(story_id=row["id"], piece_id=piece, source="t") for row in rows for piece in ("shoe", "wall")]
    document, came, _ = play(document, *both)
    assert len(of(came, c.StoryKnown)) == 2
    assert [change.location_id for change in of(came, c.SiteFound)] == [HOUSE]
    assert A.exploration_of(_sim(document))["found"] == [HOUSE]


def test_a_hidden_place_of_the_author_is_found_from_the_place_its_own_road_names() -> None:
    document = _with_house(finds_world())
    assert hidden_here(_sim(document)) == [{"id": HOUSE, "name": "the Varga house", "difficulty": 14}]
    found = _hidden(_sim(document))
    assert [change.location_id for change in of(found.changes, c.SiteFound)] == [HOUSE]
    document, _, _ = play(document, *found.changes)
    assert hidden_here(_sim(document)) == []


def test_the_fact_opens_its_quest_in_the_same_turn_and_the_journal_names_it() -> None:
    document = finds_world(comes_of_it=[{"kind": "fact", "fact": "boat-known"}])
    model, log = _sim(document)["world_model"], _sim(document)["quest_state"]
    model.setdefault("quests", {})[QUEST] = log["quests"].pop()
    model["fact_effects"] = [{"id": "e", "when": {"boat-known": True}, "quest": {"opens": QUEST}}]
    document, came, lines = play(document, *_found("shoe", "wall"))
    assert of(came, c.StoryKnown)[0].opened == QUEST
    assert of(came, c.FactSet)[0].fact_id == "boat-known"
    assert quest_of(document)["status"] == "available"
    assert lines[0] == TOLD and any("A new quest is open to you" in line for line in lines)
    assert finds.old_stories(_sim(document))[0]["quest"] == quest_of(document)["title"]


def test_a_thing_is_known_for_what_it_is_wherever_it_lies() -> None:
    row = {"kind": "recognized", "thing": LETTER_KEY, "name": "Emil's last letter", "description": "He wrote it in October."}
    document, came, _ = play(finds_world(comes_of_it=[row]), *_found("shoe", "wall"))
    where, kept = spots.thing(_sim(document), LETTER_KEY)
    assert (where, kept["name"], kept["description"]) == (HERE, row["name"], row["description"])
    gone = finds_world(comes_of_it=[row])
    ground = _sim(gone)["world_items"]["by_location"]
    ground[HERE] = [item for item in ground[HERE] if item.get("clue") != LETTER_KEY]
    _, came, _ = play(gone, *_found("shoe", "wall"))
    assert of(came, c.StoryKnown) and not of(came, c.ThingRecognized)


def test_a_story_is_listed_where_its_piece_was_found_and_not_where_another_source_lies() -> None:
    document = finds_world(about=[])
    model = _sim(document)["world_model"]
    other = next(key for key in model["locations"] if key != HERE)
    document, _, _ = play(document, c.EntryMet(entry_id=other, kind="visited", source="t"),
                          c.PieceFound(story_id=STORY, piece_id="wall", source="t", place_id=other))
    document, _, _ = play(document, c.PieceFound(story_id=STORY, piece_id="shoe", source="t", place_id=HERE))
    assert finds.old_stories(_sim(document))[0]["place"] == model["locations"][other]["name"]
    unplaced, _, _ = play(finds_world(about=[]), *_found("shoe"))
    assert finds.old_stories(_sim(unplaced))[0]["place"] == ""


def test_the_journal_lists_the_pieces_by_place_and_never_what_is_missing() -> None:
    document = finds_world()
    assert "old_stories" not in player_session_view(document)
    document, _, _ = play(document, *_found("shoe"))
    (card,) = finds.old_stories(_sim(document))
    assert card["pieces"] == ["A woman's shoe with river mud on it lay under the shed's boards."]
    assert card["place"] == _sim(document)["world_model"]["locations"][HERE]["name"]
    assert "told" not in card and STORY not in str(card)
    document, _, _ = play(document, *_found("wall"))
    (card,) = player_session_view(document)["old_stories"]
    assert card["told"] == TOLD and len(card["pieces"]) == 2
    assert TRUTH not in str(player_session_view(document))


