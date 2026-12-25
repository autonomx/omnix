"""Playthrough: a poor hero's first days (docs/rpg/improvements-after-vesper-9.md, 3): a sister at the inn feeds them once
and gives them a bed for the night, for nothing. And with nobody to help, a hero without a coin lives by work alone in
every shipped world (``scripts/rpg_first_days_sim``, whose ten runs of every opening are in docs/measurements)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))

MIRA = "npc:mira"


def _in_need(play, *, hunger: int = 75) -> None:
    """Mira as the hero's sister, and the hero hungry with an empty purse."""
    from app.apps.rpg.foundation.state.sections import copper_in
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    simulation = session["simulation_state"]
    simulation.setdefault("family", {}).setdefault("ties", {})["kin:mira"] = {
        "id": "kin:mira", "kind": "sibling", "a": "hero", "b": MIRA, "source": "made"}
    hero, ledger = simulation["player_state"], simulation["world_economy"]["ledger"]
    ledger["base"] -= copper_in(hero["currency"])  # the coin taken here, so that the world's own still adds up
    hero["currency"] = {"copper": 0}
    if hero.get("inventory_state"):
        hero["inventory_state"]["currency"] = {"copper": 0}
    simulation["survival"]["hunger"] = hunger
    save_session(session, compact=False)


def _clock(play) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(play.simulation())


def test_a_sister_feeds_a_hungry_hero_once_and_gives_them_a_bed(launch) -> None:
    play = launch("starter")
    play.turn("I look around.")
    _in_need(play)
    play.turn("Mira, I'm starving and I have no money. Could you give me something to eat?")
    fed = play.survival()["hunger"]
    assert fed < 60 and play.purses()["simulation"] == 0
    assert play.simulation()["family"]["helped"][MIRA]["meal"] == 0

    said = play.turn("Mira, please give me some more food.")
    assert play.survival()["hunger"] >= fed, said  # once a day

    evening, night = "I let the hours go by until 22.", "I lie down in Mira's room until morning."
    play.model.reads(evening, {"readings": [{"family": "wait", "confidence": 1.0, "slots": {"until_hour": 22}}]})
    play.model.reads(night, {"readings": [{"family": "rest", "confidence": 1.0, "slots": {"rest": "sleep", "until_hour": 6}}]})
    for _ in range(8):  # what comes up on the way may cut a wait short
        if _clock(play) < 22 * 60:
            play.turn(evening)
    play.turn(night)
    assert "bed" in play.simulation()["family"]["helped"][MIRA] and play.purses()["simulation"] == 0
    assert play.survival()["fatigue"] < 20


@pytest.mark.parametrize("world", ["aurelia", "starter", "vesper"])
def test_a_hero_with_nothing_lives_by_work_alone(launch, world) -> None:
    from app.apps.rpg.session.service import load_session
    from rpg_first_days_sim import judged

    session = load_session(launch(world).session_id)
    for level in ("normal", "high"):
        result = judged(session, level, runs=1)
        assert not result["missed"], (level, result["missed"])
