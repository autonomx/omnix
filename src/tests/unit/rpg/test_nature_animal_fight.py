"""The hero's animal in a fight (docs/rpg/design/living-nature.md, 5.5; scenarios 15 and 25)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.combat import distance, others, tactics, ways_out
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.fighters import ALLY
from app.apps.rpg.rules.nature import animals, in_fight
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import ROOM
from tests.unit.rpg.test_foe_powers import Play
from tests.unit.rpg.test_nature_animals import TODAY, WOLF, _animal, _day, _hills, _kept

HARMLESS = {"damage_min": 1, "damage_max": 1, "accuracy_bonus": -90, "defense": -40}  # never hits, always hit
SURE = {"accuracy_bonus": 200, "defense": -40}
BOAR = {**WOLF, "definition_id": "boar", "name": "Razorback", "tags": ["boar"], "hp": 4000, "tactics": "nearest", **HARMLESS}
STAG = {**BOAR, "definition_id": "stag", "name": "Stag"}


def _play(boar: dict[str, Any] = BOAR, wolf: dict[str, Any] = WOLF, *, target: str = "Razorback", **more: Any) -> Any:
    """A fight in text with a wolf that will fight at the hero's side."""
    more = {"trust": 70, **more}
    document = _kept(_hills(creatures=(wolf, boar, STAG)), wolf, **more)
    document["simulation_state"]["player_state"].update(hp=4000, max_hp=4000, resources={"hp": {"current": 4000, "max": 4000}})
    turn = fight(document["simulation_state"], action="confront", target_ref=target, turn_key="1")
    assert turn is not None and not turn.refused, turn
    play = Play(reduce(document, turn.changes)[0])
    play.count = 10
    return play


def _mine(play: Any) -> dict[str, Any]:
    return play.combat["participants"][_animal(play.document)["id"]]


def _foe(play: Any) -> str:
    return next(one for one, row in play.combat["participants"].items() if row["side"] == "enemy")


def _by(report: dict[str, Any], actor: str) -> list[dict[str, Any]]:
    return [row for row in report["other_turns"] if row.get("actor_id") == actor and "hit" in row]


# -- it joins --------------------------------------------------------------------------------------------------------------
def test_it_joins_with_its_kinds_numbers_and_the_health_it_has() -> None:
    play = _play(hp=9)
    row, kept = _mine(play), _animal(play.document)
    assert (row["side"], row["name"], row["hp"], row["max_hp"]) == (ALLY, "Grey Wolf", 9, kept["max_hp"])
    assert row["xp_value"] == 0 and row["animal"] and not row["guards_hero"] and "loot_table_id" not in row
    assert "The Grey Wolf has 9 of" in ways_out.how_it_stands(play.document["simulation_state"])
    assert _by(play.turn(), kept["id"])  # and it strikes the foe


def test_one_the_hero_named_goes_by_that_name() -> None:
    play = _play(name="Bramble")
    assert _mine(play)["name"] == "Bramble"
    assert "Bramble has " in ways_out.how_it_stands(play.document["simulation_state"])


@pytest.mark.parametrize("more", [{"trust": 69}, {"place": "waiting", "place_id": "town"}, {"hp": 1},
                                  {"state": "away", "away_until": TODAY + 2}])
def test_one_that_does_not_trust_enough_or_is_not_well_and_here_stays_out(more) -> None:
    play = _play(**more)
    assert not [row for row in play.combat["participants"].values() if row.get("animal")]


def test_it_comes_after_the_people_beside_the_hero_and_fights_with_them(monkeypatch) -> None:
    document = _kept(_hills(creatures=(WOLF, BOAR)), trust=70)
    simulation = document["simulation_state"]
    raider, guard = ({"actor_id": who, "enemy_id": who, "side": side, "name": who, "kind": "person", "definition_id": who,
                      "level": 1, "hp": 30, "max_hp": 30, "damage_min": 1, "damage_max": 1, "status": "active"}
                     for who, side in (("raider", "enemy"), ("guard", ALLY)))
    turn = fight(simulation, action="confront", band=(raider,), allies=(guard,), turn_key="1")
    rows = turn.report["combat_state"]["participants"]
    assert list(rows) == ["player", "raider", "guard", _animal(document)["id"]]


# -- its health is its own ------------------------------------------------------------------------------------------------
def test_what_a_blow_takes_is_kept_with_every_command_and_after_the_fight() -> None:
    play = _play({**BOAR, **SURE, "damage_min": 2, "damage_max": 2}, {**WOLF, "hp": 400}, guards=True)
    before = _animal(play.document)["hp"]
    for _ in range(4):
        play.turn()
    kept = _animal(play.document)
    assert kept["hp"] < before and kept["hp"] == _mine(play)["hp"] and kept["trust"] == 70
    document = play.document
    for count in range(20):  # it runs with the hero
        turn = fight(document["simulation_state"], action="flee", turn_key=f"away{count}")
        document = reduce(document, turn.changes)[0]
        if not document["simulation_state"]["combat_state"].get("active"):
            break
    assert document["simulation_state"]["combat_state"]["ended_reason"] and animals.at_side(document["simulation_state"])


