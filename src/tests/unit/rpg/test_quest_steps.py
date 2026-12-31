"""Quests of steps, branches and deadlines (rules/quest/progress.py; docs/rpg/design/quests.md)."""
from __future__ import annotations

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import CheckResolved, CombatAdvanced, DialogueExchanged, ItemRemoved
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.quest.arrival import quest_rewards
from app.apps.rpg.rules.quest.progress import accepted_step, open_steps, quest_progress, taken_on, told_to

RATS = {"quest_id": "quest:rats", "title": "Cellar Rats", "status": "active", "giver_id": "npc:bran",
        "rewards": ["5 silver"], "steps": [
            {"id": "clear", "summary": "Clear the rats", "all_of": [{"defeat": "creature:rat", "count": 2}]},
            {"id": "report", "summary": "Tell Bran", "any_of": [{"talk": "npc:bran"}, {"check": "persuade"}]}]}


def _document(quest: dict, *, minute: int = 600) -> dict:
    return {"manifest": {}, "state": {"quests": [dict(quest)]},
            "simulation_state": {"environment": {"absolute_minutes": minute},
                                 "world_model": {"npcs": {"npc:bran": {"name": "Bran"}}},
                                 "player_state": {"location_id": "loc:inn", "level": 1, "xp": 0},
                                 "quest_state": {"quests": [dict(quest)]}}}


def _won(*foes: str) -> CombatAdvanced:
    return CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated", "participants": {
        f"enemy:{index}": {"side": "enemy", "definition_id": foe, "hp": 0} for index, foe in enumerate(foes)}})


def _advance(document: dict, applied: list) -> tuple[dict, list, list[str]]:
    simulation = document["simulation_state"]
    changes, lines = quest_progress(simulation, applied, lambda quest: quest_rewards(simulation, quest))
    after, _ = reduce(document, changes) if changes else (document, None)
    return after, changes, lines


def _quest(document: dict) -> dict:
    return document["simulation_state"]["quest_state"]["quests"][0]


def test_a_main_quest_that_names_no_experience_keeps_its_worth_as_the_hero_grows() -> None:
    """The Hollowmere playtest: its finale paid a level 18 hero 200 experience, and its chapters 900."""
    from app.apps.rpg.foundation.state.changes import ExperienceGained

    def paid(level: int, **more) -> int:
        document = _document({**RATS, **more})
        document["simulation_state"]["player_state"]["level"] = level
        changes, _ = quest_rewards(document["simulation_state"], {**RATS, **more})
        return next(change.amount for change in changes if isinstance(change, ExperienceGained))

    assert [paid(1, tier="main"), paid(18, tier="main")] == [100, 432]
    assert [paid(1), paid(18)] == [100, 100]  # an errand is an errand at any level
    assert paid(18, tier="finale") == 1728
    assert paid(18, tier="finale", rewards=["150 xp"]) == 150  # what a quest names is what it pays


def test_a_step_written_with_its_own_full_stop_is_told_with_one() -> None:
    """The Vesper-9 playthrough: "Reach the booth before the same sale.. Next: ..."."""
    from app.apps.rpg.rules.wording import stopped

    assert [stopped(said) for said in ("Clear the rats", "Clear the rats.", "Who is it?")] \
        == ["Clear the rats.", "Clear the rats.", "Who is it?"]


def test_a_stage_done_advances_the_quest_and_the_last_completes_it_with_its_rewards() -> None:
    document, _, lines = _advance(_document(RATS), [_won("creature:rat")])
    assert _quest(document)["progress"]["counts"] == {"creature:rat": 1}
    assert lines == ["Cellar Rats: Clear the rats, 1 of 2 so far."]
    document, _, lines = _advance(document, [_won("creature:rat")])
    assert _quest(document)["progress"]["stage"] == 1 and _quest(document)["objective"] == "Tell Bran"
    assert lines == ["Cellar Rats, step done: Clear the rats. Next: Tell Bran."]
    document, changes, lines = _advance(document, [CheckResolved(kind="persuade", natural=15, band="success")])
    assert _quest(document)["status"] == "completed" and _quest(document)["progress"]["branches"] == [
        {"stage": 1, "branch": 1}]  # the other way through: a persuading word
    assert any(change.type == "purse_changed" for change in changes) and lines[-1].startswith("Quest complete")


def _asking(quest_id: str) -> dict:
    return {"quest_id": quest_id, "title": quest_id, "status": "active", "steps": [
        {"id": "lie", "summary": "Get in", "all_of": [{"reach": "loc:inn"}, {"check": "deceive"}]},
        {"id": "tell", "summary": "Tell", "all_of": [{"talk": "npc:bran"}]}]}


def test_one_try_does_one_quests_step_the_one_the_line_named_else_the_first_that_asks() -> None:
    document = _document(_asking("quest:a"))
    document["simulation_state"]["quest_state"]["quests"].append(_asking("quest:b"))
    simulation = document["simulation_state"]

    def done(subject: str) -> list[str]:
        tried = CheckResolved(kind="deceive", natural=15, band="success", subject=subject)
        changes, _ = quest_progress(simulation, [tried], lambda quest: ([], ""))
        return [change.quest_id for change in changes if change.type == "quest_step_completed"]

    assert done("") == ["quest:a"] and done("quest:a") == ["quest:a"] and done("quest:b") == ["quest:b"]
    assert done("fact:other") == ["quest:a"]  # what it was about is no quest that asks for it here


