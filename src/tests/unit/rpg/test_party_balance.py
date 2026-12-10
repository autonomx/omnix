"""The party balance simulation's gate (docs/rpg/design/party.md, "Balance simulation"; ``scripts/rpg_party_balance``):
companion growth must not make the level-matched fight shorter than its target. A grown party of 1, 2 or 3 beside a
hero of level 4 to 6, against Aurelia's creature of that level, keeps the median ordinary fight at 3 rounds or more
(EV-2's 3 to 5), and growth never wins less.

Measured 2026-12-10 (40 seeds): the grown party's medians are 5/4/3 rounds (level 4), 6/5/4 (level 5) and 8/6/5
(level 6) for 1/2/3 members; the hero alone, 8.5, 11 and 14. Every fight's foe strikes the hero alone, so one member
takes all of the party's lost health: combat depth (step D, combat.md) gives foes their tactics, and its gate is
that no single member takes most of the blows. ``test_until_combat_depth_the_hero_takes_the_blows`` is strict: when
step D spreads them, it fails, and goes.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))


@pytest.fixture(scope="module")
def table() -> list[dict]:
    from rpg_party_balance import measure

    return measure(seeds=40, sizes=(1, 2, 3))


def _pairs(table: list[dict]) -> list[tuple[dict, dict]]:
    level1 = {(row["foe"], row["members"]): row for row in table if not row["grown"]}
    return [(level1[(row["foe"], row["members"])], row) for row in table if row["grown"]]


def test_a_grown_party_keeps_the_level_matched_fight_at_its_length(table) -> None:
    from rpg_party_balance import ORDINARY_ROUNDS

    short = [(row["foe"], row["members"], row["median_rounds"]) for _, row in _pairs(table)
             if row["median_rounds"] < ORDINARY_ROUNDS[0]]
    assert short == []


def test_growth_never_wins_less(table) -> None:
    """Since combat depth's part 1 a guarding member takes the blows aimed at the hero, so their growth (health,
    mail) shortens a fight by more than a round against a level-6 foe; the floor above is the plan's gate."""
    for level1, grown in _pairs(table):
        assert grown["win_rate"] >= level1["win_rate"], (level1, grown)


def test_until_combat_depth_the_hero_takes_the_blows(table) -> None:
    """Strict: step D's foe tactics spread the blows, and then this fails and goes (combat.md's gate takes over)."""
    assert all(row["most_taken_share"] > 0.5 for row in table)
