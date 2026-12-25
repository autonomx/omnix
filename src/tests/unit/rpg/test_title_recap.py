"""The title screen's "When last we left" (docs/rpg/design/opening-screen.md, 2.2): the end of the telling shown last."""
from __future__ import annotations

from app.apps.rpg.session.title.recap import RECAP_CHARS, last_sentences, plain_text, recap_of


def _document(*tellings: str | None) -> dict:
    return {"manifest": {"session_id": ""}, "runtime_state": {"recent_interactions": [
        {"turn_id": f"turn:{index}", "visible_response": {} if text is None else {"narration": text}}
        for index, text in enumerate(tellings)]}}


def test_the_last_telling_is_told_and_a_turn_without_one_is_passed_over() -> None:
    assert recap_of(_document("The gate shuts.", "Rain falls.")) == "Rain falls."
    assert recap_of(_document("The gate shuts.", None)) == "The gate shuts."
    assert recap_of(_document()) == "" and recap_of({}) == ""


def test_before_the_first_turn_the_opening_scene_is_told() -> None:
    document = _document()
    document["runtime_state"]["current_scene"] = {"summary": "The inn is loud tonight."}
    assert recap_of(document) == "The inn is loud tonight."
    document["runtime_state"]["recent_interactions"] = [{"turn_id": "turn:1", "visible_response": {}}]
    assert recap_of(document) == "", "a scene's summary isn't what was told"


def test_only_whole_sentences_from_the_end_that_fit() -> None:
    first, last = "A" * 200 + ".", 'Mara says, "Wait here." She goes in.'
    assert last_sentences(f"{first} {last}", 60) == last
    assert last_sentences(f"{first} {last}", 20) == "She goes in."
    assert last_sentences(last) == last


def test_one_long_sentence_is_cut_at_a_word() -> None:
    told = last_sentences("the road goes on and on, " * 40)
    assert len(told) <= RECAP_CHARS and told.endswith("…") and not told.endswith((" …", ",…"))


def test_marks_are_taken_out_and_the_words_stay() -> None:
    assert plain_text("**Mara** turns.\n\n*Not now*, she says. 3 * 4 * 5 and a_name_here") \
        == "Mara turns. Not now, she says. 3 * 4 * 5 and a_name_here"
