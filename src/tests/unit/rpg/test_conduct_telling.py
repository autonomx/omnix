"""How the hero's conduct is told (docs/rpg/design/conduct-and-character.md, section 4): the card, the line, the last
page, and that each stays in the player's own field. That no prompt holds any of it is ``playthrough/test_conduct.py``."""
from __future__ import annotations

import json

from app.apps.rpg.foundation.state import conduct_book as book
from app.apps.rpg.foundation.state.changes import ConductDeed, ConductMoved
from app.apps.rpg.narration.presentation.turn_response import build_turn_response_v2
from app.apps.rpg.rules.conduct import telling
from app.apps.rpg.session.turn.run import _your_character

DACE = "npc:dace"


def _simulation(conduct: dict | None = None, *, shown: str = "shown", **more) -> dict:
    return {"world_model": {"npcs": {DACE: {"name": "Dace"}}, "locations": {"loc:inn": {"name": "the Lantern"}}},
            "campaign_rules": {"settings": {"your_character": shown}}, "conduct": conduct or {}, **more}


def _done(*kinds: str, whom: str = DACE, place: str = "loc:inn", part: dict | None = None) -> dict:
    for day, kind in enumerate(kinds):
        part = book.apply(part or {}, ConductMoved(day=day, deeds=[ConductDeed(kind=kind, target=whom, place=place)]))
    return part or {}


def test_every_kind_of_deed_has_its_words_with_a_name_and_without() -> None:
    assert set(telling.DEEDS) == set(book.WEIGHTS)
    for kind, (named, unnamed) in telling.DEEDS.items():
        for text in (named.format(whom="Dace"), unnamed):
            assert text.startswith("You ") and text.endswith(".") and "{" not in text, kind


def test_the_card_holds_the_words_their_weightiest_deeds_and_the_day_it_counts_from() -> None:
    card = telling.card(_simulation(_done("walked_on", *["let_go"] * 5)))
    assert card["since"] == "day 1" and [row["word"] for row in card["words"]] == ["Inclined to mercy"]
    acts = card["words"][0]["acts"]
    assert len(acts) == book.ACTS_KEPT and {act["text"] for act in acts} == {"You let Dace go."}
    assert all(act["when"].startswith("the Lantern, day ") for act in acts)
    assert not any(isinstance(value, (int, float)) for row in card["words"] for value in row.values())


def test_someone_or_somewhere_the_campaign_no_longer_holds_is_told_without_a_name() -> None:
    acts = telling.held(_simulation(_done(*["killed_yielded"] * 3, whom="npc:gone", place="loc:gone")))[0]["acts"]
    assert acts[0] == {"text": "You killed someone who had yielded.", "when": "day 3"}  # the latest of equals first


def test_it_is_too_early_with_no_word_and_off_says_nothing_at_all() -> None:
    assert telling.card(_simulation()) == {"words": [], "since": "day 1"}
    done = _done(*["let_go"] * 5)
    off = _simulation(done, shown="off")
    assert telling.card(off) == {} and telling.page(off) == [] and telling.line(_simulation(), off) == ""


def test_the_line_names_what_came_and_what_went() -> None:
    def held(**words: int) -> dict:
        return _simulation({"words": words})

    assert telling.line(held(), held(mercy=1)) == "Your character: Inclined to mercy."
    assert telling.line(held(mercy=1), held(mercy=2)) == "Your character: Merciful."
    assert telling.line(held(mercy=1), held()) == "Your character: no longer Inclined to mercy."
    assert telling.line(held(mercy=1), held(honesty=-1, loyalty=-1)) == (
        "Your character: Shifty, Unreliable. No longer Inclined to mercy.")
    assert telling.line(held(mercy=1), held(mercy=1)) == ""


def _document(conduct: dict, **more) -> dict:
    return {"simulation_state": _simulation(conduct, **more)}


def test_the_turn_that_ends_the_tale_holds_the_last_page_and_none_after_it_does() -> None:
    done = _done(*["let_go"] * 5)
    before = _document(done)
    finale = {"quest_state": {"quests": [{"tier": "finale", "status": "completed"}]}}
    dead = {"combat_state": {"defeat": {"hardcore": True, "ended": True}}}
    for ending in (finale, dead):
        after = _document(done, **ending)
        said = _your_character(before, after)
        assert list(said["your_character"]) == ["page"]
        assert said["your_character"]["page"][0]["word"] == "Inclined to mercy"
        assert _your_character(after, after) == {}
    assert _your_character(before, before) == {}


def test_the_reply_holds_it_in_a_field_of_its_own_and_nowhere_else() -> None:
    said = {"line": "Your character: Inclined to mercy."}
    result = {"interaction_id": "i:1", "resolved_result": {"message": "Dace runs."}, "narration": "Dace runs."}
    plain = build_turn_response_v2(result, session_id="s", command="x")
    told = build_turn_response_v2({**result, "your_character": said}, session_id="s", command="x")
    assert told["your_character"] == said and "your_character" not in plain
    assert "Inclined to mercy" not in json.dumps({key: value for key, value in told.items() if key != "your_character"})
