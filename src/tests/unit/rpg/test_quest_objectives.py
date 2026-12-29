"""A lore quest's steps, from its own objective words (docs/rpg/design/world-forge.md, 4g; the Hollowmere playtest:
an escort was finished by standing in the town it starts from)."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.genesis.worlds.play_section_generation import generate_play_sections
from app.apps.rpg.genesis.worlds.quest_objectives import objective_texts, quests_as_played

GATE, PIT, HALL = "ent:places:gate", "ent:places:pit", "ent:places:hall"
VOSK, ODA, REN = "ent:actors:vosk", "ent:actors:oda", "ent:actors:ren"


def _person(npc: str, name: str, **more) -> dict:
    return {"id": npc, "kind": "npc", "name": name, "location_id": GATE, **more}


def _canon(quest: dict, **people) -> dict:
    rows = [_person(VOSK, "Iven Toll-Keeper Vosk", **people), _person(ODA, "Odalys Rennick"),
            _person(REN, "Corin Rennick"),
            *({"id": place, "kind": "location", "name": name, "short_summary": "Wet stone."}
              for place, name in ((GATE, "The Lower Gate"), (PIT, "The Heartbeat Pit"), (HALL, "Charter Hall"))),
            {"id": "ent:quests:1", "kind": "quest", "name": "Bread", "locations": [GATE], "giver_id": VOSK, **quest}]
    return {"entities": {row["id"]: row for row in rows}}


def _steps(quest: dict, **people) -> list[dict]:
    [row] = quests_as_played(_canon(quest, **people), {"locations": [GATE, PIT, HALL]})
    return row.get("steps") or []


def _ways(step: dict) -> list[list[dict]]:
    return [way["all_of"] for way in step.get("any_of") or [step]]


def test_a_sentence_that_names_people_is_done_by_speaking_with_one_of_them() -> None:
    text = "Win Vosk's leave, or have Odalys sign for it"
    [step] = _steps({"objectives": {"steps": [text]}})  # its giver among them: nothing is left to tell
    assert step["summary"] == text
    assert _ways(step) == [[{"talk": VOSK, "about": [text]}], [{"talk": ODA, "about": [text]}]]


def test_a_family_name_two_people_share_names_neither_and_a_whole_name_its_one() -> None:
    [shared, _] = _steps({"objectives": {"steps": ["Ask among the Rennick household"]}})
    assert all("talk" not in condition for way in _ways(shared) for condition in way)
    [whole, _] = _steps({"objectives": {"steps": ["Ask Corin Rennick"]}})
    assert _ways(whole) == [[{"talk": REN, "about": ["Ask Corin Rennick"]}]]


def test_a_sentence_that_names_a_place_is_a_try_there_and_the_next_goes_on_there() -> None:
    steps = _steps({"objectives": {"steps": ["Slip past the crew into the Heartbeat Pit", "Count the lamps"]}})
    assert {condition["reach"] for way in _ways(steps[0]) for condition in way if "reach" in condition} == {PIT}
    assert _ways(steps[0])[0] == [  # what it asks comes first, and only a try made for it does it
        {"reach": PIT}, {"check": "sneak", "about": ["Slip past the crew into the Heartbeat Pit"]}]
    assert {way[1]["check"] for way in _ways(steps[0]) if "about" not in way[1]} == {"search", "notice"}
    assert _ways(steps[1]) and _ways(steps[1])[0][0] == {"talk": VOSK, "about": ["Count the lamps"]}


def test_a_quest_ends_with_its_giver_said_once() -> None:
    steps = _steps({"objectives": {"steps": ["Search the Heartbeat Pit"]}})
    assert [step["summary"] for step in steps] == ["Search the Heartbeat Pit",
                                                   "Tell Iven Toll-Keeper Vosk what came of it."]
    told = _steps({"objectives": {"steps": ["Search the Heartbeat Pit", "Bring word to Vosk"]}})
    assert [step["summary"] for step in told] == ["Search the Heartbeat Pit", "Bring word to Vosk"]


def test_a_quest_nobody_gives_ends_with_its_last_try() -> None:
    steps = _steps({"giver_id": "", "objectives": {"steps": ["Search Charter Hall", "Burn the ledger"]}})
    assert [step["summary"] for step in steps] == ["Search Charter Hall", "Burn the ledger"]
    assert _ways(steps[1])[0][0] == {"reach": HALL}


def test_the_editor_can_hold_every_step() -> None:
    quest = {"locations": [GATE, PIT, HALL], "objectives": {"steps": ["Climb down unseen and look about"] * 9}}
    assert len(_steps(quest)) <= 7 and all(len(_ways(step)) <= 8 for step in _steps(quest))
    revision = SimpleNamespace(canon=_canon(quest), topology={"locations": [GATE, PIT, HALL]}, play_sections=None,
                               scenarios=(), adventure_seeds=(), mechanics={}, world_id="w", revision=1)
    [drafted] = generate_play_sections(revision)["quests"]
    assert [step["summary"] for step in drafted["steps"]] == [step["summary"] for step in _steps(quest)]


def test_a_sentence_that_tells_a_secret_is_left_out() -> None:
    secret = "Vosk sold the winter grain to the drowned men below the stair"
    steps = _steps({"objectives": {"steps": [f"Prove that {secret}", "Search the Heartbeat Pit"]}}, hidden_truth=secret)
    assert "winter grain" not in str(steps) and steps[0]["summary"] == "Search the Heartbeat Pit"


def test_an_authors_steps_and_a_quest_without_words_stand_as_they_are() -> None:
    authored = [{"id": "a", "summary": "Go.", "all_of": [{"reach": GATE}]}]
    canon = {"entities": {}, "quests": [{"id": "q", "name": "Q", "steps": authored}]}
    assert quests_as_played(canon)[0]["steps"] == authored
    assert _steps({}) == []


def test_what_a_quest_asks_is_its_steps_else_its_primary() -> None:
    assert objective_texts({"objectives": {"primary": "Win", "steps": ["One", "Two"]}}) == ["One", "Two"]
    assert objective_texts({"objectives": {"primary": "Win"}}) == ["Win"]
    assert objective_texts({"objective": "Win"}) == ["Win"] and objective_texts({}) == []


def test_a_quest_paid_in_money_with_no_sum_pays_one_by_its_steps() -> None:
    def paid(*rewards: str) -> list[str]:
        quest = {"objectives": {"steps": ["Search the Charter Hall", "Ask Odalys"]}, "rewards": list(rewards)}
        [row] = quests_as_played(_canon(quest), {"locations": [GATE, PIT, HALL]})
        return row["rewards"]

    assert paid("Guild scrip for the escort") == ["Guild scrip for the escort", "1 gold, 5 silver"]  # told to Vosk last
    assert paid("A purse of 12 silver") == ["A purse of 12 silver"]
    assert paid("Vosk's trust", "a copper kettle", "No coin at all") == ["Vosk's trust", "a copper kettle", "No coin at all"]


def test_a_place_the_giver_sends_the_hero_to_is_no_talk_with_the_giver() -> None:
    """The Hollowmere playtest: "slip into the Hall for the clause Perrin has found" could be done by telling Perrin."""
    steps = _steps({"objectives": {"steps": ["Slip into Charter Hall for the clause Vosk has found", "Tell Vosk"]}})
    assert all("talk" not in condition for way in _ways(steps[0]) for condition in way)
    both = _steps({"objectives": {"steps": ["Meet Odalys at Charter Hall, as Vosk asked", "Tell Vosk"]}})
    assert [way[0].get("talk") for way in _ways(both[0])][:2] == [ODA, None]


def test_a_way_from_one_place_to_another_starts_at_the_first() -> None:
    """The Hollowmere playtest: "Escort the cart from Ribfall Market to Lamplit Rest" was done by hiding in Lamplit
    Rest, with Ribfall never seen."""
    text = "Escort or shadow the cart along the road from the Lower Gate to Charter Hall"
    steps = _steps({"giver_id": "", "objectives": {"primary": text}})
    assert [step["summary"] for step in steps] == ["Go to The Lower Gate, where it starts.", text]
    assert _ways(steps[0]) == [[{"reach": GATE}]]
    assert {way[0]["reach"] for way in _ways(steps[1])} == {HALL}
    back = _steps({"giver_id": "", "objectives": {"primary": "Keep the toll from the Lower Gate"}})
    assert [step["summary"] for step in back] == ["Keep the toll from the Lower Gate"]


def test_a_choice_that_names_nobody_is_told_to_the_giver() -> None:
    """The Hollowmere playtest: "Decide whether to shut down or ally with the Cutters" was done by a look about."""
    steps = _steps({"objectives": {"steps": ["Decide whether to burn Charter Hall", "Search the Heartbeat Pit"]}})
    assert _ways(steps[0]) == [[{"talk": VOSK, "about": ["Decide whether to burn Charter Hall"]}]]
    last = _steps({"objectives": {"steps": ["Search the Heartbeat Pit", "Choose who hears of it"]}})
    assert len(last) == 2 and _ways(last[1]) == [[{"talk": VOSK, "about": ["Choose who hears of it"]}]]
