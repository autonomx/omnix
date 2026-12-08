"""The balance simulation (RQ-5.3's exit; docs/rpg/design/README.md, "Balance bands").

A deterministic reasonable player plays 500 turns of each world on the pipeline's rules (``scripts/rpg_balance_sim``)
and the measures stay inside the bands: since the world's pressures raise side quests that pay (RQ-5.4), creatures
act like themselves (RQ-5.6), and the economy restocks and prices move (RQ-5.5), every one of Aurelia's (its author
wrote its creatures' numbers: the deeper the place, the stronger what lives there), and since heroes grow by points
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
PENDING: dict[str, dict[str, str]] = {
    # needs.md (2026-12-08): the player now spends turns on food and water (buying, eating, filling the waterskin), so
    # Aurelia's first 100 turns hold 5 fights (8 before), all won; one fight more or less moves the rate across the
    # band. After 500 turns the rate is inside it. Owner to decide: a smaller sample's band, or more fights early.
    "aurelia": {"after 100 turns, win_rate": "five fights: one decides the rate"},
}


def _report(launch, world: str) -> dict:
    from rpg_balance_sim import simulate

    from app.apps.rpg.session.service import load_session

    return simulate(load_session(launch(world).session_id), turns=500)


@pytest.mark.parametrize("world", ["aurelia", "starter"])
def test_a_reasonable_player_stays_inside_the_progression_bands(launch, world) -> None:
    from rpg_balance_sim import outside

    report = _report(launch, world)
    broken = [line for line in outside(report) if not any(key in line for key in PENDING.get(world, {}))]
    assert broken == [], report
    assert report[500]["unplanned"] == 0  # every command the player gives, the pipeline plays
    if world == "aurelia":  # EV-5's bands: the purse rises and is spent, and later gear is better than early gear
        assert report[500]["spent"] > report[100]["spent"] > 0
        assert report[500]["gear"] > report[100]["gear"], (report[100]["gear"], report[500]["gear"])


@pytest.mark.parametrize("world", sorted(PENDING))
def test_what_is_pending_is_still_outside_its_band(launch, world) -> None:
    """Strict: when a pending measure comes inside its band, this fails, and it leaves the pending list."""
    from rpg_balance_sim import outside

    lines = outside(_report(launch, world))
    assert all(any(key in line for line in lines) for key in PENDING[world]), (PENDING[world], lines)
