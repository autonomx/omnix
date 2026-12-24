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
    # 2026-12-22, for the owner. The simulated player used to ask the same person to join turn after turn, so its first
    # hundred turns held two or three fights. It now fights about eight, at levels 1 and 2, and a third of them end with
    # the foe running off, which the measure counts as not won (28 campaigns: 113 won, 74 got away, 30 lost or left, of
    # 229). The rules before that day's changes give the same with the same player (0.487 of fights won, 0.493 after).
    # Either a foe driven off counts as won, or Aurelia's wolves hold their ground longer, or the early band is lower.
    "aurelia": {"after 100 turns, win_rate": "many early fights end with the wolf running off"},
}


def _outside(report: dict, world: str) -> list[str]:
    """The measures outside their bands, and EV-5's for Aurelia: later gear better than early gear."""
    from rpg_balance_sim import outside

    lines = list(outside(report))
    if world == "aurelia" and not report[500]["gear"] > report[100]["gear"]:
        lines.append(f"later gear {report[500]['gear']} is no better than early gear {report[100]['gear']}")
    return lines


def _report(launch, world: str) -> dict:
    from rpg_balance_sim import typical

    from app.apps.rpg.session.service import load_session

    return typical(load_session(launch(world).session_id), turns=500)


@pytest.mark.parametrize("world", ["aurelia", "starter"])
def test_a_reasonable_player_stays_inside_the_progression_bands(launch, world) -> None:
    report = _report(launch, world)
    broken = [line for line in _outside(report, world) if not any(key in line for key in PENDING.get(world, {}))]
    assert broken == [], report
    assert report[500]["unplanned"] == 0  # every command the player gives, the pipeline plays
    if world == "aurelia":  # EV-5's bands: the purse rises and is spent, and later gear is better than early gear
        assert report[500]["spent"] > report[100]["spent"]  # later gear: in _outside


@pytest.mark.parametrize("world", sorted(PENDING))
def test_what_is_pending_is_still_outside_its_band(launch, world) -> None:
    """Strict: when a pending measure comes inside its band, this fails, and it leaves the pending list."""
    lines = _outside(_report(launch, world), world)
    assert all(any(key in line for line in lines) for key in PENDING[world]), (PENDING[world], lines)
