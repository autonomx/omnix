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
    # The four lanes merged (2026-12-10): gear's kit Iron Dagger is a 1-3 knife (was 1-5) and the pass's creatures are
    # met at their levels, so the reasonable player wins 0.27 of its fights after 100 turns and 0.41 after 500 (each
    # lane alone stayed inside: gear's against the older creatures, enemies' with the older dagger). A balance
    # question for the owner: the kit's weapon, the pass's levels, or the band.
    # With the guild (2026-12-11) the purse its requests bring buys the next piece: later gear left the list. The first
    # hundred turns go to the hall and its first request, two fights, both won: above the band now, not below.
    "aurelia": {"after 500 turns, purse": "the pass alone holds creatures: the drafts wait on the owner",
                "after 100 turns, win_rate": "two fights in the first hundred turns: the pass's few creatures",
                "after 500 turns, win_rate": "the merged kit dagger against the pass's levelled creatures",
                # weather-and-seasons.md (2026-12-11): a new game plays at Weather Normal. Muddy roads take longer
                # and need more rations (133 bought against 51 at Off), so the player starts half the fights (17
                # against 34) and is level 4 after 500 turns (5 at Off). A balance question for the owner: the
                # weather's road and needs figures, or the band.
                "after 500 turns, level": "weather at Normal: longer roads, more provisions, fewer fights",
                # guilds-and-fixers.md (2026-12-11): Starfall March's pressure hunt is the Wayfarers' Guild's request
                # now, taken at its hall and reported to its registrar rather than brought by Captain Rhea, and the
                # guild's own wolf requests want the same Echo Wolves, met rarely and only at the pass: 2 quests after
                # 500 turns (4 before). A balance question for the owner: the guild's jobs, the pass's creatures (the
                # drafts), or the band.
                "after 500 turns, quests_completed": "the guild's hunts and the pass's few wolves"},
    # The starter world's early win rate (0.50 against 0.55 when ranks came) left the list with Q-252: a hero below
    # level 3 meets fewer elders.
}


def _outside(report: dict, world: str) -> list[str]:
    """The measures outside their bands, and EV-5's for Aurelia: later gear better than early gear."""
    from rpg_balance_sim import outside

    lines = list(outside(report))
    if world == "aurelia" and not report[500]["gear"] > report[100]["gear"]:
        lines.append(f"later gear {report[500]['gear']} is no better than early gear {report[100]['gear']}")
    return lines


def _report(launch, world: str) -> dict:
    from rpg_balance_sim import simulate

    from app.apps.rpg.session.service import load_session

    return simulate(load_session(launch(world).session_id), turns=500)


@pytest.mark.parametrize("world", ["aurelia", "starter"])
def test_a_reasonable_player_stays_inside_the_progression_bands(launch, world) -> None:
    report = _report(launch, world)
    broken = [line for line in _outside(report, world) if not any(key in line for key in PENDING.get(world, {}))]
    assert broken == [], report
    assert report[500]["unplanned"] == 0  # every command the player gives, the pipeline plays
    if world == "aurelia":  # EV-5's bands: the purse rises and is spent, and later gear is better than early gear
        assert report[500]["spent"] > report[100]["spent"] > 0  # later gear: in _outside


@pytest.mark.parametrize("world", sorted(PENDING))
def test_what_is_pending_is_still_outside_its_band(launch, world) -> None:
    """Strict: when a pending measure comes inside its band, this fails, and it leaves the pending list."""
    lines = _outside(_report(launch, world), world)
    assert all(any(key in line for line in lines) for key in PENDING[world]), (PENDING[world], lines)
