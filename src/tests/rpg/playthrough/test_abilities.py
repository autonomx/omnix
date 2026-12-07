"""RQ-2.4 part 3: the loadout's abilities are turns (combat.md, ability-trees.md).

Out of a fight an ability is paid for and begins its cooldown, its heal heals and what it restores comes back; a
striking one needs a foe. The hotbar holds the hero's active abilities, one to a slot. An ability is bought with the
hero's points from the world's tree, so only when they have enough; a skill's rank also waits for its practice.
"""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def _ability(play, action: str, **fields):
    return play.client.post(f"/api/rpg/sessions/{play.session_id}/loadout-action", json={"action": action, **fields})


def _knows(play, *ability_ids: str) -> None:
    """The hero bought these with points (a Wayfarer of Aurelia starts with its path's tier-1 abilities: Aimed Shot,
    Trail Sense and Make Camp)."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    unlocked = session["state"]["ability_state"]["unlocked"]
    session["state"]["ability_state"]["unlocked"] = [*unlocked, *(row for row in ability_ids if row not in unlocked)]
    save_session(session, compact=False)


def test_an_ability_out_of_a_fight_is_paid_for_and_what_it_restores_comes_back(launch) -> None:
    play = launch("aurelia")
    sensed = play.turn("use Trail Sense")
    assert sensed["outcome"]["planned_action"] == "ability"
    assert play.public()["player"]["resources"]["stamina"]["current"] == 95

    camp = _ability(play, "use_ability", ability_name="Make Camp")  # from the ability tree: the same rule
    assert camp.status_code == 200, camp.text[:300]
    assert "12 stamina comes back to you." in camp.json()["event"]["detail"]
    assert play.public()["player"]["resources"]["stamina"]["current"] == 100  # its pool keeps its maximum
    assert play.stored()["state"]["ability_state"]["cooldowns"] == {"make_camp": 4}

    again = _ability(play, "use_ability", ability_name="Make Camp")
    assert again.status_code == 409 and "not ready yet" in again.json()["detail"]["detail"]

    aimed = _ability(play, "use_ability", ability_name="Aimed Shot")
    assert aimed.status_code == 409
    assert aimed.json()["detail"]["detail"] == "Aimed Shot needs a foe to aim at."
    assert play.public()["player"]["resources"]["stamina"]["current"] == 100  # nothing was paid


def test_the_hotbar_holds_the_heros_active_abilities(launch) -> None:
    play = launch("aurelia")
    _knows(play, "volley")
    revision = play.revision()
    put = _ability(play, "assign_hotbar", ability_name="Volley", hotbar_slot="7")
    assert put.status_code == 200, put.text[:300]
    state = play.stored()["state"]
    assert state["hotbar"]["7"] == "volley" == state["ability_state"]["hotbar"]["7"]
    assert play.revision() == revision + 1  # committed as a turn, with no time passing
    assert play.stored()["state"]["turn_count"] == state["turn_count"]

    cleared = _ability(play, "remove_hotbar", hotbar_slot="7")
    assert cleared.status_code == 200
    assert "7" not in play.stored()["state"]["hotbar"]

    unknown = _ability(play, "assign_hotbar", ability_name="Blink", hotbar_slot="8")  # in the tree, not learned
    assert unknown.status_code == 409 and unknown.json()["detail"]["detail"] == "You do not know that ability."
    outside = _ability(play, "assign_hotbar", ability_name="Make Camp", hotbar_slot="11")
    assert outside.status_code == 409 and outside.json()["detail"]["detail"] == "The hotbar has slots 1 to 10."


def test_points_buy_an_ability_and_a_skills_rank_once_its_practice_is_full(launch) -> None:
    """ability-trees.md: the tree view's Buy is a turn; what the hero cannot buy yet is refused with what it needs,
    and no turn is taken."""
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("aurelia")
    early = _ability(play, "grow", choice="ability:shield_rush")
    assert early.status_code == 409
    assert early.json()["detail"]["detail"] == "Shield Rush needs 2 points."

    session = load_session(play.session_id)
    session["simulation_state"]["player_state"].update(level=2, unspent_points=3)
    fighting = session["simulation_state"].setdefault("combat_state", {}).get("active")
    session["simulation_state"]["combat_state"]["active"] = True  # mid-fight, as a line saying it is refused
    save_session(session, compact=False)
    in_a_fight = _ability(play, "grow", choice="ability:shield_rush")
    assert in_a_fight.status_code == 409 and in_a_fight.json()["detail"]["error"] == "growth_in_a_fight"
    session = load_session(play.session_id)
    session["simulation_state"]["combat_state"]["active"] = fighting
    save_session(session, compact=False)
    revision = play.revision()
    learned = _ability(play, "grow", choice="ability:shield_rush")
    assert learned.status_code == 200, learned.text[:300]
    assert learned.json()["event"]["detail"] == "You spend 2 points: you learn Shield Rush."
    assert "shield_rush" in play.stored()["state"]["ability_state"]["unlocked"]
    assert play.player_state()["unspent_points"] == 1 and play.revision() == revision + 1

    unpractised = _ability(play, "grow", choice="skill:archery")
    assert unpractised.status_code == 409
    assert unpractised.json()["detail"]["detail"] == "Archery rank 2 needs practice (0/100)."
    session = load_session(play.session_id)
    session["simulation_state"]["player_state"]["skills"]["archery"].update(practiced=2, xp=0)
    save_session(session, compact=False)
    ranked = _ability(play, "grow", choice="skill:archery")
    assert ranked.status_code == 200, ranked.text[:300]
    assert ranked.json()["event"]["detail"] == "You spend a point: Archery rises to rank 2 (+1 damage)."
    assert play.player_state()["skills"]["archery"]["level"] == 2 and play.player_state()["unspent_points"] == 0
