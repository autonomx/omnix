"""The fight simulation with rooms and companions (scripts/rpg_tactics_sim.py; docs/rpg/design/fight-tactics.md, 14)."""
from __future__ import annotations

import json

import pytest

from scripts import rpg_points_sim, rpg_tactics_sim as sim


@pytest.mark.parametrize("room", list(sim.ROOMS))
def test_a_standard_fight_is_played_to_its_end_in_each_room(room: str) -> None:
    row = sim.band_row(("stand and strike", room, 1, 2, 2, 1))
    assert row["foe_blows"] and row["longest"] < rpg_points_sim.MOST_ROUNDS


@pytest.mark.parametrize("room", list(sim.ROOMS))
def test_every_foe_and_the_hero_stand_on_free_ground(room: str) -> None:
    rows = sim.ROOMS[room]
    assert all(rows[y][x] == "." for x, y in (sim.HERO_AT, *sim.FOES_AT))


def test_the_best_habit_is_the_one_that_wins_most_and_then_the_one_that_keeps_most_health() -> None:
    row = {"room": "open", "level": 1, "members": 0, "foes": 1, "won": 0.5, "left": 0.2}
    rows = [{**row, "habit": "a"}, {**row, "habit": "b", "left": 0.3}, {**row, "habit": "c", "won": 0.4, "left": 0.9}]
    assert [found["habit"] for found in sim.best(rows).values()] == ["b"]


def test_playing_well_uses_the_games_own_powers_potions_and_orders(monkeypatch: pytest.MonkeyPatch) -> None:
    """What the hero does beside their blows is taken by the fight and paid for: none of it is a figure of the script's."""
    fights: list[sim.SkilledFight] = []
    ends = sim.map_fight_by

    def kept(play: sim.SkilledFight, plays: object) -> dict[str, object]:
        fights.append(play)
        return ends(play, plays)  # type: ignore[arg-type]

    orders, asks = [], sim.order
    monkeypatch.setattr(sim, "order", lambda *said, **more: orders.append(asks(*said, **more)) or orders[-1])
    monkeypatch.setattr(sim, "map_fight_by", kept)
    sim.skill_row(("everything", "stand and strike", "open", 9, 2, 4, 1))
    sim.skill_row(("three potions", "stand and strike", "open", 9, 2, 4, 1))
    powers, potions = fights
    player = powers.document["simulation_state"]["player_state"]
    assert {"Cleave", "Power Strike"} <= {row["ability"] for row in powers.combat["combat_log"] if row.get("kind") == "ability"}
    assert player["resources"]["stamina"]["current"] < player["resources"]["stamina"]["max"]
    assert orders and not any(order.refused for order in orders)
    pack = potions.document["simulation_state"]["player_state"]["inventory_state"]["items"]
    assert sum(row["qty"] for row in pack if row["item_id"] == sim.POTION["item_id"]) < sim.POTION["qty"]


def test_the_powers_of_the_measured_hero_are_ones_a_hero_of_that_level_can_have_bought() -> None:
    from app.apps.rpg.rules.player import tree

    rows = {row["ability_id"]: row for row in json.loads(sim.TREE.read_text(encoding="utf-8"))["abilities"]}
    asked: dict[str, int] = {}
    for name in sim.KIT:
        needs = rows[name]["requires_skill"]
        if needs:
            asked[needs["skill_id"]] = max(asked.get(needs["skill_id"], 0), needs["rank"])
        assert not set(rows[name]["prerequisites"]) - set(sim.KIT) and rows[name]["level_required"] <= 9
    spent = sum(asked.values()) * tree.POINT_COST["skill"] + sum(tree.POINT_COST["capstone" if tree.is_capstone(rows[name]) else "ability"] for name in sim.KIT)
    assert spent <= tree.POINTS_PER_LEVEL * 8
