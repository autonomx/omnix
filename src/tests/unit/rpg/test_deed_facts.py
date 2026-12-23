"""Facts an author hangs on what the hero does to someone outside a quest (docs/rpg/design/delayed-consequences.md, 5):
the closed list of deeds and what is none of them, whom an entry names, and each once in a campaign."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c, facts_book
from app.apps.rpg.genesis.worlds.world_play_sections import (
    PlaySectionsDraft,
    parse_play_sections,
    play_section_findings,
    play_sections_document,
    with_play_sections,
)
from app.apps.rpg.rules import consequences
from app.apps.rpg.rules.deeds import spared
from app.apps.rpg.rules.party.deeds import deeds_in
from app.apps.rpg.rules.word.deeds import deeds as word_deeds

from .test_later_facts import LIORA, QUEST, RHEA, VILLAGE, _days, _document, _fact, _fold, _row, _waiting

LET_GO = c.YieldedSettled(npc_id=RHEA)
TAKEN_IN = [LET_GO, c.EscortChanged(npc_id=RHEA, law_id="law:crown")]
KILLED = c.YieldedSettled(npc_id=RHEA, finished=True)
LOAF = "def:loaf"


def _theft(**more) -> c.ActCommitted:
    return c.ActCommitted(**{"act_id": "act:1", "kind": "theft", "victim_id": RHEA, "outcome": "done", **more})


def _gift(to: str = RHEA, definition: str = LOAF) -> c.ItemRemoved:
    return c.ItemRemoved(item_id="item:7", to_npc=to, definition_id=definition)


def _entry(deed: str, who: str = "", *, name: str = "d", fact: str = "owes") -> dict:
    return {"id": name, "deed": deed, **({"who": who} if who else {}), "sets": [
        {"fact": fact, "value": True, "told": "They will remember it."}]}


def _world(*entries: dict) -> dict:
    document = _document([])
    document["simulation_state"]["world_model"]["deed_facts"] = list(entries)
    return document


def _facts(document: dict, *changes) -> list[str]:
    """The facts the turn's deeds write."""
    made, _ = consequences.turn_facts(document["simulation_state"], list(changes))
    return [change.fact_id for change in made if isinstance(change, c.FactSet)]


ALL = [_entry(deed, name=deed, fact=deed) for deed in ("spared", "killed_yielded", "stole", "gave")]


@pytest.mark.parametrize(("changes", "deeds"), [
    ([LET_GO], ["spared"]),
    (TAKEN_IN, []),  # led off to the law: neither spared nor killed
    ([KILLED], ["killed_yielded"]),
    ([_theft()], ["stole"]),
    ([_theft(kind="pickpocket")], ["stole"]),
    ([_theft(outcome="failed")], []),
    ([_theft(kind="trespass")], []),
    ([_theft(victim_id="")], []),
    ([_theft(victim_id="faction:crown")], []),  # a till is no person
    ([_gift()], ["gave"]),
    ([_gift(to="")], []),  # sold, used, seized
])
def test_the_four_deeds_and_what_is_none_of_them(changes: list, deeds: list[str]) -> None:
    assert _facts(_world(*ALL), *changes) == deeds


def test_whom_it_names_and_anyone_the_first_time_only() -> None:
    assert _facts(_world(_entry("gave", LIORA)), _gift()) == []
    assert _facts(_world(_entry("gave", LIORA)), _gift(), _gift(LIORA)) == ["owes"]
    document = _world(_entry("gave"))
    made, lines = consequences.turn_facts(document["simulation_state"], [_gift(), _gift(LIORA)])
    assert [type(change) for change in made] == [c.DeedCounted, c.FactSet] and lines == ["They will remember it."]
    document = _fold(document, made)
    assert document["simulation_state"]["later_facts"][facts_book.MADE] == ["deed:d"]
    assert _fact(document, "owes")["source"] == "deed:d"
    assert consequences.turn_facts(document["simulation_state"], [_gift(LIORA)]) == ([], [])  # once a campaign


def test_what_a_quest_or_the_person_asked_for_is_no_gift() -> None:
    document = _world(_entry("gave"))
    simulation = document["simulation_state"]
    step = {"id": "bring", "any_of": [{"all_of": [{"give": LOAF, "target": RHEA}, {"talk": LIORA}]}]}
    quest = {"quest_id": QUEST, "status": "active", "steps": [step, {"id": "next", "any_of": []}], "progress": {"stage": 0}}
    simulation["quest_state"] = {"quests": [quest]}
    assert _facts(document, _gift()) == []  # the step's other half may still be to do
    assert _facts(document, _gift(), c.QuestStepCompleted(quest_id=QUEST, stage=1, step_id="bring", branch=0)) == []
    assert _facts(document, _gift(definition="def:ring"),
                  c.QuestStepCompleted(quest_id=QUEST, stage=1, step_id="bring", branch=0)) == ["owes"]  # another thing
    assert _facts(document, _gift(LIORA)) == ["owes"]  # not to whom it asked
    quest["progress"]["stage"] = 1
    assert _facts(document, _gift()) == ["owes"]  # that step is past
    simulation["quest_state"] = {"quests": []}
    simulation["npc_asks"] = {"ask:1": {"ask_id": "ask:1", "npc_id": RHEA, "status": "met", "subject": "fact:x",
                                        "ways": {"favour": {"item": LOAF}}}}
    met = c.AskMet(ask_id="ask:1", way="favour")
    assert _facts(document, _gift(), met) == [] and _facts(document, _gift()) == ["owes"]


