"""The quest log the player manages (dynamic-quests.md, 7; Q-19, Q-20): set aside, taken up again, given up, archived."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import QuestArchived, QuestStatusChanged, RegardChanged
from app.apps.rpg.rules.direction import meaningful, protected
from app.apps.rpg.rules.player.requests import MAX_ACTIVE_STORIES, accept_quest, manage_quest, status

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
