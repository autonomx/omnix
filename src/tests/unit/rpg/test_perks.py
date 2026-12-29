"""The perks of a hero's checks (docs/rpg/design/perks-and-styles.md, 4; its scenarios 6 to 10 and 27)."""
from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.narration.presentation.outcome_facts import outcome_facts
from app.apps.rpg.rules import ability_use, checks, perks
from app.apps.rpg.rules.player import growth_view, progression
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.scene import hero_abilities

from .perk_kit import KNACK, OTHER, fall, gifted, row, simulation_of
from .test_ability_trees import _cyber_raw, _document as _tree_document
from .test_same_try import _document
from .test_real_people import PELL, TAMSIN

DAY = 1440
HARD = 16


def _hero(*given: dict[str, Any], **more: Any) -> dict[str, Any]:
    return gifted(_document(), *given, **more)


def _check(document: dict[str, Any], kind: str = "persuade", target: str = PELL, *, turn: str = "1",
           difficulty: int = HARD, **more: Any) -> checks.CheckOutcome:
    return checks.check(simulation_of(document), kind, target, turn_key=turn, difficulty=difficulty,
                        second_chance=True, quick_work=True, **more)


def _after(document: dict[str, Any], outcome: checks.CheckOutcome, *, minutes: int = 0) -> dict[str, Any]:
    document, _ = reduce(document, outcome.changes)
    simulation_of(document)["environment"]["absolute_minutes"] = _now(document) + minutes
    return document


def _now(document: dict[str, Any]) -> int:
    return int(simulation_of(document)["environment"]["absolute_minutes"])


def _types(outcome: checks.CheckOutcome) -> list[str]:
    return [change.type for change in outcome.changes]


# -- a second chance (scenarios 6 and 7) -------------------------------------------------------------------------------
def test_a_failure_becomes_a_success_at_a_cost_and_all_the_rest_follows_that(monkeypatch: pytest.MonkeyPatch) -> None:
    fall(monkeypatch, 5)
    failed, turned = _check(_hero()), _check(_hero(row("second_chance")))
    assert (failed.band, turned.band) == ("failure", "cost")
    assert "agrees, grudgingly" in " ".join(turned.lines) and "is not persuaded" not in " ".join(turned.lines)
    assert "a failure that Second Chance turns into a success at a cost." in turned.lines[0]
    assert [change.delta for change in turned.changes if isinstance(change, c.RegardChanged)] == [2]
    assert turned.record["first_band"] == "failure" and turned.record["band"] == "cost"
    assert [(one["name"], one["keeps"]) for one in turned.record["perks"]] == [("Second Chance", "second_chance")]
    assert "perks" not in failed.record and "first_band" not in failed.record


def test_the_cost_of_a_turned_failure_is_time_where_the_check_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    fall(monkeypatch, 5)
    turned = _check(_hero(row("second_chance")), "climb", "")
    assert turned.minutes == 2 * checks.MINUTES
    assert [change.delta for change in turned.changes if isinstance(change, c.HpChanged)] == [-3]  # not the fall's 6
    assert "conditions_changed" not in _types(turned)  # and no limb broken by a fall that never was


@pytest.mark.parametrize(("natural", "difficulty"), [(1, HARD), (5, 10), (5, 12)])
def test_an_easy_check_and_a_natural_one_stay_failed(monkeypatch: pytest.MonkeyPatch, natural: int,
                                                     difficulty: int) -> None:
    fall(monkeypatch, natural)
    outcome = _check(_hero(row("second_chance")), difficulty=difficulty)
    assert outcome.band == "failure" and "perk_used" not in _types(outcome)


