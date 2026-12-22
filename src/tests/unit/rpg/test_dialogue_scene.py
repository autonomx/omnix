"""A person answers as one scene (docs/rpg/design/scene-prose.md, 2; storytelling.md, 1 before it): what they do
and what they say as written, every double-quoted part theirs; an answer with no quotes is all words."""
from __future__ import annotations

import pytest

from app.apps.rpg.session.turn.dialogue import _clean, _scene


@pytest.mark.parametrize(("raw", "scene", "words"), [
    ('He tilts the licence toward the lamp. His thumb taps the bar.\n\n"Dead frame. See Oren Pike."',
     'He tilts the licence toward the lamp. His thumb taps the bar.\n\n"Dead frame. See Oren Pike."',
     "Dead frame. See Oren Pike."),
    ('*Brother Static holds the licence up to the light*\n\n"It stutters."',
     'Brother Static holds the licence up to the light\n\n"It stutters."', "It stutters."),
    # What sits between and after the quotes is the scene's now, never dropped.
    ('Brother Static leans in: "Quiet now," he says, "the choir listens." He taps the glass.',
     'Brother Static leans in: "Quiet now," he says, "the choir listens." He taps the glass.',
     "Quiet now, the choir listens."),
    ("Brother Static: Quiet as a dead channel, friend.", '"Quiet as a dead channel, friend."',
     "Quiet as a dead channel, friend."),
    ('"Rooms are five silver."', '"Rooms are five silver."', "Rooms are five silver."),
    ("“Curly quotes,” she says.", "“Curly quotes,” she says.", "Curly quotes"),
    # Curly and straight together; a question, an exclamation and an ellipsis end their parts.
    ('She looks up. “Who sent you?” A pause. "Pike!" Then, softer: "Go on…"',
     'She looks up. “Who sent you?” A pause. "Pike!" Then, softer: "Go on…"', "Who sent you? Pike! Go on…"),
    # Someone else's words inside theirs, in single quotes, stay theirs.
    ("\"He looked at me and said, 'Leave before sunrise.' I haven't seen him since.\"",
     "\"He looked at me and said, 'Leave before sunrise.' I haven't seen him since.\"",
     "He looked at me and said, 'Leave before sunrise.' I haven't seen him since."),
    ('He frowns. "The frame is dead, and Oren', 'He frowns. "The frame is dead, and Oren"',
     "The frame is dead, and Oren"),  # cut off mid-quote: closed
])
def test_an_answer_is_one_scene_and_its_quoted_words(raw: str, scene: str, words: str) -> None:
    assert _scene(_clean(raw, "Brother Static")) == (scene, words)


def test_a_quote_mark_the_model_wrote_is_taken_out_and_never_noted() -> None:
    """The code marks a person's quotes, all theirs: a mark the model wrote never names a speaker."""
    from app.apps.rpg.narration.lore_links import taken_quotes

    taken_quotes()
    cleaned = _clean('He nods. <<npc:oren|"Ask Pike.">>', "Brother Static")
    assert cleaned == 'He nods. "Ask Pike."' and taken_quotes() == ()


def test_the_codes_quote_spans_cover_every_quoted_part_with_its_marks() -> None:
    from app.apps.rpg.narration.lore_links import spoken_spans

    scene = 'He leans in. "Bad frame," he says, "see Pike." He waits.'
    spans = spoken_spans(scene, "npc:static")
    assert [scene[span["start"]:span["end"]] for span in spans] == ['"Bad frame,"', '"see Pike."']
    assert {span["speaker_id"] for span in spans} == {"npc:static"} and spoken_spans(scene, "") == []
    long = '"' + "word " * 200 + '"'
    assert spoken_spans(long, "npc:static") == [{"speaker_id": "npc:static", "start": 0, "end": len(long)}]


def test_markup_is_no_answer() -> None:
    assert _clean('{"line": "hi"}', "Brother Static") == ""


def test_an_answer_cut_off_inside_its_words_closes_its_quote_within_the_scenes_length() -> None:
    from app.apps.rpg.session.turn.dialogue import MAX_SCENE, _scene

    scene, words = _scene('He leans in. "' + "word " * 600)
    assert len(scene) <= MAX_SCENE and scene.endswith('"')
    assert words.startswith("word word")
    # Cut just before a quote opens: nothing is left open, so nothing is closed.
    opened = 'He nods. "Fine." ' + "x" * (MAX_SCENE - 18) + ' "and then'
    scene, _ = _scene(opened)
    assert len(scene) <= MAX_SCENE and scene.count('"') == 2 and scene.endswith("x")


def test_a_talk_turn_is_told_the_last_turns_as_shown_gestures_and_all() -> None:
    """The exchanges keep only the words: the last turns as told (scene-prose.md, 1) let the line use no gesture or
    image again, and a speaker who has not heard the hero's name is not told it there either (Q-128)."""
    from app.apps.rpg.rules.dialogue.plan import DialoguePlan
    from app.apps.rpg.session.turn.dialogue import _scene_as_known

    told = 'Static wipes his thumb down the orange streak on his apron. "Bad frame." Lena looks on.'
    session = {"manifest": {"session_id": "campaign:scene"}, "runtime_state": {"recent_interactions": [
        {"interaction_id": "i1", "visible_response": {"narration": told, "messages": []},
         "witnessed": {"there": ["npc:static"]}}]}}
    plan = DialoguePlan(speaker_id="npc:static", speaker_name="Brother Static")
    scene = _scene_as_known({}, session, plan, {"name": "Lena"})
    assert scene["scene_so_far"] == ['Static wipes his thumb down the orange streak on his apron. "Bad frame." '
                                     "the hero looks on."]
    assert "scene_so_far" not in _scene_as_known({}, {"manifest": {"session_id": "campaign:scene"}}, plan, {})
