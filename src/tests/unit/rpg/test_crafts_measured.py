"""What the trades are worth and how long they take (docs/rpg/design/professions.md, section 14), and the two prices of
the rules that measuring found: a thing a shop asks more, or less, for than it is worth."""
from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.rules.crafts import apart, recipes as R
from app.apps.rpg.rules.interactions.gear_items import instance_row
from tests.unit.rpg.crafts_world import KNIFE, SMITH, SWORD, forge_city
from tests.unit.rpg.test_crafts_parts import _lair
from tests.unit.rpg.test_crafts_worlds import world as _world

SCRIPTS = str(Path(__file__).resolve().parents[4] / "scripts")
world = _world  # the example worlds as they are published


@pytest.fixture(autouse=True)
def _scripts() -> Iterator[None]:
    sys.path.insert(0, SCRIPTS)
    yield
    sys.path.remove(SCRIPTS)


def test_a_published_world_keeps_the_trades_bands(world: dict[str, Any]) -> None:
    """At the first level, where a quest pays least; every level is ``rpg_economy_sim.py``'s and the fixtures'."""
    import rpg_trades_practice
    import rpg_trades_sim

    money = rpg_trades_sim.bands("world", world["simulation"], levels=(1,))
    assert money["broken"] == []
    assert money["recipes"] and money["apart"] and money["closest"]["orders"][0] > 0
    days = rpg_trades_practice.counts("world", world["simulation"])
    assert days["broken"] == []
    for trade in world["trades"]:
        ways = days["trades"][trade]
        way = ways.get("taught, to master") or ways["alone"]  # its teacher may live away from the bench
        assert way["able"] <= 40 <= way["master"], trade


def test_a_special_material_makes_nothing_worth_more_than_its_goods() -> None:
    import rpg_trades_sim

    found = rpg_trades_sim.bands("lair", _lair()["simulation_state"], levels=(1, 10))
    assert found["specials"] > 0
    assert found["broken"] == []


def test_a_recipe_is_sized_by_the_shops_price_where_that_is_the_higher() -> None:
    unsold, sold = (forge_city(sells=sells)["simulation_state"] for sells in ((), (KNIFE,)))
    before = R.recipe(unsold, KNIFE)
    sold["world_model"]["offers"][SMITH][0]["price"] = {"copper": 10 * before["worth"]}
    after = R.recipe(sold, KNIFE)
    assert after["worth"] == 10 * before["worth"]
    assert sum(after["units"].values()) > sum(before["units"].values())


def test_a_cheap_thing_gives_back_no_more_than_it_was_sold_for() -> None:
    simulation = forge_city(sells=(SWORD,))["simulation_state"]
    made = R.recipe(simulation, SWORD)
    stack = instance_row(simulation, made["row"], quantity=1)
    assert sum(apart.comes_back(simulation, stack, made).values()) > 0
    simulation["world_model"]["offers"][SMITH][0]["price"] = {"copper": 1}
    assert not any(apart.comes_back(simulation, stack, made).values())