def test_it_helps_once_a_day_whatever_the_skill(monkeypatch: pytest.MonkeyPatch) -> None:
    fall(monkeypatch, 5)
    document = _hero(row("second_chance"), row("second_chance", skill=OTHER, name="Second Wind"))
    simulation_of(document)["player_state"]["skills"][OTHER] = {
        **simulation_of(document)["player_state"]["skills"][KNACK], "checks": ["search"]}
    simulation_of(document)["player_state"]["skills"][KNACK]["checks"] = ["persuade"]
    simulation_of(document)["environment"]["absolute_minutes"] = 5 * DAY + 600
    first = _check(document)
    document = _after(document, first)
    assert first.band == "cost"
    assert _check(document, "search", "", turn="2").band == "failure"  # the other skill's perk shares the one chance
    simulation_of(document)["environment"]["absolute_minutes"] = 6 * DAY - 1
    assert _check(document, target=TAMSIN, turn="3").band == "failure"
    simulation_of(document)["environment"]["absolute_minutes"] = 6 * DAY
    slow = _check(document, "search", "", turn="4")
    # Finding that hurts no one costs time, and says so.
    assert (slow.band, slow.minutes) == ("cost", 20) and "It takes longer than it should." in slow.lines


@pytest.mark.parametrize("ordinary_first", [True, False])
def test_the_second_failure_of_a_day_is_helped_only_in_the_stronger_skill(monkeypatch: pytest.MonkeyPatch,
                                                                         ordinary_first: bool) -> None:
    fall(monkeypatch, 5)
    document = _hero(row("second_chance"), row("second_chance", stronger=True, skill=OTHER))
    skills = simulation_of(document)["player_state"]["skills"]
    skills[OTHER] = {**skills[KNACK], "checks": ["search"]}
    skills[KNACK]["checks"] = ["persuade"]
    ordinary, stronger = ("persuade", PELL), ("search", "")
    first = _check(document, *(ordinary if ordinary_first else stronger))
    assert first.band == "cost"
    document = _after(document, first)
    simulation_of(document)["checks"]["history"] = []  # so that the same try counts as a new one
    assert _check(document, *ordinary, turn="2").band == "failure"
    second = _check(document, *stronger, turn="3")
    assert second.band == "cost"
    document = _after(document, second)
    assert _check(document, *stronger, turn="4").band == "failure"  # twice a day and no more


def test_a_check_that_runs_past_midnight_uses_the_first_day_s(monkeypatch: pytest.MonkeyPatch) -> None:
    fall(monkeypatch, 5)
    document = _hero(row("second_chance"))
    simulation_of(document)["environment"]["absolute_minutes"] = 6 * DAY - 5
    first = _check(document)
    document = _after(document, first, minutes=first.minutes)
    assert _now(document) >= 6 * DAY
    assert _check(document, target=TAMSIN, turn="2").band == "cost"


def test_retraining_does_not_renew_the_day_s_chance(monkeypatch: pytest.MonkeyPatch) -> None:
    fall(monkeypatch, 5)
    document = _perked("streetwise", "second_chance", tier=3)
    document, _ = reduce(document, [c.PerkUsed(day=5), _respec(perks.rows(simulation_of(document)))])
    player = simulation_of(document)["player_state"]
    assert player["perk_day"] == {"day": 5, "used": 1} and not player["growth"].get("perks")
    assert perks.used_today(simulation_of(document), 5 * DAY + 9) == 1


def test_the_day_s_count_comes_back_from_a_save() -> None:
    document = _perked("streetwise", "second_chance", tier=3)
    document, _ = reduce(document, [c.PerkUsed(day=5)])
    loaded = json.loads(json.dumps(document))
    assert perks.used_today(simulation_of(loaded), 5 * DAY + 9) == 1
    assert perks.used_today(simulation_of(loaded), 6 * DAY) == 0


def _respec(held: list[perks.Perk]) -> c.PointsRefunded:
    return c.PointsRefunded(points=9, skills={"streetwise": 1}, abilities=tuple(one.ability_id for one in held))


# -- the second try (scenario 8) ---------------------------------------------------------------------------------------
def _tried(document: dict[str, Any], times: int) -> dict[str, Any]:
    for turn in range(times):
        document = _after(document, _check(document, turn=f"before{turn}"))
    return document


@pytest.mark.parametrize(("stronger", "times", "edge"), [
    (None, 1, "disadvantage"), (False, 1, ""), (False, 2, ""), (True, 1, "advantage"), (True, 2, "")])