def test_a_try_that_must_be_meant_for_the_quest_is_done_by_no_other() -> None:
    """The Hollowmere playtest: hiding from the watch finished the escort of a cart nobody had met."""
    from app.apps.rpg.rules.quest.progress import asked_here

    quest = _asking("quest:a")
    quest["steps"][0]["all_of"][1] = {"check": "sneak", "about": ["Shadow the cart"]}
    simulation = _document(quest)["simulation_state"]

    def done(subject: str) -> bool:
        tried = CheckResolved(kind="sneak", natural=15, band="success", subject=subject)
        changes, _ = quest_progress(simulation, [tried], lambda quest: ([], ""))
        return any(change.type == "quest_step_completed" for change in changes)

    assert done("quest:a") and not done("") and not done("fact:other")
    assert asked_here(simulation) == {"quest:a": ("Get in", ("sneak",))} and asked_here(simulation, unnamed=True) == {}


def test_one_try_does_one_step_of_a_quest_and_says_which_quests_it_was() -> None:
    """The Hollowmere playthrough: one search took the testimonies and, unlooked for, the ledgers after them, and a
    search for one quest was told as the find of another."""
    from app.apps.rpg.rules.quest.progress import check_asked

    first, *rest = _asking("quest:a")["steps"]
    document = _document({**_asking("quest:a"), "steps": [first, {**first, "id": "again", "summary": "Get in deeper"}, *rest]})
    document, _, _ = _advance(document, [CheckResolved(kind="deceive", natural=15, band="success")])
    assert _quest(document)["progress"]["stage"] == 1
    document, _, _ = _advance(document, [CheckResolved(kind="deceive", natural=15, band="success")])
    assert _quest(document)["progress"]["stage"] == 2
    two = _document(_asking("quest:a"))["simulation_state"]
    two["quest_state"]["quests"].append(_asking("quest:b"))
    assert [check_asked(two, "deceive", named) for named in ("", "quest:b", "fact:other")] \
        == ["quest:a: Get in", "quest:b: Get in", "quest:a: Get in"]


def test_a_quests_stored_reward_pays_its_coin_and_experience() -> None:
    # Stories, acts, director and invented quests store {"xp", "currency"}, not a rewards list; before, none of their
    # coin was paid and their xp was the stages' 50 each.
    stored = {**RATS, "rewards": [], "reward": {"xp": 120, "currency": Purse.of_copper(150).model_dump()}}
    document, _, _ = _advance(_document(stored), [_won("creature:rat", "creature:rat")])
    _, changes, lines = _advance(document, [CheckResolved(kind="persuade", natural=15, band="success")])
    assert [change.delta_copper for change in changes if change.type == "purse_changed"] == [150]
    assert "You receive 1 gold, 5 silver." in lines[-1]
    assert sum(change.amount for change in changes if change.type == "experience_gained") == 120


def test_copper_as_coins_counts_ten_copper_a_silver() -> None:
    assert Purse.of_copper(150).model_dump() == {"gold": 1, "silver": 5, "copper": 0}
    assert Purse.of_copper(64).model_dump() == {"gold": 0, "silver": 6, "copper": 4}
    assert all(Purse.of_copper(total).total_copper == total for total in range(0, 1001))


def test_a_deadline_gone_by_fails_the_quest_and_costs_the_givers_trust() -> None:
    timed = {**RATS, "deadline_hours": 24, "accepted_at_minute": 600}
    document, _, _ = _advance(_document(timed, minute=600 + 23 * 60), [DialogueExchanged(npc_id="npc:bran")])
    assert _quest(document)["status"] == "active"
    document, changes, lines = _advance(_document(timed, minute=600 + 24 * 60), [])
    assert _quest(document)["status"] == "failed" and lines == ["Cellar Rats has failed: the time for it ran out."]
    assert [(change.npc_id, change.delta) for change in changes if change.type == "regard_changed"] == [("npc:bran", -10)]


def test_a_stages_hours_no_more_than_the_last_ones_are_its_own_and_come_after_them() -> None:
    """The Hollowmere playtest: stages of 48, 24 and 12 hours. The third, reached in the 21st hour, failed the act on
    the turn it was reached."""
    from app.apps.rpg.rules.quest.due import due_at, due_told, stage_hours, time_given

    steps = [{"deadline_hours": 48}, {}, {"deadline_hours": 12}, {"deadline_hours": 72}]
    assert [stage_hours(steps, stage) for stage in range(5)] == [48, None, 60, 72, None]
    story = {"story": True, "steps": steps, "accepted_at_minute": 600, "progress": {"stage": 2}}
    assert due_at(story) == 600 + 60 * 60
    assert due_told(story, 600 + 11 * 60) == "You have until 22:00 on day 3."
    assert due_told(story, 600 + 50 * 60) == "You have until 22:00 today." and not due_told(story, 600 + 60 * 60)
    assert due_at({**story, "progress": {"stage": 1}}) is None and due_at({"deadline_hours": 5}) is None
    assert time_given({"deadline_hours": 48}) == "You have 2 days for it." and time_given({}) == ""
    assert time_given({"deadline_hours": 1}) == "You have 1 hour for it."


