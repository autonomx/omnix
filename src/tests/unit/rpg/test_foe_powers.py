"""The powers of the hero's foes (docs/rpg/design/powers.md, section 7): which are prepared in the open, what each row of
a foe's turn does, what a prepared one locks and strikes, what stops it, what is told, and the mark's own power."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules import ability_use, creature_kinds, ecology, groups
from app.apps.rpg.rules.combat import afflictions, distance, foe_powers, foe_warnings
from app.apps.rpg.rules.combat.fight import fight
from tests.support.rpg_grid import GridFight, ground
from tests.unit.rpg.test_powers import OPEN, SURE, _simulation

ONE = "enemy:creature-troll:1"
# Struck by anything, tough, and never missing with what it lets off; its claws are harmless.
HAG = {**SURE, "accuracy_bonus": 60, "tactics": "nearest"}
COLD = {"name": "Cold Grip", "power": "magic", "harm": "cold", "points": 4, "range": 6, "damage_min": 6, "damage_max": 6, "rest": 2}
STORM = {**COLD, "name": "Hailstorm", "shape": "burst", "damage_min": 10, "damage_max": 10}
SPARK = {**COLD, "name": "Spark", "harm": "shock", "points": 2, "damage_min": 1, "damage_max": 1}
MIRA, BRAM = "npc:mira", "npc:bram"


def _hag(*powers: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {**HAG, "powers": [deepcopy(power) for power in powers], **more}


def _met(foe: dict[str, Any], *companions: str, count: int = 1, first: str = "player", clear: bool = False) -> dict[str, Any]:
    """A fight just begun in text, its order settled: ``first`` acts first, and nobody is engaged if ``clear``."""
    document = _simulation(foe)
    simulation = document["simulation_state"]
    simulation["world_model"]["powers"] = {"sources": [{"source": "magic", "name": "Arcana", "harm_kinds": ["cold"]}],
                                           "harm_kinds": [{"kind": "cold", "name": "Cold"}, {"kind": "shock", "name": "Lightning"}]}
    simulation["player_state"].update(hp=400, resources={"hp": {"current": 400, "max": 400}})
    simulation["player_state"]["party_state"] = {"companions": [
        {"npc_id": one, "name": one[4:].title(), "hp": 90, "max_hp": 90, "level": 3} for one in companions]}
    met = fight(simulation, action="confront", target_ref="troll", turn_key="0", seen_first=True)
    assert met is not None and not met.refused
    document, _ = reduce(document, met.changes)
    combat = document["simulation_state"]["combat_state"]
    for index in range(2, count + 1):
        row = {**deepcopy(combat["participants"][ONE]), "actor_id": f"enemy:creature-troll:{index}"}
        combat["participants"][row["actor_id"]] = row
    foes = [actor for actor in combat["participants"] if actor.startswith("enemy:")]
    order = ["player", *foes, *companions] if first == "player" else [*foes, "player", *companions]
    combat["initiative_order"] = [{"actor_id": one, "initiative": 20 - at} for at, one in enumerate(order)]
    combat.update(turn_index=order.index("player"), current_actor_id="player", round=1)
    for foe_id in foes:
        combat["participants"][foe_id]["engaged"] = [] if clear else ["player"]
    return document


class Play:
    """A fight in text, a hero's whole turn at a time."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.document, self.count = document, 0

    @property
    def combat(self) -> dict[str, Any]:
        return self.document["simulation_state"]["combat_state"]

    def who(self, actor: str = ONE) -> dict[str, Any]:
        return self.combat["participants"][actor]

    def turn(self, action: str = "defend", target: str = "", **more: Any) -> dict[str, Any]:
        """What the others did, by the kind of each line of the report."""
        self.count += 1
        turn = fight(self.document["simulation_state"], action=action, target_ref=target, turn_key=str(self.count), **more)  # type: ignore[arg-type]
        assert turn is not None and not turn.refused, turn
        self.document, _ = reduce(self.document, turn.changes)
        if turn.open:
            return self.turn("end_turn")
        return turn.report


