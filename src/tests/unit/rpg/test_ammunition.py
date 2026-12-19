"""Ammunition's types and its trade (docs/rpg/design/ammunition.md, sections 2, 3 and 5): which type a weapon takes, the
hero's count of it, bundles bought and sold, what the stalls sell and what a few shots are worth."""
from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.state.changes import InventionAdded
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, world_source
from app.apps.rpg.genesis.worlds.gear_kit import outfitted, starting_pack, with_definitions
from app.apps.rpg.genesis.worlds.play_section_checks import ammunition_notes, gear_findings
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics, session_world_model
from app.apps.rpg.genesis.worlds.world_play_sections import parse_play_sections
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.economy import ammunition_trade, trade
from app.apps.rpg.rules.economy.crime import _worth
from app.apps.rpg.rules.interactions import ammunition, gear, gear_items
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.session.upgrades.ammunition import upgrade_ammunition

BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"


def _weapon(name: str, kind: str = "", **extra) -> dict:
    return {"id": f"item:{name.casefold().replace(' ', '-')}", "name": name, "type": "weapon", "rarity": "common",
            **({"kind": kind} if kind else {}), **extra}


BOW, PISTOL = _weapon("Ash Bow", "bow"), _weapon("Needler", "pistol")
NEEDLES = {"id": "needle", "name": "needle", "plural": "needles", "words": ["needler"], "recoverable": False, "price": 9,
           "bundle": 30}


def _world(*items, words=None, **extra) -> dict:
    return with_definitions({"items": list(items), **({"gear_words": {"ammunition": words}} if words else {}), **extra})


def _taken(item: dict, *, words=None) -> str:
    holder = {"world_model": _world(item, words=words)}
    kind = ammunition.taken_by(holder, gear_items.instance_row(holder, gear_items.definition(holder, item["id"])))
    return kind.id if kind is not None else ""


# -- which type a weapon takes (2) -----------------------------------------------------------------------------------------
@pytest.mark.parametrize(("item", "words", "found"), [
    ({**BOW, "ammunition": "bolt"}, None, "bolt"),  # its own word
    ({**BOW, "ammunition": "none"}, None, ""),  # a bow of light
    (PISTOL, [NEEDLES], "needle"),  # the world's type for its name
    (_weapon("Holdout", "pistol"), [NEEDLES], "light_round"),  # which no other pistol takes
    (_weapon("Holdout", "pistol"), [{**NEEDLES, "words": [], "kinds": ["pistol"]}], "needle"),  # the world's for its kind
    (BOW, None, "arrow"), (_weapon("Arbalest", "crossbow"), None, "bolt"), (_weapon("Long Gun", "rifle"), None, "heavy_round"),
    (_weapon("Shepherd's Sling"), None, "stone"),  # a sling by its word, before its kind
    (_weapon("Javelin", "thrown"), None, ""), (_weapon("Shortsword", "blade"), None, ""),
    ({**BOW, "ammunition": "moonlight"}, None, "arrow"),  # a type no one has: the next way of finding it
])
def test_a_weapons_type_is_found_in_the_order_the_design_says(item: dict, words: list | None, found: str) -> None:
    assert _taken(item, words=words) == found


def test_a_types_id_is_read_without_its_capitals() -> None:
    words = [{**NEEDLES, "id": "Needle", "words": []}]
    assert _taken({**PISTOL, "ammunition": "Needle"}, words=words) == _taken({**PISTOL, "ammunition": "needle"}, words=words) == "needle"


def test_a_light_weapons_rounds_come_by_forty_and_a_world_says_its_own() -> None:
    kinds = ammunition.types_of(_world(PISTOL, words=[NEEDLES]))
    assert (kinds["light_round"].bundle, kinds["arrow"].bundle, kinds["needle"].bundle) == (40, 20, 30)
    assert kinds["needle"].said(1) == "1 needle" and kinds["needle"].said(3) == "3 needles"
    assert not kinds["light_round"].recoverable and kinds["arrow"].recoverable


