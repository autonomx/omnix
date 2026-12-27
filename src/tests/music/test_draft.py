"""Drafting a song with the chat model: what is asked for, and what of the answer is used."""
from __future__ import annotations

import json
from typing import Any

import pytest

from app.platform.music import draft
from app.platform.music.engines import ENGINES, FAKE_ENGINE

INFO = ENGINES[FAKE_ENGINE]
ASKED = draft.DraftInput(form_key="form-0001", description="a slow country song about leaving home, female voice",
                         language="en")
ANSWER = {"title": "Mill Road", "style": "country, slow", "lyrics": "[Verse 1]\nThe mill road", "tempo": 72,
          "key": "G major", "time_signature": "3/4"}


class Model:
    def __init__(self, *answers: str) -> None:
        self.answers, self.asked = list(answers), []

    def __call__(self, messages: list[dict[str, str]]) -> str:
        self.asked.append(messages)
        return self.answers.pop(0)


def test_a_draft_is_read_from_the_answer() -> None:
    model = Model(f"Here you are:\n```json\n{json.dumps(ANSWER)}\n```")
    made = draft.write(ASKED, INFO, model)
    assert made.model_dump() == {"title": "Mill Road", "style": "country, slow", "lyrics": "[Verse 1]\nThe mill road",
                                 "tempo": 72.0, "musical_key": "G major", "time_signature": "3"}
    system, user = model.asked[0]
    assert "English" in system["content"] and "Never name a real artist" in system["content"]
    assert json.loads(user["content"]) == {"description": ASKED.description}


def test_line_breaks_inside_the_lyrics_and_odd_values_are_taken() -> None:
    made = draft.parse('{"title": null, "style": "folk", "lyrics": "[Verse]\nOne\nTwo", "tempo": "fast", "key": null, '
                       '"time_signature": "7/8"}', ASKED, INFO)
    assert made.lyrics == "[Verse]\nOne\nTwo"
    assert (made.title, made.tempo, made.musical_key, made.time_signature) == ("", None, "", "")


def test_an_unusable_answer_is_asked_for_again_with_the_reason() -> None:
    model = Model("I can't", json.dumps(ANSWER))
    assert draft.write(ASKED, INFO, model).title == "Mill Road"
    assert "wasn't one JSON object" in model.asked[1][-1]["content"]
    with pytest.raises(draft.DraftError, match="lyrics"):
        draft.write(ASKED, INFO, Model("{}", json.dumps({**ANSWER, "lyrics": ""})))


def test_a_text_that_stays_too_long_is_cut_at_a_whole_part() -> None:
    long = json.dumps({**ANSWER, "style": ", ".join(["warm guitar"] * 100), "lyrics": "\n".join(["a line to sing"] * 600)})
    model = Model(long, long)
    made = draft.write(ASKED, INFO, model)
    assert "characters long" in model.asked[1][-1]["content"]
    assert len(made.style) <= INFO.style_limit and made.style.endswith("warm guitar")
    assert len(made.lyrics) <= INFO.lyrics_limit and made.lyrics.endswith("a line to sing")


def test_an_instrumental_has_no_lyrics() -> None:
    asked = ASKED.model_copy(update={"instrumental": True})
    model = Model(json.dumps(ANSWER))
    assert draft.write(asked, INFO, model).lyrics == ""
    assert "empty string" in model.asked[0][0]["content"]


def test_only_the_lyrics_are_written_to_suit_the_style_that_is_there() -> None:
    asked = draft.DraftInput(form_key="form-0001", description="leaving home at dawn", language="de", part="lyrics",
                             style=" country, slow ")
    model = Model(json.dumps({"title": "Mill Road"}), json.dumps(ANSWER))
    made = draft.write(asked, INFO, model)
    assert made == draft.SongDraft(lyrics="[Verse 1]\nThe mill road")
    system, user = model.asked[0]
    assert "German" in system["content"] and "Never repeat the lyrics of an existing song" in system["content"]
    assert '"tempo"' not in system["content"]
    assert json.loads(user["content"]) == {"description": "leaving home at dawn", "style": "country, slow"}
    assert 'no "lyrics"' in model.asked[1][-1]["content"]
    with pytest.raises(ValueError, match="no lyrics"):
        draft.DraftInput(form_key="form-0001", description="leaving home", part="lyrics", instrumental=True)


def test_a_song_is_written_to_suit_a_style_that_was_chosen() -> None:
    asked = ASKED.model_copy(update={"style": " tavern folk, fiddle "})
    model = Model(json.dumps({**ANSWER, "style": "techno"}))
    made = draft.write(asked, INFO, model)
    assert (made.title, made.style, made.lyrics) == ("Mill Road", "tavern folk, fiddle", "[Verse 1]\nThe mill road")
    system, user = model.asked[0]
    assert "It is decided" in system["content"] and '"style": ""' not in system["content"]
    assert json.loads(user["content"]) == {"description": ASKED.description, "style": "tavern folk, fiddle"}
    assert draft.write(asked, INFO, Model(json.dumps({**ANSWER, "style": None}))).style == "tavern folk, fiddle"


def test_a_chosen_style_that_is_too_long_is_shortened_and_not_the_models_fault() -> None:
    asked = draft.DraftInput(form_key="form-long", description="a song", style="folk, " * 200)
    song = draft.parse('{"title": "T", "lyrics": "La"}', asked, ENGINES[FAKE_ENGINE])
    assert song.style.startswith("folk, folk") and len(song.style) <= ENGINES[FAKE_ENGINE].style_limit


