"""Groups and leaders (docs/rpg/design/enemies.md, section 12; step 8): a creature comes in its habit's numbers, with
its family and companions, inside the budget, led by its alpha, an elder or its highest. Met whole only with combat
depth step D (Q-190): until then every encounter is its first creature alone, and no leader is marked."""
from __future__ import annotations

import random
from collections import Counter

import pytest

from app.apps.rpg.rules import ecology, groups
from tests.unit.rpg.test_enemy_habitats import WOLF, _document, _sim

PACK_WOLF = {**WOLF, "kind": "beast", "archetype": "skirmisher", "group": "pack", "family": "wolf",
             "levels": {"low": 1, "high": 6}}
CUB = {**PACK_WOLF, "definition_id": "creature:wolf-cub", "name": "Wolf Cub", "rank": "young"}
RAT = {**WOLF, "definition_id": "creature:rat", "name": "Rat", "kind": "vermin", "archetype": "swarm", "group": "swarm",
       "levels": {"low": 1, "high": 3}}
LONER = {**WOLF, "definition_id": "creature:bear", "name": "Bear", "kind": "beast", "group": "solitary",
         "levels": {"low": 1, "high": 4}}


def _group(document: dict, first_id: str, seed: int, rank: str = "normal") -> list[dict]:
    sim = _sim(document)
    definition = ecology.definitions(sim)[first_id]
    rng = random.Random(seed)
    first = ecology.member_met(sim, first_id, definition, "loc:wood", rng, rank)
    return groups.composed_group(sim, first, definition, "loc:wood", rng)


def _budgeted(document: dict, level: int) -> dict:
    _sim(document)["player_state"]["level"] = level
    return document


def test_until_combat_depth_step_d_every_encounter_is_its_first_creature_alone() -> None:
    assert groups.GROUPS_MET is False
    document = _budgeted(_document(PACK_WOLF), 9)
    for key in range(40):
        met = ecology.compose_encounter(_sim(document), place="loc:wood", purpose="test", seed_key=str(key))
        assert len(met["members"]) == 1 and "leads" not in met["members"][0]


def test_a_group_comes_in_its_habit_s_numbers_and_never_beyond_them() -> None:
    sim = _sim(_document(PACK_WOLF, RAT, LONER))
    rows = ecology.definitions(sim)
    sizes = {key: Counter(groups.group_size(sim, rows[key], random.Random(seed)) for seed in range(200))
             for key in rows}
    assert set(sizes["creature:wolf"]) == {2, 3, 4} and set(sizes["creature:rat"]) == {3, 4, 5, 6}
    assert set(sizes["creature:bear"]) == {1}
    roomy = _budgeted(_document(PACK_WOLF), 20)  # a budget that holds any pack
    assert all(2 <= len(_group(roomy, "creature:wolf", seed)) <= 4 for seed in range(40))


def test_the_budget_lowers_ranks_first_then_the_count_never_below_one() -> None:
    tight = _budgeted(_document(PACK_WOLF), 1)
    trimmed = 0
    for seed in range(60):
        met = _group(tight, "creature:wolf", seed)
        assert met and (ecology.encounter_cost(_sim(tight), met) <= ecology.danger_high(_sim(tight)) or len(met) == 1)
        trimmed += len(met) < 4
    assert trimmed  # a level-1 hero's budget holds no full pack
    roomy = _budgeted(_document(PACK_WOLF), 20)
    assert max(len(_group(roomy, "creature:wolf", seed)) for seed in range(40)) == 4


def test_members_are_of_the_family_or_the_author_s_companions_and_an_author_s_rank_stands() -> None:
    document = _budgeted(_document(PACK_WOLF, CUB, RAT), 20)
    seen = {member["definition_id"] for seed in range(80) for member in _group(document, "creature:wolf", seed)}
    assert seen == {"creature:wolf", "creature:wolf-cub"}  # the rats are no kin
    assert all(member["rank"] == "young" for seed in range(80) for member in _group(document, "creature:wolf", seed)
               if member["definition_id"] == "creature:wolf-cub")
    linked = _budgeted(_document({**PACK_WOLF, "companions": ["creature:rat"]}, RAT), 20)
    assert "creature:rat" in {member["definition_id"] for seed in range(80)
                              for member in _group(linked, "creature:wolf", seed)}


def test_a_pack_is_led_by_its_alpha_when_the_budget_allows_else_an_elder_else_its_highest() -> None:
    roomy = _budgeted(_document(PACK_WOLF), 20)
    for seed in range(30):
        met = _group(roomy, "creature:wolf", seed)
        [leader] = [member for member in met if member.get("leads")]
        assert leader is met[0] and leader["rank"] == "alpha"
    assert groups.led([{"definition_id": "b", "level": 3, "rank": "normal"},
                       {"definition_id": "a", "level": 3, "rank": "elder"}], "pack")[1]["leads"] is True
    by_level = groups.led([{"definition_id": "b", "level": 2, "rank": "normal"},
                           {"definition_id": "a", "level": 4, "rank": "normal"}], "pair")
    assert [member.get("leads", False) for member in by_level] == [False, True]
    ties = groups.led([{"definition_id": "b", "level": 2, "rank": "normal"},
                       {"definition_id": "a", "level": 2, "rank": "normal"}], "pack")
    assert ties[1].get("leads") is True  # ties by id


@pytest.mark.parametrize("first_id", ["creature:rat", "creature:bear"])
def test_a_swarm_and_a_lone_creature_have_no_leader_and_no_alpha(first_id: str) -> None:
    document = _budgeted(_document(PACK_WOLF, RAT, LONER), 20)
    for seed in range(30):
        met = _group(document, first_id, seed)
        assert not any(member.get("leads") for member in met)
        assert all(member["rank"] != "alpha" for member in met)


def test_a_champion_leads_members_that_fit_the_normal_budget_and_a_boss_comes_alone() -> None:
    document = _budgeted(_document(PACK_WOLF), 4)
    sim = _sim(document)
    for seed in range(30):
        met = _group(document, "creature:wolf", seed, rank="champion")
        assert met[0]["rank"] == "champion" and met[0].get("leads") in (True, None)
        assert ecology.encounter_cost(sim, met[1:]) <= ecology.danger_high(sim)
    assert len(_group(document, "creature:wolf", 1, rank="boss")) == 1


def test_met_whole_once_step_d_turns_groups_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(groups, "GROUPS_MET", True)
    document = _budgeted(_document(PACK_WOLF), 20)
    sizes = {len(ecology.compose_encounter(_sim(document), place="loc:wood", purpose="test",
                                           seed_key=str(key))["members"]) for key in range(40)}
    assert sizes <= {2, 3, 4} and len(sizes) > 1
