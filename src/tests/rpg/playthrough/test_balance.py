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
    # enemies.md (2026-12-10): creatures live where their habitats say, and Aurelia's only wild place that holds any
    # is Skybridge Pass (Cinderhold is a town's ground with no one in it). A level-6 hero meets the pass's level 1 to 3
    # creatures, and rarely (0.4 a hundred turns), so loot dries up after the first hundred turns. The world drafts
    # (enemies-world-drafts.md, Q-248 to Q-251) give its deeper regions creatures. Its early win rate, pending before,
    # is inside its band now.
    "aurelia": {"after 500 turns, purse": "the pass alone holds creatures: the drafts wait on the owner"},
    # enemies.md (2026-12-10): ranks put elders and the odd champion among the first hundred turns' ten or so fights,
    # and the player breaks away below a quarter of their health; a fight left is not won (0.50 against 0.55). After
    # 500 turns the rate is inside the band. Owner to decide: the early band, or fewer elders before level 3.
    "starter": {"after 100 turns, win_rate": "elders and a champion early: the player breaks away"},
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
