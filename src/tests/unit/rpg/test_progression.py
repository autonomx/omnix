"""The hero's progression (rules/player/progression.py; docs/rpg/design/progression.md and ability-trees.md): one
experience curve, points each level, practice that unlocks a rank and a point that buys it."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import PointsSpent
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.player.growth import generic_tree, seat_hero


def _document(*, level: int = 1, xp: int = 0, points: int = 0, path: str = "scout") -> dict:
    tree = generic_tree()
    seated = seat_hero(tree, path_id=path)
    return {"manifest": {}, "simulation_state": {"player_state": {
                "level": level, "xp": xp, "unspent_points": points, "growth": seated["growth"],
                "stats": {"strength": 10, "constitution": 15, "intelligence": 12, "wisdom": 8},
                "resources": {"hp": {"current": 20, "max": 20}, "stamina": {"current": 50, "max": 50},
                              "mana": {"current": 10, "max": 10}},
                "skills": seated["skills"]}},
            "state": {"player": {"stats": {"strength": 10}, "skills": {}}, "ability_tree": tree,
                      "ability_state": seated["ability_state"], "hotbar": seated["hotbar"]}}


def _hero(document: dict) -> dict:
    return document["simulation_state"]["player_state"]


def test_one_curve_levels_the_hero_grows_their_pools_and_gives_two_points_a_level() -> None:
    assert [progression.xp_to_next(level) for level in (1, 2, 3, 4)] == [100, 200, 300, 400]  # 100, 300, 600, 1,000
    document = _document(xp=90, points=1)
    changes, lines = progression.gain(document["simulation_state"], 320)
    reached = changes[-1]
    assert (reached.level, reached.xp, reached.points_gained, reached.unspent_points) == (3, 110, 4, 5)
    # Two levels: health and stamina 5 + con +2 each, mana 5 + the better of int (+1) and wis (-1).
    assert (reached.max_hp_gain, reached.max_stamina_gain, reached.max_mana_gain) == (14, 14, 12)
    assert lines[-1] == progression.growth_hint(_hero(document)) and "5 waiting" in lines[-2]
    after, _ = reduce(document, changes)
    assert _hero(after)["unspent_points"] == 5 and after["state"]["player"]["unspent_points"] == 5  # the sheet too


def test_a_pool_the_hero_does_not_have_does_not_grow() -> None:
    document = _document(xp=90)
    del _hero(document)["resources"]["mana"]
    reached = progression.gain(document["simulation_state"], 20)[0][-1]
    assert (reached.max_hp_gain, reached.max_stamina_gain, reached.max_mana_gain) == (7, 7, 0)


def test_practice_fills_the_bar_and_goes_on_while_the_rank_waits_for_a_point() -> None:
    """Q-44, Q-1049: a full bar earns the next rank, which only a point buys; what overfills it, and what comes after,
    goes into the next bar."""
    document = _document(points=0)
    changes, lines = progression.practice(document["simulation_state"], "stealth", 30)
    assert (changes[0].level, changes[0].xp, changes[0].practiced) == (0, 30, 0) and "30/50" in lines[0]
    document, _ = reduce(document, changes)
    changes, lines = progression.practice(document["simulation_state"], "stealth", 30)
    assert (changes[0].level, changes[0].xp, changes[0].practiced) == (0, 10, 1) and "a point now buys rank 1" in lines[0]
    document, _ = reduce(document, changes)
    changes, lines = progression.practice(document["simulation_state"], "stealth", 30)
    assert (changes[0].xp, changes[0].xp_to_next, changes[0].practiced) == (40, 100, 1) and "40/100" in lines[0]
    document, _ = reduce(document, changes)
    assert _hero(document)["skills"]["stealth"]["level"] == 0  # practice never raises a rank by itself
    refused = progression.spend(document, "skill:stealth")
    assert refused.refused and refused.lines == ["Stealth rank 1 needs a point."]


def _practise(document: dict, amount: int, skill: str = "stealth") -> dict:
    return reduce(document, progression.practice(document["simulation_state"], skill, amount)[0])[0]


def _bar(document: dict, skill: str = "stealth") -> tuple[int, int, int]:
    row = _hero(document)["skills"][skill]
    return row["level"], row["practiced"], row["xp"]


def test_one_award_earns_two_ranks_and_holds_the_next_bar_one_short_of_full() -> None:
    """Scenario 2: 400 practice at rank 1 with 90 of 100 earns ranks 2 and 3, puts 199 toward rank 4 and loses the
    rest; one point, and the next practice of any size earns rank 4."""
    document = _document(level=5, points=1)
    _hero(document)["skills"]["stealth"].update(level=1, practiced=1, xp=90, xp_to_next=100)
    changes, lines = progression.practice(document["simulation_state"], "stealth", 400)
    assert lines == ["Your Stealth practice is full: points now buy ranks 2 and 3."]
    document, _ = reduce(document, changes)
    assert _bar(document) == (1, 3, 199)
    assert progression.practice(document["simulation_state"], "stealth", 30) == ([], [])  # nothing more to add
    document, _ = reduce(document, progression.spend(document, "skill:stealth").changes)
    assert _bar(document) == (2, 3, 199)  # the point touched neither the rank earned nor the bar
    assert _bar(_practise(document, 1)) == (2, 4, 0)


def test_after_retraining_an_earned_rank_waits_for_as_many_points_as_it_takes() -> None:
    """Scenario 3: rank 1 bought, rank 4 earned, 249 of 250; the first point changes nothing, and after the second the
    next practice earns rank 5, after which there is no bar."""
    document = _document(level=5, points=2)
    _hero(document)["skills"]["stealth"].update(level=1, practiced=4, xp=249, xp_to_next=250)
    for bought in (2, 3):
        assert progression.practice(document["simulation_state"], "stealth", 50) == ([], [])
        document, _ = reduce(document, progression.spend(document, "skill:stealth").changes)
        assert _bar(document) == (bought, 4, 249)
    document = _practise(document, 5)
    assert _bar(document) == (3, 5, 0)
    assert progression.practice(document["simulation_state"], "stealth", 50) == ([], [])


def test_an_hour_of_practice_is_refused_only_when_it_could_add_nothing() -> None:
    from app.apps.rpg.rules.player.growth_view import growth_view
    from app.apps.rpg.rules.player.requests import practise, status

    def seen(document: dict) -> dict:
        return next(skill["practice"] for path in growth_view(document)["paths"] for skill in path["skills"]
                    if skill["skill_id"] == "stealth")

    document = _document()
    _hero(document)["skills"]["stealth"].update(practiced=2, xp=140, xp_to_next=150)
    taken = practise(document["simulation_state"], "stealth")
    long = practise(document["simulation_state"], "stealth", 4)  # two hours fill it: the other two aren't spent
    assert long.minutes == 120 and long.lines[0] == "You practise Stealth for two hours."
    assert not taken.refused and taken.minutes == 60 and seen(document) == {
        "waiting": 2, "toward": 3, "earned": 140, "needed": 150, "maxed": False, "can_practise": True}
    told = status(document["simulation_state"], ("skills",)).lines[0]
    assert "Stealth rank 0 (ranks 1 and 2 ready for points, practice 140 of 150 toward rank 3)" in told
    _hero(document)["skills"]["stealth"]["xp"] = 149
    refused = practise(document["simulation_state"], "stealth")
    assert refused.refused and refused.lines == [
        "Your Stealth practice is full: points buy ranks 1 and 2 before you can go further."]
    assert not seen(document)["can_practise"]
    _hero(document)["skills"]["stealth"].update(level=3, practiced=5, xp=0)
    assert practise(document["simulation_state"], "stealth").refused and seen(document)["maxed"]


def test_a_point_buys_a_practised_rank_and_leaves_its_practice() -> None:
    document = _document(points=2)
    _hero(document)["skills"]["stealth"].update(practiced=1, xp=0, xp_to_next=100)
    bought = progression.spend(document, "skill:stealth")
    assert not bought.refused
    assert bought.changes == [PointsSpent(kind="skill", points=1, skill_id="stealth", rank=1)]
    assert bought.lines == ["You spend a point: Stealth rises to rank 1 (+1 to its checks)."]
    document, _ = reduce(document, bought.changes)
    stealth = _hero(document)["skills"]["stealth"]
    assert (stealth["level"], stealth["practiced"], stealth["xp"], stealth["xp_to_next"]) == (1, 1, 0, 100)
    assert _hero(document)["unspent_points"] == 1 and _hero(document)["growth"]["bought"]["skills"] == {"stealth": 1}
    assert document["state"]["player"]["skills"]["stealth"]["level"] == 1  # the sheet shows it
    # The next rank needs its own practice.
    again = progression.spend(document, "skill:stealth")
    assert again.refused and again.lines == ["Stealth rank 2 needs practice (0/100)."]


def test_a_rank_above_the_heros_level_waits_for_the_level() -> None:
    document = _document(points=3)
    _hero(document)["skills"]["archery"].update(level=2, practiced=4)
    assert progression.skill_needs(_hero(document), "archery") == [("level", "level 2")]
    _hero(document)["level"] = 2
    assert progression.skill_needs(_hero(document), "archery") == []


def test_a_rank_that_widens_a_pool_grows_it() -> None:
    document = _document(points=1, path="scholar")
    _hero(document)["skills"]["focus"].update(practiced=1)  # Focus rank 1: +5 to the power pool (its world's Focus)
    first = progression.spend(document, "skill:focus")
    assert first.changes[0].max_mana_gain == 5 and "+5 Focus maximum" in first.lines[0]
    after, _ = reduce(document, first.changes)
    assert _hero(after)["resources"]["mana"] == {"current": 15, "max": 15}


def test_an_ability_needs_its_rank_its_parent_its_level_and_its_points() -> None:
    document = _document(points=1)
    lines = progression.spend(document, "ability:pinning_shot").lines
    assert lines == ["Pinning Shot needs level 3, Marksmanship 2, 2 points."]
    assert progression.spend(document, "ability:hold_the_line").lines == [
        "Hold the Line needs level 3, Second Wind, 2 points."]  # another path's: a hero may buy from any
    assert progression.spend(document, "ability:aimed_shot").lines == ["You already know Aimed Shot."]
    _hero(document).update(level=3, unspent_points=2)
    _hero(document)["skills"]["archery"]["level"] = 2
    learned = progression.spend(document, "ability:pinning_shot")
    assert learned.changes == [PointsSpent(kind="ability", points=2, ability_id="pinning_shot")]
    after, _ = reduce(document, learned.changes)
    assert "pinning_shot" in after["state"]["ability_state"]["unlocked"]
    assert _hero(after)["unspent_points"] == 0 and _hero(after)["growth"]["bought"]["abilities"] == ["pinning_shot"]


def test_a_capstone_costs_three_points() -> None:
    document = _document(points=3)
    _hero(document)["level"] = 9
    _hero(document)["skills"]["archery"]["level"] = 4
    assert progression.spend(document, "ability:deadeye").changes[0].points == 3


def test_an_attribute_point_counts_for_the_levels_gained_and_once_a_level() -> None:
    document = _document(level=3, points=3)
    raised = progression.spend(document, "attribute:constitution")  # 15 -> 16: +1 a level, two levels gained
    assert raised.changes == [PointsSpent(kind="attribute", points=1, attribute="constitution", value=16,
                                          max_hp_gain=2, max_stamina_gain=2)]
    assert raised.lines == ["You spend a point: your constitution rises to 16. For the levels you have gained: "
                            "health +2, stamina +2."]
    document, _ = reduce(document, raised.changes)
    assert _hero(document)["resources"]["hp"] == {"current": 22, "max": 22}
    document, _ = reduce(document, progression.spend(document, "attribute:constitution").changes)
    assert progression.spend(document, "attribute:constitution").lines == [
        "+1 constitution needs a new level (at most +1 constitution a level)."]
    assert progression.spend(_document(level=1, points=1), "attribute:strength").refused  # no level gained yet


def test_the_reducer_keeps_the_points_honest() -> None:
    with pytest.raises(ChangeRejected):
        reduce(_document(points=0), [PointsSpent(kind="attribute", points=1, attribute="strength", value=11)])


def test_growth_choices_are_what_the_points_buy_now() -> None:
    document = _document(level=2, points=1)
    _hero(document)["skills"]["stealth"]["practiced"] = 1
    assert progression.growth_choices(document) == [
        "skill:stealth", "attribute:strength", "attribute:dexterity", "attribute:constitution",
        "attribute:intelligence", "attribute:wisdom", "attribute:charisma"]
    assert progression.growth_choices(_document(points=0)) == []


def test_two_points_put_into_one_thing_are_both_spent_as_far_as_they_may_be() -> None:
    """"I put 2 points into strength" spent one of them."""
    document = _document(level=3, points=3)
    before = _hero(document)["stats"]["strength"]
    grown = progression.spend_times(document, "attribute:strength", 2)
    assert [change.value for change in grown.changes] == [before + 1, before + 2] and not grown.refused
    after, _ = reduce(document, grown.changes)
    assert _hero(after)["unspent_points"] == 1 and _hero(after)["stats"]["strength"] == before + 2
    # +1 for each level gained: a third is not to be had, and is said so
    more = progression.spend_times(document, "attribute:strength", 3)
    assert len(more.changes) == 2 and len(more.lines) == 3 and not more.refused
    assert len(progression.spend_times(document, "attribute:strength", None).changes) == 1


def test_two_hours_of_practice_last_two_hours_however_the_hours_are_read() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.rules.intent.reading import ReadingSlots
    from app.apps.rpg.session.turn.acts.asking import practice

    for slots, hours in (({}, 1), ({"quantity": 2}, 2), ({"wait_minutes": 120}, 2), ({"wait_minutes": 90}, 2)):
        document = _document()
        _hero(document)["skills"]["stealth"].update(practiced=2, xp=0, xp_to_next=1000)
        play = SimpleNamespace(session=document, simulation=document["simulation_state"], slots=ReadingSlots(**slots),
                               planned=SimpleNamespace(target_id="stealth"))
        assert practice(play).minutes == hours * 60
