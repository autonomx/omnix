"""Playthrough: fights won, lost and fled, and the tactical grid (RQ-0.3)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.health.injuries import BEATEN
from tests.rpg.playthrough.campaigns import POSTGRES, in_worlds

pytestmark = POSTGRES

FOES = {"aurelia": ("Echo Wolf", "Sky Manta"), "starter": ("Bandit", "Bandit"), "vesper": ("Grey Bloom", "Kestrel Cerberus Squad")}


def _worn_down(play, hp: int = 2) -> None:
    """The hero comes to the fight nearly spent: what lives at the pass is met at its band's level (enemies.md, 7),
    and these tests are about what a lost fight costs, not about a foe strong enough to win it."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    player = session["simulation_state"]["player_state"]
    player["hp"] = hp
    player.setdefault("resources", {}).setdefault("hp", {})["current"] = hp
    save_session(session, compact=False)


def _fight(play, foe: str, *, limit: int = 40) -> int:
    """As many blows as each turn pays for until the fight ends; the number of turns it took."""
    for count in range(1, limit + 1):
        play.whole_turn(f"I keep striking the {foe}.")
        if not play.combat().get("active"):
            return count
    raise AssertionError(f"the fight with {foe} did not end in {limit} turns: {play.combat()}")


@pytest.mark.parametrize("world", in_worlds())
def test_fight_to_victory(launch, world) -> None:
    play, foe = launch(world), FOES[world][0]
    play.to_the_wild()  # creatures are met where no one lives (encounters.md)
    for _ in range(8):  # a creature that flees when hurt may get away (encounters.md): then it earned nothing
        xp, played = int(play.player_state().get("xp") or 0), play.stored()["state"]["played_turns"]
        play.whole_turn(f"I attack the {foe}.")
        combat = play.combat()
        assert combat["active"] is True and combat["current_actor_id"] == "player"
        enemy = next(actor for actor in combat["participants"] if actor.startswith("enemy:"))
        rounds = _fight(play, foe)
        final = play.combat()
        if final["participants"][enemy]["hp"] <= 0:
            break
        if final["ended_reason"] == "party_side_defeated":  # bare hands against the strongest of the road: try again
            _worn_down(play, 100)
            play.to_the_wild()
            continue
        assert int(play.player_state().get("xp") or 0) == xp and "it yields you nothing" in play.model.told()

    assert final["participants"][enemy]["hp"] <= 0  # the creature fell, the hero did not
    assert play.hp() > 0 and play.hp() == final["participants"]["player"]["hp"]
    assert int(play.player_state().get("xp") or 0) > xp  # a won fight earns experience
    assert play.stored()["state"]["played_turns"] == played + 1 + rounds  # however many commands each held (D9)
    assert "falls" in play.model.told().lower() or "defeat" in play.model.told().lower(), play.model.told()


def _minutes(play) -> int:
    return int((play.simulation().get("environment") or {}).get("absolute_minutes") or 0)


