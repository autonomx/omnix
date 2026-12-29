"""What the narrative writer is told of the scene so far and of the moment (docs/rpg/design/scene-prose.md, 1)."""
from __future__ import annotations

from app.apps.rpg.session.scene_telling import (
    creatures_told, fighting_with, moment, people_fought, scene_so_far, told_before, told_why,
)


def _row(interaction_id: str, narration: str = "", messages: tuple[dict[str, str], ...] = ()) -> dict:
    return {"interaction_id": interaction_id, "visible_response": {"narration": narration, "messages": list(messages)}}


def _session(*rows: dict) -> dict:
    return {"manifest": {"session_id": "campaign:telling"}, "runtime_state": {"recent_interactions": list(rows)}}


def test_the_scene_so_far_is_the_last_two_turns_before_this_one_oldest_first() -> None:
    session = _session(
        _row("i1", "You come in from the rain."),
        _row("i2", "Static looks up from the radio.", ({"speaker": "Brother Static", "text": '"Close the door."'},)),
        _row("i3", "You hand him the licence."),
        _row("i4", "This turn's own narration."),
    )
    assert scene_so_far(session, "i4") == [
        'Static looks up from the radio.\nBrother Static: "Close the door."',
        "You hand him the licence.",
    ]
    # A turn not yet in the rows (narrated before it is stored) reads the last two.
    assert scene_so_far(session, "i9") == ["You hand him the licence.", "This turn's own narration."]


def test_a_creature_the_outcome_names_is_told_by_what_it_is_not_by_its_name() -> None:
    simulation = {"campaign_mechanics": {"creatures": {
        "threat:bloom": {"name": "Grey Bloom", "kind": "construct", "tags": ["Eating armour"],
                         "summary": "Escaped repair machines, spread across scrap as a grey frost."},
        "threat:hound": {"name": "Vat Hound", "kind": "beast", "tags": []}}}}
    assert creatures_told(simulation, "You strike the Grey Bloom.") == [{
        "name": "Grey Bloom", "what_it_is": "Escaped repair machines, spread across scrap as a grey frost.",
        "kind": "construct", "traits": ["Eating armour"]}]
    assert creatures_told(simulation, "Two vat hounds circle.") == [{"name": "Vat Hound", "kind": "beast"}]
    assert creatures_told(simulation, "You strike the grey bloomers.") == []


def test_a_person_is_not_told_the_turn_that_told_the_hero_why() -> None:
    told = {**_row("i1", "Bread is dear: you let the barge go."), "told_cause": True}
    session = _session(told, _row("i2", "You sit down."))
    assert scene_so_far(session, "") == ["Bread is dear: you let the barge go.", "You sit down."]
    assert scene_so_far(session, "", to_a_person=True) == ["You sit down."]
    assert told_why(session) and not told_why(session, "i1")  # the narrator is warned while it reads that turn
    assert not told_why(_session(told, _row("i2", "You sit down."), _row("i3", "You rise.")))


def test_an_older_turn_that_told_the_hero_why_is_given_to_nobody_not_even_the_narrator() -> None:
    """The build's review: the narrator is warned of such a turn only while it is among the last two."""
    from app.apps.rpg.session.scene_telling import TOLD_GUISE

    why = {**_row("i1", "Bread is dear: you let the barge go."), "told_cause": True}
    guise = {**_row("i2", "She takes you for Tom."), TOLD_GUISE: True}
    rows = [why, guise, _row("i3", "The stove ticks."), _row("i4", "You sit."), _row("i5", "You rise.")]
    session = _session(*({**row, "narrative_response_id": f"told:{at}"} for at, row in enumerate(rows)))
    assert told_before(session) == ["The stove ticks."] and not told_why(session)


def test_an_answer_told_in_the_scene_is_not_repeated_and_a_speaker_id_reads_as_a_name() -> None:
    scene = 'He leans in. "Your frame," he says, "has gone bad." He taps the glass.'
    session = _session(
        _row("i1", scene, ({"speaker": "Brother Static", "text": "Your frame, has gone bad.", "in_scene": True},)),
        _row("i2", "The door bangs.", ({"speaker": "ent:actors:oren-pike", "text": '"Shut it."'},)),
    )
    assert scene_so_far(session, "") == [scene, 'The door bangs.\nOren pike: "Shut it."']


def test_a_talk_told_without_the_speakers_name_says_whose_words_they_are() -> None:
    """Playtest, Hollowmere: Aubrel's fork and words were given to Ysolde, the other woman there, on the next turn."""
    talk = {"kind": "npc_dialogue", "speaker": "Sister Aubrel Thornwick"}
    unnamed = 'She lifts the fork. "Aubrel is my name."'
    session = _session({**_row("i1", unnamed), **talk}, {**_row("i2", 'Aubrel nods. "Yes."'), **talk})
    assert scene_so_far(session) == [f"[Sister Aubrel Thornwick speaks to the hero]\n{unnamed}", 'Aubrel nods. "Yes."']


def test_who_may_be_quoted_is_who_is_here_and_who_has_spoken() -> None:
    from app.apps.rpg.narration.lore_links import quote_speakers

    simulation = {"present_npc_state": {"present_npc_ids": ["npc:oren"]},
                  "dialogue": {"exchanges": {"npc:mira": {}, "npc:oren": {}}}}
    assert quote_speakers(simulation) == ["npc:mira", "npc:oren"]
    assert quote_speakers({}) == []
    # A party member is quoted only on a turn they reacted (party.md, 8).
    party = {"companions": [{"npc_id": "npc:oren"}, {"npc_id": "npc:mira"}], "reaction": {"npc_id": "npc:mira"}}
    assert quote_speakers({**simulation, "player_state": {"party_state": party}}) == ["npc:mira"]