def test_what_trying_again_does_to_the_roll(stronger: bool | None, times: int, edge: str) -> None:
    given = () if stronger is None else (row("try_again", stronger=stronger),)
    outcome = _check(_tried(_hero(*given), times))
    assert (outcome.record.get("edge") or "") == edge
    acted = [one["keeps"] for one in outcome.record.get("perks", [])]
    assert acted == ([] if stronger is None else ["try_again"])


def test_a_first_try_uses_no_perk_of_second_tries() -> None:
    assert "perks" not in _check(_hero(row("try_again", stronger=True))).record


def test_both_perks_on_one_check_stand_in_the_record_the_line_and_what_the_narrator_is_told(
        monkeypatch: pytest.MonkeyPatch) -> None:
    fall(monkeypatch, 5)
    document = _tried(_hero(row("try_again")), 1)
    simulation_of(document)["player_state"]["growth"]["perks"].append(row("second_chance"))
    outcome = _check(document, turn="9")
    assert [one["keeps"] for one in outcome.record["perks"]] == ["try_again", "second_chance"]
    assert "no worse for trying again (Try Again)" in outcome.lines[0] and "Second Chance" in outcome.lines[0]
    assert len(outcome.rolls[0]["notes"]) == 2
    told = [fact.text for fact in outcome_facts(outcome.changes, document)]
    assert any(text.startswith("Try Again: ") for text in told)
    assert any(text.startswith("Second Chance: ") for text in told)


# -- quick work (scenario 9) -------------------------------------------------------------------------------------------
def test_a_strong_success_takes_no_time_and_a_plain_one_its_ten_minutes(monkeypatch: pytest.MonkeyPatch) -> None:
    document = _hero(row("quick_work"), lift=4)
    fall(monkeypatch, 20)
    strong = _check(document)
    assert (strong.band, strong.minutes) == ("strong", 0) and "with no time lost (Quick Work)" in strong.lines[0]
    assert _check(_hero(lift=4)).minutes == checks.MINUTES
    fall(monkeypatch, 15)
    assert (_check(document).band, _check(document).minutes) == ("success", checks.MINUTES)


@pytest.mark.parametrize("more", [(), (row("try_again"),), (row("try_again", stronger=True),)])
def test_a_repeat_takes_its_time_however_well_it_goes(monkeypatch: pytest.MonkeyPatch,
                                                      more: tuple[dict[str, Any], ...]) -> None:
    fall(monkeypatch, 20)
    document = _tried(_hero(row("quick_work"), *more, lift=4), 1)
    again = _check(document)
    assert (again.band, again.minutes) == ("strong", checks.MINUTES)


def test_only_the_first_of_two_quick_things_at_one_moment_is_free(monkeypatch: pytest.MonkeyPatch) -> None:
    fall(monkeypatch, 20)
    document = _hero(row("quick_work"), lift=4)
    first = _check(document)
    document = _after(document, first, minutes=first.minutes)
    second = _check(document, target=TAMSIN, turn="2")
    assert (first.minutes, second.minutes) == (0, checks.MINUTES)
    document = _after(document, second, minutes=second.minutes)
    assert _check(document, "search", "", turn="3").minutes == 0


# -- the weapon in hand (4.1) ------------------------------------------------------------------------------------------
BLADES = ("sword", "blade", "dagger")


@pytest.mark.parametrize(("words", "weapon", "covered"), [
    (BLADES, {"name": "Iron Sword", "kind": "sword"}, True),
    (BLADES, {"name": "Rusty Cutlass", "kind": "blade"}, True),
    (BLADES, {"name": "Duskbringer", "kind": "blade"}, True),
    (BLADES, {"name": "Hunting Bow", "kind": "bow"}, False),
    (BLADES, None, False),
    (("fists", "knuckles"), None, True),
    (("bow",), {"name": "Iron Sword", "kind": "blade"}, False),
    (("pistol", "shotgun"), {"name": "Mono Katana", "kind": "blade"}, False),
    (("pistol", "shotgun"), {"name": "Old Shotgun", "kind": "blade"}, True),
    (("lightsabre",), {"name": "Father's Gift", "kind": "blade"}, True)])
