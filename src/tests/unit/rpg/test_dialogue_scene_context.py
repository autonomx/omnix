"""The scene a person answers in (docs/rpg/design/storytelling.md, 6): a conversation goes on from where it is."""
from __future__ import annotations

from app.apps.rpg.rules.dialogue.scene import part_of_day, scene_context

STATIC, OREN, INES = "npc:static", "npc:oren", "npc:ines"


def _simulation(*, tick: int = 20, present: tuple[str, ...] = (STATIC, OREN), minutes: int = 23 * 60) -> dict:
    return {
        "tick": tick,
        "environment": {"absolute_minutes": minutes},
        "world_model": {"npcs": {STATIC: {"name": "Brother Static"}, OREN: {"name": "Oren Pike"},
                                 INES: {"name": "Ines Okoro"}}},
        "present_npc_state": {"present_npc_ids": list(present)},
        "dialogue": {"exchanges": {
            STATIC: [{"player": "Long ago?", "npc": "Before the flood.", "tick": 2},
                     {"player": "Quiet night?", "npc": "The choir's thin tonight.", "tick": 18},
                     {"player": "Look at my licence?", "npc": "Dead frame.", "tick": 19}],
            OREN: [{"player": "Trouble?", "npc": "Not since you came.", "tick": 16},  # before Static was here
                   {"player": "Frames?", "npc": "At the market.", "tick": 17, "present": [OREN, STATIC]}],
            INES: [{"player": "Ships?", "npc": "None tonight.", "tick": 19}],  # not here: not this scene
        }},
    }


def test_the_scene_is_what_was_just_said_here_in_order_and_what_came_before() -> None:
    """What just happened is what happened at this place since the hero came, without the errand told elsewhere
    (real-people.md, 4); results kept before places were recorded are left out. Of all that, only what the speaker was
    there for and missed nothing in (conduct-and-character.md, step 1b)."""
    static = {"witnessed": {"there": [OREN, STATIC]}}
    runtime = {"player_journal": {"entries": [{
        "results": ["You talk with Ines at the docks.", "You arrive at the Undertone.", "Brother Static answers."],
        "happened": [{"place": "location:undertone", "text": "Your errand: find the courier."},
                     {"place": "location:docks", "text": "You talk with Ines at the docks."},
                     {"place": "location:undertone", "text": "You arrive at the Undertone.", **static},
                     {"place": "location:undertone", "text": "You take the brass lamp.",
                      "witnessed": {"there": [OREN, STATIC], "missed": [STATIC]}},
                     {"place": "location:undertone", "text": "Brother Static answers.", **static}]}]}}
    scene = scene_context({**_simulation(), "player_state": {"location_id": "location:undertone"}}, runtime, STATIC)
    assert scene["this_scene"] == [
        {"to": "Oren Pike", "hero_said": "Frames?", "answer": "At the market."},
        {"to": "them", "hero_said": "Quiet night?", "answer": "The choir's thin tonight."},
        {"to": "them", "hero_said": "Look at my licence?", "answer": "Dead frame."},
    ]
    assert scene["earlier_with_them"] == [{"hero": "Long ago?", "they": "Before the flood."}]
    assert scene["just_happened"] == ["Brother Static answers."]  # the lamp is left out, and nothing older moves up
    runtime["player_journal"]["entries"][0]["happened"].pop(3)
    seen = scene_context({**_simulation(), "player_state": {"location_id": "location:undertone"}}, runtime, STATIC)
    assert seen["just_happened"] == ["You arrive at the Undertone.", "Brother Static answers."]
    assert scene["mood"] == "late night; the talk with them is under way"
    # Whoever else the same call writes for: only what they were both there for.
    assert [row["answer"] for row in scene_context(_simulation(), runtime, STATIC, OREN)["this_scene"]] == [
        "At the market."]


def test_what_broke_in_on_the_scene_is_still_known_after_a_few_small_acts() -> None:
    """A runner shouted of a stopped wagon beside a captain; three turns later the captain had never heard of it (the
    Hollowmere playtest). One who was not there, or stands elsewhere, is not told."""
    here, runner = "location:undertone", "A runner shouts that the oil wagon has been stopped."
    there = {"place": here, "witnessed": {"there": [STATIC]}}
    acts = [{"text": text, **there} for text in ("You spend a point.", "You eat a meal.")]
    runtime = {"player_journal": {"entries": [{"happened": [{"text": runner, **there}, *acts]}]}}
    simulation = {**_simulation(), "player_state": {"location_id": here},
                  "world_facts": {"complication:1": {"value": True, "told": runner}}}
    scene = scene_context(simulation, runtime, STATIC)
    assert scene["just_happened"] == ["You spend a point.", "You eat a meal."]
    assert scene["saw_here_today"] == [runner]
    assert "saw_here_today" not in scene_context(simulation, runtime, OREN)
    elsewhere = {**simulation, "player_state": {"location_id": "location:docks"}}
    assert "saw_here_today" not in scene_context(elsewhere, runtime, STATIC)
    runtime["player_journal"]["entries"][0]["happened"].pop()  # one of the last two turns: told once
    assert "saw_here_today" not in scene_context(simulation, runtime, STATIC)


def test_a_price_that_was_met_is_known_to_be_settled() -> None:
    """A surveyor talked round went on asking for the reason or the four gold: his own last words did (the Hollowmere
    playtest)."""
    now = 23 * 60
    ask = {"ask_id": "ask:1", "npc_id": STATIC, "about": "the pencil sheet", "status": "granted", "met_at": now - 10,
           "met_by": "persuade"}

    def told(speaker: str = STATIC, **over: object) -> list[str]:
        return scene_context({**_simulation(), "npc_asks": {"ask:1": {**ask, **over}}}, {}, speaker).get(
            "they_asked_and_got", [])

    assert told() == ["They asked something of the hero over the pencil sheet. The hero has met it: it is settled."]
    assert told(OREN) == told(status="open") == told(status="closed") == told(met_at=now - 25 * 60) == []


def test_a_first_word_has_no_scene_but_its_mood() -> None:
    simulation = _simulation(tick=60, present=(STATIC,), minutes=9 * 60)
    scene = scene_context(simulation, {}, STATIC)
    assert scene == {"mood": "morning; the talk has not begun",
                     "people_here": [{"name": "Brother Static", "pronouns": "not stated", "now": "awake"}],
                     "earlier_with_them": [{"hero": "Quiet night?", "they": "The choir's thin tonight."},
                                           {"hero": "Look at my licence?", "they": "Dead frame."}]}


def test_the_parts_of_the_day() -> None:
    assert [part_of_day(hour * 60) for hour in (2, 6, 10, 14, 19, 23, 26)] == [
        "deep night", "early morning", "morning", "afternoon", "evening", "late night", "deep night"]
