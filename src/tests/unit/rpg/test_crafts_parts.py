"""Creatures' parts as goods, and special materials (docs/rpg/design/professions.md, sections 5.2 and 5.3)."""
from __future__ import annotations

from collections import Counter
from typing import Any

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import loot
from app.apps.rpg.rules.combat.blows import weapon_material
from app.apps.rpg.rules.combat.fighters import taking
from app.apps.rpg.rules.crafts import acts, making, materials as M, parts, recipes, special
from app.apps.rpg.rules.interactions.gear_items import value_of
from app.apps.rpg.rules.interactions.items import equip_item
from app.apps.rpg.rules.powers import harm
from tests.unit.rpg.crafts_world import FINE, KNIFE, SWORD, balanced, forge_city, give, goods, pattern, thing, trade

WYRM, WOLF, HOUND, ORE = "creature:ash-wyrm", "creature:grey-wolf", "creature:clock-hound", "item:t:moon-ore"
CLOAK = "item:t:cloak"
SCALE = loot.drop_id(WYRM, "scale")
PELT, FANG = loot.drop_id(WOLF, "pelt"), loot.drop_id(WOLF, "fang")
FINE_GEARS, FLAWLESS_GEARS = (loot.drop_id(HOUND, "gears", grade) for grade in (loot.FINE, loot.FLAWLESS))


def _lair(**professions: Any) -> dict[str, Any]:
    """The city, with a wyrm of fire and a wolf in the world and their parts among its things."""
    doc = goods(forge_city(), metal=60, timber=60, cloth=60)
    simulation = doc["simulation_state"]
    creatures = {WYRM: {"name": "Ash Wyrm", "kind": "dragon", "tags": ["breathes fire"], "level": 6},
                 WOLF: {"name": "Grey Wolf", "kind": "beast", "level": 12},
                 HOUND: {"name": "Clock Hound", "kind": "construct", "level": 12}}
    simulation["campaign_mechanics"]["creatures"].update(creatures)
    world = simulation["world_model"]
    world.setdefault("item_definitions", {}).update(loot.all_drop_definitions(creatures))
    world["items"] += [thing(CLOAK, "Traveller's Cloak", "uncommon", "cloak"),
                       {"id": ORE, "name": "Moon Ore", "type": "material", "price": {"copper": 45}}]
    world["economy"]["goods"]["goods:materials"] = {"group": "materials", "base": 10, "bulk": 1, "spoils_k": 0}
    if professions:
        world["professions"] = {**world.get("professions", {}), **professions}
    for name in ("smithing", "weaving"):
        trade(doc, name, "able", 60)
    for one in (CLOAK, SWORD, FINE):
        pattern(doc, one)
    return doc


def _craft(doc: dict[str, Any], definition_id: str, *things: str, but: tuple[str, ...] = (), key: str = "t"):
    """A thing made with ``things`` in it: asked about, then agreed to but for the questions in ``but``."""
    simulation = doc["simulation_state"]
    asked = acts.act(simulation, acts.MAKE, target_id=definition_id, turn_key=key, now=600, things=things)
    if not asked.asks:
        return asked
    (card,) = asked.asks
    agreed = [one for one in card["agreed"] if not one.startswith(but)] if but else card["agreed"]
    return acts.act(simulation, acts.MAKE, target_id=card["target"], turn_key=key, now=600, agreed=agreed,
                    things=(card.get("with", ""),))


def _gone(done) -> Counter:
    return Counter({(change.item_id): change.quantity for change in done.changes if change.type == "item_removed"})


def _piece(done) -> dict[str, Any]:
    return next(change for change in done.changes if change.type == "item_added")


# -- parts as goods (5.2) --------------------------------------------------------------------------------------------


