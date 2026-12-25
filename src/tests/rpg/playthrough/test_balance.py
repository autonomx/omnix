"""The balance simulation (RQ-5.3's exit; docs/rpg/design/README.md, "Balance bands").

A deterministic reasonable player plays 500 turns of each world on the pipeline's rules (``scripts/rpg_balance_sim``),
twenty-eight campaigns from the same start, and the median of each measure stays inside the bands (one campaign's are chance: a
single die moves all of them): since the world's pressures raise side quests that pay (RQ-5.4), creatures act like
themselves (RQ-5.6), and the economy restocks and prices move (RQ-5.5), every one of Aurelia's (its author wrote its
creatures' numbers: the deeper the place, the stronger what lives there), and since heroes grow by points
on their world's tree (ability-trees.md) the starter world's win rate too (0.80 after 100 turns, 0.88 after 500): it
was a strict expected failure while a level's choice raised an attribute by 2 and use alone raised ranks, so a hero
outgrew its bestiary (little between the town's rats and bandits and the northern pass's Icefang Wolves).
A measure that leaves its band again goes into ``PENDING`` with its reason.

The pace of the fights is judged on the fights of all the campaigns joined, after 100 turns and after 500
(``scripts/rpg_balance_fights``): the rounds of ordinary ones, how many drag on, and a fixed set of boss fights.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
# Each world's measures outside their bands now, with the reason.
PENDING: dict[str, dict[str, str]] = {
    # 2026-12-24, for the owner. The bands of the fights were met by no single number for a boss's health: at less than
    # twice an ordinary foe's, Aurelia's bosses still last too long and the others' fall too soon.
    "aurelia": {"after 100 turns, boss_rounds": "its creatures are sturdy for their level: a fixed boss takes 14 rounds",
                "after 500 turns, boss_rounds": "the same: 15 rounds"},
    "vesper": {"after 100 turns, past_10_share": "two armoured guardians, the Lockdown Warden and the Sludge Mender, stand a "
                                                 "level or two over a new hero, whose pistol takes about 2 a shot off them",
               "after 100 turns, past_20_share": "the same two",
               "after 500 turns, past_20_share": "the same two: 1.3% of the fights so far, most of them the early ones",
               "after 100 turns, boss_rounds": "at the edge: a fixed boss takes 13 rounds since main was merged, 12 before",
               "after 500 turns, boss_rounds": "its strongest wild creatures are raised to level 5 at most, and the hero is "
                                               "level 10: 6 rounds, and 7 or 8 from other starts",
               "after 500 turns, level ": "a hero who does its quests, 17 by then, is level 10"},
}


def _outside(report: dict, world: str) -> list[str]:
    """The measures outside their bands, and EV-5's for Aurelia: later gear better than early gear."""
    from rpg_balance_fights import missed
    from rpg_balance_sim import outside

    lines = list(outside(report))
    for at, row in report.items():
        lines += [f"after {at} turns, {line}" for line in missed(row["counted"], fixed_bosses=row["boss_set"])]
    if world == "aurelia" and not report[500]["gear"] > report[100]["gear"]:
        lines.append(f"later gear {report[500]['gear']} is no better than early gear {report[100]['gear']}")
    return lines


def _report(launch, world: str) -> dict:
    from rpg_balance_sim import typical

    from app.apps.rpg.session.service import load_session

    return typical(load_session(launch(world).session_id), turns=500)


@pytest.mark.parametrize("world", ["aurelia", "starter", "vesper"])
def test_a_reasonable_player_stays_inside_the_progression_bands(launch, world) -> None:
    """Strict: a pending measure that comes inside its band fails too, and leaves the pending list."""
    report = _report(launch, world)
    lines, pending = _outside(report, world), PENDING.get(world, {})
    said = "\n".join(["outside their bands:", *lines, *(f"after {at} turns, a fixed boss: {row['boss_set']['boss_rounds']}"
                                                      for at, row in report.items())])
    print(said)
    assert [line for line in lines if not any(key in line for key in pending)] == [], said
    assert [key for key in pending if not any(key in line for line in lines)] == [], said
    assert report[500]["unplanned"] == 0  # every command the player gives, the pipeline plays
    if world == "aurelia":  # EV-5's bands: the purse rises and is spent, and later gear is better than early gear
        assert report[500]["spent"] > report[100]["spent"]  # later gear: in _outside