# -- the hero's count (3) --------------------------------------------------------------------------------------------------
def _hero(world: dict, *rows, purse: int = 500, here: str = "loc:town") -> dict:
    money = {"gold": purse // 100, "silver": purse // 10 % 10, "copper": purse % 10}
    return {"manifest": {}, "state": {"player": {}}, "simulation_state": {
        "tick": 600, "world_model": world, "present_npc_state": {"present_npc_ids": []},
        "player_state": {"location_id": here, "currency": money,
                         "inventory_state": {"currency": dict(money), "items": [dict(row) for row in rows]}},
        "survival": {"hunger": 0, "thirst": 0, "fatigue": 0}}}


def _shots(world: dict, type_id: str, count: int, **extra) -> dict:
    holder = {"world_model": world}
    row = gear_items.instance_row(holder, gear_items.definition(holder, f"ammo:{type_id}"), quantity=count)
    return {**row, **extra}


def test_the_count_is_every_stack_together_and_stolen_shots_go_last() -> None:
    world = _world(BOW)
    stolen = _shots(world, "arrow", 5, item_id="ammo:arrow~taken", act_id="act:1")
    simulation = _hero(world, stolen, _shots(world, "arrow", 3), _shots(world, "bolt", 9))["simulation_state"]
    assert ammunition.count(simulation, "arrow") == 8 and ammunition.count(simulation, "bolt") == 9
    assert [(row.item_id, row.quantity) for row in ammunition.used(simulation, "arrow", 4)] == [
        ("ammo:arrow", 3), ("ammo:arrow~taken", 1)]


def test_a_worlds_own_shots_are_of_a_type_by_their_name_and_of_none_are_a_curio() -> None:
    world = _world({"id": "item:broadheads", "name": "Broadhead Arrows", "type": "ammunition"},
                   {"id": "item:moonshot", "name": "Moonshot", "type": "ammunition"})
    made = {item["id"]: item["gear"] for item in world["items"]}
    assert (made["item:broadheads"]["kind"], made["item:broadheads"]["ammunition"]) == ("ammunition", "arrow")
    assert made["item:moonshot"]["kind"] == "curio"


# -- buying and selling (5) ------------------------------------------------------------------------------------------------
STALL = "stall:loc:town"


def _market(*items, meal: int = 8, seller: dict | None = None, pack=(), **hero) -> dict:
    world = _world(*items, locations={"loc:town": {"name": "Town", "kind": "town"}},
                   providers={STALL: {"provider_id": STALL, "provider_name": "Provisions stall", "location_id": "loc:town",
                                      "service_kinds": ["staples"], "stall": True}},
                   offers={STALL: [], "npc:cook": [{"offer_id": "npc:cook:stew", "label": "Stew", "service_kind": "meal",
                                                    "price": {"copper": meal}}]})
    if seller:
        world["providers"]["npc:smith"] = {"provider_id": "npc:smith", "provider_name": "Ada", "aliases": ["ada"],
                                           "location_id": "loc:town", "service_kinds": ["shop_goods"], **seller}
        world["offers"]["npc:smith"] = seller.get("offers", [])
    world = ammunition_trade.with_ammunition(world, pack=pack)
    campaign = _hero(world, *pack, **hero)
    campaign["simulation_state"]["present_npc_state"]["present_npc_ids"] = ["npc:smith"] if seller else []
    return campaign


def _held(document: dict, type_id: str) -> int:
    return ammunition.count(document["simulation_state"], type_id)


def test_the_stall_sells_what_the_worlds_weapons_shoot_at_the_price_of_a_meal() -> None:
    simulation = _market(BOW, PISTOL, meal=8)["simulation_state"]
    offers = simulation["world_model"]["offers"][STALL]
    assert [offer["label"] for offer in offers] == ["Bundle of 20 arrows", "Bundle of 40 pistol rounds"]
    assert {offer["price"]["copper"] for offer in offers} == {8} and all(offer["stock"] is None for offer in offers)
    # Asked again, nothing is added twice.
    again = ammunition_trade.with_ammunition(simulation["world_model"])
    assert again["offers"] == simulation["world_model"]["offers"]


@pytest.mark.parametrize(("quantity", "bundles", "got"), [(20, False, 20), (30, False, 40), (2, False, 20), (2, True, 40),
                                                          (None, False, 20), (1000, False, 200)])
def test_a_count_of_shots_is_made_up_to_whole_bundles(quantity: int | None, bundles: bool, got: int) -> None:
    campaign = _market(BOW)
    outcome = trade.buy(campaign["simulation_state"], f"{STALL}:ammo:arrow", quantity=quantity, bundles=bundles)
    after, _ = reduce(campaign, outcome.changes)
    assert _held(after, "arrow") == got
    assert ammunition.stacks(after["simulation_state"], "arrow")[0]["item_id"] == "ammo:arrow"


def test_bought_and_found_shots_share_one_stack() -> None:
    campaign = _market(BOW, pack=[_shots(_world(BOW), "arrow", 7)])
    after, _ = reduce(campaign, trade.buy(campaign["simulation_state"], f"{STALL}:ammo:arrow").changes)
    [stack] = ammunition.stacks(after["simulation_state"], "arrow")
    assert stack["qty"] == 27


SMITH = {"buys": {"item_types": ["weapon"], "price_fraction": 1.0}}


def _cheap(price: int) -> dict:
    return {**SMITH, "offers": [{"offer_id": "npc:smith:arrows", "offer_key": "arrows", "provider_id": "npc:smith",
                                 "label": "Arrows", "service_kind": "shop_goods", "price": {"copper": price}, "stock": None,
                                 "effects": {"items_added": [{"item_id": "ammo:arrow", "name": "Arrows", "quantity": 20,
                                                              "type": "ammunition"}]}}]}


@pytest.mark.parametrize(("held", "quantity", "bundles", "left", "paid"), [
    (45, None, False, 25, 4), (45, 45, False, 5, 8), (45, 39, False, 25, 4), (45, 2, True, 5, 8), (19, None, False, 19, 0)])
def test_shots_are_sold_by_the_whole_bundle_for_half(held, quantity, bundles, left, paid) -> None:
    campaign = _market(BOW, seller=SMITH, pack=[_shots(_world(BOW), "arrow", held)], purse=0)
    outcome = trade.sell(campaign["simulation_state"], "ammo:arrow", "npc:smith", quantity, bundles=bundles)
    assert outcome.refused == (paid == 0)
    after, _ = reduce(campaign, outcome.changes)
    assert _held(after, "arrow") == left
    assert after["simulation_state"]["player_state"]["currency"]["copper"] == paid


@pytest.mark.parametrize("asked", [1, 3, 8, 40])
def test_no_round_of_buying_and_selling_pays(asked: int) -> None:
    """With a seller who asks less than the stall, or more: what a bundle fetches is never over half the cheapest."""
    campaign = _market(BOW, seller=_cheap(asked), pack=[_shots(_world(BOW), "arrow", 20)])
    outcome = trade.sell(campaign["simulation_state"], "ammo:arrow", "npc:smith")
    got = sum(change.delta_copper for change in outcome.changes if change.type == "purse_changed") if not outcome.refused else 0
    assert got <= min(asked, 8) // 2


def test_a_shop_that_deals_in_neither_weapons_nor_shots_buys_none_and_the_stall_nothing() -> None:
    campaign = _market(BOW, seller={"buys": {"item_types": ["potion"]}}, pack=[_shots(_world(BOW), "arrow", 20)])
    outcome = trade.sell(campaign["simulation_state"], "ammo:arrow", "npc:smith")
    assert outcome.refused and not outcome.changes


def test_a_few_shots_are_worth_their_share_and_a_stolen_bundle_no_more_than_it_cost() -> None:
    campaign = _market(BOW, pack=[_shots(_world(BOW), "arrow", 20)])
    simulation = campaign["simulation_state"]
    stack = ammunition.stacks(simulation, "arrow")[0]
    assert [_worth(simulation, stack, shots) for shots in (1, 5, 20, 50)] == [0, 2, 8, 20]  # of a bundle of eight copper


# -- what else brings a weapon into play -----------------------------------------------------------------------------------
def test_a_weapon_the_story_brings_puts_its_shots_at_every_stall() -> None:
    from app.apps.rpg.rules import inventions

    campaign = _market(BOW)
    campaign["simulation_state"]["world_model"]["locations"]["loc:town"]["id"] = "loc:town"
    play = {"type": "weapon", "equipment": {"slot": "main_hand", "stats": {"damage_min": 1, "damage_max": 4}},
            "location_id": "loc:town", "points": 5}
    row, out, why = inventions._item(campaign["simulation_state"], "item:long-rifle", "Long Rifle", "a rifle", play)
    assert not why and [offer["offer_key"] for offer in out["stall_offers"]] == ["ammo:heavy_round"]
    after, _ = reduce(campaign, [InventionAdded(entry_id="item:long-rifle", family="item", name="Long Rifle", row=row,
                                                play=out)])
    keys = [offer["offer_key"] for offer in after["simulation_state"]["world_model"]["offers"][STALL]]
    assert keys == ["ammo:arrow", "ammo:heavy_round"]
    _, again, _ = inventions._item(after["simulation_state"], "item:other-rifle", "Other Rifle", "a rifle", play)
    assert "stall_offers" not in again  # sold there already


# -- what a hero sets out with, and a running campaign's upgrade -----------------------------------------------------------
SHOT = {"ability_id": "ability:aimed", "name": "Aimed Shot", "resource_cost": {"stamina": 5},
        "effect_ops": [{"op": "resource_delta", "resource": "hp", "target": "enemy", "amount": -8},
                       {"op": "modify_next_check", "check": "ranged_attack", "amount": 1}]}


def test_a_hero_whose_ability_shoots_is_given_a_bow_and_one_with_a_bow_its_arrows() -> None:
    assert ability_use.needs_a_shooter(SHOT) and not ability_use.needs_a_shooter(
        {**SHOT, "resource_cost": {"mana": 5}})  # paid from the power pool: nothing leaves a weapon
    world = _world()
    _, pack = starting_pack(world, [{"id": "iron_dagger", "name": "Iron Dagger"}])
    given = {row["name"]: row["quantity"] for row in outfitted(world, pack, [SHOT])}
    assert given == {"Shortbow": 1, "Arrows": 20}
    assert outfitted(world, pack, []) == []
    cheap = _world(_weapon("Yew Bow", "bow", rarity="epic"), BOW, _weapon("Javelin", "thrown"))  # the world's own, plain
    assert [row["name"] for row in outfitted(cheap, pack, [SHOT])] == ["Ash Bow", "Arrows"]
    _, kit = starting_pack(world, [{"id": "shortbow", "name": "Shortbow"}, {"id": "arrow_bundle", "name": "Arrow Bundle"}])
    assert [(row["name"], row["quantity"]) for row in kit] == [("Shortbow", 1), ("Arrows", 20)]
    assert outfitted(world, kit, [SHOT]) == []  # the kit's bundle is that bundle, not one more


def _running(*items, pack, abilities=()) -> dict:
    campaign = _market(*items, pack=pack)
    campaign["simulation_state"]["world_model"]["offers"] = {STALL: []}  # as it was launched, before ammunition
    tree = {"abilities": [dict(row) for row in abilities]}
    campaign["state"] = {"player": {}, "ability_tree": tree}
    campaign["simulation_state"]["player_state"]["abilities"] = {}
    return campaign


def test_a_running_campaign_gets_its_arrows_its_stalls_and_no_more_when_it_is_upgraded_again() -> None:
    world = _world(BOW)
    holder = {"world_model": world}
    old = {"item_id": "kit:arrow-bundle", "name": "Arrow Bundle", "qty": 2, "category": "ammunition",
           "definition_id": "kit:arrow-bundle", "gear": {"definition_id": "kit:arrow-bundle", "kind": "curio"}}
    bow = gear_items.instance_row(holder, gear_items.definition(holder, BOW["id"]))
    campaign = _running(BOW, pack=[bow, old])
    once = upgrade_ammunition(copy.deepcopy(campaign))
    assert _held(once, "arrow") == 40
    assert [offer["offer_key"] for offer in once["simulation_state"]["world_model"]["offers"][STALL]] == ["ammo:arrow"]
    assert upgrade_ammunition(copy.deepcopy(once)) == once
    bare = upgrade_ammunition(_running(BOW, pack=[bow]))
    assert _held(bare, "arrow") == 20  # a bow with none


# -- what keeps a world from publishing, and what its author is told -------------------------------------------------------
def test_a_bundle_is_its_arrows_wherever_it_lies_and_a_held_one_keeps_who_holds_it() -> None:
    old = {"item_id": "kit:arrow-bundle", "name": "Arrow Bundle", "qty": 2, "category": "ammunition",
           "definition_id": "kit:arrow-bundle", "gear": {"definition_id": "kit:arrow-bundle", "kind": "curio"}}
    campaign = _running(BOW, pack=[])
    simulation = campaign["simulation_state"]
    simulation["world_items"] = {"by_location": {"loc:town": [dict(old)]}}
    simulation["player_state"]["party_state"] = {"companions": [{"npc_id": "npc:a", "inventory": {"items": [dict(old)]}}]}
    simulation["law"] = {"held": [{**old, "held_by": "law:town", "act_id": "act:1"}]}
    once = upgrade_ammunition(copy.deepcopy(campaign))
    after = once["simulation_state"]
    for rows in (after["world_items"]["by_location"]["loc:town"], after["law"]["held"],
                 after["player_state"]["party_state"]["companions"][0]["inventory"]["items"]):
        assert [(row["definition_id"], row["qty"], row["gear"]["ammunition"]) for row in rows] == [("ammo:arrow", 40, "arrow")]
    assert after["law"]["held"][0]["held_by"] == "law:town"
    assert upgrade_ammunition(copy.deepcopy(once)) == once


def _findings(canon: dict) -> list[str]:
    return gear_findings(canon, parse_play_sections(canon)[0])


def test_an_unknown_type_and_a_reward_the_world_lacks_are_refused() -> None:
    assert _findings({"items": [{**BOW, "ammunition": "moonlight"}]}) == [f"play_section_unknown_ammunition:items:{BOW['id']}"]
    assert _findings({"items": [{**PISTOL, "ammunition": "needle"}], "gear_words": {"ammunition": [NEEDLES]}}) == []
    assert _findings({"items": [], "gear_words": {"ammunition": [{"id": "needle", "bundle": 0}]}}) == [
        "play_section_bad_ammunition:needle"]
    quests = [{"id": "quest:q", "title": "Q", "rewards": ["item:nowhere", "the town's thanks"]}]
    assert _findings({"items": [], "quests": quests}) == ["play_section_unknown_reward:quests:quest:q"]


def test_a_weapons_loading_and_a_creatures_shots_are_written_within_their_bounds() -> None:
    gun = {**PISTOL, "holds": 12, "reload": 3}
    assert _findings({"items": [gun]}) == []
    assert _findings({"items": [{**gun, "holds": 80, "reload": 1}]}) == [
        f"play_section_bad_{key}:items:{PISTOL['id']}" for key in ("holds", "reload")]
    archer = {"id": "creature:archer", "name": "Archer", "ammunition": "arrow"}
    assert _findings({"items": [], "bestiary": [archer]}) == []
    assert _findings({"items": [], "bestiary": [{**archer, "ammunition": "moonlight"}]}) == [
        "play_section_unknown_ammunition:bestiary:creature:archer"]
    canon = {"items": [gun], "bestiary": [archer]}
    model = session_world_model(SimpleNamespace(canon=canon, topology={}, world_id="world:x", revision=1,
                                                entity_manifest={}), SimpleNamespace(starting_location_id=""))
    holder = {"world_model": with_definitions(model)}
    held = gear_items.instance_row(holder, gear_items.definition(holder, PISTOL["id"]))
    assert (ammunition.holds(holder, held), ammunition.reload_of(holder, held)) == (12, 3)
    creatures = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1))["creatures"]
    assert creatures["creature:archer"]["ammunition"] == "arrow"


