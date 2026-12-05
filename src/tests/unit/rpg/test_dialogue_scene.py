"""A person answers as a small scene (docs/rpg/design/storytelling.md, 1): what they do is the narrator's, the
quoted words are theirs, and an answer with no quotes is all words."""
from __future__ import annotations

import pytest

from app.apps.rpg.session.turn.dialogue import _clean, _scene


@pytest.mark.parametrize(("raw", "action", "words"), [
    ('He tilts the licence toward the lamp. His thumb taps the bar.\n\n"Dead frame. See Oren Pike."',
     "He tilts the licence toward the lamp. His thumb taps the bar.", "Dead frame. See Oren Pike."),
    ('*Brother Static holds the licence up to the light*\n\n"It stutters."',
     "Brother Static holds the licence up to the light.", "It stutters."),
    ('Brother Static leans in: "Quiet now," he says, "the choir listens."',
     "Brother Static leans in.", "Quiet now, the choir listens."),
    ("Brother Static: Quiet as a dead channel, friend.", "", "Quiet as a dead channel, friend."),
    ('"Rooms are five silver."', "", "Rooms are five silver."),
    ("“Curly quotes,” she says.", "", "Curly quotes"),
    ('He frowns. "The frame is dead, and Oren', "He frowns.", "The frame is dead, and Oren"),  # cut off mid-quote
])
def test_an_answer_splits_into_what_they_do_and_what_they_say(raw: str, action: str, words: str) -> None:
    assert _scene(_clean(raw, "Brother Static")) == (action, words)


def test_markup_is_no_answer() -> None:
    assert _clean('{"line": "hi"}', "Brother Static") == ""