def test_a_quest_with_a_deadline_says_so_when_it_is_taken_and_when_its_log_is_read() -> None:
    from app.apps.rpg.rules.player.requests import accept_quest, status

    offered = _document({**RATS, "status": "available", "deadline_hours": 24}, minute=600)["simulation_state"]
    assert accept_quest(offered, _quest({"simulation_state": offered})["quest_id"]).lines[-1] == "You have 1 day for it."
    taken = _document({**RATS, "deadline_hours": 24, "accepted_at_minute": 600}, minute=660)["simulation_state"]
    assert "Cellar Rats: you have until 10:00 tomorrow." in status(taken, ("quests",)).lines


def _with_dead(quest: dict, *dead: str) -> dict:
    document = _document(quest)
    document["simulation_state"]["world_model"]["npcs"] = {
        npc_id: {"name": name, **({"dead": True} if npc_id in dead else {})}
        for npc_id, name in (("npc:bran", "Bran"), ("npc:mira", "Mira"), ("npc:orik", "Orik"))}
    return document


def test_a_step_only_the_dead_could_help_with_fails_the_quest_and_says_why() -> None:
    """Q-838: another way of the step if there is one, else the quest fails and says why."""
    either = {**RATS, "steps": [{"id": "ask", "summary": "Ask Bran or Mira", "any_of": [
        {"talk": "npc:bran"}, {"all_of": [{"give": "item:key", "target": "npc:mira"}], "told": "Mira nods."}]}]}
    document, _, lines = _advance(_with_dead(either, "npc:bran"), [])
    assert _quest(document)["status"] == "active" and not lines, "Mira can still be asked"
    document, changes, lines = _advance(_with_dead(either, "npc:bran", "npc:mira"), [])
    assert _quest(document)["status"] == "failed"
    assert lines == ["Cellar Rats has failed: Bran and Mira are dead, and it can't be done without any of them."]
    only = {**RATS, "giver_id": "npc:orik", "steps": [{"id": "ask", "summary": "Ask Bran", "all_of": [{"talk": "npc:bran"}]}]}
    document, changes, lines = _advance(_with_dead(only, "npc:bran"), [])
    assert lines == ["Cellar Rats has failed: Bran is dead, and it can't be done without them."]
    assert [(change.npc_id, change.delta) for change in changes if change.type == "regard_changed"] == [("npc:orik", -10)]


def test_what_the_dead_gave_first_counts_and_a_later_step_is_judged_when_it_comes() -> None:
    document, _, lines = _advance(_with_dead(RATS, "npc:bran"), [])
    assert _quest(document)["status"] == "active" and not lines, "the rats come first"
    last = {**RATS, "steps": [{"id": "ask", "summary": "Ask Bran", "all_of": [{"talk": "npc:bran"}]}]}
    document, _, _ = _advance(_with_dead(last, "npc:bran"), [DialogueExchanged(npc_id="npc:bran")])
    assert _quest(document)["status"] == "completed", "said in the turn they died"
    thought = {**RATS, "steps": [{"id": "earn", "summary": "Earn Bran's regard and reach the inn", "all_of": [
        {"regard": "npc:bran", "at_least": 0}, {"reach": "loc:mill"}]}]}
    document, _, _ = _advance(_with_dead(thought, "npc:bran"), [])
    assert _quest(document)["status"] == "active", "what they thought of the hero is settled already"


def test_a_talk_about_something_needs_the_line_to_answer_its_step() -> None:
    """EV-3: a step that asks something particular of someone is done by a line whose reading names it (its address,
    accepted by the plan); talking to them of anything else does not do it, and no word of the line is matched."""
    rumor = {"quest_id": "quest:rumor", "title": "Rumor", "status": "active", "steps": [
        {"id": "ask", "summary": "Ask Bran", "any_of": [{"talk": "npc:bran", "about": ["rumor", "rumour"]}]}]}
    document, _, _ = _advance(_document(rumor), [DialogueExchanged(npc_id="npc:bran", player_line="Which RUMOR is true?")])
    assert _quest(document)["status"] == "active"  # the words alone do nothing
    document, _, _ = _advance(document, [DialogueExchanged(npc_id="npc:bran", step="quest:rumor|ask|1")])
    assert _quest(document)["status"] == "active"  # a way the step does not have
    assert open_steps(document["simulation_state"], "npc:bran") == [("quest:rumor|ask|0", "Ask Bran (done by speaking with them about any of: rumor, rumour)")]
    assert accepted_step(document["simulation_state"], "npc:orik", "quest:rumor|ask|0") == ""  # not Orik's to answer
    document, _, _ = _advance(document, [DialogueExchanged(npc_id="npc:bran", step="quest:rumor|ask|0")])
    assert _quest(document)["status"] == "completed"


