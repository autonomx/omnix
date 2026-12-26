"""The hero's perks in a fight (docs/rpg/design/perks-and-styles.md, 4.2; scenarios 11 to 22): the blow struck back, the
blow taken for a companion, the free steps, what stays held, a foe nobody has hurt, and the points of a felled foe."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules import held_abilities, perks
from app.apps.rpg.rules.combat import blows, fight_perks, hero_turn, walking
from app.apps.rpg.rules import action_points as points
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.fight_core import HURT
from app.apps.rpg.rules.combat.runtime_turns import next_turn
from app.apps.rpg.rules.powers import contract, risk
from app.apps.rpg.rules.powers.blow import PowerBlow
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.perk_kit import row
from tests.unit.rpg.test_companions_on_the_grid import FRONT, ROOM, SHARP, T1, TOUGH, _fight, _say, _turn
from tests.unit.rpg.test_fight_on_the_grid import BOW, _grid
from tests.unit.rpg.test_foe_powers import BRAM, COLD, HAG, MIRA, ONE, STORM, Play, _hag, _met, _of
from tests.unit.rpg.test_held_abilities import CRY, _use
from tests.unit.rpg.test_powers import SURE, _ability

TWO = "enemy:creature-troll:2"
BLADES = "blades"
CLAWS = {**SURE, "points": 8, "attacks": [{"name": "claw", "points": 4, "damage_min": 1, "damage_max": 1}]}  # twice a turn
KEEN = {**HAG, "damage_min": 9, "damage_max": 9}  # never misses, and hits for nine


def _sword(name: str = "Iron Sword", kind: str = "blade") -> dict[str, Any]:
    return {"item_id": "item:arm", "name": name, "equipment": {"slot": "main_hand", "stats": {"damage_min": 4, "damage_max": 4}},
            "gear": {"definition_id": "def:arm", "kind": kind, "slot": "main_hand",
                     "table": [{"from": 1, "to": 20, "stats": {"damage_min": 4, "damage_max": 4}}]}}


def _gifted(document: dict[str, Any], *keeps: str, stronger: bool = False, weapon: dict[str, Any] | None = None,
            words: tuple[str, ...] = ("sword", "blade", "cutlass")) -> dict[str, Any]:
    """The hero with perks of one weapon skill, and a sword in hand (``weapon``: {} for empty hands)."""
    player = document["simulation_state"]["player_state"]
    player["skills"] = {**player.get("skills", {}), BLADES: {"level": 3, "xp": 0, "role": "weapon", "words": list(words)}}
    player["growth"] = {**player.get("growth", {}), "perks": [row(one, stronger=stronger, skill=BLADES) for one in keeps]}
    held = _sword() if weapon is None else weapon
    if held:
        player.setdefault("inventory_state", {}).update(items=[deepcopy(held)], equipment={"main_hand": held["item_id"]})
    return document


def _play(foe: dict[str, Any], *keeps: str, companions: tuple[str, ...] = (), count: int = 1, **more: Any) -> Play:
    document = _gifted(_met(foe, *companions, count=count), *keeps, **more)
    document["simulation_state"]["combat_state"].pop("party_saw_first", None)  # no other edge than a perk's
    return Play(document)


def _answers(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [one for one in report["other_turns"] if one.get("answer")]


def _acted(blow: dict[str, Any]) -> list[str]:
    return [one["keeps"] for one in blow.get("perks", ())]


def _sim(play: Play | GridFight) -> dict[str, Any]:
    return play.document["simulation_state"]


# -- answer --------------------------------------------------------------------------------------------------------------
def test_the_first_miss_is_answered_and_no_other_before_the_heros_next_turn() -> None:
    """Scenario 11: whoever misses second, and in whatever round."""
    play = _play(CLAWS, "answer", count=2)
    for _ in range(2):  # after the hero's turn a miss is answered again
        report = play.turn("end_turn")
        assert [one["target_id"] for one in _answers(report)] == [ONE]
        rows = report["other_turns"]
        at = rows.index(_answers(report)[0])
        assert rows[at - 1]["actor_id"] == ONE and rows[at - 1]["hit"] is False  # right after the miss
        assert len([one for one in rows if one.get("target_id") == "player" and one.get("hit") is False]) == 4


@pytest.mark.parametrize("more", [{"status_effects": [{"kind": "stunned", "duration_turns": 2, "target_actor_id": "player"}]},
                                  {"reacted": True}, {"loses_turn": True}])
def test_a_hero_with_no_reaction_to_give_answers_nothing(more: dict[str, Any]) -> None:
    play = _play(CLAWS, "answer")
    play.who("player").update(more)
    assert walking.strikes_back(_sim(play), play.combat, {}, ONE, {"hit": False, "target_id": "player"}) is None


def test_the_one_reaction_goes_to_a_miss_or_to_a_foe_who_flees() -> None:
    """Scenario 12, both ways round."""
    missed = {"hit": False, "target_id": "player"}
    play = _play(CLAWS, "answer")
    assert walking.as_it_flees(_sim(play), play.combat, {}, ONE)
    assert walking.strikes_back(_sim(play), play.combat, {}, ONE, missed) is None
    play = _play(CLAWS, "answer")
    assert walking.strikes_back(_sim(play), play.combat, {}, ONE, missed)
    assert walking.as_it_flees(_sim(play), play.combat, {}, ONE) == []


def test_a_shot_a_hit_and_a_blow_at_somebody_else_are_not_answered() -> None:
    """Scenario 13."""
    archer = {**SURE, "attacks": [{"name": "arrow", "mode": "shot", "points": 4, "range": 8, "damage_min": 1, "damage_max": 1}]}
    play = _grid((3, 4), (7, 4), foe={**archer, "moves": "hold"}, holding=_sword())
    _gifted(play.document, "answer")
    shot = play.do("end_turn").report["other_turns"]
    assert [one["hit"] for one in shot if one.get("target_id") == "player"] and not [one for one in shot if one.get("answer")]
    play = _play(CLAWS, "answer", companions=(MIRA,))
    for blow in ({"hit": True, "target_id": "player"}, {"hit": False, "target_id": MIRA}):
        assert walking.strikes_back(_sim(play), play.combat, {}, ONE, blow) is None


def test_an_answer_does_half_and_the_masterys_does_all() -> None:
    done = {}
    for stronger in (False, True):
        play = _play({**CLAWS, "armor": 0}, "answer", stronger=stronger)
        done[stronger] = _answers(play.turn("end_turn"))[0]
    assert done[True]["damage_applied"] // 2 == done[False]["damage_applied"] > 0
    assert done[False]["halved"] and "halved" not in done[True] and _acted(done[False]) == ["answer"]


def test_an_answer_that_fells_the_foe_ends_its_turn_and_the_fight() -> None:
    """Scenario 14: its second blow never comes, and the fight ends as any other does."""
    play = _play(CLAWS, "answer")
    play.who()["hp"] = 1
    report = play.turn("end_turn")
    assert [bool(one.get("answer")) for one in report["other_turns"] if "hit" in one] == [False, True]
    assert not play.combat.get("active")
    play = _play({**CLAWS, "creature_kind": "undead"}, "answer", count=2)
    play.who()["hp"] = 1
    report = play.turn("end_turn")
    assert len([one for one in _of(report, ONE) if "hit" in one]) == 1 and len([one for one in _of(report, TWO) if "hit" in one]) == 2
    assert play.combat["active"]


def test_the_answers_dice_are_shown_and_it_is_told() -> None:
    play = _play(CLAWS, "answer")
    report = play.turn("end_turn")
    assert any(one["label"].startswith("You strike back") for one in report["rolls"])
    assert "dice" not in _answers(report)[0]


# -- the weapon ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("weapon", "works"), [
    (_sword("Sea Cutlass"), True), (_sword("Oathkeeper"), True), (_sword("Black Cudgel", "blunt"), False), (BOW, False), ({}, False)])
def test_a_blades_perks_work_with_a_blade_alone(weapon: dict[str, Any], works: bool) -> None:
    """Scenario 15."""
    play = _play(CLAWS, "answer", "step_between", "first_steps", "keep_hold", "fresh_foe", "press_on", companions=(MIRA,), weapon=weapon)
    simulation, combat = _sim(play), play.combat
    fight_perks.enter(simulation, combat)
    combat["held"] = {"ability_id": "cry", "started_at": 0, "turns_left": 3}
    assert (fight_perks.takes(simulation, deepcopy(combat), ONE, MIRA).who == "player") is works
    assert (fight_perks.fresh(simulation, combat, ONE) is not None) is works
    assert (fight_perks.keeps_hold(simulation, deepcopy(combat)) is not None) is works
    assert fight_perks.free_steps(simulation, combat) == (points.FREE_STEPS if works else 0)
    hero_turn.pay(combat, 4)
    assert bool(fight_perks.press_on(simulation, combat, {"defeated": True})) is works
    assert (walking.strikes_back(simulation, combat, {}, ONE, {"hit": False, "target_id": "player"}) is not None) is works


# -- step_between --------------------------------------------------------------------------------------------------------
def test_the_hero_takes_a_blow_aimed_at_a_companion_once_a_turn() -> None:
    play = _play(KEEN, "step_between", companions=(MIRA,))
    play.who()["engaged"] = ["player", MIRA]
    simulation, combat = _sim(play), play.combat
    first, second = (blows.strike(simulation, combat, {}, ONE, MIRA) for _ in range(2))
    assert (first["target_id"], first["stepped_between"], _acted(first)) == ("player", MIRA, ["step_between"])
    assert first["target_defense"] == play.who("player")["defense"] + int(play.who("player").get("unspent") or 0)
    assert second["target_id"] == MIRA and "stepped_between" not in second


def test_a_companion_already_guarded_is_struck_for_once_and_the_reaction_is_kept() -> None:
    """Scenario 16."""
    play = _play(KEEN, "step_between", companions=(MIRA, BRAM))
    play.who(BRAM)["guards"] = MIRA
    blow = blows.strike(_sim(play), play.combat, {}, ONE, MIRA)
    assert blow["target_id"] == BRAM and blow["guarded_by"] == BRAM and not play.who("player").get("reacted")


@pytest.mark.parametrize("power", [COLD, STORM])
def test_a_power_aimed_at_one_is_taken_and_an_area_strikes_everyone_in_it(power: dict[str, Any]) -> None:
    play = Play(_gifted(_met(_hag({**power, "damage_min": 20, "damage_max": 20}), MIRA), "step_between"))
    play.who()["engaged"] = [MIRA, "player"]
    names = [MIRA] if power is COLD else ["player", MIRA]
    play.who()["preparing"] = {"power": 0, "name": power["name"], "target_id": MIRA, "lost": 0, "names": names, "told": True}
    struck = [one for one in _of(play.turn("end_turn")) if one.get("power")]
    assert sorted(one["target_id"] for one in struck) == (["player"] if power is COLD else [MIRA, "player"])
    assert any(one.get("stepped_between") for one in struck) is (power is COLD)


def test_what_the_hero_took_is_not_handed_on_to_whoever_guards_them() -> None:
    """Scenario 17, by hand and with a power."""
    for kind in ("attack", "power"):
        play = _play(KEEN, "step_between", companions=(MIRA, BRAM))
        play.who()["engaged"] = ["player", MIRA]
        play.who(BRAM)["guards"] = "player"
        combat = play.combat
        taken = fight_perks.takes(_sim(play), combat, ONE, MIRA)
        power = PowerBlow(contract.power_of(_ability()), 5, 5, terms=[]) if kind == "power" else None  # type: ignore[arg-type]
        blow = blows.strike(_sim(play), combat, {}, ONE, MIRA, kind=kind, settled=taken, power=power)
        assert blow["target_id"] == "player" and blow["stepped_between"] == MIRA and "guarded_by" not in blow
        assert len([one for one in combat["combat_log"] if one["kind"] == kind]) == 1


def test_a_shot_at_a_companion_meets_the_heros_own_cover() -> None:
    rows = ["." * 14, "." * 14, "...c..........", "." * 14, "." * 14]
    archer = {**SHARP, "moves": "hold", "attacks": [{"name": "arrow", "mode": "shot", "points": 8, "range": 12, "damage_min": 2, "damage_max": 2}]}
    play = _fight(rows, (2, 2), {MIRA: {"cell": (2, 3), "role": FRONT, "hp": 20, "max_hp": 90}}, (10, 2), foe=archer)
    _say(play, MIRA, "stay")
    _gifted(play.document, "step_between")
    play.field.read(play.combat)
    heros, hers = (play.field.shot(play.combat, T1, one) for one in ("player", MIRA))
    assert heros != hers and heros  # the hero alone stands behind something
    play.who(T1)["tactics"] = "weakest"
    shot = next(one for one in _turn(play) if one.get("actor_id") == T1 and "hit" in one)
    assert (shot["target_id"], shot["stepped_between"], shot["cover"]) == ("player", MIRA, heros)


def test_the_mastery_halves_what_is_left_after_armour_and_never_to_nothing() -> None:
    for harm, does in ((9, 4), (1, 1)):
        play = _play({**KEEN, "damage_min": harm, "damage_max": harm}, "step_between", stronger=True, companions=(MIRA,))
        play.who()["engaged"] = ["player", MIRA]
        play.who("player")["armor"] = 0
        assert blows.strike(_sim(play), play.combat, {}, ONE, MIRA)["damage_applied"] == does
    play = _play(KEEN, "step_between", stronger=True, companions=(MIRA,))
    play.who()["engaged"] = ["player", MIRA]
    hush = contract.power_of(_ability("Hush", harm=None, carried_by=None, effect_ops=[
        {"op": "apply_status", "status": "silenced", "target": "enemy"}]))
    assert hush is not None
    blow = blows.strike(_sim(play), play.combat, {}, ONE, MIRA, kind="power", power=PowerBlow(hush, 0, 0, terms=[]),
                        settled=fight_perks.takes(_sim(play), play.combat, ONE, MIRA))
    assert blow["target_id"] == "player" and blow["damage_applied"] == 0 and "halved" not in blow


def test_on_the_map_only_one_beside_the_hero_is_stepped_in_for() -> None:
    for cell, taker in (((5, 5), "player"), ((5, 7), MIRA)):
        play = _fight(ROOM, (5, 4), {MIRA: {"cell": cell, "role": FRONT, "hp": 400, "max_hp": 400}}, (6, 6), foe=SHARP)
        _gifted(play.document, "step_between")
        assert fight_perks.takes(_sim(play), play.combat, T1, MIRA).who == taker


def test_a_companion_who_walks_is_stepped_in_for_from_where_they_are_by_then() -> None:
    """The blow drawn by a walk is judged where the walker stands as it falls, and not where they set out."""
    away = ((4, 4), (5, 3), (6, 3), (7, 3), (8, 3), (9, 3), (10, 3))  # past the foe, five squares from the hero by then
    past = ((9, 4), (8, 4), (7, 4), (6, 4), (5, 5), (4, 5))  # struck at right beside the hero
    through = ((6, 4), (5, 4), (4, 4), (3, 4))  # struck at in the hero's own square
    for hero, foe, path, taker in (((3, 4), (7, 4), away, MIRA), ((5, 4), (7, 3), past, "player"),
                                   ((5, 4), (6, 3), through, "player")):
        play = _fight(ROOM, hero, {MIRA: {"cell": path[0], "role": FRONT, "hp": 400, "max_hp": 400}}, foe, foe=SHARP)
        _gifted(play.document, "step_between")
        play.field.read(play.combat)
        made: list[dict[str, Any]] = []
        walking.goes(_sim(play), play.combat, {}, play.field, MIRA, path, made)
        struck = [one for one in made if one.get("actor_id") == T1 and "hit" in one]
        assert struck and struck[0]["target_id"] == taker
        assert bool(play.who("player").get("reacted")) is (taker == "player")


def test_in_a_text_fight_a_foe_neither_of_them_fights_is_not_stepped_before() -> None:
    play = _play(KEEN, "step_between", companions=(MIRA,), count=2)
    play.who(ONE)["engaged"], play.who(TWO)["engaged"] = ["player"], [MIRA]
    assert fight_perks.takes(_sim(play), deepcopy(play.combat), TWO, MIRA).who == MIRA
    play.who(ONE)["engaged"] = ["player", MIRA]  # shoulder to shoulder against one foe
    assert fight_perks.takes(_sim(play), deepcopy(play.combat), TWO, MIRA).who == "player"


# -- fresh_foe -----------------------------------------------------------------------------------------------------------
def _edge(play: Play | GridFight, foe: str = ONE) -> bool:
    fight_perks.enter(_sim(play), play.combat)
    return fight_perks.fresh(_sim(play), play.combat, foe) is not None


def test_the_first_blow_at_a_fresh_foe_is_at_advantage_and_a_miss_spends_it() -> None:
    """Scenario 18."""
    play = _play({**SURE, "defense": 45}, "fresh_foe")
    assert _edge(play)
    first, second = (blows.strike(_sim(play), play.combat, {}, "player", ONE, number=at) for at in (1, 2))
    assert not first["hit"] and first["edge"] == "advantage" and _acted(first) == ["fresh_foe"]
    assert not second.get("edge") and not second.get("perks")


def test_a_power_of_the_heros_own_has_no_edge_and_a_harmless_one_spends_nothing() -> None:
    play = _play({**SURE, "defense": 90}, "fresh_foe")
    _edge(play)
    power = PowerBlow(contract.power_of(_ability()), 5, 5, terms=[])  # type: ignore[arg-type]
    missed = blows.strike(_sim(play), play.combat, {}, "player", ONE, kind="power", power=power)
    assert not missed["hit"] and not missed.get("edge") and _edge(play)
    play.who()["defense"] = -40
    assert blows.strike(_sim(play), play.combat, {}, "player", ONE, kind="power", power=power)["hit"] and not _edge(play)


def test_a_power_the_weapon_carries_and_a_bomb_have_no_edge_and_leave_the_first_blow_fresh() -> None:
    carried = PowerBlow(contract.power_of(_ability(carried_by="weapon")), 0, 0, terms=[])  # type: ignore[arg-type]
    assert not carried.power.own
    for how in ({"power": carried}, {"attack": {"name": "bomb", "damage_min": 3, "damage_max": 3}}):
        play = _play({**SURE, "defense": 90}, "fresh_foe")
        assert _edge(play)
        missed = blows.strike(_sim(play), play.combat, {}, "player", ONE, **how)
        assert not missed["hit"] and not missed.get("edge") and not missed.get("perks") and _edge(play)
        play.combat.pop("watched")  # a perk bought now reads the fight's log, and finds no blow of the weapon's alone
        assert _edge(play)


def test_a_companions_blow_hurts_a_foe_and_healing_does_not_undo_it() -> None:
    """Scenario 19: ``blows.strike``, the first of the four places a foe loses health."""
    play = _play(SURE, "fresh_foe", companions=(MIRA,))
    _edge(play)
    assert blows.strike(_sim(play), play.combat, {}, MIRA, ONE)["hit"] and play.who()[HURT]
    play.who()["hp"] = play.who()["max_hp"]
    assert not _edge(play)


def test_poison_or_bleeding_hurts_a_foe() -> None:
    play = _play(SURE, "fresh_foe")
    _edge(play)
    play.who()["status_effects"] = [{"kind": "poisoned", "duration_turns": 3, "damage_per_turn": 2, "target_actor_id": ONE}]
    after = next_turn(play.combat)
    assert after["participants"][ONE]["hp"] < after["participants"][ONE]["max_hp"] and after["participants"][ONE][HURT]


def test_a_foes_own_power_turned_on_it_hurts_it() -> None:
    play = _play(SURE, "fresh_foe")
    _edge(play)
    _sim(play)["world_model"]["powers"]["sources"][0]["risk"] = "backlash"
    power = contract.power_of(_ability())
    assert power is not None
    assert risk.backlash(_sim(play), play.combat, ONE, power, {"attack_roll": 1}, low=4, high=8, price=4)
    assert play.who()[HURT]


def test_burning_ground_hurts_a_foe() -> None:
    from tests.unit.rpg.test_ground_of_a_fight import _lit

    play = _fight(ROOM, (2, 4), {}, (12, 4), foe={**TOUGH, "moves": "hold"})
    _gifted(play.document, "fresh_foe")
    assert _edge(play, T1)
    _lit(play, (12, 4))
    _turn(play)
    assert play.who(T1)[HURT] and not _edge(play, T1)


def test_a_foe_who_came_hurt_or_was_guarded_by_another_is_judged_by_the_one_struck() -> None:
    play = _play(SURE, "fresh_foe", count=2)
    play.who(TWO)["hp"] -= 1
    assert _edge(play) and not _edge(play, TWO)
    play.who(ONE)["leader"] = True
    play.who(TWO)["tactics"] = "protect"
    blow = blows.strike(_sim(play), play.combat, {}, "player", ONE)
    assert blow["target_id"] == TWO and not blow.get("perks")  # the guard took it, and the guard isn't fresh


def test_no_marks_are_kept_for_a_hero_without_the_perk() -> None:
    play = _play(CLAWS, "answer")
    play.turn("attack", "troll")
    assert not {fight_perks.TRIED, HURT} & set(play.who()) and "watched" not in play.combat
    play = _play(CLAWS, "fresh_foe")
    play.turn("attack", "troll")
    assert {fight_perks.TRIED, HURT} <= set(play.who())


def test_a_perk_bought_in_the_middle_of_a_fight_reads_what_was_tried() -> None:
    play = _play({**SURE, "defense": 45}, count=2)
    blows.strike(_sim(play), play.combat, {}, "player", ONE)
    # A line of the log that names a foe but is no blow, such as a walk towards it, tried nothing.
    play.combat["combat_log"].append({"actor_id": "player", "target_id": TWO, "action": "move"})
    _gifted(play.document, "fresh_foe")
    assert not _edge(play) and _edge(play, TWO)


# -- keep_hold -----------------------------------------------------------------------------------------------------------
OGRE = {**HAG, "damage_min": 170, "damage_max": 170}  # each blow a heavy one of the hero's 400


def _holding(*keeps: str) -> Play:
    play = Play(_gifted(_met(OGRE), *keeps))
    play.document = _use(play.document, CRY)
    held_abilities.enter(_sim(play), play.combat)
    assert play.combat["held"]
    return play


def test_the_first_heavy_blow_ends_nothing_held_and_the_second_does() -> None:
    """Scenario 20: the damage and the wound are the same."""
    plain, kept = _holding(), _holding("keep_hold")
    wounds: list[dict[str, Any]] = [{}, {}]
    without, first = (blows.strike(_sim(play), play.combat, wound, ONE, "player") for play, wound in zip((plain, kept), wounds, strict=True))
    assert plain.combat["held"]["ended"] == "heavy_blow" and not kept.combat["held"].get("ended")
    assert without["damage_applied"] == first["damage_applied"] and without["wounded"] and first["wounded"]
    assert len(wounds[0]["player"]) == len(wounds[1]["player"]) and _acted(first) == ["keep_hold"]
    blows.strike(_sim(kept), kept.combat, wounds[1], ONE, "player")
    assert kept.combat["held"]["ended"] == "heavy_blow"


def test_a_heavy_blow_with_nothing_held_uses_nothing_up_and_going_down_ends_it_all_the_same() -> None:
    """Scenario 21."""
    play = Play(_gifted(_met(OGRE), "keep_hold"))
    assert "perks" not in blows.strike(_sim(play), play.combat, {}, ONE, "player") and fight_perks.HOLD_KEPT not in play.combat
    down = _holding("keep_hold")
    down.who("player")["hp"] = 100
    blows.strike(_sim(down), down.combat, {}, ONE, "player")
    assert down.combat["held"]["ended"] and fight_perks.HOLD_KEPT not in down.combat


# -- press_on and first_steps --------------------------------------------------------------------------------------------
def test_a_felled_foe_gives_points_back_once_and_never_above_the_turns_own() -> None:
    """Scenario 22."""
    play = _play(CLAWS, "press_on", count=3)
    for one in (ONE, TWO, "enemy:creature-troll:3"):
        play.who(one).update(hp=1)
    most, price = hero_turn.most(play.combat), points.weapon_price("blade")
    back = []
    for key in ("a", "b"):
        turn = fight(_sim(play), action="attack", target_ref="troll", turn_key=key)
        assert turn is not None and not turn.refused and turn.report["defeated"]
        play.document, _ = reduce(play.document, turn.changes)
        back.append(turn.report.get("points_back"))
        assert key == "b" or hero_turn.left(play.combat) == most - price + 2
    assert back == [2, None]
    simulation, combat = _sim(play), play.combat
    hero_turn.begin(simulation, combat)
    hero_turn.pay(combat, 1)
    assert fight_perks.press_on(simulation, combat, {"defeated": True})["points_back"] == 1 and hero_turn.left(combat) == most
    assert perks.KEEPS["press_on"].stronger and points.PRESS_ON == {False: 2, True: 3}


def test_the_first_two_points_of_walking_are_free_and_add_nothing_when_unused() -> None:
    walked = _grid((2, 4), (14, 4), foe={**TOUGH, "moves": "hold"}, holding=_sword())
    _gifted(walked.document, "first_steps")
    had = walked.left
    for to, left in (((3, 4), had), ((4, 4), had), ((5, 4), had - 1)):
        assert not walked.do("step", to=to).refused and walked.left == left
    still = _grid((2, 4), (14, 4), foe={**TOUGH, "moves": "hold"}, holding=_sword())
    _gifted(still.document, "first_steps")
    assert hero_turn.view(still.combat)["end_defence"] == points.unspent(had, had)


def test_hard_ground_still_costs_double_and_closing_in_text_costs_two() -> None:
    muddy = ["." * 16, "..~~~...........", "." * 16]
    play = _grid((1, 1), (14, 1), rows=muddy, foe={**TOUGH, "moves": "hold"}, holding=_sword())
    _gifted(play.document, "first_steps")
    had = play.left
    play.do("step", to=(2, 1))
    assert play.left == had
    text = Play(_gifted(_met(TOUGH, clear=True), "first_steps"))
    turn = fight(_sim(text), action="close_in", target_ref="troll", turn_key="1")
    assert turn is not None and not turn.refused and turn.report["hero_turn"]["points_left"] == hero_turn.most(text.combat) - 2


def test_an_answer_on_the_map_needs_the_foe_in_reach() -> None:
    play = _grid((5, 4), (6, 4), foe=TOUGH, holding=_sword())
    _gifted(play.document, "answer")
    turn = play.do("end_turn").report["other_turns"]
    assert [one["target_id"] for one in turn if one.get("answer")] == [T1]
    play.who(T1)["cell"] = [9, 4]
    play.field.read(play.combat)
    hero_turn.begin(_sim(play), play.combat)
    assert walking.strikes_back(_sim(play), play.combat, {}, T1, {"hit": False, "target_id": "player"}) is None