def _of(report: dict[str, Any], actor: str = ONE) -> list[dict[str, Any]]:
    return [row for row in report["other_turns"] if row.get("actor_id") == actor]


def _powers(report: dict[str, Any], actor: str = ONE) -> list[str]:
    return [row["power_name"] for row in _of(report, actor) if row.get("power")]


# -- as it joins ---------------------------------------------------------------------------------------------------------
def test_which_are_prepared_and_which_are_quick() -> None:
    row = _met(_hag(SPARK, STORM, {**SPARK, "condition": "pinned"}, {**SPARK, "condition": "dimmed"},
                    {**COLD, "damage_max": 30}))["simulation_state"]["combat_state"]["participants"][ONE]
    assert [power["prepared"] for power in row["powers"]] == [False, True, True, False, True]
    assert [power.get("strength") for power in row["powers"]] == [2] * 5  # by its level, 3, whether or not a condition is written on it
    assert all(power["rest"] >= 1 for power in row["powers"] if power["prepared"])


def test_the_marks_own_power_is_the_same_each_time_and_one_an_author_wrote_takes_its_place() -> None:
    row = _met({**HAG, "power_user": "magic"})["simulation_state"]
    mine = row["combat_state"]["participants"][ONE]["powers"]
    top = foe_powers.top(row, row["combat_state"]["participants"][ONE])
    assert [(p["name"], p["harm"], p["damage_max"], p["damage_min"], p["prepared"], p["rest"]) for p in mine] == [
        ("Arcana: Cold", "cold", 2 * top, top, True, 2)]
    again = _met({**HAG, "power_user": "magic"})["simulation_state"]["combat_state"]["participants"][ONE]["powers"]
    assert again == mine
    assert _met(_hag(SPARK, power_user="magic"))["simulation_state"]["combat_state"]["participants"][ONE]["powers"][0]["name"] == "Spark"
    assert "powers" not in _met({**HAG, "power_user": "psionics"})["simulation_state"]["combat_state"]["participants"][ONE]
    assert "powers" not in _met({**HAG, "tactics": "caster"})["simulation_state"]["combat_state"]["participants"][ONE]


def test_with_no_list_of_its_sources_the_marks_power_is_never_one_the_hero_cannot_feel() -> None:
    simulation = _met(HAG)["simulation_state"]
    simulation["world_model"]["powers"] = {"sources": [{"source": "magic", "name": "Arcana"}], "harm_kinds": [
        {"kind": kind, "name": kind} for kind in ("signal", "spirit", "heat")]}
    kinds = {foe_powers.joined(simulation, {"definition_id": f"creature:{n}", "level": 3, "power_user": "magic"})["powers"][0]["harm"]
             for n in range(12)}
    assert kinds == {"heat"}


def test_a_powers_damage_is_scaled_to_the_level_its_user_is_met_at() -> None:
    row = {"level": 3, "hp": 30, "damage_min": 2, "damage_max": 6, "attacks": [], "powers": [deepcopy(COLD)]}
    higher = creature_kinds.numbers_at(row, 9)
    assert higher["powers"][0]["damage_max"] > 6 and row["powers"][0]["damage_max"] == 6
    assert creature_kinds.numbers_at(row, 3).get("powers", row["powers"]) == row["powers"]


# -- its turn ------------------------------------------------------------------------------------------------------------
def test_a_quick_one_is_used_once_and_rests() -> None:
    play = Play(_met(_hag(SPARK)))
    assert _powers(play.turn()) == ["Spark"]
    assert play.who()["powers"][0]["resting"] == 2
    assert [_powers(play.turn()) for _ in range(3)] == [[], [], ["Spark"]]


def test_a_prepared_one_takes_a_whole_turn_and_comes_on_the_next() -> None:
    play = Play(_met(_hag(STORM, SPARK)))
    report = play.turn()
    assert _of(report) == [] and play.who()["preparing"]["names"] == ["player"] and not play.who().get("unspent")
    report = play.turn()
    assert _powers(report) == ["Hailstorm"]  # and no quick one beside it
    assert "preparing" not in play.who() and play.who()["powers"][0]["resting"] == 2