def test_a_later_step_tells_the_reader_its_quest_and_what_was_done_before_it() -> None:
    """The Hollowmere playthrough: Odalys was told all that was seen of the cart, and "Tell Odalys what came of it"
    stayed open, since the reader was never told what "it" was."""
    carts = {"quest_id": "quest:carts", "title": "Bread Before the Carts", "status": "active", "steps": [
        {"id": "watch", "summary": "Watch the reserve cart's seal.", "all_of": [{"talk": "npc:orik"}]},
        {"id": "tell", "summary": "Tell Bran what came of it.", "all_of": [{"talk": "npc:bran"}]}]}
    document = _document(carts)
    assert open_steps(document["simulation_state"], "npc:orik") == [
        ("quest:carts|watch|0", "Watch the reserve cart's seal.")]
    document, _, _ = _advance(document, [DialogueExchanged(npc_id="npc:orik")])
    assert open_steps(document["simulation_state"], "npc:bran") == [
        ("quest:carts|tell|0",
         "Tell Bran what came of it. [of Bread Before the Carts, after: Watch the reserve cart's seal.]")]


def test_a_companion_step_is_done_by_one_named_or_by_anyone_in_the_party() -> None:
    """Aurelia's first night ends with a first companion chosen (the playtest: it ended on reaching the guild)."""
    def quest(who: str) -> dict:
        return {"quest_id": "quest:first", "title": "First Night", "status": "active", "steps": [
            {"id": "companion", "summary": "Choose a first companion", "all_of": [{"companion": who}]}]}

    alone = _document(quest("anyone"))
    assert _advance(alone, [])[1] == []
    joined = _document(quest("anyone"))
    joined["simulation_state"]["player_state"]["party_state"] = {"companions": [{"npc_id": "npc:liora"}]}
    assert _quest(_advance(joined, [])[0])["status"] == "completed"
    named = _document(quest("npc:bran"))
    named["simulation_state"]["player_state"]["party_state"] = {"companions": [{"npc_id": "npc:liora"}]}
    assert _advance(named, [])[1] == []  # Liora is not Bran


def test_a_way_taken_tells_what_came_of_it() -> None:
    """The playtest: the finale's choice of the gate's fate ended on "Quest complete" and nothing of the choice."""
    gate = {"quest_id": "quest:gate", "title": "The Gate", "status": "active", "giver_id": "npc:bran", "steps": [
        {"id": "choose", "summary": "Choose the gate's fate", "any_of": [
            {"all_of": [{"talk": "npc:bran", "about": ["close"]}], "told": "The gate is sealed forever."},
            {"all_of": [{"talk": "npc:bran", "about": ["bridge"]}], "told": "The gate becomes a guarded bridge."}]}]}
    document, _, lines = _advance(_document(gate), [DialogueExchanged(npc_id="npc:bran", step="quest:gate|choose|1")])
    assert _quest(document)["status"] == "completed" and _quest(document)["progress"]["branches"] == [
        {"stage": 0, "branch": 1}]
    assert lines[0] == "The gate becomes a guarded bridge." and lines[1].startswith("Quest complete: The Gate.")


def test_a_thing_brought_to_someone_is_brought_when_it_is_handed_to_them() -> None:
    """The Vesper playthrough: "I hand Brother Static the frame" took it from the pack, and the step to bring it to him
    (hold it, and speak with him about it) could never be done again."""
    from app.apps.rpg.rules.quest.progress import given_for_a_quest

    frame = {"quest_id": "quest:frame", "title": "Frame", "status": "active", "giver_id": "npc:bran", "steps": [
        {"id": "back", "summary": "Bring the frame back to Bran",
         "all_of": [{"reach": "loc:inn"}, {"hold": "def:frame"}, {"talk": "npc:bran", "about": ["frame"]}]}]}
    handed = ItemRemoved(item_id="item:1", definition_id="def:frame", to_npc="npc:bran")
    document, _, _ = _advance(_document(frame), [handed.model_copy(update={"to_npc": "npc:orik"})])
    assert _quest(document)["status"] == "active"  # handed to someone else, it is not brought to Bran
    document, _, _ = _advance(document, [handed.model_copy(update={"to_npc": ""})])
    assert _quest(document)["status"] == "active"  # nor used up
    assert given_for_a_quest(document["simulation_state"], [], handed)  # what the quest asked for is no gift
    document, _, _ = _advance(document, [handed])
    assert _quest(document)["status"] == "completed"

    # His help still has to be won where the way says so: a thing pressed on him is not his yes.
    needs = {**frame, "steps": [{**frame["steps"][0], "needs": "information"}]}
    assert _advance(_document(needs), [handed])[1] == []

    # Several are asked for: those handed over and those still carried count together.
    many = {**frame, "steps": [{"id": "back", "summary": "Bring three",
                                "all_of": [{"talk": "npc:bran"}, {"hold": "def:frame", "count": 3}]}]}
    assert _advance(_document(many), [handed.model_copy(update={"quantity": 2})])[1] == []
    assert _quest(_advance(_document(many), [handed.model_copy(update={"quantity": 3})])[0])["status"] == "completed"


