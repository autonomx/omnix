"""Playthrough: the word that a fight is going nowhere, as the player gets it (improvements-after-vesper-9.md, 2)."""
from __future__ import annotations

from app.apps.rpg.rules.combat.going_nowhere import OVER_ROUNDS
from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def _five_rounds_for_nothing(play) -> None:
    """The fight as it stands after five rounds in which nothing the hero did told."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    combat = session["simulation_state"]["combat_state"]
    foes = [row for row in combat["participants"].values() if row.get("side") == "enemy"]
    for foe in foes:
        foe["hp"] = foe["max_hp"] = 400
    now, had = int(combat.get("round") or 1), sum(foe["hp"] for foe in foes)
    combat["round"] = now + OVER_ROUNDS
    combat["foes_health"] = {"seen": [[now + passed, had] for passed in range(OVER_ROUNDS)]}
    save_session(session, compact=False)


def test_a_fight_going_nowhere_is_said_beside_the_telling_and_not_every_round(launch) -> None:
    play = launch("aurelia")
    play.to_the_wild()
    play.whole_turn("I attack the Echo Wolf.")
    assert play.combat()["active"] is True
    _five_rounds_for_nothing(play)

    ended = play.turn("I end my turn.")["outcome"]["presentation"]
    notices = [line for line in ended.get("notices") or () if "going nowhere" in line]
    assert len(notices) == 1 and "break away" in notices[0]  # a way the rules allow, named
    assert "going nowhere" not in play.model.told()
    assert "going nowhere" not in str(play.stored()["state"].get("timeline"))

    again = play.turn("I end my turn.")["outcome"]["presentation"]
    assert not any("going nowhere" in line for line in again.get("notices") or ())
