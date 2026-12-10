"""A world's own money (world-economy.md, section 3): Vesper-9 counts in credits, from its bundle to the screen."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def test_a_credit_world_says_every_amount_in_credits(launch) -> None:
    play = launch("vesper")
    assert play.simulation()["world_model"]["currency"]["units"][0]["plural"] == "credits"
    purse = play.purse()

    bought = play.turn("I buy a Stim Patch from Pell Sato.")
    said = bought["visible_response"]["plain_text"]
    assert "You pay 10 credits to Pell Sato" in said, said
    assert not any(word in said for word in (" gold", " silver", " copper")), said
    assert play.purse() == purse - 10  # stored as internal units, as before

    shown = _purse(play)
    assert {key: shown[key] for key in ("total", "said")} == {"total": purse - 10, "said": f"{purse - 10} credits"}


def test_a_world_that_names_no_money_keeps_gold_silver_and_copper(launch) -> None:
    play = launch("starter")
    assert "currency" not in play.simulation()["world_model"]
    shown = _purse(play)
    assert shown["total"] == play.purse() and "credit" not in shown["said"]


def _purse(play) -> dict:
    """The purse as the play screen's session route sends it."""
    response = play.client.get(f"/api/rpg/sessions/{play.session_id}")
    assert response.status_code == 200, response.text[:300]
    return response.json()["session"]["purse"]