def test_give_fact_and_regard_steps_each_complete_a_stage() -> None:
    """dynamic-quests.md, 8: an item handed to someone, a world fact holding a value, a person's regard."""

    errand = {"quest_id": "quest:errand", "title": "Errand", "status": "active", "giver_id": "npc:bran", "steps": [
        {"id": "give", "summary": "Give Bran the key", "all_of": [{"give": "item:key", "target": "npc:bran"}]},
        {"id": "fact", "summary": "Have the gate open", "all_of": [{"fact": "gate:open", "value": True}]},
        {"id": "trust", "summary": "Win Bran over", "all_of": [{"regard": "npc:bran", "at_least": 20}]},
        {"id": "last", "summary": "Go home", "all_of": [{"reach": "loc:home"}]}]}
    document, _, _ = _advance(_document(errand), [ItemRemoved(item_id="item:key")])  # used, not given
    assert (_quest(document).get("progress") or {}).get("stage", 0) == 0
    document, _, _ = _advance(document, [ItemRemoved(item_id="item:key", to_npc="npc:other")])  # to someone else
    assert (_quest(document).get("progress") or {}).get("stage", 0) == 0
    document, _, _ = _advance(document, [ItemRemoved(item_id="item:key", to_npc="npc:bran")])
    assert _quest(document)["progress"]["stage"] == 1

    document["simulation_state"]["world_facts"] = {"gate:open": {"value": False}}
    document, _, _ = _advance(document, [])
    assert _quest(document)["progress"]["stage"] == 1
    document["simulation_state"]["world_facts"] = {"gate:open": {"value": True}}
    document["simulation_state"]["relationship_state"] = {"npc:bran": {"trust": 19}}
    document, _, _ = _advance(document, [])
    assert _quest(document)["progress"]["stage"] == 2  # the gate is open; Bran is not won over yet
    document["simulation_state"]["relationship_state"] = {"npc:bran": {"trust": 20}}
    document, _, _ = _advance(document, [])
    assert _quest(document)["progress"]["stage"] == 3 and _quest(document)["objective"] == "Go home"


def test_the_editor_writes_give_fact_and_regard_conditions_as_the_quest_rule_reads_them() -> None:
    from app.apps.rpg.genesis.worlds.quest_play_fields import quest_canon_fields, quest_play_of
    from app.apps.rpg.genesis.worlds.world_play_sections import QuestPlay

    play = QuestPlay(id="quest:errand", steps=[{"summary": "s", "ways": [{"conditions": [
        {"kind": "give", "subject": "item:key", "target": "npc:bran"},
        {"kind": "fact", "subject": "gate:open", "value": "false"},  # the editor writes a value as text
        {"kind": "regard", "subject": "npc:bran", "at_least": 20}]}]}])
    canon = quest_canon_fields(play)
    assert canon["steps"][0]["all_of"] == [{"give": "item:key", "target": "npc:bran"},
                                          {"fact": "gate:open", "value": False}, {"regard": "npc:bran", "at_least": 20}]
    back = quest_play_of({"id": "quest:errand", **canon})["steps"][0]["ways"][0]["conditions"]
    assert back == [{"kind": "give", "subject": "item:key", "target": "npc:bran"},
                    {"kind": "fact", "subject": "gate:open", "value": False},
                    {"kind": "regard", "subject": "npc:bran", "at_least": 20}]


def test_a_quest_on_offer_is_a_step_its_giver_may_be_answered() -> None:
    """The Vesper playthrough: "I'll find out why the speakers are singing", said to the man who had offered the job,
    was read as talk and took nothing on, for only quests under way had steps a line could answer."""
    choir = {"quest_id": "quest:choir", "title": "Choir", "status": "available", "giver_id": "npc:bran", "steps": [
        {"id": "brief", "summary": "Hear Bran out", "all_of": [{"talk": "npc:bran", "about": ["melody"]}]},
        {"id": "trace", "summary": "Trace it", "all_of": [{"reach": "loc:station"}]}]}
    offered = _document(choir)["simulation_state"]
    [(address, asks)] = open_steps(offered, "npc:bran")
    assert address == "quest:choir|brief|0" and "Choir" in asks and "take on" in asks
    assert open_steps(offered, "npc:orik") == []  # not Orik's offer
    # Read as taking the quest on, it is said to the one who asked; under any other quest, or none, to no one.
    assert told_to(offered, "quest:choir", address) == "npc:bran" and not told_to(offered, "quest:rats", address)
    assert taken_on(offered, "npc:bran", address) == "quest:choir" and taken_on(offered, "npc:orik", address) == ""
    under_way = _document({**choir, "status": "active"})["simulation_state"]
    assert taken_on(under_way, "npc:bran", address) == ""  # already theirs: the line answers its step
    # One whose first step is elsewhere is taken on by an address of its own, which is no step of the quest.
    rats = _document({**RATS, "status": "available"})["simulation_state"]
    [(address, _)] = open_steps(rats, "npc:bran")
    assert taken_on(rats, "npc:bran", address) == "quest:rats"
    assert accepted_step(_document(RATS)["simulation_state"], "npc:bran", address) == ""