def test_nothing_is_prepared_before_the_heros_first_turn() -> None:
    document = _met(_hag(STORM, SPARK), first="foe")
    combat = document["simulation_state"]["combat_state"]
    assert foe_powers.before_the_hero(combat, ONE) and foe_powers.begins(combat, None, ONE, "player") is None
    combat["round"] = 2
    assert foe_powers.begins(combat, None, ONE, "player") == 0


def test_one_the_target_cannot_feel_is_never_used_on_them() -> None:
    target = {"actor_id": "player", "side": "party", "creature_kind": "person"}
    signal, stun = {**COLD, "harm": "signal"}, {"name": "Freeze", "condition": "stunned"}
    assert not foe_powers.lands(target, signal) and not foe_powers.lands(target, stun)  # the hero is never stunned
    assert foe_powers.lands({**target, "actor_id": MIRA}, stun)
    assert not foe_powers.lands({**target, "condition_immunities": ["Dimmed"]}, {"condition": "dimmed"})
    dimmed = {"player": target}
    afflictions.land({"participants": dimmed, "initiative_order": []}, "player", "dimmed", source_id=ONE)
    assert not foe_powers.lands(target, {"condition": "dimmed"}, quick=True) and foe_powers.lands(target, {"condition": "dimmed"})
    assert foe_powers.lands(target, {**SPARK, "condition": "dimmed"}, quick=True)  # its harm still does something


def test_a_slowed_foe_pays_what_it_has_and_the_power_still_comes() -> None:
    play = Play(_met(_hag(STORM)))
    play.turn()
    play.who()["powers"][0]["points"] = 12
    afflictions.land(play.combat, ONE, "slowed", source_id="player")
    assert _powers(play.turn()) == ["Hailstorm"]


def test_a_quick_one_at_once_comes_before_the_walk_and_one_by_hand_after_it() -> None:
    touch = {**SPARK, "name": "Withering Touch", "range": 1}
    report = Play(_met(_hag(touch, SPARK), clear=True)).turn()
    assert [row.get("power_name") or row["kind"] for row in _of(report)][:2] == ["Spark", "engage"]
    report = Play(_met(_hag(touch), clear=True)).turn()
    kinds = [row.get("power_name") or row["kind"] for row in _of(report)]
    assert kinds[:2] == ["engage", "Withering Touch"]


def test_a_dear_quick_power_leaves_no_points_to_close_in() -> None:
    play = Play(_met(_hag({**SPARK, "points": 8}), clear=True))
    report = play.turn()
    assert _powers(report) == ["Spark"] and not play.who()["engaged"]


def test_one_that_struck_early_uses_no_power_and_begins_none() -> None:
    for power in (SPARK, STORM):
        play = Play(_met(_hag(power)))
        play.who()["struck_early"] = True
        assert _powers(play.turn()) == [] and not foe_powers.preparing(play.who())


def test_a_pinned_foe_uses_a_power_on_whom_it_reaches_and_loses_no_turn() -> None:
    play = Play(_met(_hag(SPARK), clear=True))
    afflictions.land(play.combat, ONE, "pinned", source_id="player")
    assert _powers(play.turn()) == ["Spark"]
    bare = Play(_met(HAG, clear=True))
    afflictions.land(bare.combat, ONE, "pinned", source_id="player")
    assert not any(row.get("kind") == "attack" for row in _of(bare.turn()))


def test_a_creature_with_powers_and_no_attacks_keeps_its_plain_blow_and_closes_in() -> None:
    play = Play(_met(_hag(SPARK), clear=True))
    first, rows = _of(play.turn()), _of(play.turn())
    assert not distance.ranged_foe(play.who())
    assert [row.get("power_name") or row["kind"] for row in first] == ["Spark", "engage"]  # and no points left to strike
    assert any(row.get("target_id") == "player" and not row.get("power") and "hit" in row for row in rows)


