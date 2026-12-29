"""Playthrough: a romance with a companion (party.md, 10; RQ-0.3 scenarios 22, 27 and 28) in Aurelia. Asked at
friend, Liora courts the hero; a rest holds the scene that makes them a couple, told to the narrator as the turn's
one party speaker; the hero ends it, and she stays, hurt."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES

LIORA = "npc:liora-fen"


def _drawn(play, *, affection: int, stage: str) -> None:
    """Liora as days of travel left her: at friend, drawn to the hero (affection is earned in play; set here)."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    row = session["simulation_state"]["relationship_state"][LIORA]
    row.update(trust=max(45, int(row.get("trust") or 0)), affection=affection)
    row["romance"] = {**row.get("romance", {}), "stage": stage}
    save_session(session, compact=False)


def _romance(play) -> dict:
    return play.simulation()["relationship_state"][LIORA]["romance"]


def test_liora_courts_the_hero_becomes_a_couple_at_camp_and_stays_when_it_ends(launch) -> None:
    play = launch("aurelia")
    play.turn("I ask Liora Fen to join my party as a companion.")
    assert play.party() == [LIORA]
    _drawn(play, affection=45, stage="interested")
    play.turn("Liora, will you let me court you?")
    assert _romance(play)["stage"] == "courting"
    _drawn(play, affection=65, stage="courting")
    play.turn("I make camp and rest.")
    romance = _romance(play)
    assert (romance["stage"], romance["scene"]) == ("together", "together")
    assert "quiet" in romance["today"]["sources"]  # the scene brought them closer
    assert play.model.writer_payloads[-1].get("member_romance", {}).get("stage") == "together"
    assert "Together with you" in play.public()["party"][0]["romance"]
    play.turn("Liora, I want to end it between us.")
    assert _romance(play)["stage"] == "none" and play.party() == [LIORA]  # still at friend: she stays, hurt