def test_a_turn_narrated_after_its_commit_that_cannot_be_read_is_left_out() -> None:
    # No narration in the document and none in the (in-memory, empty) response table: nothing to tell.
    session = _session({"interaction_id": "i1"}, _row("i2", "You wait by the stove."))
    assert scene_so_far(session, "i3") == ["You wait by the stove."]
    assert scene_so_far({}, "i1") == []


def test_the_moment_is_the_part_of_the_day_and_whether_the_hero_is_indoors() -> None:
    def simulation(minutes: int, kind: str) -> dict:
        return {"environment": {"absolute_minutes": minutes},
                "player_state": {"location_id": "loc:here"},
                "world_model": {"locations": {"loc:here": {"land": {"kind": kind}}}}}

    def hour_and_roof(told: dict) -> dict:
        return {key: told[key] for key in ("part_of_day", "indoors")}

    assert hour_and_roof(moment(simulation(23 * 60, "building"))) == {"part_of_day": "late night", "indoors": True}
    assert hour_and_roof(moment(simulation(9 * 60, "road"))) == {"part_of_day": "morning", "indoors": False}
    assert hour_and_roof(moment({})) == {"part_of_day": "deep night", "indoors": False}


def test_the_moment_says_the_season_and_the_weather_as_the_rules_read_them(monkeypatch) -> None:
    """The Hollowmere playthrough: told only "afternoon", the narrator put the hero in "the afternoon heat" at -12 C."""
    from dataclasses import replace

    from app.apps.rpg.session import scene_telling

    base = scene_telling.weather.here({})

    def told(**now: object) -> dict:
        monkeypatch.setattr(scene_telling.weather, "here", lambda simulation: replace(base, **now))
        return {key: value for key, value in moment({}).items() if key in {"season", "weather_outside"}}

    assert told(season="winter", sky="clear", strength="heavy", warmth="freezing", ground="deep_snow") == {
        "season": "winter", "weather_outside": "clear, freezing, deep snow on the ground"}
    assert told(season="autumn", sky="rain", strength="heavy", warmth="cold", ground="dry") == {
        "season": "autumn", "weather_outside": "heavy rain, cold"}
    assert told(sky="none") == {}  # under no sky: a closed hall, a station


def test_a_foe_in_the_fight_is_told_by_how_hurt_it_stands() -> None:
    simulation = {"campaign_mechanics": {"creatures": {"threat:warden": {"name": "Lockdown Warden"}}},
                  "combat_state": {"participants": {
                      "a": {"name": "Lockdown Warden", "side": "enemy", "status": "active", "hp": 26, "max_hp": 46},
                      "b": {"name": "Lockdown Warden", "side": "enemy", "status": "defeated", "hp": 0, "max_hp": 46}}}}
    # Which of the two it is, though the other is down: every line of the fight calls it the first.
    assert creatures_told(simulation, "The first Lockdown Warden misses you.") == [
        {"name": "Lockdown Warden", "how_it_stands": "the first: plainly hurt"}]
    del simulation["combat_state"]["participants"]["b"]
    assert creatures_told(simulation, "The Lockdown Warden misses you.") == [
        {"name": "Lockdown Warden", "how_it_stands": "plainly hurt"}]


def test_a_foe_who_is_a_person_is_told_as_one() -> None:
    """The 2026-12-22 playthrough: told only a name, the narrator made one of a toll crew "it" and "the thing"."""
    simulation = {"combat_state": {"participants": {
        "a": {"name": "Osric Wend", "side": "enemy", "kind": "person", "status": "active", "hp": 33, "max_hp": 44},
        "b": {"name": "Lockdown Warden", "side": "enemy", "kind": "creature", "status": "active", "hp": 9, "max_hp": 9},
        "c": {"name": "Marit Hollow", "side": "enemy", "kind": "person", "status": "active", "hp": 9, "max_hp": 9}}}}
    told = people_fought(simulation, "You strike at Osric Wend. The Lockdown Warden misses you.")
    assert [row["name"] for row in told] == ["Osric Wend"] and told[0]["how_they_stand"]


def test_the_writer_is_told_the_weapon_in_hand_and_what_an_ability_used_is() -> None:
    session = {"state": {"ability_state": {"unlocked": ["a:needle", "a:ping"]}, "ability_tree": {"abilities": [
                   {"ability_id": "a:needle", "name": "Needle of Noise", "description": "A burst of static."},
                   {"ability_id": "a:ping", "name": "Ping", "description": "A look for signals."}]}},
               "simulation_state": {"player_state": {
                   "inventory_state": {"items": [{"item_id": "i:gun", "name": "Pocket Revolver"}],
                                       "equipment": {"main_hand": "i:gun"}}}}}
    assert fighting_with(session, "Your Needle of Noise misses the warden.") == {"hero_fights_with": {
        "in_hand": ["Pocket Revolver"], "abilities": [{"name": "Needle of Noise", "what_it_is": "A burst of static."}]}}


def test_the_moment_says_where_the_hero_is_and_what_kind_of_world_it_is() -> None:
    """The 2026-12-22 playthrough: told neither, the narrator put ale rings and tallow in a nightclub of 2099."""
    simulation = {"player_state": {"location_id": "loc:club"}, "world_model": {"locations": {"loc:club": {
        "name": "The Undertone", "description": "A nightclub round a dead pump.\n\nIts owner is a spy."}}}}
    told = moment(simulation, {"genre": "cyberpunk", "tone": "noir"})
    assert told["place"] == {"name": "The Undertone", "what_it_is": "A nightclub round a dead pump."}
    assert told["kind_of_world"] == "cyberpunk, noir"
