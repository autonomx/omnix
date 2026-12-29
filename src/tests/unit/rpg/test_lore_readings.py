"""What a World Forge world's prose says of its season and of what word goes round (genesis/worlds/lore_readings.py; the
Hollowmere playtest)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.core.seasons import season_on
from app.apps.rpg.genesis.worlds.lore_readings import (
    DRAFTED, WORD_OF_IT, goal_rumour, opening_calendar, opening_evidence, season_spoken_of, told_knowledge, told_routines,
)


def _canon(*texts: str, **more) -> dict:
    return {"entities": {f"e{n}": {"id": f"e{n}", "kind": "place", "name": f"Place {n}", "dossier": {"text": text}}
                         for n, text in enumerate(texts)}, **more}


WINTER = _canon("The winter reserve is thin.", "Winter lamps burn all day.", "The road holds until spring, if winter lets it.",
                "Ice in the winter shafts; no winter so long.", "A wet stair.")


def test_a_world_set_in_winter_opens_in_winter() -> None:
    assert season_spoken_of(WINTER) == "winter"
    assert season_on(0, opening_calendar(WINTER)) == "winter"


def test_its_author_s_opening_day_stands_and_their_seasons_lengths_are_kept() -> None:
    assert opening_calendar({**WINTER, "calendar": {"opening_day": 90}}) == {"opening_day": 90}
    seasons = [{"name": "", "days": days} for days in (10, 10, 10, 10, 10, 50)]
    calendar = opening_calendar({**WINTER, "calendar": {"days_per_year": 100, "seasons": seasons}})
    assert calendar["opening_day"] == 51 and season_on(0, calendar) == "winter"
    endless = [{"name": "", "days": days} for days in (0, 0, 100, 0, 0, 0)]  # a world with no winter opens as before
    assert "opening_day" not in opening_calendar({**WINTER, "calendar": {"days_per_year": 100, "seasons": endless}})


def test_a_world_that_names_a_season_in_passing_opens_as_before() -> None:
    assert opening_calendar(_canon("Winter wheat.", "A market.", "A mill.", "A ford.")) == {}
    assert season_spoken_of(_canon("Winter and summer courts.", "A summer fair.", "A winter fair.")) == ""
    assert season_spoken_of({}) == ""


@pytest.mark.parametrize("goal, told", [
    ("Find her past", "find her past"),
    ("Hold the reserve until the thaw.", "hold the reserve until the thaw"),
    ("Keep the wounded alive on old poultice, and die without anyone learning that he was healed as a boy.",
     "keep the wounded alive on old poultice"),
    ("Keep the copies and the reserve untouched, while deciding whether to reveal an older clause.",
     "keep the copies and the reserve untouched"),
    ("Move the stock of counterfeit marrow through the back inns", ""),
    ("Move the stock of uncharted and counterfeit marrow through the inns, and secure a buyer", ""),
])
def test_word_goes_round_of_a_goal_as_far_as_what_is_kept_quiet(goal, told) -> None:
    assert goal_rumour("Hesk", goal, []) == (f"Hesk is said to be working to {told}." if told else "")


def test_word_never_tells_a_secret() -> None:
    assert goal_rumour("Hesk", "Sell the abbey's silver bell to the river clans",
                       ["He means to sell the abbey's silver bell to the river clans."]) == ""


def test_a_published_worlds_drafted_word_is_told_as_it_is_now_and_an_authors_as_written() -> None:
    def rows(beat_id: str) -> list[dict]:
        return [{"npc_id": "n", "goals": [{"goal_id": "g", "summary": "Smuggle bone", "beats": [
            {"id": beat_id, "rumour": "N is said to be working to smuggle bone.."}]}]}]

    drafted = {DRAFTED: ["routines"]}
    assert told_routines(rows(WORD_OF_IT), {"n": "N"}, {}, drafted)[0]["goals"][0]["beats"] == []
    assert told_routines(rows("mine"), {"n": "N"}, {}, drafted) == rows("mine")
    # published again by its author with the draft as it was, it is still the draft's word; one they changed stands
    assert told_routines(rows(WORD_OF_IT), {"n": "N"}, {}, {})[0]["goals"][0]["beats"] == []
    changed = rows(WORD_OF_IT)
    changed[0]["goals"][0]["beats"][0]["rumour"] = "N buys bones at a good price, they say."
    assert told_routines(changed, {"n": "N"}, {}, {}) == changed


_THREADED = {"entities": {
    **{f"a:{number}": {"id": f"a:{number}", "kind": "character", "name": name}
       for number, name in enumerate(("Odalys Vane", "Brannoch Dall", "Iven Vosk", "Tamsin Reed"), start=1)},
    "a:4": {"id": "a:4", "kind": "character", "name": "Tamsin Reed", "secrets": ["Tamsin poisoned the well at the ford."]},
    "t:1": {"id": "t:1", "kind": "opening_thread", "name": "The Short Cart", "local_actor_ids": ["a:1", "a:2", "a:3"],
            "mission_signature": {"antagonist": "Brannoch Dall's bent tally"},
            "initial_evidence": {
                "clues": ["The crowd mutters.", "Vosk's tally is lower than the manifest.", "Dall's seal lies over a scraped one.",
                          "Vosk's book holds a private cipher.", "Tamsin poisoned the well at the ford."],
                "first_scene": "The players see it.", "primary": "A cart weighs less than Odalys's manifest."}}}}


def test_the_people_where_a_story_opens_know_what_they_saw_of_it() -> None:
    seen = opening_evidence(_THREADED)
    event, crowd = ("A cart weighs less than Odalys's manifest.", False), ("The crowd mutters.", False)
    assert seen == {
        "a:1": [event, crowd],
        "a:2": [("Dall's seal lies over a scraped one.", True), event, crowd],
        "a:3": [("Vosk's tally is lower than the manifest.", False), ("Vosk's book holds a private cipher.", True), event, crowd],
    }


def test_a_published_worlds_drafted_knowledge_gains_what_was_seen_once() -> None:
    drafted, mine = {DRAFTED: ["knowledge"]}, [{"npc_id": "a:1", "facts": [{"fact_id": "x", "text": "Mine."}]}]
    told = told_knowledge(mine, _THREADED, drafted)
    assert [fact["fact_id"] for fact in told[0]["facts"]] == ["x", "1-seen-1", "1-seen-2"]
    assert [row["npc_id"] for row in told] == ["a:1", "a:2", "a:3"]
    assert told[1]["facts"][0]["shares"] == "when_trusted" and told[1]["facts"][0]["trust_needed"] > 0
    assert told_knowledge(told, _THREADED, drafted) == told
    assert told_knowledge(mine, _THREADED, {}) == mine
