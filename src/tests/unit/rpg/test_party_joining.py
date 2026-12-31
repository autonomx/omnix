"""Joining for real (docs/rpg/design/party.md, section 1, build step 1): the recruit ask through the disposition,
the party's own refusals and points, kinds and wages, story recruits, leave reasons and going home, the version 31
upgrade."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state.changes import (
    AskGranted,
    AskMade,
    AskMet,
    CheckResolved,
    CompanionJoined,
    CompanionLeft,
    CompanionPaid,
    CompanionWageMissed,
    ItemRemoved,
    PurseChanged,
    QuestStatusChanged,
    QuestStepCompleted,
    RegardChanged,
)
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.dialogue import asks, disposition
from app.apps.rpg.rules.economy.asked_coin import pay_ask
from app.apps.rpg.rules.party import join as joining
from app.apps.rpg.rules.party.upkeep import party_upkeep
from app.apps.rpg.rules.people_memory import witnessed
from app.apps.rpg.rules.quest.marks import marks_problem
from app.apps.rpg.session.upgrades.party_joining import upgrade_party_joining
from tests.unit.rpg.health_worlds import ill

INES, GUIDE, SELLER, GUARD, KIN = "npc:ines", "npc:guide", "npc:seller", "npc:guard", "npc:kin"
QUEST = "quest:the-road"
DAY = 24 * 60
MEAL = 6  # the world has no meals of its own: the staple meal (rules/pricing.py)


def _profile(**traits: int) -> dict:
    return {"bio": "Grew up on the river road.", "manner": "plain",
            "temperament": {"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3, **traits}}


def _simulation(*, profiles: dict | None = None, trust: dict | None = None, steps: list | None = None,
                level: int = 1, silver: int = 10, members: list | None = None) -> dict:
    profiles = profiles or {}
    people = {
        INES: {"name": "Ines Okoro", "role": "scout", "location_id": "loc:square"},
        GUIDE: {"name": "Dov Hale", "role": "guide", "location_id": "loc:square"},
        SELLER: {"name": "Mara Venn", "role": "baker", "location_id": "loc:square"},
        GUARD: {"name": "Tor Brann", "role": "town guard", "location_id": "loc:square"},
        KIN: {"name": "Lio Venn", "role": "child", "location_id": "loc:square"},
    }
    for npc_id, profile in profiles.items():
        people[npc_id]["profile"] = profile
    return {
        "tick": 10,
        "environment": {"absolute_minutes": 600},
        "player_state": {"location_id": "loc:square", "level": level,
                         "inventory_state": {"currency": {"gold": 0, "silver": silver, "copper": 0}},
                         "party_state": {"companions": list(members or []), "max_size": 3}},
        "present_npc_state": {"location_id": "loc:square", "present_npc_ids": list(people)},
        "relationship_state": {npc_id: {"trust": value} for npc_id, value in (trust or {}).items()},
        "world_model": {
            "npcs": people,
            "locations": {"loc:square": {"name": "Square"}, "loc:mill": {"name": "Mill"}},
            "items": [{"id": "item:lantern", "name": "Lantern"}],
            "offers": {SELLER: [{"offer_id": "offer:bread", "label": "Bread", "price": {"copper": 2}}]},
        },
        "quest_state": {"quests": [{"quest_id": QUEST, "title": "The Road", "status": "active",
                                    "progress": {"stage": 0},
                                    "steps": steps if steps is not None else [
                                        {"id": "go", "summary": "Reach the mill", "all_of": [{"location": "loc:mill"}]}]}]},
    }


def _document(simulation: dict) -> dict:
    return {"manifest": {"id": "session:t"}, "simulation_state": simulation, "runtime_state": {"state_revision": 4},
            "state": {"party": []}}


def _applied(simulation: dict, changes: list) -> dict:
    document, _ = reduce(_document(simulation), changes)
    return document["simulation_state"]


def _check(ask_id: str, band: str = "success") -> CheckResolved:
    return CheckResolved(kind="persuade", target_id=GUIDE, natural=15, total=15, difficulty=13, band=band,
                         ask_id=ask_id)


def _member(npc_id: str, **row) -> dict:
    return {"npc_id": npc_id, "name": npc_id, "role": "scout", "hp": 100, "max_hp": 100, "status": "active",
            "kind": "companion", "wage": 0, "joined_for": "", "joined_at": 0, **row}


# -- the decision -------------------------------------------------------------------------------------------------


def test_a_willing_person_of_little_greed_joins_free_as_a_companion() -> None:
    simulation = _simulation(profiles={INES: _profile(warmth=5, caution=1)})
    outcome = joining.join(simulation, INES, revision=4)
    assert not outcome.refused
    joined = [change for change in outcome.changes if isinstance(change, CompanionJoined)]
    assert [(change.kind, change.wage, change.joined_at, change.limit) for change in joined] == [("companion", 0, 600, 3)]
    party = _applied(simulation, outcome.changes)["player_state"]["party_state"]["companions"]
    assert party[0]["kind"] == "companion" and party[0]["joined_at"] == 600


def test_a_stall_keeper_refuses_with_no_terms_and_a_gift_turns_it_into_an_ask_met_by_their_favour() -> None:
    # Scenario 1: warmth 3, caution 4 (-1), and the stall (-3): -4, a refusal with no card and no check.
    profile = {**_profile(caution=4), "favour_item": "item:lantern"}
    simulation = _simulation(profiles={SELLER: profile})
    refused = joining.join(simulation, SELLER, revision=4)
    assert refused.changes == [] and "won't join" in refused.lines[0] and not refused.refused
    # Days later, the hero's gift (+2): -2, an ask with the favour among its terms.
    given = _applied(simulation, witnessed(simulation, [ItemRemoved(item_id="item:other", to_npc=SELLER)], revision=5))
    asked = joining.join(given, SELLER, revision=6)
    made = [change for change in asked.changes if isinstance(change, AskMade)]
    assert made and made[0].kind == "recruit" and made[0].ways["favour"]["item"] == "item:lantern"
    assert "buy" not in made[0].ways and set(made[0].ways["checks"]) == {"persuade"}
    assert made[0].ways["coin"] == made[0].ways["wage"] == 3 * MEAL
    # Their terms are said whole, in the world's own money: a day's wage, the favour, or being convinced.
    assert asked.lines == ["Mara Venn would come with you for a wage of 1 silver, 8 copper a day, or if you bring them "
                           "Lantern, or if you can convince them."]
    given["world_model"]["currency"] = {"units": [{"id": "credit", "name": "credit", "plural": "credits", "worth": 1}]}
    assert "for a wage of 18 credits a day" in joining.join(given, SELLER, revision=6).lines[0]
    # Bringing the lantern meets it; the party step brings them, free (greed 3).
    opened = _applied(given, asked.changes)
    changes, lines = joining.recruits_met(opened, [ItemRemoved(item_id="item:lantern", to_npc=SELLER)])
    assert changes[:2] == [AskMet(ask_id=made[0].ask_id, way="favour", met_at=600), AskGranted(ask_id=made[0].ask_id)]
    assert [(change.npc_id, change.kind) for change in changes if isinstance(change, CompanionJoined)] == [
        (SELLER, "companion")]
    assert lines == ["Mara Venn joins your party."]


def test_a_willing_greedy_person_asks_a_wage_that_a_harder_check_waives() -> None:
    # Scenario 14: give (willingness 4) with greed 5: the wage, and a persuade check at +2.
    simulation = _simulation(profiles={GUIDE: _profile(warmth=5, caution=1, greed=5)})
    asked = joining.join(simulation, GUIDE, revision=4)
    made = next(change for change in asked.changes if isinstance(change, AskMade))
    plain = disposition.check_difficulty(simulation, GUIDE, joining.recruit_subject(), "persuade")
    assert made.ways["waives"] is True and made.ways["checks"] == {"persuade": plain + 2}
    assert made.ways["wage"] == 5 * MEAL and "wage of 3 silver" in asked.lines[0]
    opened = _applied(simulation, asked.changes)
    # The check aimed at it from the card meets it, and they come free.
    aim = disposition.aim(opened, "persuade", GUIDE, topics=(joining.RECRUIT_SUBJECT,))
    assert aim.ask_id == made.ask_id and aim.difficulty == plain + 2
    changes, _ = joining.recruits_met(opened, [_check(made.ask_id)])
    assert [(change.kind, change.wage) for change in changes if isinstance(change, CompanionJoined)] == [("companion", 0)]
    assert joining.recruits_met(opened, [_check(made.ask_id, band="failure")]) == ([], [])
    # Paid instead: a hireling at the wage.
    paid = pay_ask(opened, made.ask_id)
    assert paid.changes == [PurseChanged(delta_copper=-30, reason=f"ask:{made.ask_id}", counterparty="sink:ask")]
    changes, lines = joining.recruits_met(_applied(opened, paid.changes), paid.changes)
    assert [(change.kind, change.wage) for change in changes if isinstance(change, CompanionJoined)] == [("hireling", 30)]
    assert lines == ["Dov Hale joins your party for a wage."]


def test_on_ask_a_met_check_brings_a_greedy_person_at_a_wage_with_no_second_check() -> None:
    simulation = _simulation(profiles={GUIDE: _profile(greed=5)})  # willingness 0: ask
    asked = joining.join(simulation, GUIDE, revision=4)
    made = next(change for change in asked.changes if isinstance(change, AskMade))
    assert "waives" not in made.ways
    changes, _ = joining.recruits_met(_applied(simulation, asked.changes), [_check(made.ask_id)])
    assert [(change.kind, change.wage) for change in changes if isinstance(change, CompanionJoined)] == [("hireling", 30)]
    assert not any(isinstance(change, AskMade) for change in changes)


def test_the_wage_follows_greed_and_the_level_they_join_at() -> None:
    simulation = _simulation(profiles={GUIDE: _profile(greed=4)}, level=9)  # joins at 8: 4 x (1 + 2) meals
    assert joining.join_level(simulation) == 8
    assert joining.wage(simulation, GUIDE) == 12 * MEAL
    assert joining.wage(_simulation(profiles={GUIDE: _profile(greed=1)}), GUIDE) == MEAL


@pytest.mark.parametrize(("setup", "reason"), [
    ("needed", "a quest of yours still needs them here"),
    ("never", "this is not their road"),
    ("story", "not before you have seen something through for them"),
    ("distrust", "they don't trust you enough"),
    ("attacked", "not after what you did"),
])
def test_the_partys_own_refusals_come_before_willingness(setup: str, reason: str) -> None:
    simulation = _simulation(profiles={INES: _profile(warmth=5, caution=1)})
    if setup == "needed":
        simulation = _simulation(profiles={INES: _profile(warmth=5, caution=1)},
                                 steps=[{"id": "ask", "summary": "Ask Ines", "all_of": [{"talk": INES}]}])
    elif setup in {"never", "story"}:
        simulation["world_model"]["npcs"][INES]["recruitable"] = setup
    elif setup == "distrust":
        simulation["relationship_state"] = {INES: {"trust": -20}}
    else:
        simulation["people_memory"] = {INES: [{"memory_id": "m:1", "event": "attacked", "subject": "hero", "day": 1}]}
    outcome = joining.join(simulation, INES, revision=4)
    assert outcome.changes == [] and reason in outcome.lines[0]


def test_somebody_of_a_story_can_be_asked_once_a_quest_of_theirs_is_done() -> None:
    """World Forge marked nine of ten people "story" and wrote no quest that brings one along: nobody could ever join."""
    simulation = _simulation(profiles={INES: _profile(warmth=5, caution=1)})
    simulation["world_model"]["npcs"][INES]["recruitable"] = "story"
    quest = simulation["quest_state"]["quests"][0]
    quest["giver_id"] = INES
    assert joining.refusal(simulation, INES) == "a_story_first"
    quest["status"] = "completed"
    assert joining.refusal(simulation, INES) == ""
    quest["giver_id"] = GUIDE
    assert joining.refusal(simulation, INES) == "a_story_first"
    simulation["world_model"]["npcs"][INES]["personal_story"] = quest.get("quest_id") or quest.get("id")
    assert joining.refusal(simulation, INES) == ""
    # A quest that brings them along itself is the only way with them, whatever else is done.
    simulation["quest_state"]["quests"].append({"quest_id": "quest:own", "status": "available", "steps": [
        {"id": "s", "summary": "s", "any_of": [{"all_of": [{"talk": INES}], "joins": INES}]}]})
    assert joining.refusal(simulation, INES) == "not_their_road"


def test_giving_a_quest_alone_does_not_keep_them_here() -> None:
    simulation = _simulation(profiles={INES: _profile(warmth=5, caution=1)})
    simulation["quest_state"]["quests"][0]["giver_id"] = INES
    assert joining.refusal(simulation, INES) == ""


def test_a_full_party_refuses_with_no_turn_and_the_reducer_holds_to_the_joins_limit() -> None:
    members = [_member(f"npc:m{n}") for n in range(3)]
    simulation = _simulation(profiles={INES: _profile(warmth=5, caution=1)}, members=members)
    outcome = joining.join(simulation, INES, revision=4)
    assert outcome.refused and outcome.minutes == 0 and "full" in outcome.lines[0]
    with pytest.raises(ChangeRejected):
        reduce(_document(simulation), [CompanionJoined(npc_id=INES, name="Ines", limit=3)])
    document, _ = reduce(_document(simulation), [CompanionJoined(npc_id=INES, name="Ines", limit=4)])
    assert len(document["simulation_state"]["player_state"]["party_state"]["companions"]) == 4


@pytest.mark.parametrize(("role", "tied"), [
    ("town guard", 1), ("captain of the town watch", 1), ("gate sentry", 1), ("prison warden", 1),
    ("gatewarden of the grove", 1), ("one of the town watchmen", 1),
    ("freelance guide and bodyguard", 0), ("innkeeper, watching the common room", 0),
])
def test_only_a_guard_on_duty_is_tied_to_a_post(role: str, tied: int) -> None:
    """Found by the playthrough (2026-12-19): Ines, a guide and bodyguard for hire, was held to be on guard duty."""
    simulation = _simulation()
    simulation["world_model"]["npcs"][GUIDE]["role"] = role
    assert joining.ties(simulation, GUIDE) == tied


def test_ties_cost_three_each_and_at_most_four() -> None:
    simulation = _simulation(profiles={SELLER: {**_profile(), "shields": [KIN]}})
    assert joining.ties(simulation, SELLER) == 2  # the stall, and the household shielded here
    assert joining.recruit_points(simulation, SELLER) == -4
    assert joining.ties(simulation, GUARD) == 1 and joining.recruit_points(simulation, GUARD) == -3


# -- wages --------------------------------------------------------------------------------------------------------


def test_a_three_day_journey_pays_a_hirelings_wage_three_times() -> None:
    simulation = _simulation(members=[_member(GUIDE, kind="hireling", wage=30, joined_at=600)])
    changes, lines = party_upkeep(simulation, before=600, after=600 + 3 * DAY)
    assert [change for change in changes if isinstance(change, CompanionPaid)] == [
        CompanionPaid(npc_id=GUIDE, copper=30, day=day) for day in (1, 2, 3)]
    assert sum(change.delta_copper for change in changes if isinstance(change, PurseChanged)) == -90
    assert len(lines) == 3
    # Their joining day is not paid again.
    assert party_upkeep(simulation, before=600, after=700) == ([], [])


def test_the_warning_tells_an_illness_only_of_one_in_sight() -> None:
    grave = ill(grave_in=-60, now=600)  # a day grave, and one to go
    for waiting_at, told in (("loc:square", True), ("loc:far", False)):
        simulation = _simulation(silver=0, members=[_member(GUIDE, kind="hireling", wage=30, joined_at=600,
                                                            waiting_at=waiting_at, conditions=[grave])])
        lines = party_upkeep(simulation, before=600, after=600 + DAY)[1]
        assert "warns you" in lines[0] and ("gravely ill" in lines[0]) is told


def test_an_unpaid_day_warns_and_the_next_they_leave_and_go_home() -> None:
    simulation = _simulation(silver=0, members=[_member(GUIDE, kind="hireling", wage=30, joined_at=600)])
    changes, lines = party_upkeep(simulation, before=600, after=600 + DAY)
    unpaid = RegardChanged(npc_id=GUIDE, name=GUIDE, delta=-3, reason="unpaid")  # each day unpaid costs bond (2)
    assert changes == [CompanionWageMissed(npc_id=GUIDE, day=1), unpaid] and "warns you" in lines[0]
    warned = _applied(simulation, changes)
    assert warned["player_state"]["party_state"]["companions"][0]["unpaid_days"] == 1
    changes, lines = party_upkeep(warned, before=600 + DAY, after=600 + 2 * DAY)
    assert changes == [CompanionWageMissed(npc_id=GUIDE, day=2), unpaid,
                       CompanionLeft(npc_id=GUIDE, reason="unpaid", home_id="loc:square")]
    assert "leaves your party" in lines[0]
    # A day paid in between clears the count.
    paid = _applied(warned, [CompanionPaid(npc_id=GUIDE, copper=30, day=2)])
    assert paid["player_state"]["party_state"]["companions"][0]["unpaid_days"] == 0


def test_a_missed_wage_is_made_good_by_paying_what_is_owed() -> None:
    # "Rhee, here are the twelve credits I owe you" was answered "You owe no one here", and the next day they left.
    from app.apps.rpg.rules.economy import credit
    from app.apps.rpg.rules.party.upkeep import pay_what_is_owed

    poor = _simulation(silver=0, members=[_member(GUIDE, kind="hireling", wage=30, joined_at=600)])
    assert not credit.owes(poor, GUIDE)
    warned = _applied(poor, party_upkeep(poor, before=600, after=600 + DAY)[0])
    assert credit.owes(warned, GUIDE)
    changes, lines = pay_what_is_owed(warned, GUIDE)
    assert not changes and "haven't that much" in lines[0]
    earned = _applied(warned, [PurseChanged(delta_copper=50, reason="work", counterparty="sink:wages")])
    outcome = credit._repay(earned, GUIDE, 0)
    assert not outcome.refused and "wage you owed" in outcome.lines[0]
    assert sum(change.delta_copper for change in outcome.changes if isinstance(change, PurseChanged)) == -30
    assert not credit.owes(_applied(earned, outcome.changes), GUIDE)


# -- story recruits and leaving -----------------------------------------------------------------------------------


def test_a_way_that_joins_someone_brings_a_story_recruit_who_leaves_when_the_quest_ends_unless_a_friend() -> None:
    steps = [{"id": "free", "summary": "Free Ines", "any_of": [{"all_of": [{"location": "loc:mill"}], "joins": INES}]},
             {"id": "home", "summary": "Go home", "all_of": [{"location": "loc:square"}]}]
    simulation = _simulation(steps=steps)
    assert marks_problem(steps[0], 0, [{"location": "loc:mill"}], people={INES}, items=set()) == ""
    assert "joins" in marks_problem(steps[0], 0, [{"location": "loc:mill"}], people=set(), items=set())
    done = QuestStepCompleted(quest_id=QUEST, stage=1, step_id="free", branch=0)
    changes, _ = joining.join_consequences(simulation, [done])
    assert [(change.npc_id, change.kind, change.joined_for) for change in changes
            if isinstance(change, CompanionJoined)] == [(INES, "companion", QUEST)]
    # a story recruit's join adds +3 to their trust, once (party.md, 2)
    assert [(change.delta, change.reason) for change in changes if isinstance(change, RegardChanged)] == [(3, "joined")]
    joined = _applied(simulation, changes)
    ended = QuestStatusChanged(quest_id=QUEST, status="completed")
    changes, lines = joining.join_consequences(joined, [ended])
    assert changes == [CompanionLeft(npc_id=INES, reason="story_done", home_id="loc:square")]
    joined["relationship_state"] = {INES: {"trust": 40}}
    assert joining.join_consequences(joined, [ended]) == ([], [])


def test_a_dismissed_member_goes_home_to_their_routines_place() -> None:
    simulation = _simulation(members=[_member(INES)])
    simulation["world_model"]["routines"] = [{"npc_id": INES, "schedule": [
        {"from_hour": 0, "to_hour": 24, "location_id": "loc:mill", "activity": "grinding"}]}]
    outcome = joining.leave(simulation, INES)
    assert outcome.changes == [CompanionLeft(npc_id=INES, reason="dismissed", home_id="loc:mill")]


def test_a_met_ask_waits_while_the_party_is_full_and_the_next_ask_brings_them() -> None:
    simulation = _simulation(profiles={GUIDE: _profile(greed=5)})
    asked = joining.join(simulation, GUIDE, revision=4)
    made = next(change for change in asked.changes if isinstance(change, AskMade))
    opened = _applied(simulation, asked.changes)
    full = copy.deepcopy(opened)
    full["player_state"]["party_state"]["companions"] = [_member(f"npc:m{n}") for n in range(3)]
    paid = pay_ask(full, made.ask_id).changes
    changes, lines = joining.recruits_met(_applied(full, paid), paid)
    assert changes == [AskMet(ask_id=made.ask_id, way="coin", met_at=600)] and lines == []
    waiting = _applied(_applied(full, paid), changes)
    waiting["player_state"]["party_state"]["companions"].pop()
    outcome = joining.join(waiting, GUIDE, revision=8)
    assert isinstance(outcome.changes[0], AskGranted)
    assert (outcome.changes[1].kind, outcome.changes[1].wage) == ("hireling", 30)


def test_a_check_aimed_at_a_recruit_ask_meets_it_through_the_asks_step() -> None:
    from app.apps.rpg.rules.dialogue.plan import speaker_topics

    simulation = _simulation(profiles={GUIDE: _profile(greed=5)})
    assert joining.RECRUIT_SUBJECT not in dict(speaker_topics(simulation, GUIDE))
    asked = joining.join(simulation, GUIDE, revision=4)
    made = next(change for change in asked.changes if isinstance(change, AskMade))
    opened = _applied(simulation, asked.changes)
    assert joining.RECRUIT_SUBJECT in dict(speaker_topics(opened, GUIDE))  # the card's check keeps its topic
    check = _check(made.ask_id)
    met, _ = joining.recruits_met(opened, [check])
    assert met[0] == AskMet(ask_id=made.ask_id, way="persuade", met_at=600)
    # The asks' step, later in the turn, finds it granted already and meets nothing twice.
    assert asks.ask_consequences(_applied(opened, met), [check, *met], revision=5) == ([], [])


# -- the upgrade --------------------------------------------------------------------------------------------------


def test_version_31_makes_every_member_a_companion_and_moves_their_trust_to_the_relation_row() -> None:
    simulation = _simulation(members=[{"npc_id": INES, "name": "Ines", "trust": 50},
                                      {"npc_id": GUIDE, "name": "Dov", "trust": 20}], trust={GUIDE: 35})
    upgraded = upgrade_party_joining({"simulation_state": simulation})["simulation_state"]
    rows = upgraded["player_state"]["party_state"]["companions"]
    assert [(row["kind"], row["wage"], row["joined_for"], row["joined_at"], "trust" in row) for row in rows] == [
        ("companion", 0, "", 0, False)] * 2
    assert upgraded["relationship_state"] == {GUIDE: {"trust": 35}, INES: {"trust": 50}}