@pytest.mark.parametrize("world", in_worlds("aurelia"))
def test_fight_to_defeat_is_a_setback(launch, world) -> None:
    """A lost fight (docs/rpg/design/stakes.md): the hero wakes where they last rested, eight hours later, at a
    quarter of their strength and battered, a fifth of the purse gone; a night's rest ends being battered. A beating may
    leave one injury besides (disease-and-medicine.md, 3), which takes weeks, not a night."""
    play, foe = launch(world), FOES[world][1]
    play.turn("go to Starfall Village")
    play.turn("I rent a room for the night from Orik Stonewake.")
    play.turn("I go to my room and sleep for the night.")
    assert play.player_state().get("rest_point") == "location:aurelia:starfall-village"
    play.turn("go to Skybridge Pass")
    play.clear_the_road()  # what the road brings is not the fight this is about
    purse, minutes = play.purse(), _minutes(play)
    _worn_down(play)
    play.turn(f"I attack the {foe}.")
    _fight(play, foe, limit=60)

    state = play.player_state()
    assert not play.combat().get("active") and play.combat()["ended_reason"] == "party_side_defeated"
    assert play.location() == "location:aurelia:starfall-village"  # back where they last rested
    assert play.hp() == 100 // 4
    battered, *injuries = [condition["kind"] for condition in state.get("conditions") or ()]
    assert battered == "battered" and len(injuries) <= 1 and set(injuries) <= set(BEATEN)
    assert play.purse() == purse - max(1, purse // 5)
    assert _minutes(play) >= minutes + 8 * 60
    assert state.get("defeats") == 1
    told = play.model.told()
    assert "the fight is lost" in told and "8 hours later" in told, told

    play.turn("I rent a room for the night from Orik Stonewake.")  # a full rest ends being battered
    play.turn("I go to my room and sleep for the night.")
    assert [condition["kind"] for condition in play.player_state().get("conditions") or ()] == injuries


@pytest.mark.parametrize("world", in_worlds("aurelia"))
def test_hardcore_defeat_ends_the_campaign(launch, world) -> None:
    play, foe = launch(world, gameplay={"permadeath": True}), FOES[world][1]
    play.to_the_wild()
    _worn_down(play)
    play.turn(f"I attack the {foe}.")
    if play.combat().get("active"):  # the opening blows may already have ended it
        _fight(play, foe, limit=60)
    assert play.simulation()["campaign_end"]["reason"] == "defeated"
    assert "Your story ends here." in play.model.told()
    refused = play.post_turn("look around")
    assert refused.status_code == 409 and refused.json()["detail"]["error"] == "rpg_campaign_ended"


@pytest.mark.parametrize("world", in_worlds())
def test_fleeing_ends_the_fight_and_counts(launch, world) -> None:
    play, foe = launch(world), FOES[world][0]
    play.to_the_wild()
    play.whole_turn(f"I attack the {foe}.")
    assert play.combat()["active"] is True
    hunger, turns = play.survival()["hunger"], play.turn_count()
    play.turn(f"I flee from the {foe}.")
    told = play.model.told()
    assert "You break away" in told or "cuts you off" in told, told
    assert play.turn_count() == turns + 1
    if "You break away" in told:
        assert "parting blow" in told, told  # breaking away costs a blow from each foe standing (RQ-5.1)
        assert not play.combat().get("active")
        assert not (play.stored()["runtime_state"].get("combat_state") or {}).get("active")
    assert play.survival()["hunger"] >= hunger  # time passes in a fight too


def _hero_and_foe(play) -> tuple[list[int], str, list[int]]:
    hero = next(actor for actor in play.map_instance()["snapshot"]["actors"] if actor["actor_id"].startswith("player:"))
    foe, row = next((actor, row) for actor, row in play.combat()["participants"].items() if actor.startswith("enemy:"))
    return hero["cell"], foe, row["cell"]


def _apart(left: list[int], right: list[int]) -> int:
    return max(abs(left[0] - right[0]), abs(left[1] - right[1]))


def test_the_fight_stands_on_the_local_map(launch) -> None:
    """RQ-7.7: the local map follows the hero, and a fight's foe stands on it: beside the hero when the fight
    begins, struck from the grid, left behind by the hero's grid move, and closing in again when it acts."""
    play = launch("aurelia")
    opening = play.map_instance()["map_instance_id"]
    play.to_the_wild()
    here = play.map_instance()
    assert here["map_instance_id"] != opening and here["map_instance_id"].endswith("map-aurelia-skybridge-pass:1")
    assert here["location_id"] == "location:aurelia:skybridge-pass"

    play.turn("I attack the Echo Wolf.")
    assert play.combat()["active"] is True
    hero, foe, cell = _hero_and_foe(play)
    assert _apart(hero, cell) == 1  # beside the hero
    play.turn("I end my turn.")
    attacked = play.tactical_attack(foe)
    assert attacked.status_code == 200, attacked.text[:300]
    if not play.combat().get("active"):
        return  # it fled
    left = play.combat()["hero_turn"]["points_left"]
    assert attacked.json()["tactical"]["points_left"] == left < play.combat()["hero_turn"]["max_points"]
    assert "left." in attacked.json()["lines"][-1] and attacked.json()["suggestions"]  # said at once, and what is next
    hero, foe, cell = _hero_and_foe(play)
    counted, played = play.turn_count(), play.stored()["state"]["played_turns"]
    squares = sorted({(hero[0] + dx, hero[1] + dy) for dx in range(-3, 4) for dy in range(-3, 4)}, key=lambda point: (_apart(list(point), hero), point[::-1]))  # the nearest first: points are left
    far = [target for target in squares if _apart(list(target), cell) >= 2]
    asked = [play.tactical_move(target, submission_id=f"ask-{index}").json() for index, target in enumerate(far)]
    assert any(answer.get("detail", {}).get("asks") == [foe] for answer in asked)  # it will strike as they go: asked first
    marked = {tuple(row["cell"]): row for row in play.grid()["tactical"]["squares"]}  # as the grid marks them
    for target, answer in zip(far, asked):
        if answer.get("detail", {}).get("asks"):
            assert marked[target]["blows"] == 1 and marked[target]["cost"] <= left
    assert _hero_and_foe(play)[0] == hero
    away, moved = next((target, answer) for index, target in enumerate(far)  # the first open square at least two from the foe
                       if (answer := play.tactical_move(target, submission_id=f"move-{index}", leaving=[foe])).status_code == 200)
    back = min(row["cost"] for row in play.grid()["tactical"]["squares"] if _apart(row["cell"], cell) == 1)
    [close_in] = [card for card in moved.json()["suggestions"] if card["label"].startswith("Close in")]
    assert close_in["price"] == back and not close_in["refused"]  # counted from where the walk left them
    assert any(row["kind"] == "early_blow" for row in play.combat()["combat_log"])
    assert _hero_and_foe(play)[2] == cell  # the foe has not acted yet: it stands where it was
    assert _apart(list(away), cell) >= 2
    assert play.turn_count() > counted and play.stored()["state"]["played_turns"] == played  # D9: no turn is over
    refused = play.tactical_attack(foe, submission_id="attack-2")
    assert refused.status_code == 409 and "not within your reach" in refused.text, refused.text[:300]
    play.turn("I defend myself.")
    assert play.stored()["state"]["played_turns"] == played + 1
    if play.combat().get("active"):
        hero, _, cell = _hero_and_foe(play)
        assert _apart(hero, cell) == 1  # it closed in on its turn


def test_a_turn_of_several_actions_takes_a_minute_once_is_told_once_and_can_be_undone_in_the_middle(launch) -> None:
    """action-points.md, 7 and 8: while the hero's turn goes on no minute passes and no narrator speaks; as it ends the
    narrator is given all of it, in order; undo gives back the last action and its points."""
    play = launch("aurelia")
    play.to_the_wild()
    _worn_down(play, 100)
    minutes, told = _minutes(play), len(play.model.writer_payloads)
    first = play.turn("I attack the Echo Wolf.")
    record = play.combat()["hero_turn"]
    assert record["acted"] and record["points_left"] < record["max_points"]
    assert "left." in first["visible_response"]["plain_text"]  # "Six points left."
    before = play.combat()
    second = play.turn("I attack the Echo Wolf.")
    if not play.combat().get("active"):
        return  # two blows felled it
    struck = play.combat()["hero_turn"]
    assert struck["points_left"] < record["points_left"] and struck["blows"] == 2
    assert _minutes(play) == minutes and len(play.model.writer_payloads) == told  # no time, and no one told yet
    undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert undone.status_code == 200, undone.text[:300]
    assert play.combat() == before  # the points, the blow and its dice
    again = play.turn("I attack the Echo Wolf.")
    assert again["visible_response"]["plain_text"] == second["visible_response"]["plain_text"]  # and the same roll again
    ended = play.turn("I end my turn.")
    assert _minutes(play) > minutes and len(play.model.writer_payloads) == told + 1
    assert "You strike at the " in play.model.told() and " twice" in play.model.told(), play.model.told()
    assert play.combat().get("hero_turn", {}).get("told", []) == []
    assert ended["outcome"]["presentation"]["rolls"] is not None


def test_a_step_undone_puts_the_hero_back_and_can_be_taken_again(launch) -> None:
    """rewind.md: the hero's square is the map's own, so an undo moves them back on it (a step can't be had for free);
    and the same step again, on the same turn number, is a new move of the map."""
    play = launch("aurelia")
    play.to_the_wild()
    _worn_down(play, 100)
    play.turn("I attack the Echo Wolf.")
    play.turn("I end my turn.")
    cell = _hero_and_foe(play)[2]
    stood, before = _hero_and_foe(play)[0], play.combat()
    assert before["active"] and _apart(stood, cell) == 1  # it stands beside them
    for _ in range(2):  # undone, then the same once more
        stepped = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
            "command": "I step clear of them.", "card": {"family": "attack", "slots": {"fight_move": "step_clear"}}})
        assert stepped.status_code == 200, stepped.text[:300]
        assert _hero_and_foe(play)[0] != stood
        undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
        assert undone.status_code == 200, undone.text[:300]
        assert _hero_and_foe(play)[0] == stood and play.combat() == before


