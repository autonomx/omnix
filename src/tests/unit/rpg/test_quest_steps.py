"""Quests of steps, branches and deadlines (rules/quest/progress.py; docs/rpg/design/quests.md)."""
from __future__ import annotations

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import CheckResolved, CombatAdvanced, DialogueExchanged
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


def test_a_step_written_with_its_own_full_stop_is_told_with_one() -> None:
    """The Vesper-9 playthrough: "Reach the booth before the same sale.. Next: ..."."""
    from app.apps.rpg.rules.quest.progress import _stop

    assert [_stop(said) for said in ("Clear the rats", "Clear the rats.", "Who is it?")] \
        == ["Clear the rats.", "Clear the rats.", "Who is it?"]


def test_a_stage_done_advances_the_quest_and_the_last_completes_it_with_its_rewards() -> None:
    document, _, lines = _advance(_document(RATS), [_won("creature:rat")])
    assert _quest(document)["progress"]["counts"] == {"creature:rat": 1} and not lines  # one of two
    document, _, lines = _advance(document, [_won("creature:rat")])
    assert _quest(document)["progress"]["stage"] == 1 and _quest(document)["objective"] == "Tell Bran"
    assert lines == ["Cellar Rats: Clear the rats. Next: Tell Bran."]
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
    from app.apps.rpg.foundation.state.changes import ItemRemoved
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
    from app.apps.rpg.foundation.state.changes import ItemRemoved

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
        "Something else, not what you came for. Lying here: Ferrous Gaff."]
    assert not check_asked(_document(quest)["simulation_state"], "search")
