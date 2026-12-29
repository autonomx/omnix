"""The quest log the player manages (dynamic-quests.md, 7; Q-19, Q-20): set aside, taken up again, given up, archived."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import QuestArchived, QuestStatusChanged, RegardChanged
from app.apps.rpg.rules.direction import meaningful, protected
from app.apps.rpg.rules.player.requests import accept_quest, manage_quest, status
from app.apps.rpg.rules.quest.limits import MAX_ACTIVE_STORIES

GIVER = "npc:orren"


def _simulation(*quests: dict) -> dict:
    return {"quest_state": {"quests": list(quests)},
            "world_model": {"npcs": {GIVER: {"name": "Orren"}}, "quests": {}}}


def _quest(quest_id: str, status_: str, **extra) -> dict:
    return {"quest_id": quest_id, "title": quest_id.split(":")[-1].title(), "status": status_, "giver_id": GIVER, **extra}


def test_an_active_quest_is_set_aside_and_taken_up_again_with_no_time_and_no_event_of_the_story() -> None:
    aside = manage_quest(_simulation(_quest("quest:a", "active")), "quest:a", "inactive")
    assert not aside.refused and aside.minutes == 0
    assert aside.changes == [QuestStatusChanged(quest_id="quest:a", status="inactive", by_log=True)]
    again = manage_quest(_simulation(_quest("quest:a", "inactive")), "quest:a", "active")
    assert again.changes == [QuestStatusChanged(quest_id="quest:a", status="active", by_log=True)]
    assert not meaningful(again.changes)  # tending the log does not reset the game master's stall count


def test_giving_up_a_quest_costs_its_givers_regard_and_one_of_the_worlds_own_only_ends() -> None:
    given_up = manage_quest(_simulation(_quest("quest:a", "inactive")), "quest:a", "abandon")
    assert given_up.changes[0] == QuestStatusChanged(quest_id="quest:a", status="abandoned", by_log=True, cause="given_up")
    assert isinstance(given_up.changes[1], RegardChanged) and given_up.changes[1].delta == -10
    worlds = manage_quest(_simulation(_quest("quest:a", "active", giver_id="world")), "quest:a", "abandon")
    assert [type(change) for change in worlds.changes] == [QuestStatusChanged]


def test_an_offer_cannot_be_abandoned_and_declining_it_costs_nothing() -> None:
    refused = manage_quest(_simulation(_quest("quest:a", "available")), "quest:a", "abandon")
    assert refused.refused and refused.changes == []


def test_only_an_ended_quest_is_archived_and_restored() -> None:
    assert manage_quest(_simulation(_quest("quest:a", "active")), "quest:a", "archive").refused
    archived = manage_quest(_simulation(_quest("quest:a", "abandoned")), "quest:a", "archive")
    assert archived.changes == [QuestArchived(quest_id="quest:a", archived=True)]
    assert manage_quest(_simulation(_quest("quest:a", "completed", archived=True)), "quest:a", "archive").refused
    restored = manage_quest(_simulation(_quest("quest:a", "completed", archived=True)), "quest:a", "restore")
    assert restored.changes == [QuestArchived(quest_id="quest:a", archived=False)]


def test_only_an_offer_is_taken_on() -> None:
    for status_ in ("held", "inactive", "awaiting_chapter", "abandoned", "expired"):
        assert accept_quest(_simulation(_quest("quest:a", status_)), "quest:a").refused, status_
    assert not accept_quest(_simulation(_quest("quest:a", "available")), "quest:a").refused


def test_a_held_story_is_not_in_the_log_to_manage() -> None:
    assert manage_quest(_simulation(_quest("quest:a", "held")), "quest:a", "abandon").refused


def test_no_more_than_the_limit_of_story_quests_are_under_way() -> None:
    running = [_quest(f"quest:s{n}", "active", story=True) for n in range(MAX_ACTIVE_STORIES)]
    offer = _quest("quest:new", "available", story=True)
    assert accept_quest(_simulation(*running, offer), "quest:new").refused
    aside = _quest("quest:aside", "inactive", story=True)
    assert manage_quest(_simulation(*running, aside), "quest:aside", "active").refused
    # an authored quest is not one of the game master's stories, and one set aside does not count
    assert not accept_quest(_simulation(*running, _quest("quest:authored", "available")), "quest:authored").refused
    assert not accept_quest(_simulation(running[0], aside, offer), "quest:new").refused


def test_a_quest_set_aside_keeps_its_giver_protected_and_is_listed_apart() -> None:
    simulation = _simulation(_quest("quest:a", "inactive"))
    assert GIVER in protected(simulation)
    lines = status(simulation, ("quests",)).lines
    assert "You have no active quest." in lines and "Set aside: A." in lines


def test_whom_a_step_asks_for_is_told_with_where_they_are_now() -> None:
    """The playtest: "Hear from Inspector Nadi Vale", and no answer of the game said where Vale was."""
    simulation = _simulation(_quest("quest:a", "active", locations=["loc:stair"], steps=[
        {"id": "hear", "summary": "Hear from Orren", "conditions": [{"talk": GIVER}]}]))
    simulation["world_model"].update(
        locations={"loc:inn": {"name": "The Inn"}, "loc:stair": {"name": "The Stair"}},
        npcs={GIVER: {"name": "Orren", "location_id": "loc:stair"}})
    simulation["player_state"] = {"location_id": "loc:inn"}
    assert "Orren is at The Stair at this hour." in status(simulation, ("quests",)).lines
    simulation["player_state"]["location_id"] = "loc:stair"
    assert not any("at this hour" in line for line in status(simulation, ("quests",)).lines)


def test_who_has_the_storys_next_act_is_named_to_a_hero_who_knows_them_and_is_elsewhere() -> None:
    """The Hollowmere playtest: the next act was written and waited for its giver to be met, and "what do I do next?"
    was answered with nothing under way."""
    simulation = _simulation(_quest("quest:act", "held", arc={"thread_id": "main-1"}), _quest("quest:side", "held"))
    simulation["world_model"].update(locations={"loc:inn": {"name": "The Inn"}, "loc:stair": {"name": "The Stair"}},
                                     npcs={GIVER: {"name": "Orren", "location_id": "loc:stair"}})
    simulation["player_state"] = {"location_id": "loc:inn"}

    def told() -> list[str]:
        return [line for line in status(simulation, ("quests",)).lines if "may have something for you" in line]

    assert told() == []  # somebody the hero has never heard of is not given away
    simulation["hero_knowledge"] = {"entries": {GIVER: {"kind": "met"}}}
    assert len(told()) == 1 and told()[0].startswith("Orren") and "Act" not in told()[0]
    simulation["present_npc_state"] = {"present_npc_ids": [GIVER]}
    simulation["player_state"]["location_id"] = "loc:stair"
    assert told() == []  # here, they say it themselves


def test_with_no_quest_under_way_the_last_one_finished_is_named() -> None:
    lines = status(_simulation(_quest("quest:a", "completed"), _quest("quest:b", "completed")), ("quests",)).lines
    assert lines == ["You have no active quest.", "The last you finished: B."]
    simulation = _simulation(_quest("quest:a", "completed"), _quest("quest:b", "completed"))
    simulation["quest_state"]["quests"][0]["ended_at_minute"] = 900  # the finale, taken on long before the others
    assert status(simulation, ("quests",)).lines[1] == "The last you finished: A."


def test_asking_how_groups_stand_with_the_hero_tells_their_regard_and_not_what_is_carried() -> None:
    """The playtest: "How do the Litany and the Free Mesh stand with me?" was answered with health and the pack."""
    simulation = {"group_standing": {"g:guild": 25, "g:watch": -30, "g:mill": 3},
                  "world_model": {"groups": {"g:guild": {"name": "The Guild"}, "g:watch": {"name": "The Watch"},
                                             "g:mill": {"name": "The Mill"}}}}
    assert status(simulation, ("standing",)).lines == ["How they regard you: respected: The Guild; wary: The Watch."]
    assert status({"world_model": {}}, ("standing",)).lines == [
        "No group holds you in any special regard, good or bad."]


def test_asking_how_everyone_is_tells_the_party_beside_the_hero_too() -> None:
    simulation = {"world_model": {}, "player_state": {"resources": {"hp": {"current": 90, "max": 100}}, "party_state": {
        "companions": [{"npc_id": "npc:ines", "name": "Ines", "hp": 8, "max_hp": 26, "needs": {"hunger": 90}},
                       {"npc_id": "npc:dace", "name": "Dace", "hp": 9, "max_hp": 9, "waiting_at": "loc:inn"}]}}}
    lines = status(simulation, ("health",)).lines
    assert lines[0].startswith("You have 90 of 100 health")
    assert lines[1:] == ["Ines has 8 of 26 health and is starving."]


def test_a_counting_step_says_how_far_it_has_got() -> None:
    """The playtest: one of two drones beaten, "how is my gig going?" said only "Defeat 2 Scrubber Drones"."""
    from app.apps.rpg.rules.player.requests import status

    def told(beaten: int) -> str:
        quest = {"id": "quest:drones", "title": "Drones", "status": "active", "objective": "Defeat 2 drones",
                 "steps": [{"id": "do", "all_of": [{"defeat": "threat:drone", "count": 2}]}],
                 "progress": {"stage": 0, "counts": {"threat:drone": beaten}}}
        return status({"quest_state": {"quests": [quest]}}, ("quests",)).lines[0]

    assert told(0) == "Active quests: Drones (Defeat 2 drones)."
    assert told(1) == "Active quests: Drones (Defeat 2 drones, 1 of 2 so far)."