def _needs_materials(doc: dict[str, Any], units: int) -> None:
    """The plain knife made of ``units`` of materials and nothing else."""
    simulation = doc["simulation_state"]
    world = simulation["world_model"]
    row = next(one for one in world["items"] if one["id"] == KNIFE)
    row["price"] = {"copper": units * 10 * 100 // 80}
    world.setdefault("professions", {})["recipes"] = [{"makes": {"item_id": KNIFE}, "goods": [{"group": "materials", "share": 1000}]}]


def test_parts_are_used_from_the_cheapest_and_trophies_never() -> None:
    doc = _lair()
    simulation = doc["simulation_state"]
    held = {one: give(doc, one, 3) for one in (FINE_GEARS, PELT, FANG, SCALE)}
    worths = [worth for _, worth in parts.carried(simulation)]
    assert worths == sorted(worths) and len(worths) == 2  # a fang is a trophy, a scale too
    (cheap, cheap_worth), (dear, dear_worth) = parts.carried(simulation)
    assert cheap["item_id"] == held[PELT] and dear["item_id"] == held[FINE_GEARS] and cheap_worth < dear_worth
    base = 10
    used = parts.used(simulation, (3 * cheap_worth) // base)
    assert [(row["item_id"], count) for row, count in used.rows] == [(held[PELT], 3)]
    assert parts.units(simulation) == (3 * cheap_worth + 3 * dear_worth) // base
    everything = parts.used(simulation, 10_000)
    assert everything.units == parts.units(simulation) and sum(count for _, count in everything.rows) == 6
    # a dear part isn't put in on top of cheap ones that are then not needed
    few = parts.used(simulation, (dear_worth + base) // base)
    assert few.worth - min(worth for row, worth in parts.carried(simulation)
                           if row["item_id"] in {one["item_id"] for one, _ in few.rows}) < few.units * base


def test_a_piece_is_made_of_what_the_hero_s_kills_left_and_the_market_s_goods_go_first() -> None:
    doc = _lair()
    _needs_materials(doc, 4)
    simulation = doc["simulation_state"]
    wanted = recipes.recipe(simulation, KNIFE)["units"]["materials"]
    pelt = give(doc, PELT, 40)
    assert recipes.recipe(simulation, KNIFE)["trade"]
    done = _craft(doc, KNIFE)
    assert not done.refused, done.lines
    worth = value_of(simulation, M.carried_of(simulation, PELT)[0])
    assert _gone(done) == {pelt: -(-wanted * 10 // worth)}
    after, _ = reduce(doc, done.changes)
    assert balanced(after)
    doc = goods(doc, materials=wanted)
    assert pelt not in _gone(_craft(doc, KNIFE))


def test_a_good_deal_lost_to_rounding_is_asked_about() -> None:
    doc = _lair()
    _needs_materials(doc, 1)
    simulation = doc["simulation_state"]
    give(doc, FLAWLESS_GEARS)
    asked = acts.act(simulation, acts.MAKE, target_id=KNIFE, turn_key="t", now=600)
    assert asked.refused and "rounding" in asked.asks[0]["agreed"]
    assert any("would be lost" in line for line in asked.lines), asked.lines
    assert _craft(doc, KNIFE, but=("rounding",)).refused
    assert not _craft(doc, KNIFE).refused


@pytest.mark.parametrize("wanted_by", ["quest", "upgrade"])
def test_a_part_somebody_asks_for_isn_t_used_without_asking(wanted_by: str) -> None:
    doc = _lair()
    _needs_materials(doc, 4)
    simulation = doc["simulation_state"]
    pelt = give(doc, PELT, 40)
    if wanted_by == "quest":
        simulation.setdefault("quest_state", {}).setdefault("quests", []).append(
            {"quest_id": "quest:pelts", "status": "active", "objectives": [{"goal": {"kind": "bring", "give": PELT}}]})
    else:
        world = simulation["world_model"]
        world["offers"]["npc:brenna"].append({"offer_id": "offer:up", "service_kind": "upgrade",
                                              "recipe": {"materials": [{"item_id": PELT, "quantity": 1}]}})
    key = f"part:{PELT}"
    asked = acts.act(simulation, acts.MAKE, target_id=KNIFE, turn_key="t", now=600)
    assert key in asked.asks[0]["agreed"], asked.lines
    refused = _craft(doc, KNIFE, but=(key,))
    assert refused.refused and not refused.changes
    assert _gone(_craft(doc, KNIFE))[pelt]


# -- special materials (5.3) -----------------------------------------------------------------------------------------


def test_a_wyrm_s_scale_in_a_cloak_halves_its_fire_in_the_next_fight() -> None:
    doc = _lair()
    simulation = doc["simulation_state"]
    assert special.element_of(simulation, WYRM) == "heat"
    plain = recipes.recipe(simulation, CLOAK)
    scale = give(doc, SCALE, 2)
    done = _craft(doc, CLOAK, SCALE)
    assert not done.refused, done.lines
    assert _gone(done)[scale] == 1 and any("Ash Wyrm Scale is on it" in line for line in done.lines)
    made = _piece(done)
    assert "resists:heat" in made.gear["properties"] and made.name == "Traveller's Cloak"
    after, _ = reduce(doc, done.changes)
    assert balanced(after)
    # the scale stands in for goods, and the piece is still paid for (5.1)
    put = making.considered(simulation, CLOAK, things=(SCALE,))
    assert sum(put["units"].values()) <= sum(plain["units"].values())
    paid = sum(put["bases"][group] * count for group, count in put["units"].items()) + value_of(
        simulation, M.carried_of(simulation, SCALE)[0])
    assert paid * 100 >= 80 * put["worth"]
    hero = after["simulation_state"]
    assert "resists" not in taking(hero, "player").get("harm", {})
    worn, _ = reduce(after, equip_item(hero, made.item_id).changes)
    row = taking(worn["simulation_state"], "player")
    assert harm.stance(row, "heat") == "resisting" and harm.stance(row, "cold") != "resisting"


def test_a_second_special_material_or_one_of_no_use_is_refused_before_anything_is_spent() -> None:
    doc = _lair(materials=[{"item_id": ORE, "group": "metal", "units": 2, "gives": "material:silver", "on": ["blade"]},
                           {"item_id": SCALE, "group": "", "units": 0, "gives": "resists:heat", "on": ["cloak"]}])
    give(doc, SCALE)
    give(doc, ORE)
    give(doc, FANG)
    for item, things, said in ((CLOAK, (SCALE, ORE), "not both"), (SWORD, (SCALE,), "no use in"),
                               (SWORD, (FANG,), "leaves no mark")):
        refused = _craft(doc, item, *things)
        assert refused.refused and not refused.changes and said in refused.lines[0], refused.lines
    trade(doc, "smithing", "learning", 5)
    assert "have to be able in" in _craft(doc, SWORD, ORE).lines[0]


def test_silver_takes_no_property_s_room_and_a_property_without_room_is_refused() -> None:
    written = [{"item_id": ORE, "group": "metal", "units": 2, "gives": "material:silver", "on": ["blade"]},
               {"item_id": SCALE, "group": "metal", "units": 1, "gives": "keen", "on": ["blade"]}]
    doc = _lair(materials=written)
    simulation = doc["simulation_state"]
    row = next(one for one in simulation["world_model"]["items"] if one["id"] == FINE)
    row["gear"]["properties"] = ["light", "bleeding"]
    give(doc, ORE)
    give(doc, SCALE)
    refused = _craft(doc, FINE, SCALE)
    assert refused.refused and not refused.changes and "no room" in refused.lines[0], refused.lines
    done = _craft(doc, FINE, ORE)
    assert not done.refused, done.lines
    made = _piece(done)
    after, _ = reduce(doc, done.changes)
    worn, _ = reduce(after, equip_item(after["simulation_state"], made.item_id).changes)
    assert weapon_material(worn["simulation_state"]) == "silver" != weapon_material(simulation)


def test_a_card_puts_the_material_in_that_the_question_was_about() -> None:
    from app.apps.rpg.session.turn import crafts, plan_action
    from app.apps.rpg.session.turn.intent import valid_readings
    from app.apps.rpg.session.turn.resolution import resolve_turn
    from app.apps.rpg.session.turn.scene import scene_view

    doc = _lair()
    scale = give(doc, SCALE)
    scene = scene_view(doc["simulation_state"], doc.get("runtime_state") or {}, [])
    (read,) = valid_readings([{"family": "craft", "target_id": CLOAK, "confidence": 0.9, "slots": {"with": scale}}], scene)
    assert read.slots.with_thing == scale and read.slots.model_dump(by_alias=True)["with"] == scale
    asked = resolve_turn(plan_action(read), doc, "I make a cloak with the scale")
    assert asked.refused and asked.choices[0].action["slots"]["with"] == scale, asked.lines
    card = asked.choices[0].action
    wide = crafts.with_thing(scene, doc["simulation_state"], card)
    (again,) = valid_readings([{**card, "confidence": 1.0}], wide)
    done = resolve_turn(plan_action(again).model_copy(update={"agreed": tuple(card["agreed"])}), doc, "I make it")
    assert not done.refused and any("Scale is on it" in line for line in done.lines), done.lines
    # a person or a place is no thing to put in
    (read,) = valid_readings([{"family": "craft", "target_id": CLOAK, "confidence": 0.9, "slots": {"with": "npc:brenna"}}], scene)
    assert not read.slots.with_thing


def test_the_page_offers_what_a_material_carried_would_give() -> None:
    from app.apps.rpg.edge.api.payloads.trades_view import trades_view

    doc = _lair()
    scale = give(doc, SCALE)
    made = {row["definition_id"]: row for row in trades_view(doc)["makes"]}
    (row,) = made[CLOAK]["specials"]
    assert row["name"] == "Ash Wyrm Scale" and "heat" in row["gives"] and not row["use"]["why_not"]
    assert row["use"]["card"]["slots"]["with"] == scale and row["use"]["card"]["agreed"] == [f"plan:{CLOAK}:1:{SCALE}"]
    assert made[SWORD]["specials"] == []
