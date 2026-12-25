"""Playthrough: the gear a player chooses is theirs on a published world.

The new game keeps the chosen kit in its metadata, but the published launch looked for it on the hero's sheet, so it
never found it: the opening's kit replaced it, and a world to come reskinned it besides (the M2 dev split, 2026-10-31:
a hero who chose an Iron Dagger on Vesper-9 carried a Utility Knife).
"""
from __future__ import annotations

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough, in_worlds, launch_aurelia, launch_vesper

pytestmark = POSTGRES


def test_a_chosen_kit_is_carried_as_chosen_on_a_world_to_come(tmp_path, monkeypatch) -> None:
    session_id, _ = launch_vesper(tmp_path, monkeypatch, new_game={
        "generated_class_summary": "Starter gear: Iron Dagger, Travel Cloak, 10 silver"})
    items = Playthrough(session_id).simulation()["player_state"]["inventory_state"]["items"]
    names = {str(row.get("name")) for row in items}
    assert {"Iron Dagger", "Travel Cloak"} <= names and "Utility Knife" not in names, names


def test_with_no_kit_chosen_a_world_to_come_reskins_the_default(tmp_path, monkeypatch) -> None:
    session_id, _ = launch_vesper(tmp_path, monkeypatch)
    names = {str(row.get("name")) for row in Playthrough(session_id).simulation()["player_state"]["inventory_state"]["items"]}
    assert "Iron Dagger" not in names, names


def _carried(play) -> dict[str, dict]:
    return {str(row.get("item_id")): row for row in play.simulation()["player_state"]["inventory_state"]["items"]}


def _in_hand(play) -> dict:
    """The row in the pack of what is in the hero's hand, as the rules and the play screen both read it."""
    held = play.simulation()["player_state"]["inventory_state"]["equipment"]["main_hand"]
    row = _carried(play)[held]
    assert row["name"] in play.facts()["equipment"], "the screen shows nothing in hand"
    return row


@pytest.mark.parametrize("world", in_worlds())
def test_a_new_campaign_starts_with_its_openings_weapon_in_hand(launch, world) -> None:
    """improvements-after-vesper-9.md, 2.4: a hero who fought with bare hands or a knife made for level 1 fought twice as
    long as the rest. The weapon is as good as one the hero could buy at level 3, so it grows with them that far."""
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats

    play = launch(world)
    weapon = _in_hand(play)
    made = weapon["gear"]
    assert gear.kind_of(made["kind"]).family == gear.WEAPON and made["level"] == 3, made
    stats = project_equipment_stats(play.simulation())["stats"]
    assert (stats["damage_min"], stats["damage_max"]) == tuple(gear.row_for(made, 1)[key] for key in ("damage_min", "damage_max"))


def test_a_weapon_the_player_picked_is_the_one_in_hand(tmp_path, monkeypatch) -> None:
    kit = _in_hand(Playthrough(launch_aurelia(tmp_path, monkeypatch)[0]))
    picked = "item:watch-hunting-bow"
    play = Playthrough(launch_aurelia(tmp_path, monkeypatch, new_game={"starting_items": [picked]})[0])
    held = _in_hand(play)
    assert held["gear"]["definition_id"] == picked != kit["gear"]["definition_id"]
    assert held["gear"]["level"] == kit["gear"]["level"]  # no poorer for having been picked
    assert kit["gear"]["definition_id"] in {row["gear"].get("definition_id") for row in _carried(play).values() if row.get("gear")}