REFERENCE = """[Verse 1]
The old grey miller counted all his bags of flour
And cursed the rain that ruined every hour
[Chorus]
Turn, turn, the wheel goes round"""


def test_the_lyrics_are_written_the_way_the_reference_is() -> None:
    asked = ASKED.model_copy(update={"part": "lyrics", "style": "tender ballad"})
    model = Model(json.dumps({"form": "a miller grumbles, in couplets", "lyrics": "[Verse]\nMy own new words about the road"}))
    assert draft.write(asked, INFO, model, REFERENCE).lyrics.endswith("about the road")
    system, user = model.asked[0]
    assert json.loads(user["content"])["reference"] == REFERENCE
    # The notes come before the lyrics they are written by, and nothing asks for the short lines of a ballad.
    assert "tender" not in str(model.asked) and '"style"' not in system["content"]
    assert '{"form": "", "lyrics": ""}' in system["content"]
    assert not any(text in system["content"] for text in (draft._WORDS_THAT_FIT, draft._ONE_BREATH))
    plain = Model(json.dumps(ANSWER))
    draft.write(ASKED.model_copy(update={"style": "tender ballad"}), INFO, plain)
    assert "reference" not in str(plain.asked) and '"form"' not in plain.asked[0][0]["content"]
    assert all(text in plain.asked[0][0]["content"] for text in (draft._WORDS_THAT_FIT, draft._ONE_BREATH))


def test_a_whole_song_can_be_written_the_way_the_reference_is() -> None:
    model = Model(json.dumps({"form": {"tone": "grumbling"}, **ANSWER}))
    chosen = ASKED.model_copy(update={"style": "tender ballad"})
    assert draft.write(chosen, INFO, model, REFERENCE).style == "tender ballad"
    assert '{"form": "", "title": "", "lyrics"' in model.asked[0][0]["content"] and "tender" not in str(model.asked)


@pytest.mark.parametrize(("line", "taken"), [
    ("Turn, turn, the wheel goes ROUND", True),
    ("so I cursed the rain that ruined every plan", True),
    ("the old grey road", False),
    ("Turn, turn away", False),
    ("the wheel goes on and on", False),
])
def test_lines_of_the_reference_are_found(line: str, taken: bool) -> None:
    assert draft.repeated_lines(f"[Verse 1]\n{line}\n{line}", REFERENCE) == ([line] if taken else [])


def test_a_hook_with_another_name_in_it_is_still_the_references() -> None:
    hook = "Bring a lamp to the miller"
    ours = "Bring a lamp to Ada"
    assert draft.repeated_lines(ours, f"{hook}\nO river of silver") == []
    assert draft.repeated_lines(ours, f"{hook}\nO river of silver\n{hook}") == [ours]
    assert draft.repeated_lines(ours, f"{hook}\n{hook}", "a song called bring a lamp to Ada") == []


def test_the_owners_own_words_may_be_sung() -> None:
    assert draft.repeated_lines("turn turn the wheel goes round", REFERENCE, "a song that says: turn, turn, the wheel goes "
                                                                            "round") == []
    assert draft.repeated_lines("雨が降る夜の町を歩く", "昨日は雨が降る夜の町を見た") == ["雨が降る夜の町を歩く"]


def test_a_copied_line_is_sent_back_and_never_kept() -> None:
    copied = json.dumps({"title": "T", "lyrics": "The wheel goes round\nTurn, turn, the wheel goes round"})
    own = json.dumps({"title": "T", "lyrics": "Nothing of theirs"})
    model = Model(copied, own)
    assert draft.write(ASKED.model_copy(update={"part": "lyrics"}), INFO, model, REFERENCE).lyrics == "Nothing of theirs"
    assert model.asked[1][-2] == {"role": "assistant", "content": copied}
    assert "Turn, turn, the wheel goes round" in model.asked[1][-1]["content"]
    with pytest.raises(draft.CopiedWords):
        draft.write(ASKED.model_copy(update={"part": "lyrics"}), INFO, Model(copied, copied, copied), REFERENCE)


def test_every_language_of_the_engines_has_a_name() -> None:
    assert {code for info in ENGINES.values() for code in info.languages} <= set(draft.LANGUAGE_NAMES)


@pytest.mark.postgres
def test_a_draft_is_one_job_and_its_answer_is_the_song(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(draft, "ask_the_writer", Model(json.dumps(ANSWER)))
    asked = draft.start(ASKED)
    assert draft.start(ASKED).id == asked.id and draft.get(asked.id).state == "waiting"
    assert studio.work_all() == 1
    done = draft.get(asked.id)
    assert done.state == "ready" and done.draft is not None and done.draft.title == "Mill Road"


@pytest.mark.postgres
def test_a_draft_that_cannot_be_written_says_so(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(draft, "ask_the_writer", Model("no", "no"))
    asked = draft.start(ASKED)
    studio.work_all()
    failed = draft.get(asked.id)
    assert failed.state == "failed" and "didn't write a usable song" in failed.message
    cancelled = draft.start(ASKED.model_copy(update={"form_key": "form-0002"}))
    draft.cancel(cancelled.id)
    assert draft.get(cancelled.id).state == "cancelled" and studio.work_all() == 0


@pytest.mark.postgres
def test_a_draft_that_keeps_copying_is_not_given(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    copied = json.dumps({**ANSWER, "lyrics": "Turn, turn, the wheel goes round"})
    monkeypatch.setattr(draft, "ask_the_writer", Model(copied, copied, copied))
    asked = draft.start(ASKED, REFERENCE)
    studio.work_all()
    failed = draft.get(asked.id)
    assert failed.state == "failed" and "repeating lines of the recording" in failed.message