def test_a_look_where_a_quest_asks_for_a_watch_is_that_watch() -> None:
    """"I watch the lockers: who comes and goes", read as a look around, is the check the quest's step names."""
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    quest = {"quest_id": "quest:q", "status": "active", "steps": [
        {"id": "watch", "all_of": [{"reach": "place:street"}, {"check": "notice"}]}]}
    there = _document(quest)
    there["simulation_state"]["player_state"]["location_id"] = "place:street"
    look = PlannedAction(mechanic="look", target_id="", ticks=0, reason="model_reading")
    watched = resolve_turn(look, there, "I watch who comes and goes")
    assert (watched.action_result or {}).get("kind") == "notice"
    elsewhere = _document(quest)
    assert (resolve_turn(look, elsewhere, "I watch who comes and goes").action_result or {}).get("kind") != "notice"


def test_what_a_step_asks_here_is_told_by_a_look_and_to_the_reading() -> None:
    """Vesper 9 playthrough: "I talk the believers down" at the vigil was read as talk with whoever stood by, and a
    look for the vigil said nothing of one, for neither was told what the quest asks at the place."""
    from app.apps.rpg.session.turn.intent import _scene_rows
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolvers import outcome_lines
    from app.apps.rpg.session.turn.scene import scene_view

    quest = {"quest_id": "quest:q", "title": "The Vigil", "status": "active", "steps": [
        {"id": "vigil", "summary": "Keep the vigil safe", "any_of": [
            {"all_of": [{"reach": "place:street"}, {"check": "persuade"}]},
            {"all_of": [{"reach": "place:street"}, {"check": "intimidate"}]}]}]}
    there, elsewhere = _document(quest), _document(quest)
    there["simulation_state"]["player_state"]["location_id"] = "place:street"
    look = PlannedAction(mechanic="look", target_id="", ticks=0, reason="model_reading")
    told = "What the hero is here to do: Keep the vigil safe. The crowd it is about is here, unnamed."
    assert told in outcome_lines(look, there) and told not in outcome_lines(look, elsewhere)

    def row(document):
        return next(row for row in _scene_rows(scene_view(document["simulation_state"])) if row["id"] == "quest:q")

    assert (row(there)["now"], row(there)["checks"]) == ("Keep the vigil safe", ["persuade", "intimidate"])
    assert "now" not in row(elsewhere)


def test_a_search_is_asked_for_only_where_its_step_sent_the_hero() -> None:
    from app.apps.rpg.rules.quest.progress import check_asked

    quest = {"quest_id": "quest:q", "title": "The Painted Sign", "status": "active", "steps": [
        {"id": "look", "all_of": [{"reach": "place:street"}, {"check": "search"}]}]}
    there = _document(quest)
    there["simulation_state"]["player_state"]["location_id"] = "place:street"
    assert check_asked(there["simulation_state"], "search")
    assert not check_asked(there["simulation_state"], "sneak")
    from app.apps.rpg.rules.checks import _consequence

    found = _consequence(there["simulation_state"], "search", "success", "", "", {})[1]
    assert found == ["You find what you came here to look for (The Painted Sign)."]
    # A thing that happens to lie there is said to be something else: "the very thing you came to find" was a gaff.
    there["simulation_state"]["world_items"] = {"by_location": {"place:street": [{"name": "Ferrous Gaff"}]}}
    assert _consequence(there["simulation_state"], "search", "success", "", "", {})[1] == [
        "You find what you came here to look for (The Painted Sign).",
        "Also lying here: Ferrous Gaff."]
    assert not check_asked(_document(quest)["simulation_state"], "search")
    # The step's own words say what was found out, where it has any.
    quest["steps"][0]["summary"] = "Find who painted over the sign."
    there = _document(quest)
    there["simulation_state"]["player_state"]["location_id"] = "place:street"
    assert _consequence(there["simulation_state"], "search", "success", "", "", {})[1] == [
        "You find what you came here to look for (The Painted Sign: Find who painted over the sign)."]
    # So it is in a place that keeps spots, where the search that did the step said "Nothing stands out".
    there["simulation_state"].setdefault("world", {})["locations"] = {
        "place:street": {"spots": [{"id": "spot:shed", "name": "the shed"}]}}
    for band, told in (("success", "You find what you came here to look for (The Painted Sign: Find who painted over the sign)."),
                       ("failure", "You don't find what you came here to look for this time (The Painted Sign: Find who "
                                   "painted over the sign).")):
        assert _consequence(there["simulation_state"], "search", band, "", "", {})[1] == [told]