def test_no_creature_is_met_where_people_live(launch) -> None:
    """RQ-7.7: a wolf is met on the road, not in the guild hall; a quest sends the hero to its own foes."""
    play = launch("aurelia")
    refused = play.turn("I attack the Echo Wolf.")  # Liora Fen lives in the grove
    assert refused["visible_response"]["plain_text"].startswith("No Echo Wolf is here."), refused
    assert play.combat().get("active") is not True


def test_fighting_a_person_costs_trust_and_earns_nothing(launch) -> None:
    """RQ-2.6 part 2: a person present can be fought, by numbers from what they do; the one attacked and everyone
    who sees it trust the hero less; beaten, they yield, for no experience or spoils; and a companion is not turned on."""
    play = launch("starter")  # Bran and Mira in the common room
    xp = int(play.player_state().get("xp") or 0)
    started = play.turn("I attack Bran.")
    combat = play.combat()
    assert combat["active"] is True and combat["participants"]["npc:bran"]["kind"] == "person"
    assert "The fight begins: you against Bran." in started["visible_response"]["plain_text"]
    regard = play.simulation()["relationship_state"]
    assert regard["npc:bran"]["trust"] == -40 and regard["npc:mira"]["trust"] == -15
    assert {row["name"]: row["stance"] for row in play.public()["relationships"]}["Bran"] == "Wary"

    play.turn("I end my turn.")
    guarded = play.turn("I defend myself.")
    assert guarded["visible_response"]["plain_text"].startswith("You raise your guard.")
    last = guarded
    for _ in range(30):
        if not play.combat().get("active"):
            break
        last = play.whole_turn("I keep striking Bran.")
    combat = play.combat()
    assert combat.get("active") is not True and combat["ended_reason"] == "enemy_side_defeated"
    assert "and Bran yields." in last["visible_response"]["plain_text"]
    assert int(play.player_state().get("xp") or 0) == xp  # no experience for beating people


