"""Telling somebody what became of an old story (docs/rpg/design/finds-and-old-stories.md, section 5.1)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.edge.api.payloads.finds_view import with_finds
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.finds_book import TOLD as TELLINGS
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import finds, people_memory
from app.apps.rpg.rules.dialogue.plan import speaker_topics
from app.apps.rpg.session.turn.planning import plan_action as plan
from app.apps.rpg.session.turn.telling import tell_story
from tests.unit.rpg.deep_quest_world import CULPRIT, QUEST, WITNESS, of, play, quest_of
from tests.unit.rpg.finds_world import STORY, finds_world

TOPIC = f"tell:{STORY}"
LINE = "Orik sits down on the step."


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _known(**more: Any) -> dict[str, Any]:
    pieces = [c.PieceFound(story_id=STORY, piece_id=piece, source="t") for piece in ("shoe", "wall")]
    return play(finds_world(**more), *pieces)[0]


def _line(topics: list[str], target: str = WITNESS, **more: Any) -> IntentCandidate:
    return IntentCandidate(family="talk", target_kind="person", target_id=target, confidence=1.0,
                           slots=ReadingSlots(topics=topics), **more)


def _tell(document: dict[str, Any], target: str = WITNESS):
    return tell_story(document, plan(_line([TOPIC], target)))


def test_a_known_story_is_told_once_and_moves_how_they_see_the_hero() -> None:
    document = _known()
    told = _tell(document)
    assert not told.refused and told.minutes == 10 and LINE in told.lines
    assert [row.delta for row in of(told.changes, c.RegardChanged)] == [8]
    after, _ = reduce(document, told.changes)
    assert WITNESS in A.finds_of(_sim(after))["stories"][STORY][TELLINGS]
    assert any(row["text"] == "The hero told me what became of Marta."
               for row in people_memory.memories_of(_sim(after), WITNESS))
    again = _tell(after)
    assert again.refused and not of(again.changes, c.RegardChanged) and LINE not in again.lines
    assert finds.to_tell(_sim(after), WITNESS) == []


def test_nobody_is_told_what_the_hero_does_not_know() -> None:
    document = finds_world()
    assert finds.to_tell(_sim(document), WITNESS) == [] and _tell(document).refused
    assert LINE in finds.withheld(_sim(document))


def test_only_the_one_it_concerns_can_be_told() -> None:
    document = _known()
    assert TOPIC in dict(speaker_topics(_sim(document), WITNESS))
    assert TOPIC not in dict(speaker_topics(_sim(document), CULPRIT))
    assert _tell(document, CULPRIT).refused


def test_asking_about_it_is_only_talk() -> None:
    assert plan(_line([TOPIC])).mechanic == "tell_story"
    assert plan(_line([TOPIC], asks=True)).mechanic == "talk"
    assert plan(_line([])).mechanic == "talk"


def test_one_who_is_gone_is_told_nothing() -> None:
    document = _known()
    simulation = _sim(document)
    simulation["present_npc_state"]["present_npc_ids"].remove(WITNESS)
    simulation["npc_index"][WITNESS]["location_id"] = "location:elsewhere"
    simulation["world_model"]["npcs"][WITNESS] |= {"location_id": "", "home_location_id": ""}
    assert finds.to_tell(simulation, WITNESS) == [] and _tell(document).refused


def test_telling_can_open_a_quest_and_the_story_names_it() -> None:
    row = {"kind": "tell", "npc": WITNESS, "line": LINE, "fact": "orik-told"}
    document = _known(comes_of_it=[row])
    model, log = _sim(document)["world_model"], _sim(document)["quest_state"]
    model.setdefault("quests", {})[QUEST] = log["quests"].pop()
    model["fact_effects"] = [{"id": "e", "when": {"orik-told": True}, "quest": {"opens": QUEST}}]
    told = _tell(document)
    assert of(told.changes, c.StoryTold)[0].opened == QUEST
    document, _, lines = play(document, *told.changes)
    assert quest_of(document)["status"] == "available" and any("A new quest is open to you" in line for line in lines)
    assert finds.old_stories(_sim(document))[0]["quest"] == quest_of(document)["title"]


def test_the_menu_offers_it_with_the_card_that_plays_it() -> None:
    document = _known()
    here = {"talk_to": [{"id": WITNESS, "name": "Orik"}, {"id": CULPRIT, "name": "Liora"}]}
    orik, liora = with_finds(document, _sim(document), {"here": here})["here"]["talk_to"]
    row, = orik["tell"]
    assert "tell" not in liora and row["name"] == "The boat that was mended"
    card = row["card"]
    assert plan(_line(card["slots"]["topics"], card["target_id"])).second_target_id == TOPIC