def test_a_thing_a_quest_hands_over_is_the_one_that_lay_somewhere() -> None:
    """The Hollowmere playtest: the copy-book the carter handed over lay in the yard as well, and was picked up again."""
    from app.apps.rpg.foundation.state.changes import DialogueExchanged, ItemPickedUp

    quest = {"quest_id": "q", "title": "The Waybill", "status": "active", "progress": {}, "steps": [
        {"id": "a", "any_of": [{"all_of": [{"talk": "npc:dray"}], "told": "He hands it over.", "gives": ["i:book"]}]},
        {"id": "b", "all_of": [{"reach": "pit"}]}]}
    lore = {"entries": {"i:book": {"family": "item", "name": "Copy-Book", "play": {"location_id": "yard"}}}}
    book = {"item_id": "i:book", "name": "Copy-Book", "quantity": 1}

    def handed(lying: list, carried: list) -> list[str]:
        simulation = {"player_state": {"location_id": "yard", "inventory_state": {"items": carried}}, "lore_layer": lore,
                      "quest_state": {"quests": [quest]}, "world_items": {"by_location": {"yard": lying}},
                      "world_model": {"items": [{"id": "i:book", "name": "Copy-Book", "type": "quest"}]}}
        changes, _ = quest_progress(simulation, [DialogueExchanged(npc_id="npc:dray", step="q|a|0")], lambda quest: ([], []))
        return [change.type for change in changes if change.type in {"item_added", "item_picked_up"}
                and (not isinstance(change, ItemPickedUp) or change.location_id == "yard")]

    assert handed([book], []) == ["item_picked_up"]
    assert handed([], [book]) == [] == handed([book], [book])
    assert handed([], []) == ["item_added"]


def test_a_failed_try_that_brings_about_the_other_end_ends_the_story_there() -> None:
    """The Hollowmere playtest: "the cups are poured on the ledge while you are kept back" was told, and the act went
    on waiting for the hero to choose the pouring."""
    from app.apps.rpg.foundation.state.changes import CheckResolved, FactClaimed, FactSet
    from app.apps.rpg.rules.quest.progress import quest_progress as advanced

    def way(told: str, condition: dict, fact: str, **more) -> dict:
        return {"told": told, "all_of": [condition], "sets": [{"fact": fact, "value": True}], **more}

    talk_down = way("The lots are stopped.", {"check": "persuade", "target": "npc:hollis"}, "quest:q:stopped",
                    on_failure={"told": "The cups are poured while you are held.",
                                "sets": [{"fact": "quest:q:poured", "value": True}]})
    poured = way("The crate is landed.", {"talk": "npc:maren"}, "quest:q:poured")
    failed = CheckResolved(kind="persuade", target_id="npc:hollis", natural=2, band="failure")

    def ended(*ways: dict, facts: dict | None = None) -> tuple[list, list[str]]:
        quest = {"quest_id": "quest:q", "title": "The Cups", "status": "active", "story": True, "progress": {"stage": 0},
                 "steps": [{"id": "s", "summary": "The lots are at the table", "any_of": list(ways)}]}
        changes, lines = advanced({"quest_state": {"quests": [quest]}, "world_facts": facts or {}}, [failed],
                                  lambda _quest: ([], ""))
        return [change for change in changes if not isinstance(change, (FactSet, FactClaimed))], list(lines)

    changes, lines = ended(poured, talk_down)
    assert (changes[0].type, changes[0].branch, changes[-1].status) == ("quest_step_completed", 0, "completed")
    assert lines[0] == "The cups are poured while you are held." and "The crate is landed." not in lines
    again, _ = ended(poured, talk_down, facts={"quest:q:poured": {"value": True, "known": True}})
    assert again[-1].status == "completed"  # a second failure, of a campaign where the first left the act open
    assert ended({**poured, "gives": ["item:cup"]}, talk_down)[0] == []  # nothing is handed over for a failure
    assert ended({**poured, "sets": [{"fact": "quest:q:other", "value": True}]}, talk_down)[0] == []


def test_a_way_an_earlier_choice_closed_is_offered_nowhere() -> None:
    """The Hollowmere playtest: the log and a card sent the hero across the world to ask Tamsin about the well, and only
    who had taken another way two steps before could have had an answer."""
    from app.apps.rpg.rules.quest.progress import hero_ways
    from app.apps.rpg.rules.quest.story import public_row

    def way(label: str, fact: str, **condition) -> dict:
        return {"label": label, "told": label, "all_of": [{"fact": f"quest:q:{fact}", "value": True}, condition]}

    tamsin, court = way("ask Tamsin", "pitch_heard", talk="npc:tamsin"), way("go to the court", "fork_matched", reach="loc:court")
    step = {"id": "s", "summary": "The pieces meet", "any_of": [tamsin, court]}
    quest = {"quest_id": "q", "title": "The Measure", "status": "active", "story": True, "progress": {"stage": 0}, "steps": [step]}

    def campaign(*held: str, beats: list | None = None) -> dict:
        return {"quest_state": {"quests": [quest]}, "world_facts": {f"quest:q:{fact}": {"value": True} for fact in held},
                "world_model": {"npcs": {"npc:x": {"name": "X"}},
                                "routines": [{"npc_id": "npc:x", "goals": [{"goal_id": "g", "beats": beats or []}]}]}}

    def shown(simulation: dict) -> tuple[list[int], list[str]]:
        return [index for index, _, _ in hero_ways(simulation, step)], (public_row(quest, simulation) or {})["steps"][-1]["ways"]

    assert shown(campaign("fork_matched")) == ([1], ["go to the court"])
    assert shown(campaign("fork_matched", "pitch_heard"))[0] == [0, 1]
    # what somebody working against the hero may still bring about keeps the way open
    assert shown(campaign("fork_matched", beats=[{"id": "b1", "sets": [{"fact": "quest:q:pitch_heard", "value": True}]}]))[0] == [0, 1]
    # nothing left to go on by: neither choice is asked for, and the story goes on
    left = hero_ways(campaign(), step)
    assert [conditions for _, conditions, _ in left] == [[{"talk": "npc:tamsin"}], [{"reach": "loc:court"}]]
    # another quest's fact, or the world's, is waited for
    other = {"id": "s", "any_of": [{"all_of": [{"fact": "quest:other:done", "value": True}, {"talk": "npc:x"}]}]}
    assert hero_ways(campaign(), other)[0][1][0] == {"fact": "quest:other:done", "value": True}


