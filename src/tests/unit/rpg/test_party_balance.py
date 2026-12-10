"""The party balance simulation's gate (docs/rpg/design/party.md, "Balance simulation"; ``scripts/rpg_party_balance``):
companion growth must not make the level-matched fight shorter than its target. A grown party of 1, 2 or 3 beside a
hero of level 4 to 6, against Aurelia's creature of that level, keeps the median ordinary fight at 3 rounds or more
(EV-2's 3 to 5), and growth never wins less.

Measured 2026-12-10 (40 seeds, after combat depth part 3, the foe fighting by each of nearest, weakest, avenge and
caster in turn, a party of soldier, scout and scholar): the grown party's medians are 5/4/4 rounds (level 4), 6/5/5
(level 5) and 8/6/6 (level 6) for 1/2/3 members; no member is brought down; the foe flees in 3-20% of fights. The
share of the foe's blows at its main target is 0.70-0.81 with one member and 0.60-0.68 with two or three: a lone foe
keeps striking the one beside it, as ``nearest`` means, so the plan's "no single member takes most of the blows" holds
for no make-up yet (an open question for the owner, current-state.md). A protector (a guard) takes the blows aimed at
the hero by design, so the run has none. The tests below hold the spread where it is, and the support comparison
waits for heal picks on the companion path.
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


def test_the_foes_blows_spread_over_the_party(table) -> None:
    """A ratchet on the measured spread (combat.md, part 4): the foe's main target takes at most 85% of its blows with
    one member beside the hero, and at most 70% with two or three."""
    for row in table:
        assert row["main_target_share"] <= (0.85 if row["members"] == 1 else 0.70), row


def test_the_run_reports_downs_surrenders_and_flights(table) -> None:
    assert all({"downed_rate", "yield_rate", "flee_rate"} <= row.keys() for row in table)
    assert all(row["downed_rate"] == 0 for row in table)  # no member falls against a level-matched lone foe
