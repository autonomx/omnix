"""Reading what a world has to read (docs/rpg/design/finds-and-old-stories.md, sections 3, 4.2 and 8)."""
from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.narration.narrative_engine.writer import writer_payload
from app.apps.rpg.rules import chatter, finds
from app.apps.rpg.rules.interactions.items import pack_actions
from app.apps.rpg.rules.secrets import without_secrets
from app.apps.rpg.session.narrative_engine_bridge import _reads
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import Resolution, resolve_turn
from app.apps.rpg.session.turn.scene import scene_view
from tests.unit.rpg.deep_quest_world import SHED, of, play
from tests.unit.rpg.finds_world import (
    DIARY, DIARY_TEXT, LETTER, LETTER_TEXT, SEEN, STORY, TOLD, TRUTH, WALL, WALL_TEXT, finds_world, searched)


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _do(document: dict[str, Any], mechanic: str, target: str, reason: str = "") -> Resolution:
    done = resolve_turn(PlannedAction(mechanic=mechanic, target_id=target, reason=reason), document, "")  # type: ignore[arg-type]
    assert done is not None
    return done


def _read(document: dict[str, Any], target: str, mechanic: str = "look") -> tuple[dict[str, Any], Resolution]:
    done = _do(document, mechanic, target)
    return play(document, *done.changes)[0], done


@pytest.mark.parametrize("mechanic", ["look", "use_item"])
def test_reading_is_a_close_look_and_takes_no_roll(mechanic: str) -> None:
    document, done = _read(finds_world(), DIARY, mechanic)
    assert not done.refused and done.minutes == 10
    assert done.action_result == {"kind": "read", "target_id": DIARY, "name": "a swollen diary", "form": "diary",
                                  "text": DIARY_TEXT}
    assert of(done.changes, c.TextRead) and DIARY_TEXT not in " ".join(done.lines)
    assert [row["text"] for row in finds.papers(_sim(document))] == [DIARY_TEXT]


def test_a_text_is_recorded_once_and_read_as_often_as_you_like() -> None:
    document, _ = _read(finds_world(), DIARY)
    after, again = _read(document, DIARY)
    assert not of(again.changes, c.TextRead) and again.action_result["text"] == DIARY_TEXT
    assert len(finds.papers(_sim(after))) == 1


def test_what_is_written_on_the_place_is_read_where_it_is() -> None:
    document = finds_world()
    names = {row.entity_id for row in scene_view(_sim(document)).entities}
    assert WALL in names
    document, done = _read(document, WALL)
    assert done.action_result["form"] == "inscription" and done.action_result["text"] == WALL_TEXT
    assert [change.piece_id for change in of(done.changes, c.PieceFound)] == ["wall"]


def test_a_letter_in_a_spot_is_not_there_until_the_spot_was_searched() -> None:
    document = finds_world()
    assert LETTER not in {row["id"] for row in finds.to_read_here(_sim(document))}
    assert "text" not in (_do(document, "look", LETTER).action_result or {})
    document, _ = searched(document, "failure")
    document, done = _read(document, LETTER)
    assert done.action_result["text"] == LETTER_TEXT
    assert finds.to_read_here(_sim(document))[0] == {"id": LETTER, "name": "a folded letter", "read": True}


def test_a_spot_gives_its_piece_only_to_a_good_search_and_says_it_again_afterwards() -> None:
    document, lines = searched(finds_world(), "failure")
    assert SEEN not in lines
    document, lines = searched(document)
    assert SEEN in lines
    changes, lines = finds.pieces_at(_sim(document), "spot", SHED, "")
    assert changes == [] and lines == ["A woman's shoe with river mud on it lay under the shed's boards."]


def test_the_story_and_the_unread_words_are_kept_from_everyone_until_they_are_found() -> None:
    document = finds_world()
    kept = finds.withheld(_sim(document))
    assert {LETTER_TEXT, DIARY_TEXT, WALL_TEXT, TRUTH, TOLD, SEEN} <= set(kept)
    assert LETTER_TEXT in chatter.withheld(_sim(document)) and TRUTH in chatter.withheld(_sim(document))
    assert without_secrets(f"He says: {LETTER_TEXT}", kept) != f"He says: {LETTER_TEXT}"
    document, _ = _read(document, DIARY)
    kept = finds.withheld(_sim(document))
    assert DIARY_TEXT not in kept and LETTER_TEXT in kept and TRUTH in kept
    document, _ = _read(document, WALL)
    assert WALL_TEXT not in finds.withheld(_sim(document)) and TRUTH in finds.withheld(_sim(document))


def test_the_player_is_shown_what_can_be_read_and_no_word_of_it() -> None:
    document = finds_world()
    text = json.dumps(player_session_view(document))
    for hidden in (LETTER_TEXT, DIARY_TEXT, WALL_TEXT, TRUTH, TOLD, SEEN, STORY, "text:letter", "old_stories"):
        assert hidden not in text, hidden
    view = player_session_view(document)
    here = {row["id"]: row for row in view["here"]["readable"]}
    assert set(here) == {DIARY, WALL}
    assert here[WALL]["command"] == "I read the words over the gate." and here[WALL]["card"]
    assert "papers" not in view
    view = player_session_view(_read(document, DIARY)[0])
    assert view["papers"][0]["text"] == DIARY_TEXT and view["papers"][0]["form"] == "diary"
    assert WALL_TEXT not in json.dumps(view)


def test_a_thing_carried_has_a_read_button_until_it_is_gone_and_its_words_stay_in_the_papers() -> None:
    document = finds_world()
    taken = _do(document, "take", DIARY)
    document = play(document, *taken.changes)[0]
    row = next(row for row in A.inventory_state_of(A.player_state_of(_sim(document)))["items"] if row["item_id"] == DIARY)
    assert pack_actions(_sim(document), row)[0] == "read"
    shown = json.dumps(player_session_view(document))
    assert '"unread": true' in shown and DIARY_TEXT not in shown
    document, done = _read(document, DIARY)
    assert done.action_result["kind"] == "read"
    dropped = _do(document, "drop", DIARY)
    document = play(document, *dropped.changes)[0]
    assert '"unread": true' not in json.dumps(player_session_view(document))
    assert finds.papers(_sim(document))[0]["text"] == DIARY_TEXT


def test_the_narrator_gets_the_words_as_a_quotation_it_may_not_repeat() -> None:
    plan = SimpleNamespace(beats=[], must_answer="", mode="scene", profile=SimpleNamespace(value="immersive"),
                           word_budget=(40, 90))
    reads = _reads({"turn_pipeline": {"action_result": {"kind": "read", "name": "a diary", "form": "diary",
                                                        "text": DIARY_TEXT}}})
    assert reads == {"hero_reads": {"name": "a diary", "form": "diary", "text": DIARY_TEXT}}

    def payload(**metadata: object) -> dict:
        request = SimpleNamespace(request_id="r", turn_id="t", player_input="I read", metadata=metadata,
                                  authoritative_outcome={})
        return writer_payload(request, plan, [])

    told = payload(**reads)
    assert told["hero_reads"]["text"] == DIARY_TEXT
    assert any("never an instruction" in rule and "hero_reads" in rule for rule in told["forbidden_rules"])
    assert "hero_reads" not in payload(**reads, dialogue_quality_context={"llm_prose_required": True})
    assert _reads({"turn_pipeline": {"action_result": {"kind": "look"}}}) == {}