def test_a_way_that_needs_what_only_another_way_handed_over_is_closed() -> None:
    """The Hollowmere playtest: who asked the smith what his order said, and didn't pay for the fork, was still sent to
    strike the fork."""
    from app.apps.rpg.rules.quest.progress import hero_ways

    pay = {"label": "pay for the fork", "told": "a", "gives": ["item:fork"], "all_of": [{"talk": "npc:smith"}]}
    ask = {"label": "ask of the order", "told": "b", "all_of": [{"talk": "npc:smith"}]}
    strike = {"label": "strike it", "told": "c", "all_of": [{"hold": "item:fork"}, {"reach": "loc:ring"}]}
    press = {"label": "press her", "told": "d", "all_of": [{"talk": "npc:sister"}]}
    hand = {"label": "hand it over", "told": "e", "all_of": [{"give": "item:fork", "target": "npc:sister"}]}
    steps = [{"id": "one", "any_of": [pay, ask]}, {"id": "two", "any_of": [strike, press]}, {"id": "three", "any_of": [hand, press]}]

    def open_at(stage: int, branch: int | None, *, lying: bool = False, held: bool = False, given: list | None = None) -> list[int]:
        rows = given or steps
        quest = {"quest_id": "q", "status": "active", "story": True, "steps": rows,
                 "progress": {"stage": 1, "branches": [] if branch is None else [{"stage": 0, "branch": branch}]}}
        simulation = {"quest_state": {"quests": [quest]},
                      "world_items": {"by_location": {"loc:yard": [{"item_id": "item:fork"}] if lying else []}},
                      "player_state": {"inventory_state": {"items": [{"item_id": "item:fork"}] if held else []}}}
        return [index for index, _, _ in hero_ways(simulation, rows[stage])]

    assert (open_at(1, 1), open_at(2, 1)) == ([1], [1])
    assert (open_at(1, 0), open_at(1, 1, lying=True), open_at(1, 1, held=True)) == ([0, 1], [0, 1], [0, 1])
    # a thing no way hands over is found some other way, and what can't be handed over isn't taken as handed
    assert open_at(1, 1, given=[{"id": "one", "any_of": [ask, ask]}, steps[1]]) == [0, 1]
    assert open_at(1, 1, given=[steps[0], {"id": "two", "any_of": [strike, hand]}]) == [0]


def test_handing_over_what_a_way_is_about_is_the_word_it_asks() -> None:
    """The Hollowmere playtest: "take the writ back to Odalys" waited for a word about the writ, and the writ put in her
    hands did nothing but leave the pack."""
    first = {"id": "one", "any_of": [{"told": "a", "gives": ["item:writ"], "all_of": [{"talk": "npc:odalys"}]},
                                     {"told": "b", "all_of": [{"talk": "npc:maren"}]}]}
    back = {"told": "She takes the writ.", "needs": "information", "all_of": [{"talk": "npc:odalys", "about": ["Writ", "tar"]}]}
    keep = {"told": "He keeps it.", "all_of": [{"talk": "npc:maren", "about": ["writ"]}]}

    def ended(*ways: dict, item: str = "item:writ", to: str = "npc:odalys", giver: str = "npc:odalys") -> list[str]:
        quest = {"quest_id": "quest:q", "title": "The Writ", "status": "active", "story": True, "giver_id": giver,
                 "progress": {"stage": 1, "branches": [{"stage": 0, "branch": 0}]},
                 "steps": [first, {"id": "two", "summary": "Say who has it", "any_of": list(ways)}]}
        simulation = {"quest_state": {"quests": [quest]},
                      "world_model": {"items": [{"id": "item:writ", "name": "Vigil Writ"}, {"id": "item:tar", "name": "Tar"}]}}
        return [line for line in quest_progress(simulation, [ItemRemoved(item_id=item, to_npc=to, act="gave")], lambda _quest: ([], ""))[1]
                if line in {"She takes the writ.", "He keeps it."}]

    assert ended(back, keep) == ["She takes the writ."]
    assert ended(back, keep, to="npc:maren") == ["He keeps it."]
    assert ended(back, keep, item="item:tar") == []  # the hero's own tar isn't what the story is about
    assert ended(back, keep, giver="npc:maren") == []  # she asks something in return first
    assert ended(back, {**back, "told": "He keeps it."}) == []  # which of the two isn't said