# -- whom it strikes -----------------------------------------------------------------------------------------------------
def test_an_area_in_text_names_who_is_beside_the_one_it_is_aimed_at_and_does_them_half() -> None:
    play = Play(_met(_hag(STORM), MIRA, BRAM))
    play.who()["engaged"] = ["player", MIRA]
    play.turn("end_turn")
    assert play.who()["preparing"]["names"][:2] == ["player", MIRA]
    blows = {row["target_id"]: row for row in _of(play.turn("end_turn")) if row.get("power")}
    assert blows["player"]["hit"] and blows[MIRA]["damage_applied"] <= blows["player"]["damage_applied"]


def test_falling_back_spares_all_who_were_named_and_the_power_is_spent() -> None:
    play = Play(_met(_hag(STORM), MIRA))
    play.turn("end_turn")
    report = play.turn("fall_back")
    assert _powers(report) == [] and [row["kind"] for row in _of(report)][:1] == ["power_spent"]
    assert play.who()["powers"][0]["resting"]


def test_falling_back_from_nobody_is_allowed_while_a_power_is_prepared() -> None:
    document = _met(_hag(STORM), clear=True)
    refused = fight(document["simulation_state"], action="fall_back", turn_key="x")
    assert refused is not None and refused.refused
    play = Play(document)
    play.turn("end_turn")
    assert foe_powers.preparing(play.who())
    assert _powers(play.turn("fall_back")) == []


def test_a_guard_takes_a_power_for_one_and_not_an_area() -> None:
    heavy = {**COLD, "damage_min": 20, "damage_max": 20}
    for power, taker in ((heavy, "player"), (STORM, MIRA)):
        play = Play(_met(_hag(power), MIRA))
        play.who()["engaged"] = [MIRA]
        play.combat["participants"][ONE]["preparing"] = {"power": 0, "name": power["name"], "target_id": MIRA, "lost": 0,
                                                         "names": [MIRA], "told": True}
        report = play.turn("defend", MIRA)
        assert [row["target_id"] for row in _of(report) if row.get("power")] == [taker]


# -- what stops it -------------------------------------------------------------------------------------------------------
def _preparing(**more: Any) -> dict[str, Any]:
    combat = _met(_hag(STORM, **more))["simulation_state"]["combat_state"]
    foe_powers.begin(combat, None, ONE, "player", 0)
    return combat


@pytest.mark.parametrize(("blow", "why"), [
    ({"strong": True, "harm": "shock"}, "shock"),
    ({"conditions": [{"kind": "silenced", "result": "landed"}]}, "silenced"),
    ({"conditions": [{"kind": "stunned", "result": "landed"}]}, "stunned"),
    ({"damage_applied": 41}, "hurt"),
    ({"harm": "shock"}, ""), ({"strong": True, "harm": "shock", "harm_untouched": True}, ""),
    ({"conditions": [{"kind": "stunned", "result": "immune"}]}, ""), ({"damage_applied": 40}, ""),
])
def test_what_scatters_what_it_prepares(blow: dict[str, Any], why: str) -> None:
    combat = _preparing(hp=50)
    combat["participants"][ONE]["max_hp"] = 100
    foe_powers.struck(combat, ONE, blow)
    told = foe_powers.scattered(combat)
    assert [row["why"] for row in told] == ([why] if why else [])
    assert bool(foe_powers.preparing(combat["participants"][ONE])) is (not why)
    assert bool(combat["participants"][ONE]["powers"][0].get("resting")) is bool(why)


def test_what_it_loses_is_added_up_and_healing_takes_nothing_off() -> None:
    combat = _preparing()
    row = combat["participants"][ONE]
    row["max_hp"] = row["hp"] = 100
    foe_powers.hurt(combat, ONE, 25)
    row["hp"] = 100
    foe_powers.hurt(combat, ONE, 15)
    assert foe_powers.preparing(row)["lost"] == 40
    foe_powers.hurt(combat, ONE, 1)
    assert not foe_powers.preparing(row)