def test_a_gift_that_completes_one_step_and_is_what_the_next_asks_for_is_no_gift() -> None:
    document = _world(_entry("gave"))
    regard = {"id": "liked", "any_of": [{"all_of": [{"regard": RHEA, "at_least": 2}]}]}
    bring = {"id": "bring", "any_of": [{"all_of": [{"give": LOAF, "target": RHEA}, {"talk": LIORA}]}]}
    quest = {"quest_id": QUEST, "status": "active", "steps": [regard, bring], "progress": {"stage": 1}}
    document["simulation_state"]["quest_state"] = {"quests": [quest]}
    liked = c.QuestStepCompleted(quest_id=QUEST, stage=1, step_id="liked", branch=0)
    assert _facts(document, _gift(), liked) == []
    quest["status"] = "completed"
    assert _facts(document, _gift(), liked) == ["owes"]  # over: nothing in it asks any more


def test_kit_handed_to_a_companion_counts_only_when_they_are_named() -> None:
    for who, facts in (("", []), (RHEA, ["owes"])):
        document = _world(_entry("gave", who))
        document["simulation_state"]["player_state"]["party_state"] = {"companions": [{"npc_id": RHEA, "name": "Rhea"}]}
        assert _facts(document, _gift()) == facts


def test_its_later_fact_waits_under_the_deeds_own_name() -> None:
    entry = {**_entry("spared", RHEA, name="let_go"), "sets": [
        _row("owes", True, 10, fact="owes", told_at="hero", needs_alive=RHEA, because="You let them go.")]}
    document = _world(entry)
    made, lines = consequences.turn_facts(document["simulation_state"], [LET_GO])
    document = _fold(document, made)
    assert _waiting(document) == ["deed:let_go#owes"] and lines == []
    assert consequences.turn_facts(document["simulation_state"], [LET_GO])[0] == []  # neither row nor deed again
    document, _, lines = _days(document, 10)
    assert _fact(document, "owes")["known"] and lines
    assert _fact(document, "owes")["because"] == "You let them go."


def test_the_word_and_the_party_take_an_arrest_for_no_mercy() -> None:
    simulation = _world()["simulation_state"]
    assert spared([LET_GO]) == {RHEA} and spared(TAKEN_IN) == set() == spared([KILLED])
    assert [deed.kind for deed in deeds_in(simulation, [LET_GO])] == ["spared"]
    assert deeds_in(simulation, TAKEN_IN) == []

    def told(changes: list) -> list[str]:
        seen = {"place": VILLAGE, "day": 0, "minute": 600, "awake": [LIORA]}
        return [row.word["act"] for row in word_deeds(simulation, changes, seen=seen)[0] if isinstance(row, c.WordMade)]

    assert told([LET_GO]) == ["spared"] and told(TAKEN_IN) == []


def test_the_game_master_may_not_write_what_a_deed_writes() -> None:
    simulation = _world(_entry("gave"))["simulation_state"]
    assert consequences.authored_outcome(simulation, "owes") and not consequences.authored_outcome(simulation, "other")


# -- a world's data -------------------------------------------------------------------------------------------------


def _canon(*entries: dict) -> dict:
    return {"entities": {RHEA: {"id": RHEA, "kind": "npc", "name": "Rhea", "location_id": "loc:inn"},
                         "loc:inn": {"id": "loc:inn", "kind": "location", "name": "Inn"}}, "deed_facts": list(entries)}


def test_a_world_keeps_its_deeds_and_says_what_is_wrong_with_them() -> None:
    assert play_sections_document(_canon(_entry("gave", RHEA)))["deed_facts"] == [_entry("gave", RHEA)]
    assert parse_play_sections(_canon(_entry("insulted", RHEA)))[1]
    canon = _canon(_entry("gave", RHEA), _entry("stole", "npc:nobody"))
    found = play_section_findings(canon, location_ids={"loc:inn"}, region_ids=set())
    assert "play_section_repeated_deed_fact:d" in found and "play_section_unknown_person:deed_facts:npc:nobody" in found


def test_a_draft_from_before_the_section_leaves_it_and_an_empty_one_takes_it_away() -> None:
    canon = _canon(_entry("gave", RHEA))
    assert with_play_sections(canon, PlaySectionsDraft())["deed_facts"] == canon["deed_facts"]
    assert "deed_facts" not in with_play_sections(canon, PlaySectionsDraft(deed_facts=()))