def test_an_author_is_told_of_a_bow_by_name_only_and_of_abilities_no_shop_can_arm() -> None:
    canon = {"items": [{**_weapon("Lantern Staff", "blunt"), "tags": ["ranged"]}]}
    sections = parse_play_sections(canon)[0]
    assert ammunition_notes(canon, sections, [SHOT]) == [
        "play_section_shoots_by_name:items:item:lantern-staff", "play_section_no_one_sells_a_shooter:progression:Aimed Shot"]


# -- the bundled worlds (Q-647) --------------------------------------------------------------------------------------------
def _canon_of(name: str) -> dict:
    if name == "market":
        return world_source(STARTER)["revision"]["canon"]
    data = json.loads(zipfile.ZipFile(next(BUNDLES.glob(f"{name}*.zip"))).read("world.json"))
    return max(data["world_revisions"], key=lambda row: row["revision"])["document"]["canon"]


@pytest.mark.parametrize(("name", "seller", "types"), [
    ("market", "npc:elara", {"arrow", "bolt"}), ("aurelia", "npc:captain-rhea-sunward", {"arrow", "bolt"})])
def test_a_bundled_world_sells_weapons_that_shoot_and_their_shots_by_one_person(name: str, seller: str, types: set) -> None:
    canon = _canon_of(name)
    model = session_world_model(SimpleNamespace(canon=canon, topology={}, world_id="world:x", revision=1,
                                                entity_manifest={}), SimpleNamespace(starting_location_id=""))
    holder = {"world_model": with_definitions(model)}
    offers = holder["world_model"]["offers"][seller]
    added = [offer["effects"]["items_added"][0] for offer in offers if offer.get("effects", {}).get("items_added")]
    assert {ammunition.offered_type(holder, row) for row in added} - {""} == types
    assert all(row["quantity"] == 20 for row in added if ammunition.offered_type(holder, row))
    weapons = [row["item_id"] for row in added
               if gear_items.definition(holder, row["item_id"]).get("gear", {}).get("kind") in ammunition.SHOOTING]
    assert len(weapons) == 2 and ammunition_trade.weapon_on_sale(holder["world_model"])
    assert _findings(canon) == []


def test_the_gear_kind_is_one_the_engine_has() -> None:
    assert gear.KINDS[ammunition.KIND].family == gear.PLAIN and set(ammunition.SHOOTING) <= set(gear.KINDS)
    assert growth_tree.abilities({}) == {}
