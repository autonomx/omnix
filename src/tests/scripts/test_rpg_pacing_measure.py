"""What ``rpg_pacing_measure`` makes of the campaigns it watched (improvements-after-vesper-9.md, 4)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import rpg_pacing_measure as pacing  # noqa: E402


def _campaign(**said: Any) -> dict[str, Any]:
    return {"turns": 300, "level": 9, "landed": 0.4, "levels": {8: 250, 9: 300}, "used": "blades", "lost_share": 0.1,
            "offered": {"blades": 100}, "kept": {"blades": 90}, "waits": {}, "at_500": {},
            "ranks": {"blades": {1: {"earned": 0, "bought": 0}, 2: {"earned": 10, "bought": 14}}},
            "bought": {"skills": 4, "abilities": 3, "attributes": 2, "waiting": 0},
            "fourth_earned": 200, "fourth_bought": 210, "fourth_level": 7, "last_open": True, "last_paid": False, **said}


def test_a_row_holds_the_practice_of_every_bar_it_filled() -> None:
    assert pacing._earned({"level": 1, "xp": 20}) == 50 + 20
    assert pacing._earned({"level": 1, "practiced": 3, "xp": 5}) == 50 + 100 + 150 + 5


def test_rank_four_is_judged_only_where_its_weapon_was_used() -> None:
    rows = [_campaign() for _ in range(8)] + [_campaign(fourth_level=9), _campaign(fourth_level=None)]
    found = pacing.judged([*rows, _campaign(landed=0.1, fourth_level=None)])
    assert (found["measured"], found["met"], found["meets_target"]) == (10, 0.8, True)
    assert found["lost_share"] == 0.1 and found["waited_for_a_point"] == 4  # the rank given at the start isn't counted
    assert (found["reached_level_9"], found["last_open"], found["last_paid"]) == (11, 11, 0)


def test_a_campaign_that_never_came_to_the_level_is_not_measured() -> None:
    """The build's review: one that bought the rank at level 5 and stopped there counted as having met the target."""
    found = pacing.judged([*(_campaign() for _ in range(10)), _campaign(level=5, levels={5: 100}, fourth_level=5)])
    assert (found["measured"], found["met"]) == (10, 1.0)
    assert pacing.judged([_campaign(level=5, levels={5: 100}, fourth_level=5) for _ in range(10)])["met"] is None


def test_too_few_campaigns_judge_nothing() -> None:
    found = pacing.judged([_campaign() for _ in range(9)])
    assert found["met"] is None and found["meets_target"] is None