def test_a_broken_nerve_scatters_it_and_one_down_says_nothing() -> None:
    combat = _preparing()
    combat["participants"][ONE]["breaking"] = True
    assert [row["why"] for row in foe_powers.scattered(combat)] == ["nerve"]
    combat = _preparing()
    combat["participants"][ONE].update(hp=0, status="defeated")
    assert foe_powers.scattered(combat) == [] and not foe_powers.preparing(combat["participants"][ONE])


def test_one_scattered_is_told_and_its_user_goes_by_the_table_again() -> None:
    play = Play(_met(_hag(STORM, SPARK)))
    play.turn("end_turn")
    turn = fight(play.document["simulation_state"], action="ability", target_ref=ONE, turn_key="s", cost=2, ability_name="Hush",
                 ability=ability_use.in_fight({"ability_id": "hush", "name": "Hush", "kind": "active", "power": "magic", "tier": 4,
                                               "effect_ops": [{"op": "apply_status", "status": "silenced", "target": "enemy"}]}))
    assert turn is not None and not turn.refused
    assert any("Hailstorm" in line for line in turn.lines), turn.lines


# -- on the hero's map ---------------------------------------------------------------------------------------------------
def _grid(foe: dict[str, Any], hero: tuple[int, int] = (2, 4), cell: tuple[int, int] = (6, 4), *companions: str,
          rows: list[str] = OPEN) -> GridFight:
    return GridFight(_met(foe, *companions), rows, hero, {ONE: cell})


def _through(play: GridFight, action: str = "defend", target: str = "", **more: Any) -> dict[str, Any]:
    turn = play.do(action, target, **more)
    assert not turn.refused, turn.lines
    return turn.report if not turn.open else _through(play, "end_turn")


def test_an_area_locks_its_squares_and_whoever_steps_out_is_clear() -> None:
    play = _grid(_hag(STORM))
    _through(play)
    kept = play.who(ONE)["preparing"]
    assert kept["middle"] == [2, 4] and [3, 5] in kept["squares"] and "names" not in kept
    stayed = GridFight(deepcopy(play.document), OPEN, (2, 4), {})
    whole = [row for row in _of(_through(stayed)) if row.get("power")]
    beside = GridFight(deepcopy(play.document), OPEN, (3, 5), {})
    half = [row for row in _of(_through(beside)) if row.get("power")]
    away = GridFight(deepcopy(play.document), OPEN, (2, 8), {})
    report = _through(away)
    assert whole[0]["damage_applied"] > half[0]["damage_applied"] > 0
    assert _powers(report) == [] and _of(report)[0]["kind"] == "power_spent"


def test_one_out_of_range_or_behind_a_wall_is_not_begun_and_the_foe_comes_on() -> None:
    far = _grid(_hag(STORM), (2, 4), (20, 4))
    _through(far)
    assert not foe_powers.preparing(far.who(ONE)) and far.who(ONE)["cell"][0] < 20
    walled = [*OPEN]
    walled = [row[:4] + "#" + row[5:] for row in walled[:-1]] + [walled[-1]]
    hidden = _grid(_hag(STORM), (2, 4), (6, 4), rows=walled)
    _through(hidden)
    assert not foe_powers.preparing(hidden.who(ONE))


def test_a_power_for_one_locks_the_hero_who_is_clear_out_of_its_range() -> None:
    play = _grid(_hag({**COLD, "damage_min": 20, "damage_max": 20}))
    _through(play)
    assert play.who(ONE)["preparing"]["names"] == ["player"]
    away = GridFight(deepcopy(play.document), OPEN, (15, 4), {})
    assert _powers(_through(away)) == [] and _powers(_through(play)) == ["Cold Grip"]