def test_a_companion_is_not_turned_on(launch) -> None:
    play = launch("aurelia")
    play.turn("I ask Liora Fen to join my party as a companion.")
    assert "npc:liora-fen" in play.party()
    refused = play.turn("I attack Liora Fen.")
    assert "You will not turn on Liora Fen." in refused["visible_response"]["plain_text"]
    assert play.combat().get("active") is not True


def test_abilities_in_a_fight_cost_cool_down_and_act(launch) -> None:
    """RQ-2.6 part 2: an ability aimed at a foe opens the fight with it; it costs its stamina or mana and cools down
    for its turns; a control ability leaves its condition on the foe; the hotbar uses the same rule in a fight; a rest restores the
    pools; and a bare "attack" in a fight strikes the foe in front of the hero."""
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("aurelia")
    play.to_the_wild()  # a foe that lives at the pass and stands its ground (a wolf may flee from the first shot)
    session = load_session(play.session_id)
    session["state"]["ability_state"]["unlocked"].append("thornwall")  # bought with points (ability-trees.md)
    save_session(session, compact=False)
    unarmed = play.turn("use Aimed Shot on the Sky Manta")  # the dagger is in hand, the bow in the pack (ammunition.md, 4)
    assert unarmed["visible_response"]["plain_text"] == "Aimed Shot needs a weapon that shoots in your hand."
    assert play.public()["player"]["resources"]["stamina"]["current"] == 100
    play.turn("I equip the Watch Hunting Bow.")
    opened = play.turn("use Aimed Shot on the Sky Manta")
    text = opened["visible_response"]["plain_text"]
    # Met at its level, its rank may name it ("Young Sky Manta", enemies.md, 8).
    assert text.startswith("The fight begins: you against the ") and "Sky Manta." in text.split("\n")[0], text
    assert "You use Aimed Shot." in text
    assert play.public()["player"]["resources"]["stamina"]["current"] == 90
    assert play.inventory()["Arrows"] == 19  # a shot like any other
    assert play.stored()["state"]["ability_state"]["cooldowns"] == {"aimed_shot": 2}  # it runs down with whole turns
    again = play.turn("use Aimed Shot on the Sky Manta")
    assert again["visible_response"]["plain_text"] == "Aimed Shot is not ready yet (2 more turns)."
    play.turn("I end my turn.")
    assert play.stored()["state"]["ability_state"]["cooldowns"] == {"aimed_shot": 1}
    thorns = play.client.post(f"/api/rpg/sessions/{play.session_id}/loadout-action",
                              json={"action": "use_ability", "ability_name": "Thornwall"})
    assert thorns.status_code == 200, thorns.text[:300]
    # Thornwall names the condition it leaves (powers.md); an ability that names none leaves a foe "hindered".
    assert "Sky Manta is pinned, and can't move for a turn." in thorns.json()["event"]["detail"]
    assert "Sky Manta is pinned, and can't move for a turn." in thorns.json()["event"]["detail"]
    assert play.public()["player"]["resources"]["mana"]["current"] == 12  # Aether, stored as the power pool
    struck = play.turn("attack")
    assert struck["outcome"]["planned_action"] == "fight"
    for _ in range(20):
        if not play.combat().get("active"):
            break
        play.whole_turn("I keep striking the Sky Manta.")
    play.turn("I make camp and sleep for the night.")
    resources = play.public()["player"]["resources"]
    assert resources["stamina"]["current"] == 100 and resources["mana"]["current"] == 30


