"""People remember the hero (docs/rpg/design/memory.md; owner decisions Q-68 to Q-75): the writer proposes, the rules
decide, the reducer keeps, recall chooses what reaches a line, and the person's card shows it."""
from __future__ import annotations

import copy
from typing import Any

from app.apps.rpg.edge.api.payloads.player_view import _here
from app.apps.rpg.foundation.state.changes import (
    CheckResolved,
    CombatAdvanced,
    CombatEnded,
    ItemRemoved,
    MemoryNoted,
    PurseChanged, QuestStatusChanged,
    QuestStepCompleted,
    RegardChanged,
    SettingsChanged,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import people_memory, settings
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn import dialogue as turn_dialogue
from tests.support.rpg_reading import answered, planned

ORIK, MIRA = "npc:orik", "npc:mira"
DAY = 24 * 60


def _simulation(*, day: int = 1) -> dict[str, Any]:
    return {
        "environment": {"absolute_minutes": (day - 1) * DAY + 600},
        "present_npc_state": {"location_id": "loc:inn", "present_npc_ids": [ORIK, MIRA]},
        "player_state": {"location_id": "loc:inn"},
        "world_model": {
            "npcs": {ORIK: {"name": "Orik Stonewake", "role": "innkeeper", "location_id": "loc:inn",
                            "secrets": ["He buried the smuggler's gold under the cellar"]},
                     MIRA: {"name": "Mira", "role": "cook", "location_id": "loc:inn"}},
            "items": [{"id": "item:lantern-bread", "name": "Lantern Bread"}],
            "knowledge": [{"npc_id": ORIK, "facts": [
                {"fact_id": "fact:road", "text": "The east road floods after rain.", "topics": ["road"]}]}],
        },
        "quest_state": {"quests": [
            {"quest_id": "quest:rats", "title": "Rats in the Cellar", "objective": "Clear the cellar",
             "status": "active", "giver_id": ORIK, "locations": ["loc:inn"]}]},
    }


def _document(**kwargs: Any) -> dict[str, Any]:
    return {"simulation_state": _simulation(**kwargs), "runtime_state": {"state_revision": 7}}


def _memory(subject: str, text: str, *, kind: str = "confided", importance: int = 2, day: int = 1, keep: int = 50,
            npc: str = ORIK, tag: str = "", status: str = "") -> MemoryNoted:
    return MemoryNoted(npc_id=npc, memory_id=f"memory:1:{npc}:{tag or text[:20]}", day=day, kind=kind,
                       subject=subject, text=text, importance=importance, keep=keep, status=status)


def _rows(document: dict[str, Any], npc: str = ORIK) -> list[dict[str, Any]]:
    return people_memory.memories_of(document["simulation_state"], npc)


def test_a_day_one_confidence_reaches_the_line_on_day_fifty_when_its_topic_comes_up_and_not_otherwise() -> None:
    document, _ = reduce(_document(), [_memory("fact:road", "The hero said their sister drowned on the east road.",
                                               importance=4)])
    later = copy.deepcopy(document)
    later["simulation_state"]["environment"]["absolute_minutes"] = 49 * DAY + 600  # day 50
    asked = planned(later["simulation_state"], ORIK, "Tell me about the road east")
    assert asked is not None and asked.context()["remembers_of_hero"] == [
        "day 1, 49 days ago: The hero said their sister drowned on the east road."]
    other = planned(later["simulation_state"], ORIK, "Good evening.")
    assert other is not None and "remembers_of_hero" not in other.context()
    assert other.context()["memory_subjects"]["hero"] and "quest:rats" in other.context()["memory_subjects"]


def test_recall_gives_five_on_the_topic_first_then_of_the_hero_and_two_open_promises() -> None:
    changes = [_memory(f"loc:{n}", f"The hero asked about the road, time {n}.", kind="asked", importance=1 + n % 5)
               for n in range(7)]
    changes += [_memory("hero", "The hero gave me a kind word.", kind="did", importance=5)]
    changes += [_memory("quest:rats", "The hero promised to clear my cellar.", kind="promised", status="open"),
                _memory("loc:far", "The hero promised to visit the far town.", kind="promised", status="open"),
                _memory("loc:mill", "The hero promised to see the mill.", kind="promised", status="open")]
    simulation = reduce(_document(), changes)[0]["simulation_state"]
    recalled = people_memory.recall(simulation, ORIK, [f"loc:{n}" for n in range(7)])
    assert len([line for line in recalled if "the road" in line]) == 5 and not any("kind word" in line for line in recalled)
    assert sum("still open)" in line for line in recalled) == 2
    assert not any("cellar" in line for line in recalled)  # the two newest open promises
    small_talk = people_memory.recall(simulation, ORIK, [])
    assert any("kind word" in line for line in small_talk) and not any("the road" in line for line in small_talk)
    # What the hero did to somebody else before their eyes is a memory of the hero (the Hollowmere playtest: a witness
    # to an attack said "I've no quarrel with you that I know of").
    saw = reduce(_document(), [MemoryNoted(
        npc_id=ORIK, memory_id="saw:mira", day=1, kind="saw", event=people_memory.SAW_ATTACK, subject=MIRA,
        text="I saw the hero attack Mira.", importance=4, keep=50, status="")])[0]
    assert any("attack Mira" in line for line in people_memory.recall(saw["simulation_state"], ORIK, []))


def test_a_full_memory_loses_its_least_important_not_its_oldest() -> None:
    changes = [_memory(f"loc:{n}", f"Memory {n}.", kind="did", importance=5 if n == 0 else 1 if n == 20 else 3,
                       tag=str(n)) for n in range(50)]
    document, _ = reduce(_document(), changes)
    assert len(_rows(document)) == 50
    document, _ = reduce(document, [_memory("fact:road", "Memory 50.", kind="asked", importance=3, tag="50")])
    texts = [row["text"] for row in _rows(document)]
    assert len(texts) == 50 and "Memory 20." not in texts and texts[0] == "Memory 0." and texts[-1] == "Memory 50."
    # A new memory less important than all those kept is not added.
    document, _ = reduce(document, [_memory("loc:x", "A trifle.", kind="asked", importance=1, tag="trifle")])
    assert "A trifle." not in [row["text"] for row in _rows(document)]


def test_the_same_kind_and_subject_replaces_the_older_memory() -> None:
    document, _ = reduce(_document(), [_memory("fact:road", "The hero asked about the road.", kind="asked"),
                                       _memory("fact:road", "The hero asked again about the flooded road.", kind="asked")])
    assert [row["text"] for row in _rows(document)] == ["The hero asked again about the flooded road."]


def test_a_lowered_limit_drops_nothing_until_the_person_next_gains_a_memory() -> None:
    changes = [_memory(f"loc:{n}", f"Memory {n}.", kind="did", importance=1 + n % 5, tag=str(n)) for n in range(30)]
    before, _ = reduce(_document(), changes)
    lowered, _ = reduce(before, settings.change(before["simulation_state"], {"memory_per_person": "10"}).changes)
    assert settings.memory_per_person(lowered["simulation_state"]) == 10 and len(_rows(lowered)) == 30
    gained = people_memory.witnessed(lowered["simulation_state"], [RegardChanged(npc_id=ORIK, delta=-20,
                                                                                 reason="attacked")], revision=8)
    assert [change.keep for change in gained] == [10]
    after, _ = reduce(lowered, gained)
    rows = _rows(after)
    assert len(rows) == 10 and rows[-1]["text"] == "The hero attacked me." and min(row["importance"] for row in rows) >= 4
    assert len(_rows(lowered)) == 30  # the turn before it (what Undo restores) still holds all 30


def test_memories_per_person_is_a_setting_any_campaign_may_change_either_way() -> None:
    assert settings.DEFAULTS["memory_per_person"] == "50" and settings.memory_per_person({}) == 50
    hardcore = {"campaign_rules": {"hardcore": True, "settings": {}}}
    assert settings.change(hardcore, {"memory_per_person": "200"}).changes == [
        SettingsChanged(settings={"memory_per_person": "200"})]
    assert not settings.change(hardcore, {"memory_per_person": "10"}).refused
    assert settings.change(hardcore, {"memory_per_person": "7"}).refused  # not one of its choices


def _remembering(line: str, *memories: str) -> str:
    return line + '\nOFFERS: {"offers": []}\nREMEMBERS: {"memories": [' + ", ".join(memories) + "]}"


def test_the_writers_proposals_are_kept_only_when_the_rules_allow_them(monkeypatch) -> None:
    good = '{"kind": "confided", "subject": "fact:road", "text": "The hero said their sister drowned on the road.", "importance": 9}'
    secret = '{"kind": "confided", "subject": "hero", "text": "The hero knows of the smuggler gold buried under the cellar."}'
    elsewhere = '{"kind": "asked", "subject": "loc:nowhere", "text": "The hero asked about the road."}'
    monkeypatch.setattr(turn_dialogue, "_write_line",
                        lambda *args, **kwargs: _remembering('Orik frowns. "The road floods, aye."', good, secret))
    session = _document()
    resolved = answered(session, ORIK, '"My sister drowned on the road east. Tell me about the road."')
    noted = [change for change in resolved.changes if isinstance(change, MemoryNoted)]
    assert resolved.line == "The road floods, aye." and "REMEMBERS" not in resolved.scene
    assert noted == [MemoryNoted(npc_id=ORIK, memory_id="memory:7:npc:orik:said0", day=1, kind="confided",
                                 subject="fact:road", text="The hero said their sister drowned on the road.",
                                 importance=5, keep=50)]
    monkeypatch.setattr(turn_dialogue, "_write_line",
                        lambda *args, **kwargs: _remembering('"The road floods."', elsewhere,
                                                             '{"kind": "boasted", "subject": "hero", "text": "The road."}'))
    resolved = answered(session, ORIK, "Tell me about the road.")
    assert not [change for change in resolved.changes if isinstance(change, MemoryNoted)]
    # Words of a memory that share nothing with what was said are of no exchange of this turn.
    unsaid = '{"kind": "promised", "subject": "hero", "text": "The hero vowed to slay the dragon of the north."}'
    monkeypatch.setattr(turn_dialogue, "_write_line", lambda *args, **kwargs: _remembering('"The road floods."', unsaid))
    resolved = answered(session, ORIK, "Tell me about the road.")
    assert not [change for change in resolved.changes if isinstance(change, MemoryNoted)]


def test_the_remembers_line_is_read_in_any_case_or_without_its_mark_and_never_shown() -> None:
    proposal = '{"kind": "asked", "subject": "hero", "text": "x"}'
    for written in (f'"Aye."\nOFFERS: {{"offers": []}}\nREMEMBERS: {{"memories": [{proposal}]}}',
                    f'"Aye."\nOFFERS: {{"offers": []}}\nRemembers: [{proposal}]',
                    f'"Aye."\nOFFERS: {{"offers": []}}\n{{"memories": [{proposal}]}}'):
        rest, proposed = turn_dialogue._remembers_split(written)
        assert proposed == [{"kind": "asked", "subject": "hero", "text": "x"}]
        assert turn_dialogue._offers_split(rest) == ('"Aye."\n', [])
    assert turn_dialogue._remembers_split('"Aye."') == ('"Aye."', None)
    assert turn_dialogue._spoken('"Aye."\nREMEMB') == '"Aye."\n'


def test_people_remember_what_they_saw_the_hero_do() -> None:
    simulation = _simulation()
    changes = [RegardChanged(npc_id=ORIK, delta=-20, reason="attacked"),
               RegardChanged(npc_id=MIRA, delta=-10, reason="saw_an_attack"),
               ItemRemoved(item_id="item:lantern-bread", to_npc=MIRA),
               RegardChanged(npc_id="npc:nobody", delta=-10, reason="saw_an_attack")]  # no one the world names
    seen = people_memory.witnessed(simulation, changes, revision=3)
    assert [(change.npc_id, change.event, change.subject, change.text, change.importance) for change in seen] == [
        (ORIK, "attacked", "hero", "The hero attacked me.", 5),
        (MIRA, "saw_attack", ORIK, "I saw the hero attack Orik Stonewake.", 4),
        (MIRA, "gift", "hero", "The hero gave me Lantern Bread.", 3)]
    document, _ = reduce({"simulation_state": simulation}, seen)
    assert len(_rows(document, MIRA)) == 2  # the same kind (saw) and subject, but two events: both kept
    # The fight rule ends a fight it won with its last blow (``active`` false), with no CombatEnded of its own.
    fight = {"active": False, "ended_reason": "enemy_side_defeated",
             "participants": {"enemy:wolf": {"side": "enemy", "hp": 0, "name": "Echo Wolf"},
                              "player": {"side": "party", "hp": 9}}}
    won = people_memory.witnessed(simulation, [CombatAdvanced(combat_state=fight)], revision=4)
    assert {change.npc_id for change in won} == {ORIK, MIRA}
    assert won[0].text == "I saw the hero win a fight against the Echo Wolf."
    simulation["player_state"]["party_state"] = {"companions": [
        {"npc_id": MIRA, "name": "Mira"}, {"npc_id": "npc:left", "name": "Left", "waiting_at": "loc:road"}]}
    beside = people_memory.witnessed(simulation, [CombatAdvanced(combat_state=fight)], revision=4)
    assert {change.npc_id: change.text for change in beside if change.event == "won_a_fight"} == {
        ORIK: "I saw the hero win a fight against the Echo Wolf.",
        MIRA: "I fought at the hero's side, and we beat the Echo Wolf."}  # and one left waiting saw nothing
    under_way = {**fight, "active": True, "ended_reason": ""}
    fled = {**fight, "ended_reason": "enemy_fled"}
    for state in (under_way, fled):
        assert not people_memory.witnessed(simulation, [CombatAdvanced(combat_state=state)], revision=4)
    assert people_memory.witnessed(simulation, [CombatAdvanced(combat_state=under_way), CombatEnded(outcome="victory")],
                                   revision=4)


def test_somebody_paid_what_they_asked_remembers_it() -> None:
    """The Hollowmere playtest: a wake-broker paid two silver to read his slate read it, and then told the hero that
    the reading costs two silver."""
    simulation = _simulation()
    simulation["npc_asks"] = {"ask:1": {"ask_id": "ask:1", "npc_id": ORIK, "about": "Have the slate read out."}}
    [paid] = people_memory.witnessed(simulation, [PurseChanged(delta_copper=-20, reason="ask:ask:1")], revision=3)
    assert (paid.npc_id, paid.event, paid.importance) == (ORIK, "paid:ask:1", 3)
    assert paid.text == "The hero paid me the 2 silver I asked for. It was over this: Have the slate read out."


def _persuaded(band: str = "success", about: str = "", npc: str = ORIK) -> CheckResolved:
    return CheckResolved(kind="persuade", target_id=npc, natural=15, band=band, about=about)


def test_a_person_talked_round_remembers_it_and_what_the_hero_was_out_to_do() -> None:
    simulation = _simulation()
    simulation["quest_state"]["quests"][0]["steps"] = [
        {"id": "step-1", "summary": "Get Orik to shut the cellar trade down"},
        {"id": "step-2", "summary": "Find where the smuggler's gold is buried under the cellar"}]

    def kept(*changes: Any) -> list[tuple[str, str, int]]:
        return [(row.npc_id, row.text, row.importance)
                for row in people_memory.witnessed(simulation, list(changes), revision=5)]

    assert kept(_persuaded()) == [(ORIK, "The hero talked me round.", 3)]
    assert kept(_persuaded("cost")) == [(ORIK, "The hero talked me round, though I was loath to be.", 3)]
    first = QuestStepCompleted(quest_id="quest:rats", stage=1, step_id="step-1")
    assert kept(_persuaded(), first) == [
        (ORIK, 'The hero talked me round. I gave them what they came for, and I ask nothing more for it. They were out to: "Get Orik to shut the cellar trade down"', 3)]
    second = QuestStepCompleted(quest_id="quest:rats", stage=2, step_id="step-2")  # it names a secret of his
    given = "The hero talked me round. I gave them what they came for, and I ask nothing more for it."
    assert kept(_persuaded(), second) == [(ORIK, given, 3)]
    simulation["quest_state"]["quests"][0]["steps"][0]["gives"] = ["item:cellar-key"]  # what they handed over is named
    assert "I gave them cellar key, and I ask nothing more for it." in kept(_persuaded(), first)[0][1]
    assert not kept(_persuaded("failure")) and not kept(_persuaded(about="join")) and not kept(_persuaded(npc=""))
    # Two matters are two memories, and the line writer is told of both.
    document: dict[str, Any] = {"simulation_state": simulation}
    for change in (first, None):
        document, _ = reduce(document, people_memory.witnessed(
            document["simulation_state"], [_persuaded(), *([change] if change else [])], revision=5))
    assert len(_rows(document)) == 2
    assert any("cellar trade" in line for line in people_memory.recall(document["simulation_state"], ORIK, ()))


def test_a_quest_of_theirs_done_keeps_the_promise_and_one_failed_breaks_it() -> None:
    document, _ = reduce(_document(), [_memory("quest:rats", "The hero promised to clear my cellar.",
                                               kind="promised", status="open", importance=4)])
    simulation = document["simulation_state"]
    assert any("still open" in line for line in people_memory.recall(simulation, ORIK, []))
    done = people_memory.witnessed(simulation, [QuestStatusChanged(quest_id="quest:rats", status="completed")],
                                   revision=9)
    assert [(change.kind, change.event, change.status) for change in done] == [("saw", "quest_done", ""),
                                                                              ("promised", "", "kept")]
    assert done[0].text == "The hero did Rats in the Cellar for me."
    kept = reduce(document, done)[0]["simulation_state"]
    assert [row["status"] for row in people_memory.memories_of(kept, ORIK) if row["kind"] == "promised"] == ["kept"]
    assert not any("still open" in line for line in people_memory.recall(kept, ORIK, []))
    failed = people_memory.witnessed(simulation, [QuestStatusChanged(quest_id="quest:rats", status="abandoned")],
                                     revision=9)
    assert [(change.kind, change.status) for change in failed] == [("promised", "broken")]


def test_the_persons_card_lists_what_they_remember_newest_first() -> None:
    document, _ = reduce(_document(day=3), [_memory("hero", "The hero gave me a kind word.", kind="did", day=1),
                                            _memory("quest:rats", "The hero promised to clear my cellar.",
                                                    kind="promised", status="open", day=2)])
    here = _here(document["simulation_state"])
    orik = next(row for row in here["talk_to"] if row["id"] == ORIK)
    assert [(row["day"], row["text"], row.get("promise")) for row in orik["remembers"]] == [
        (2, "The hero promised to clear my cellar.", "open"), (1, "The hero gave me a kind word.", None)]
    # A day-1 promise settled on day 3 is still a day-1 memory on the card, below the day-2 one.
    settled, _ = reduce(document, [_memory("hero", "The hero promised to come back.", kind="promised", status="open",
                                           day=1, tag="back"),
                                   _memory("hero", "The hero promised to come back.", kind="promised", status="kept",
                                           day=1, tag="back2")])
    days = [row["day"] for row in next(row for row in _here(settled["simulation_state"])["talk_to"]
                                       if row["id"] == ORIK)["remembers"]]
    assert days == sorted(days, reverse=True)
    assert "remembers" not in next(row for row in here["talk_to"] if row["id"] == MIRA)


def test_a_version_23_campaign_upgrades_with_no_memories() -> None:
    older = {"manifest": {"id": "session:x", "schema_version": 23}, "state": {}, "simulation_state": {},
             "runtime_state": {}}
    assert upcast_campaign_document(older)["simulation_state"]["people_memory"] == {}


def test_only_the_shown_answers_proposals_count_and_none_when_the_plans_own_line_answers(monkeypatch) -> None:
    first = '{"kind": "confided", "subject": "hero", "text": "The hero said their sister drowned."}'
    second = '{"kind": "asked", "subject": "fact:road", "text": "The hero asked about the road east."}'
    answers = iter([_remembering("I buried the smuggler's gold under the cellar.", first),  # a secret: asked again
                    _remembering('"The road floods."', second)])
    monkeypatch.setattr(turn_dialogue, "_write_line", lambda *args, **kwargs: next(answers))
    resolved = answered(_document(), ORIK, "My sister drowned. Tell me about the road east.")
    assert [change.text for change in resolved.changes if isinstance(change, MemoryNoted)] == [
        "The hero asked about the road east."]
    monkeypatch.setattr(turn_dialogue, "_write_line", lambda *args, **kwargs: None)  # the model cannot be reached
    resolved = answered(_document(), ORIK, "My sister drowned. Tell me about the road east.")
    assert not resolved.written_by_model
    assert not [change for change in resolved.changes if isinstance(change, MemoryNoted)]


def test_a_memory_is_of_the_heros_words_not_only_the_speakers() -> None:
    simulation = _simulation()
    about = people_memory.subjects(simulation, ORIK, ["fact:road"])
    proposal = [{"kind": "confided", "subject": "hero", "text": "The hero said the Ashen Hand took their sister."}]
    assert not people_memory.remembered(simulation, ORIK, proposal, about=about, secrets=(), revision=1,
                                        said="Good evening.")
    assert people_memory.remembered(simulation, ORIK, proposal, about=about, secrets=(), revision=1,
                                    said="The Ashen Hand took my sister.")


def test_an_importance_out_of_reach_reads_as_ordinary() -> None:
    about = {"hero": "the hero themself"}
    for importance in (float("inf"), float("nan"), "lots", None, True, 4.9, "5"):
        noted = people_memory.remembered(_simulation(), ORIK, [{"kind": "asked", "subject": "hero", "importance": importance,
                                                                "text": "The hero asked about the road."}],
                                         about=about, secrets=(), revision=1, said="What of the road?")
        assert 1 <= noted[0].importance <= 5
    assert people_memory.read_memories('{"memories": [{"importance": Infinity}]}') == [{"importance": float("inf")}]


def test_the_line_writer_settles_a_promise_it_was_told_is_open_and_no_other() -> None:
    document, _ = reduce(_document(), [_memory("loc:mill", "The hero promised to see the mill.", kind="promised",
                                               status="open", importance=4)])
    later = copy.deepcopy(document)
    later["simulation_state"]["environment"]["absolute_minutes"] = 4 * DAY
    simulation = later["simulation_state"]
    about = people_memory.subjects(simulation, ORIK, [])
    assert "loc:mill" in about  # a promise still open may be settled whatever the line's topics
    assert any("on loc:mill: still open" in line for line in people_memory.recall(simulation, ORIK, []))
    kept = people_memory.remembered(simulation, ORIK, [{"kind": "promised", "subject": "loc:mill", "status": "kept",
                                                        "text": "The hero saw the mill as promised."}],
                                    about=about, secrets=(), revision=5, said="I went to see the mill, as I said.")
    assert [(change.text, change.day, change.importance, change.status) for change in kept] == [
        ("The hero promised to see the mill.", 1, 4, "kept")]
    settled = reduce(later, kept)[0]["simulation_state"]
    assert not any("still open" in line for line in people_memory.recall(settled, ORIK, []))
    # Settling a promise they do not keep open is no memory at all.
    assert not people_memory.remembered(settled, ORIK, [{"kind": "promised", "subject": "loc:mill", "status": "broken",
                                                         "text": "The hero never saw the mill."}],
                                        about={**about, "loc:mill": ""}, secrets=(), revision=6, said="The mill? Never.")


def test_the_remembers_line_never_takes_the_offers_reading_or_the_speakers_words() -> None:
    proposal = '{"kind": "asked", "subject": "hero", "text": "x"}'
    offers = '{"offers": [{"thing": "the pot", "holds": 0}]}'
    before = f'"Aye."\nREMEMBERS: {{"memories": [{proposal}]}}\nOFFERS: {offers}'
    rest, proposed = turn_dialogue._remembers_split(before)
    assert proposed == [{"kind": "asked", "subject": "hero", "text": "x"}]
    assert turn_dialogue._offers_split(rest)[1] == [{"thing": "the pot", "holds": 0}]
    misspelled = f'"Aye."\nOFFERS: {offers}\nREMEMBER: {{"memories": []}}'
    assert turn_dialogue._offers_split(turn_dialogue._remembers_split(misspelled)[0])[1] == [
        {"thing": "the pot", "holds": 0}]
    words = f'"He remembers: [the war] too well."\nOFFERS: {offers}'
    rest, proposed = turn_dialogue._remembers_split(words)
    assert proposed is None and rest == words
    assert turn_dialogue._remembers_split('"Aye."\nREMEMBERS:')[0] == '"Aye."\n'  # its mark alone is never shown


def test_a_held_reply_stands_for_a_plan_whose_topics_name_only_more_subjects() -> None:
    plan = planned(_simulation(), ORIK, "Good evening.")
    assert plan is not None
    from dataclasses import replace

    wider = replace(plan, memory_subjects={**plan.memory_subjects, "loc:inn": "the inn"})
    assert turn_dialogue._held_context(wider) == turn_dialogue._held_context(plan)
    assert wider.context() != plan.context()


def test_the_turns_consequences_see_what_people_saw_on_every_path() -> None:
    from app.apps.rpg.session.turn.consequences import turn_consequences

    document, _ = reduce(_document(), [_memory("quest:rats", "The hero promised to clear my cellar.",
                                               kind="promised", status="open")])
    _, changes, _ = turn_consequences(document, [QuestStatusChanged(quest_id="quest:rats", status="expired")])
    assert [(change.kind, change.status) for change in changes if isinstance(change, MemoryNoted)] == [
        ("promised", "broken")]