def test_what_was_begun_in_text_is_put_on_the_squares_or_taken_back() -> None:
    def begun(hero: tuple[int, int], cell: tuple[int, int], power: dict[str, Any], target: str = "player") -> dict[str, Any]:
        document = _met(_hag(power), MIRA)
        combat = document["simulation_state"]["combat_state"]
        combat["participants"][ONE]["engaged"] = ["player", MIRA]
        foe_powers.begin(combat, None, ONE, target, 0)
        combat["participants"][ONE]["cell"] = list(cell)
        combat["participants"][MIRA]["cell"] = [hero[0], hero[1] + 2]
        field = ground(OPEN, hero)
        combat.update(grid={"map": "drawn"}, on_grid=True)
        if not distance.on_the_grid(combat):
            pytest.fail("the fight has no squares")
        foe_powers.laid(combat, field)
        return combat["participants"][ONE]

    laid = begun((2, 4), (6, 4), STORM)["preparing"]
    assert laid["middle"] == [2, 4] and "names" not in laid  # a companion named beside the hero is let go
    hers = begun((2, 4), (6, 4), STORM, MIRA)["preparing"]
    assert hers["middle"] == [2, 6] and "names" not in hers  # aimed at a companion it takes its squares too
    back = begun((2, 4), (20, 4), STORM)
    assert "preparing" not in back and not back["powers"][0].get("resting")
    assert begun((2, 4), (6, 4), {**COLD, "damage_min": 20, "damage_max": 20})["preparing"]["names"] == ["player"]


def test_a_fight_that_leaves_the_map_loses_what_had_squares_and_keeps_what_had_names() -> None:
    combat = _preparing()
    combat["participants"][ONE]["preparing"] = {"power": 0, "name": "Hailstorm", "target_id": "player", "squares": [[1, 1]]}
    foe_powers.off_the_grid(combat)
    assert [row["why"] for row in foe_powers.scattered(combat)] == ["grid"]
    combat = _preparing()
    foe_powers.off_the_grid(combat)
    assert foe_powers.preparing(combat["participants"][ONE])


# -- what is told --------------------------------------------------------------------------------------------------------
def test_what_is_coming_is_told_once_with_whom_when_and_what_would_stop_it() -> None:
    play = Play(_met(_hag(STORM), MIRA))
    play.who()["engaged"] = ["player", MIRA]
    play.turn("end_turn")
    changes, lines = foe_warnings.announced(play.document["simulation_state"])
    assert len(lines) == 1
    for words in ("Troll", "Hailstorm", "next turn", "you and Mira", "hurting it badly", "lightning", "falling back would spare you both"):
        assert words.casefold() in lines[0].casefold(), (words, lines[0])
    document, _ = reduce(play.document, changes)
    assert foe_warnings.announced(document["simulation_state"]) == ([], [])


def test_on_the_map_it_is_told_by_its_squares() -> None:
    play = _grid(_hag(STORM))
    _through(play)
    _, lines = foe_warnings.announced(play.document["simulation_state"])
    assert "squares marked" in lines[0] and "stepping out" in lines[0] and "guard would soften" in lines[0]


# -- what one costs ------------------------------------------------------------------------------------------------------
def test_a_power_costs_a_quarter_more_of_the_danger_budget_and_one_of_a_group_keeps_its_own() -> None:
    simulation = _met(_hag(SPARK))["simulation_state"]
    member = {"definition_id": "creature:troll", "level": 3, "rank": "normal"}
    withal = ecology.member_cost(simulation, member)
    assert withal == pytest.approx(1.25 * ecology.member_cost(simulation, {**member, "no_powers": True}))
    pack = [dict(member), {**member, "leads": True}, dict(member)]
    assert [bool(row.get("no_powers")) for row in groups.one_with_powers(pack, {"creature:troll"})] == [True, False, True]
    pack = [{**member, "definition_id": "creature:rat", "leads": True}, dict(member), dict(member)]
    assert [bool(row.get("no_powers")) for row in groups.one_with_powers(pack, {"creature:troll"})] == [False, False, True]