def test_a_perk_of_a_weapon_skill_works_only_with_its_weapons(words: tuple[str, ...], weapon: dict[str, Any] | None,
                                                              covered: bool) -> None:
    assert perks.covers(words, weapon) is covered


# -- bought, shown, never used (scenario 10) ---------------------------------------------------------------------------
def _perked(skill_id: str, keeps: str, *, tier: int, name: str = "Known Face", **more: Any) -> dict[str, Any]:
    """A campaign in the cyber tree's world whose hero has bought one perk on ``skill_id``."""
    raw = copy.deepcopy(_cyber_raw())
    path = next(row["path_id"] for row in raw["paths"] if skill_id in row["skills"])
    ability = next(row for row in raw["abilities"] if row["path_id"] == path and int(row.get("tier") or 1) < 4)
    ability.update({"name": name, "kind": "passive", "tier": tier, "keeps": keeps, "effect_ops": [], "resource_cost": {},
                    "prerequisites": [], "requires_skill": {"skill_id": skill_id, "rank": tier}, **more})
    ability.pop("cooldown_turns", None)
    from app.apps.rpg.rules.player import tree as _tree

    document = _tree_document(_tree.normalized_tree(raw, source="world"), path=path, level=12, points=9)
    player = simulation_of(document)["player_state"]
    player["skills"][skill_id]["level"] = tier
    done = progression.spend(document, f"ability:{ability['ability_id']}")
    document, _ = reduce(document, done.changes)
    assert [one.name for one in perks.rows(simulation_of(document))] == [name], done.lines
    return document


def _mine(document: dict[str, Any]) -> str:
    return perks.rows(simulation_of(document))[0].ability_id


def test_a_perk_is_kept_by_the_hero_s_growth_and_shown_as_working_by_itself() -> None:
    document = _perked("streetwise", "second_chance", tier=3)
    view = growth_view.growth_view(document)
    assert view is not None
    shown = next(one for path in view["paths"] for one in path["abilities"] if one["ability_id"] == _mine(document))
    assert shown["perk"] == {"keeps": "second_chance", "words": perks.KEEPS["second_chance"].words, "stronger": False,
                             "idle": False}
    assert shown["lasting"] != "story"


@pytest.mark.parametrize("fighting", [False, True])
@pytest.mark.parametrize("by", ["id", "name"])
def test_a_perk_cannot_be_used(fighting: bool, by: str) -> None:
    document = _perked("streetwise", "second_chance", tier=3)
    if fighting:
        simulation_of(document)["combat_state"] = {"active": True, "participants": []}
    ref = _mine(document) if by == "id" else "Known Face"
    done = resolve_turn(PlannedAction(mechanic="ability", target_id=ref, ticks=0), document, "I use Known Face.")  # type: ignore[arg-type]
    assert done is not None and done.refused and "by itself" in " ".join(done.lines)
    assert [change.type for change in done.changes] == ["turn_counted"]


def test_a_perk_is_not_among_what_the_reader_may_choose_and_its_name_is_known_all_the_same() -> None:
    document = _perked("streetwise", "second_chance", tier=3)
    assert _mine(document) not in {one[0] for one in hero_abilities(document)}
    assert ability_use.named_by_itself(document, "I use my known face on the guard") == _mine(document)
    assert ability_use.named_by_itself(document, "I look around") == ""


def test_a_perk_never_goes_on_the_hotbar() -> None:
    document = _perked("streetwise", "second_chance", tier=3)
    done = ability_use.set_hotbar(document, "1", _mine(document))
    assert done.refused and not done.changes


# -- a hero with none (scenario 27) ------------------------------------------------------------------------------------
def test_a_hero_without_perks_rolls_and_reads_as_before() -> None:
    for turn in range(30):
        for kind in ("persuade", "search", "climb"):
            plain = checks.check(simulation_of(_hero()), kind, "", turn_key=str(turn), difficulty=13)
            asked = _check(_hero(), kind, "", turn=str(turn), difficulty=13)
            assert plain == asked and "perks" not in asked.record