def test_with_no_health_left_it_is_away_three_days_and_back_on_the_fourth_with_half() -> None:
    """Scenario 15."""
    play = _play({**BOAR, **SURE, "damage_min": 60, "damage_max": 60}, guards=True, hp=8)
    lines: list[str] = []
    for count in range(6):
        turn = fight(play.document["simulation_state"], action="end_turn", turn_key=f"t{count}")
        play.document = reduce(play.document, turn.changes)[0]
        lines += turn.lines
    held = _animal(play.document)
    assert (held["state"], held["hp"], held["away_until"]) == ("away", 0, TODAY + 3)
    assert len([line for line in lines if "drags itself off, badly hurt" in line]) == 1  # told once, not every turn
    assert play.combat["active"] and not animals.fights(play.document["simulation_state"])
    document = play.document
    document, _ = _day(document, TODAY + 2)
    assert _animal(document)["state"] == "away"
    document, said = _day(document, TODAY + 3)
    back = _animal(document)
    assert back["state"] != "away" and back["trust"] <= 60 and abs(back["hp"] - back["max_hp"] // 2) <= 1, back
    assert "comes back to you, hurt" in " ".join(said)


def test_a_blow_of_the_heros_own_costs_its_trust_once_a_command_and_can_lose_it() -> None:
    play = _play(trust=75)
    simulation, mine = play.document["simulation_state"], _animal(play.document)["id"]
    blow = {"kind": "power", "actor_id": "player", "target_id": mine, "hit": True, "round": 1}
    combat = {**play.combat, "combat_log": [blow, dict(blow)]}
    changes, lines = in_fight.came_of_it(simulation, combat, 0)
    assert [change.trust for change in changes] == [45] and len(lines) == 1 and "that blow was yours" in lines[0]
    assert in_fight.came_of_it(simulation, combat, 2) == ([], [])  # an older blow is paid for
    low = reduce(play.document, [c.AnimalChanged(animal_id=mine, trust=20)])[0]
    changes, lines = in_fight.came_of_it(low["simulation_state"], combat, 0)
    assert isinstance(changes[0], c.AnimalLeft) and "gone" in lines[0]


# -- whom a foe turns on ------------------------------------------------------------------------------------------------------
def test_a_foe_turns_on_it_only_when_it_struck_that_foe_or_was_told_to_guard() -> None:
    play = _play({**BOAR, "hp": 40000})
    combat, foe, mine = play.combat, _foe(play), _animal(play.document)["id"]
    combat.update(round=3, combat_log=[{"kind": "attack", "round": 2, "actor_id": foe, "target_id": "player", "hit": False}])
    assert tactics.prey(combat, foe) == ["player"]
    assert {others.target_of({**combat, "round": count}, foe) for count in range(3, 9)} == {"player"}
    combat["combat_log"].append({"kind": "attack", "round": 2, "actor_id": mine, "target_id": foe, "hit": True})
    assert mine in tactics.prey(combat, foe)
    turned = [others.target_of({**combat, "round": count}, foe) for count in range(3, 9)]
    assert turned.count(mine) == 2  # one turn in three
    combat["combat_log"].append({"kind": "attack", "round": 3, "actor_id": foe, "target_id": "player", "hit": False})
    combat["round"] = 4
    assert tactics.prey(combat, foe) == ["player"]  # it has had its turn since
    combat["participants"][mine]["guards_hero"] = True
    turned = [others.target_of({**combat, "round": count}, foe) for count in range(4, 10)]
    assert turned.count(mine) == 3  # every other one


def test_for_the_hero_it_never_flees_and_is_no_leader_and_leaves_no_spoils() -> None:
    play = _play({**BOAR, "hp": 1})
    turn = fight(play.document["simulation_state"], action="attack", turn_key="50")
    assert turn is not None
    after = reduce(play.document, turn.changes)[0]
    assert tactics.leader(play.combat) == ""
    assert _animal(after)["level"] == _animal(play.document)["level"]


# -- on the map -------------------------------------------------------------------------------------------------------------
def test_on_the_map_it_walks_to_the_foe_and_is_let_be_until_it_strikes() -> None:
    play = _play({**BOAR, "hp": 40000, "tactics": "pack"}, {**WOLF, **HARMLESS, "hp": 400})
    foe, mine = _foe(play), _animal(play.document)["id"]
    grid = GridFight(play.document, ROOM, (4, 4), {foe: (9, 4), mine: (3, 6)})
    seen: list[str] = []
    for _ in range(4):
        turn = grid.do("end_turn")
        assert not turn.refused, turn.lines
        seen += [row["target_id"] for row in _by(turn.report, foe)]
        assert _by(turn.report, mine) or grid.who(mine)["cell"] != [3, 6]
    assert seen and set(seen) == {"player"}  # it never hit the foe, so the foe never turned on it
    assert distance.on_the_grid(grid.combat)
    grid.document = reduce(grid.document, [c.AnimalChanged(animal_id=mine, guards=True)])[0]
    turn = grid.do("end_turn")
    assert mine in tactics.prey(grid.combat, foe)