def test_a_won_fight_raises_a_level_whose_points_wait_and_then_buy(launch) -> None:
    """RQ-5.3, ability-trees.md: the one curve levels the hero, with health and two points that wait without
    blocking play; a point raises an attribute by 1, at most once a level."""
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("aurelia")
    play.to_the_wild()
    session = load_session(play.session_id)
    session["simulation_state"]["player_state"]["xp"] = 95  # five short of level 2
    session["state"]["player"]["xp"] = {"current": 95, "max": 100}
    save_session(session, compact=False)
    pools = session["simulation_state"]["player_state"]["resources"]
    most = {name: int(pools.get(name, {}).get("max") or 0) for name in ("stamina", "mana")}
    for _ in range(20):
        play.whole_turn("I keep striking the Echo Wolf.")
        if not play.combat().get("active"):
            break
    player = play.player_state()
    assert player["level"] == 2 and player["unspent_points"] == 2
    assert player["resources"]["hp"]["max"] == 105  # 5 more health a level (constitution 10)
    for name, before in most.items():  # stamina and mana grow too, for a hero who has them (attributes of 10)
        assert player["resources"][name]["max"] == (before + 5 if before else 0), name
    play.turn("look around")  # play goes on while the points wait
    raised = play.turn("raise my strength")
    assert raised["visible_response"]["plain_text"] == "You spend a point: your strength rises to 11."
    assert play.player_state()["stats"]["strength"] == 11 and play.player_state()["unspent_points"] == 1
    again = play.turn("raise my strength")  # +1 a level: the second waits for level 3
    assert play.player_state()["stats"]["strength"] == 11 and play.player_state()["unspent_points"] == 1 and again


def test_constitution_raised_with_a_point_counts_for_the_level_gained(launch) -> None:
    """The tree view's +1 is a card like a typed line: constitution 11 -> 12 adds a level's worth of its modifier
    (+1) to health and stamina for level 2 (progression.md)."""
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("aurelia")
    session = load_session(play.session_id)
    session["simulation_state"]["player_state"].update(level=2, unspent_points=1)
    session["simulation_state"]["player_state"].setdefault("stats", {})["constitution"] = 11
    save_session(session, compact=False)
    before = play.player_state()["resources"]
    card = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
        "command": "raise constitution", "card": {"family": "grow", "slots": {"choice": "attribute:constitution"}}})
    assert card.status_code == 200, card.text[:300]
    player = play.player_state()
    assert player["stats"]["constitution"] == 12 and player["unspent_points"] == 0
    assert player["resources"]["hp"]["max"] == before["hp"]["max"] + 1
    if int(before.get("stamina", {}).get("max") or 0):
        assert player["resources"]["stamina"]["max"] == before["stamina"]["max"] + 1
