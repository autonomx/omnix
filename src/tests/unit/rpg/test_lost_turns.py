"""Turns lost, reeling and their one lock (edge-reactions-and-sustain.md, 2.2 and 2.4; Q-637, Q-638, D6, D7)."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules.combat import lost_turns
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.session.upgrades.combat_turns import upgrade_combat_turns
from tests.support.rpg_fights import whole_turn
from tests.unit.rpg.test_fight import TROLL, _document

SLOW = {**TROLL, "defense": -20, "vulnerabilities": [{"trigger_tag": "fire", "condition": "stunned"}]}
STUNNED = {"kind": "stunned", "duration_turns": 1}


def _open(*, companions: int = 0, seen_first: bool = False) -> dict[str, Any]:
    document = _document(hp=50)
    simulation = document["simulation_state"]
    simulation["campaign_mechanics"]["creatures"]["creature:troll"] = SLOW
    npcs = simulation["world_model"].setdefault("npcs", {})
    rows = []
    for index in range(companions):
        npcs[f"npc:m{index}"] = {"name": f"M{index}", "role": "soldier"}
        rows.append({"npc_id": f"npc:m{index}", "name": f"M{index}", "role": "soldier", "hp": 40, "max_hp": 40,
                     "status": "active", "kind": "companion", "stance": "follow", "orders": "follow"})
    if rows:
        simulation["player_state"]["party_state"] = {"companions": rows}
    return _whole(document, "confront" if seen_first else "attack", "0", seen_first=seen_first)[0]


def _do(document: dict[str, Any], action: str, key: str, **more: Any):
    turn = fight(document["simulation_state"], action=action, target_ref="troll", turn_key=key, **more)
    assert turn is not None and not turn.refused, turn
    return reduce(document, turn.changes)[0], turn


def _whole(document: dict[str, Any], action: str, key: str, **more: Any):
    if action == "confront":  # the fight stands at the hero's turn: nothing to end
        return _do(document, action, key, **more)
    document, first, _ = whole_turn(document, action=action, target_ref="troll", turn_key=key, **more)
    return document, first


def _combat(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]["combat_state"]


def _foe(document: dict[str, Any]) -> dict[str, Any]:
    return next(row for row in _combat(document)["participants"].values() if row["side"] == "enemy")


def test_a_weakness_struck_costs_the_foe_one_turn_and_never_two_running() -> None:
    for companions in range(4):
        document = _open(companions=companions)
        foe_id = _foe(document)["actor_id"]
        start = len(_combat(document)["combat_log"])
        for count in range(8):
            document, turn = _whole(document, "attack", f"w{count}", weakness="fire")
        acts = [row["kind"] for row in _combat(document)["combat_log"][start:]
                if row.get("actor_id") == foe_id and row["kind"] in {"attack", "engage", "lost_turn"}]
        assert acts.count("lost_turn") >= 3  # with companions too, whoever acts first (D7)
        assert "lost_turn lost_turn" not in " ".join(acts)  # it acts between any two it loses (D6)


def test_a_foe_reels_through_the_heros_next_turn_and_no_longer() -> None:
    document = _open(companions=1)
    document, first, last = whole_turn(document, action="attack", target_ref="troll", turn_key="w", weakness="fire")
    assert first.report["weakness"]["effect"] == "stun" and any("loses its turn" in line for line in last.lines)
    foe = _foe(document)
    assert foe["reeling_until"] == _combat(document)["round"] and foe["owed_a_turn"] is True
    start = len(_combat(document)["combat_log"])
    document, turn = _whole(document, "attack", "again", weakness="fire")
    assert turn.report["weakness"]["effect"] == "held"  # struck before it has acted: nothing lost, nothing renewed
    blow = next(row for row in _combat(document)["combat_log"][start:] if row.get("actor_id") == "player" and row["kind"] == "attack")
    assert blow["edge"] == "advantage" and turn.report["rolls"][0]["edges"] == ["It is reeling"]
    after = [row for row in _combat(document)["combat_log"][start:] if row["kind"] == "attack" and row["actor_id"] != "player"]
    assert after and not any(row.get("edge") for row in after)  # a companion later in the same round gets nothing
    assert "reeling_until" not in _foe(document) and "owed_a_turn" not in _foe(document)  # it took its turn
    document, turn = _whole(document, "attack", "third", weakness="fire")
    assert turn.report["weakness"]["effect"] == "stun"  # and the weakness works in full again


def test_a_weakness_that_hurts_more_does_its_damage_every_time() -> None:
    combat = {"round": 3, "participants": {"f": {"side": "enemy", "owed_a_turn": True}}}
    assert lost_turns.reel(combat, "f") is False and "loses_turn" not in combat["participants"]["f"]
    combat["participants"]["f"].pop("owed_a_turn")
    assert lost_turns.reel(combat, "f") is True and combat["participants"]["f"]["reeling_until"] == 4
    assert lost_turns.reel(combat, "f") is False  # already owed


def test_a_stunned_heros_turn_is_lost_as_it_comes_up() -> None:
    document = _open()
    foe_id = _foe(document)["actor_id"]
    _combat(document)["participants"]["player"]["status_effects"] = [{**STUNNED, "target_actor_id": "player"}]
    start, was = len(_combat(document)["combat_log"]), _combat(document)["round"]
    document, turn = _do(document, "defend", "s")
    assert "You are stunned, and lose your turn." in turn.lines
    log = _combat(document)["combat_log"][start:]
    assert [row["kind"] for row in log if row["kind"] in {"attack", "lost_turn"}] == ["attack", "lost_turn", "attack"]
    assert all(row["actor_id"] == foe_id for row in log if row["kind"] == "attack")  # the foe acts twice between
    assert _combat(document)["current_actor_id"] == "player" and _combat(document)["round"] == was + 2
    assert _combat(document)["participants"]["player"]["owed_a_turn"] is True
    document, turn = _whole(document, "attack", "after")  # the next command is played in full
    assert turn.report["hit"] and "owed_a_turn" not in _combat(document)["participants"]["player"]


def test_stunned_while_owed_a_turn_is_no_second_lost_turn() -> None:
    document = _open()
    foe = _foe(document)
    foe.update(owed_a_turn=True, status_effects=[{**STUNNED, "target_actor_id": foe["actor_id"]}])
    start = len(_combat(document)["combat_log"])
    document, _ = _do(document, "defend", "x")
    kinds = [row["kind"] for row in _combat(document)["combat_log"][start:] if row.get("actor_id") == foe["actor_id"]]
    assert "attack" in kinds and "lost_turn" not in kinds and not _foe(document)["status_effects"]


def test_a_companion_ordered_to_flank_has_advantage_and_the_others_none() -> None:
    document = _document(hp=50)
    simulation = document["simulation_state"]
    simulation["campaign_mechanics"]["creatures"]["creature:troll"] = SLOW
    simulation["world_model"].setdefault("npcs", {}).update({f"npc:m{index}": {"name": f"M{index}", "role": "soldier"} for index in range(2)})
    simulation["player_state"]["party_state"] = {"companions": [
        {"npc_id": f"npc:m{index}", "name": f"M{index}", "role": "soldier", "hp": 40, "max_hp": 40, "status": "active",
         "kind": "companion", "stance": stance, "orders": stance} for index, stance in enumerate(("flank", "follow"))]}
    document, _ = _do(document, "attack", "0")
    edges = {row["actor_id"]: row.get("edge") for row in _combat(document)["combat_log"]
             if row["kind"] == "attack" and str(row.get("actor_id")).startswith("npc:m")}
    assert edges == {"npc:m0": "advantage", "npc:m1": None}


def test_having_seen_the_foe_first_sharpens_the_partys_first_blow_and_no_other() -> None:
    document = _open(seen_first=True)
    assert _combat(document)["party_saw_first"] is True
    document, _ = _do(document, "close_in", "a")  # moving does not spend it
    assert _combat(document)["party_saw_first"] is True
    document, turn = _do(document, "attack", "b")
    assert turn.report["rolls"][0]["edges"] == ["You saw them first"]
    assert "party_saw_first" not in _combat(document)
    document, turn = _do(document, "attack", "c")
    assert turn.report["rolls"][0]["edge"] == ""
    assert "party_saw_first" not in _combat(_open())


def test_an_open_fights_old_note_becomes_the_fighters_own() -> None:
    def upgraded(named: str, **row: Any) -> dict[str, Any]:
        combat = {"active": True, "pending_skip_turn_actor_id": named,
                  "participants": {"player": {"side": "party", "hp": 5}, "npc:m": {"side": "party", "hp": 5},
                                   "enemy:x": {"side": "enemy", "hp": 5, **row}}}
        document = {"simulation_state": {"combat_state": combat}}
        once = deepcopy(upgrade_combat_turns(document))
        assert upgrade_combat_turns(document) == once and "pending_skip_turn_actor_id" not in combat
        return {actor: fighter for actor, fighter in combat["participants"].items() if fighter.get("loses_turn")}

    for actor in ("player", "npc:m", "enemy:x"):
        assert list(upgraded(actor)) == [actor]
    assert upgraded("enemy:gone") == {} and upgraded("enemy:x", hp=0) == {} and upgraded("enemy:x", status="fled") == {}


def test_an_open_fight_from_before_points_is_made_one_with_them_once() -> None:
    document = _open()
    combat = _combat(document)
    for name in ("hero_turn", "foe_health"):
        combat.pop(name)
    foe = _foe(document)
    foe.update(hp=90, max_hp=100)
    combat["participants"]["npc:m"] = {"side": "party", "hp": 9, "max_hp": 9, "guarding": True}
    combat.update(left={"creature:archon": 31}, tactical_state={"turn": [2, 0], "movement_remaining": 20})
    upgraded = upgrade_combat_turns(document)
    combat, foe = _combat(upgraded), _foe(upgraded)
    assert (foe["hp"], foe["max_hp"], combat["left"]) == (180, 200, {"creature:archon": 62})
    assert combat["participants"]["npc:m"] == {"side": "party", "hp": 9, "max_hp": 9, "unspent": 2}
    assert combat["hero_turn"]["points_left"] == 8 and "tactical_state" not in combat
    once = deepcopy(upgraded)
    assert upgrade_combat_turns(upgraded) == once


def test_a_carried_weapon_is_worked_out_again_without_its_kinds_old_step_and_keeps_its_id() -> None:
    from app.apps.rpg.rules.interactions import gear

    document = _document(hp=50)
    store = document["simulation_state"]["player_state"]["inventory_state"]
    heavy = {"definition_id": "item:maul", "kind": "heavy", "level": 1, "position": 0.25, "offset": 0.25, "slot": "main_hand",
             "table": [{"from": 1, "to": 1, "stats": {"damage_min": 1, "damage_max": 4, "accuracy_bonus": -1}}], "fingerprint": "old"}
    legacy = {**heavy, "definition_id": "legacy:maul"}
    store["items"] = [{"item_id": "item:maul@1~old", "name": "Maul", "gear": heavy}, {"item_id": "legacy", "gear": legacy}]
    once = deepcopy(upgrade_combat_turns(document))
    made, kept = once["simulation_state"]["player_state"]["inventory_state"]["items"]
    assert made["item_id"] == "item:maul@1~old" and made["gear"]["fingerprint"] == "old" and made["gear"]["offset"] == 0.0
    assert gear.row_for(made["gear"], 1).get("accuracy_bonus", 0) == 0 and kept["gear"] == legacy
    assert upgrade_combat_turns(deepcopy(once)) == once
