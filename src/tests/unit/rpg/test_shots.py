"""What the hero's blows use up (docs/rpg/design/ammunition.md, sections 3, 4, 6 and 8; ``rules/combat/shots.py``): shots
by what is done, running out, reloading, weapons and bombs thrown, gathering, and gear in a fight."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import ItemRemoved, Jailed
from app.apps.rpg.rules import ability_use, loot
from app.apps.rpg.rules.combat import offers, shots
from app.apps.rpg.rules import action_points as points
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.interactions import ammunition, gear_items
from app.apps.rpg.rules.interactions.items import best_of_its_name, bomb_of, equip_item, in_a_fight, pack_actions, use_item
from app.apps.rpg.session.turn.fight_cards import fight_cards
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.acts.powers import spent_in_a_fight, thrown_at
from app.apps.rpg.session.turn.resolution import resolve_turn
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_ammunition import _world
from tests.unit.rpg.test_fight import OGRE, RAT, TROLL, _document

FOE = "enemy:creature-troll:1"
# Sure to be hit, barely hurting back, and there to the end: what is counted is the hero's side.
SOFT = {**TROLL, "defense": -20, "behaviour": "fearless"}
ITEMS = ({"id": "item:bow", "name": "Ash Bow", "type": "weapon", "kind": "bow"},
         {"id": "item:gun", "name": "Old Pistol", "type": "weapon", "kind": "pistol"},
         {"id": "item:snub", "name": "Snub Pistol", "type": "weapon", "kind": "pistol", "holds": 2, "reload": 3},
         {"id": "item:light", "name": "Bow of Light", "type": "weapon", "kind": "bow", "ammunition": "none"},
         {"id": "item:axe", "name": "Throwing Axe", "type": "weapon", "kind": "thrown"},
         {"id": "item:luck", "name": "Lucky Javelin", "type": "weapon", "kind": "thrown", "rarity": "rare", "unique": True},
         {"id": "item:sword", "name": "Shortsword", "type": "weapon", "kind": "blade"},
         {"id": "item:shield", "name": "Round Shield", "type": "shield"},
         {"id": "item:ring", "name": "Silver Ring", "type": "jewellery"},
         {"id": "item:flask", "name": "Fire Bomb", "type": "bomb", "points": 4},
         {"id": "item:once", "name": "Smoke Bomb", "type": "bomb", "points": 4, "a_turn": 1},
         {"id": "item:keg", "name": "Powder Bomb", "type": "bomb", "points": 8},
         {"id": "item:draught", "name": "Healing Potion", "type": "potion", "points": 4},
         {"id": "item:sip", "name": "Healing Sip", "type": "potion", "points": 2, "use": {"effect": "heal", "share": 30}})
HARM = {"op": "resource_delta", "target": "target", "resource": "hp", "amount": -10}
AIMED = {"ability_id": "a:aimed", "name": "Aimed Shot", "resource_cost": {"stamina": 10}, "range": "ranged",
         "effect_ops": [{"op": "modify_next_check", "check": "ranged_attack", "amount": 2}, HARM]}
SMITE = {"ability_id": "a:smite", "name": "Smite", "resource_cost": {"stamina": 10},
         "effect_ops": [HARM]}
BOLT = {"ability_id": "a:bolt", "name": "Star Bolt", "resource_cost": {"mana": 5}, "range": "ranged",
        "effect_ops": [HARM]}
HINDER = {"ability_id": "a:mire", "name": "Mire", "resource_cost": {"stamina": 5},
          "effect_ops": [{"op": "modify_next_check", "check": "enemy_mobility", "amount": -2, "duration_turns": 2}]}


def _hero(hand: tuple[str, int] | str, *more: tuple[str, int] | str, foe: dict[str, Any] = SOFT, hp: int = 50, rules: dict | None = None,
          conditions: tuple[dict, ...] = ()) -> dict[str, Any]:
    """A hero on the road with ``hand`` in hand (one or a stack) and so many of each other thing."""
    document = _document(hp=hp)
    simulation = document["simulation_state"]
    simulation["world_model"].update({key: value for key, value in _world(*ITEMS).items() if key != "locations"})
    simulation["campaign_mechanics"]["creatures"]["creature:troll"] = foe
    simulation["campaign_rules"]["settings"] = rules or {}
    rows = []
    for entry in (hand, *more):
        item_id, count = (entry, 1) if isinstance(entry, str) else entry
        if item_id:
            row = gear_items.instance_row(simulation, gear_items.definition(simulation, item_id), quantity=count)
            rows.append({**row, "item_id": item_id})
    player = simulation["player_state"]
    player["inventory_state"].update(items=rows, equipment={"main_hand": rows[0]["item_id"]} if hand else {})
    player["conditions"] = [dict(row) for row in conditions]
    document["state"]["player"]["resources"] = {"stamina": {"current": 100, "max": 100}, "mana": {"current": 50, "max": 50}}
    abilities = [AIMED, SMITE, BOLT, HINDER]
    document["state"].update(ability_tree={"abilities": deepcopy(abilities)},
                             ability_state={"unlocked": [row["ability_id"] for row in abilities]})
    return document


def _do(document: dict[str, Any], action: str, key: str = "1", **more: Any):
    turn = fight(document["simulation_state"], action=action, turn_key=key, **more)  # type: ignore[arg-type]
    assert turn is not None
    return (document if turn.refused else reduce(document, turn.changes)[0]), turn


def _met(document: dict[str, Any], *, beside: bool = False) -> dict[str, Any]:
    document, turn = _do(document, "confront", "0", target_ref="troll", seen_first=not beside)
    assert not turn.refused
    return document


def _left(document: dict[str, Any], type_id: str = "arrow") -> int:
    return ammunition.count(document["simulation_state"], type_id)


def _combat(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]["combat_state"]


def _pack(document: dict[str, Any]) -> dict[str, int]:
    return {row["item_id"]: int(row.get("qty") or 1)
            for row in document["simulation_state"]["player_state"]["inventory_state"]["items"]}


def _ability(document: dict[str, Any], row: dict[str, Any], key: str = "2"):
    return _do(document, "ability", key, ability=ability_use.in_fight(row), ability_name=row["name"], cost=4)


# -- what a blow uses (4) --------------------------------------------------------------------------------------------------
def test_every_shot_uses_one_hit_or_miss() -> None:
    document, turn = _do(_met(_hero("item:bow", ("ammo:arrow", 5))), "attack")
    assert turn.report["hit"] and _left(document) == 4 and _combat(document)["shots"] == {"arrow": 1}
    document, turn = _do(_met(_hero("item:bow", ("ammo:arrow", 5), foe={**TROLL, "defense": 400})), "attack")
    assert not turn.report["hit"] and _left(document) == 4


def test_as_many_shots_as_the_points_pay_for_use_as_many() -> None:
    document, turn = _do(_met(_hero("item:bow", ("ammo:arrow", 5))), "keep_striking")
    blows = [row for row in turn.report["hero_did"] if row.get("target_id") == FOE]
    assert len(blows) == 2 and _left(document) == 3


def test_a_shot_is_told_as_a_shot_and_a_thrown_axe_as_a_blow() -> None:
    _, one = _do(_met(_hero("item:bow", ("ammo:arrow", 5))), "attack")
    assert any(line.startswith("Your shot hits the ") for line in one.lines)
    _, two = _do(_met(_hero("item:bow", ("ammo:arrow", 5))), "keep_striking")
    assert any(line.startswith("You shoot at the ") for line in two.lines)
    _, axe = _do(_met(_hero(("item:axe", 3))), "attack")
    assert not any("shot" in line or "shoot" in line for line in axe.lines)


def test_the_last_few_are_told_once_a_turn() -> None:
    _, turn = _do(_met(_hero("item:bow", ("ammo:arrow", 5))), "keep_striking")
    assert [line for line in turn.lines if "arrow" in line] == ["You have 3 arrows left."]
    _, many = _do(_met(_hero("item:bow", ("ammo:arrow", 9))), "attack")
    assert not [line for line in many.lines if "arrow" in line]


def test_as_many_shots_as_the_hero_says() -> None:
    document, turn = _do(_met(_hero("item:bow", ("ammo:arrow", 9))), "keep_striking", blows=1)
    assert _left(document) == 8 and turn.open, turn.lines
    document, _ = _do(_met(_hero("item:bow", ("ammo:arrow", 9))), "attack", blows=2)
    assert _left(document) == 7


def test_keep_striking_stops_at_the_last_shot() -> None:
    document, turn = _do(_met(_hero("item:bow", ("ammo:arrow", 1))), "keep_striking")
    assert len([row for row in turn.report["hero_did"] if row.get("target_id") == FOE]) == 1
    assert _left(document) == 0 and "That was your last arrow." in turn.lines


@pytest.mark.parametrize(("row", "hand", "used"), [(AIMED, "item:bow", 1), (SMITE, "item:bow", 1), (BOLT, "item:bow", 0),
                                                   (HINDER, "item:bow", 0), (SMITE, "item:sword", 0)])
def test_an_ability_uses_a_shot_when_its_blow_is_one(row: dict, hand: str, used: int) -> None:
    document = _met(_hero(hand, ("ammo:arrow", 5)), beside=hand == "item:sword")
    assert ability_use.not_ready(document, row) == ""
    document, turn = _ability(document, row)
    assert not turn.refused and _left(document) == 5 - used


def test_an_ability_that_shoots_needs_a_weapon_that_shoots_and_a_shot_for_it() -> None:
    blade, empty = _hero("item:sword", ("ammo:arrow", 5)), _hero("item:bow")
    assert ability_use.not_ready(blade, AIMED) == "Aimed Shot needs a weapon that shoots in your hand."
    assert ability_use.not_ready(blade, SMITE) == "" and ability_use.not_ready(blade, BOLT) == ""
    assert "You have no arrows left." in ability_use.not_ready(empty, AIMED)
    assert "You have no arrows left." in ability_use.not_ready(empty, SMITE)  # with a bow in hand it is a shot
    assert ability_use.not_ready(empty, BOLT) == "" and ability_use.not_ready(empty, HINDER) == ""
    assert ability_use.not_ready(_hero("item:light"), AIMED) == ""  # a bow of light shoots without
    uncounted = {"ammunition": "not_counted"}
    assert ability_use.not_ready(_hero("item:sword", rules=uncounted), AIMED) == ""
    assert ability_use.not_ready(_hero("item:bow", rules=uncounted), AIMED) == ""


def test_a_refused_shot_uses_nothing_and_takes_no_time() -> None:
    document = _hero("item:bow", ("ammo:arrow", 5))
    met = _met(document)
    wall = GridFight(met, ["......", "..#...", "......"], (0, 1), {FOE: (4, 1)})
    assert wall.do("attack").refused and _left(wall.document) == 5
    spent, _ = _do(met, "keep_striking")
    assert _left(spent) == 3


def test_a_shot_undone_is_in_the_pack_again() -> None:
    before = _met(_hero("item:bow", ("ammo:arrow", 5)))
    kept = deepcopy(before)
    after, _ = _do(before, "attack")
    assert _left(after) == 4 and before == kept  # what a turn leaves behind is the document before it


def test_not_counted_nothing_is_used_or_shown_or_thrown_away() -> None:
    uncounted = {"ammunition": "not_counted"}
    document, turn = _do(_met(_hero("item:bow", rules=uncounted)), "attack")
    assert not turn.refused and "shots" not in _combat(document)
    assert offers.ammunition_view(document["simulation_state"], _combat(document)) == {}
    document, _ = _do(_met(_hero("item:axe", rules=uncounted)), "attack")
    assert _pack(document)["item:axe"] == 1


# -- none left -------------------------------------------------------------------------------------------------------------
def test_an_empty_bow_shoots_no_one_afar_and_strikes_one_beside_as_bare_hands() -> None:
    document = _met(_hero("item:bow"))
    _, refused = _do(document, "attack")
    assert refused.refused and refused.lines == [
        "You have no arrows left. Draw another weapon, close in, or fall back."]
    document = _met(_hero("item:bow"), beside=True)
    before = _combat(document)["hero_turn"]["points_left"]
    document, turn = _do(document, "attack")
    assert not turn.refused and "Your Ash Bow is empty: you strike with it." in turn.lines
    assert before - _combat(document)["hero_turn"]["points_left"] == points.BARE_HANDS
    blow = next(row for row in turn.report["hero_did"] if row.get("target_id") == FOE)
    assert blow["ranged"] is False if "ranged" in blow else True
    assert not any(term["label"] == "Engaged" for term in turn.report["rolls"][0]["terms"])  # no shot at close quarters
    assert offers.blow_now(document["simulation_state"], _combat(document)) == (points.BARE_HANDS, False)


def test_a_fight_is_not_opened_with_an_empty_bow_and_no_one_charges_with_one() -> None:
    _, refused = _do(_hero("item:bow"), "attack", target_ref="troll")
    assert refused.refused and refused.lines == ["You have no arrows left. Draw another weapon."]
    _, charging = _do(_met(_hero("item:bow")), "charge")
    assert charging.refused
    _, closing = _do(_met(_hero("item:bow")), "close_in")
    assert not closing.refused


@pytest.mark.parametrize("beside", [True, False])
def test_a_hero_with_an_empty_bow_and_nothing_else_is_offered_something_they_can_do(beside: bool) -> None:
    document = _met(_hero("item:bow"), beside=beside)
    cards = [card for card in fight_cards(document) if not card.refused]
    assert cards and not any("Charge" in card.label for card in cards)
    play = GridFight(deepcopy(document), ["." * 12] * 5, (2, 2), {FOE: (3, 2) if beside else (9, 2)})
    assert not play.do("attack" if beside else "close_in").refused


# -- the last shot of a fight that is lost ---------------------------------------------------------------------------------
def test_the_last_shot_leaves_before_what_a_robber_takes(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.combat import stakes

    monkeypatch.setattr(stakes, "DEFEAT_ITEM_LOSS_CHANCE", 1.1)  # always robbed
    document = _hero("item:bow", ("ammo:arrow", 1), foe={**OGRE, "definition_id": "creature:troll", "name": "Troll"}, hp=5)
    document, turn = _do(document, "attack", target_ref="troll")
    document, turn = _do(document, "end_turn", "2") if not turn.ended else (document, turn)
    assert turn.ended == "defeat" and _left(document) == 0
    removed = [change for change in turn.changes if isinstance(change, ItemRemoved)]
    assert len(removed) <= 1  # the bow in hand is not taken, and the arrow only once


@pytest.mark.parametrize("arrows", [1, 3])
def test_the_last_shot_leaves_before_what_the_watch_takes(arrows: int) -> None:
    from tests.unit.rpg.test_crime_reach import ALDRIC, SQUARE, _arrested, _at, _wanted

    doc = _arrested(_wanted(_at(SQUARE, present=(ALDRIC,))))
    simulation = doc["simulation_state"]
    made = _world(*ITEMS)
    simulation["world_model"].setdefault("item_definitions", {}).update(made["item_definitions"])
    simulation["world_model"]["items"] = [*(simulation["world_model"].get("items") or []), *made["items"]]
    rows = [gear_items.instance_row(simulation, gear_items.definition(simulation, key), quantity=count)
            for key, count in (("item:bow", 1), ("ammo:arrow", arrows))]
    player = simulation["player_state"]
    player["inventory_state"] = {**player.get("inventory_state", {}), "items": rows, "equipment": {"main_hand": "item:bow"}}
    combat = simulation["combat_state"]
    for row in combat["participants"].values():
        row.update({"accuracy_bonus": 60, "damage_min": 400, "damage_max": 400} if row["side"] == "enemy" else {"hp": 1})
    for count in range(6):
        doc, turn = _do(doc, "attack" if count == 0 else "end_turn", f"watch{count}")
        assert not turn.refused, turn.lines
        if turn.ended:
            break
    assert any(isinstance(change, Jailed) for change in turn.changes) and _left(doc) == 0


# -- reloading (3) ---------------------------------------------------------------------------------------------------------
def test_a_pistol_holds_so_many_and_is_reloaded_for_its_price() -> None:
    document = _met(_hero("item:snub", ("ammo:light_round", 5)))
    held = shots.in_hand(document["simulation_state"], _combat(document))
    assert (held.holds, held.loaded, held.carried) == (2, 2, 5)
    _, early = _do(document, "reload")
    assert early.refused and early.lines == ["Your Snub Pistol is loaded already."]
    document, turn = _do(document, "keep_striking")  # two shots of three points: 2 left
    assert "Your Snub Pistol is empty: it wants reloading." in turn.lines and _left(document, "light_round") == 3
    _combat(document)["participants"][FOE]["engaged"] = []  # it hasn't come up yet
    _, dry = _do(document, "attack", "2")
    assert dry.refused and dry.lines == ["Your Snub Pistol is empty, and you carry 3 pistol rounds: reload it."]
    if _combat(document)["hero_turn"]["points_left"] < 3:
        document, _ = _do(document, "end_turn", "3")
    left = _combat(document)["hero_turn"]["points_left"]
    document, turn = _do(document, "reload", "4")
    assert not turn.refused and "You reload your Snub Pistol: 2 pistol rounds in it." in turn.lines
    assert left - _combat(document)["hero_turn"]["points_left"] == 3 and _left(document, "light_round") == 3


def test_a_pistol_loads_for_three_points_and_a_rifle_for_four_unless_they_say() -> None:
    prices = []
    for weapon in ("item:gun", "item:rifle", "item:snub"):
        document = _met(_hero(weapon, ("ammo:light_round", 5), ("ammo:heavy_round", 5)))
        prices.append(shots.reload_price(document["simulation_state"], shots.in_hand(document["simulation_state"], _combat(document))))
    assert prices == [3, 4, 3]


def test_every_fight_opens_with_the_weapon_loaded_and_there_is_nothing_to_reload_between() -> None:
    document, turn = _do(_hero("item:snub", ("ammo:light_round", 5)), "reload")
    assert turn.refused and "between fights" in turn.lines[0]
    met = _met(_hero("item:gun", ("ammo:light_round", 4)))
    held = shots.in_hand(met["simulation_state"], _combat(met))
    assert (held.holds, held.left) == (6, 4)  # no more than are carried
    bow = _met(_hero("item:bow", ("ammo:arrow", 4)))
    assert _do(bow, "reload")[1].lines == ["There is nothing in your hand to reload."]


# -- thrown weapons (8) ----------------------------------------------------------------------------------------------------
def test_a_thrown_weapon_is_its_own_shot_and_all_of_them_are_picked_up() -> None:
    document = _met(_hero(("item:axe", 3), foe={**RAT, "definition_id": "creature:troll", "name": "Troll", "hp": 1,
                                                "defense": -20}))
    document, turn = _do(document, "attack")
    assert turn.ended == "victory" and _pack(document)["item:axe"] == 3
    assert any(line == "You gather your Throwing Axe." for line in turn.lines)


def test_the_last_one_thrown_leaves_the_hand_empty_and_comes_back_to_it() -> None:
    document = _met(_hero("item:luck"))
    document, turn = _do(document, "attack")
    assert "That was your last Lucky Javelin: your hand is empty." in turn.lines and "item:luck" not in _pack(document)
    simulation = document["simulation_state"]
    assert not simulation["player_state"]["inventory_state"]["equipment"].get("main_hand")
    assert [row["name"] for row in _combat(document)["thrown"]] == ["Lucky Javelin"]
    skills = [change for change in turn.changes if type(change).__name__ == "SkillPractised"]
    assert all("unarmed" not in str(change) for change in skills)  # the practice is in what was thrown
    _combat(document)["participants"][FOE]["hp"] = 1
    _combat(document)["participants"][FOE]["engaged"] = ["player"]
    for key in range(2, 12):
        document, turn = _do(document, "attack", str(key))
        if turn.ended:
            break
    assert turn.ended == "victory"
    [back] = [row for row in document["simulation_state"]["player_state"]["inventory_state"]["items"]
              if row["item_id"] == "item:luck"]
    assert back["qty"] == 1 and back["gear"]["rarity"] == "rare"
    assert document["simulation_state"]["player_state"]["inventory_state"]["equipment"]["main_hand"] == "item:luck"


def test_beside_the_hero_it_strikes_by_hand_and_is_not_used_up() -> None:
    document, turn = _do(_met(_hero(("item:axe", 2)), beside=True), "attack")
    assert not turn.refused and _pack(document)["item:axe"] == 2 and "thrown" not in _combat(document)


def test_a_quests_thing_is_never_thrown_away() -> None:
    document = _hero("item:luck")
    document["simulation_state"]["player_state"]["inventory_state"]["items"][0]["quest_item"] = True
    _, refused = _do(_met(document), "attack")
    assert refused.refused and "You won't throw your Lucky Javelin away" in refused.lines[0]
    _, struck = _do(_met(document, beside=True), "attack")
    assert not struck.refused


def test_in_a_fight_the_only_creatures_a_line_can_mean_are_the_ones_fought() -> None:
    """Else "keep shooting at it" was asked about: which of the region's five creatures? (the combat intent gate)."""
    from app.apps.rpg.session.turn.scene import scene_view

    def creatures(document: dict[str, Any]) -> set[str]:
        return {row.entity_id for row in scene_view(document["simulation_state"], {}, ()).of("creature")}

    before = _hero(("item:axe", 3))
    assert len(creatures(before)) > 1 and creatures(_met(before)) == {"creature:troll"}


# -- bombs (8; action-points.md, 3) ----------------------------------------------------------------------------------------
def _threw(document: dict[str, Any], item_id: str, target: str = ""):
    done = thrown_at({**document, "manifest": {"campaign_id": "c", "session_id": "c"}}, item_id, target)
    assert done is not None
    return (document if done.refused else reduce(document, done.changes)[0]), done


def test_a_bomb_does_its_prices_share_doubled_and_is_gone_hit_or_miss() -> None:
    full = {"definition": _hero("", "item:flask", "item:keg")["simulation_state"]}["definition"]
    four, eight = bomb_of(full, "item:flask"), bomb_of(full, "item:keg")
    assert four and eight and eight["damage_max"] == 2 * four["damage_max"]
    assert bomb_of(full, "item:sword") is None
    document = _met(_hero("item:sword", "item:flask"))
    before = _combat(document)["participants"][FOE]["hp"]
    document, done = _threw(document, "item:flask")
    assert not done.refused and "item:flask" not in _pack(document)
    lost = before - _combat(document)["participants"][FOE]["hp"]
    assert four["damage_min"] <= lost <= four["damage_max"]
    missed, done = _threw(_met(_hero("item:sword", "item:flask", foe={**TROLL, "defense": 400})), "item:flask")
    assert not done.refused and "item:flask" not in _pack(missed)


@pytest.mark.parametrize(("price", "least", "most"), [(3, 7, 7), (2, 1, 7), (8, 4, 28)])
def test_a_bombs_share_is_rounded_once_of_the_doubled_number(price: int, least: int, most: int) -> None:
    simulation = _hero("", "item:flask")["simulation_state"]
    [row] = simulation["player_state"]["inventory_state"]["items"]
    row["gear"].update(points=price, use={"effect": "throw", "damage_min": {3: 5, 2: 1, 8: 1}[price],
                                          "damage_max": {3: 5, 2: 7, 8: 7}[price]})
    assert bomb_of(simulation, "item:flask") == {"damage_min": least, "damage_max": most}


def test_a_turn_holds_as_many_bombs_as_its_points_pay_for_unless_their_author_says() -> None:
    foe = {**TROLL, "hp": 400, "max_hp": 400}
    document, _ = _threw(_met(_hero("item:sword", ("item:flask", 3), foe=foe)), "item:flask")
    assert _combat(document)["hero_turn"]["points_left"] == 4 and "item:flask" in offers.item_prices(document)
    document, again = _threw(document, "item:flask")
    assert not again.refused and _pack(document)["item:flask"] == 1
    document, _ = _threw(_met(_hero("item:sword", ("item:once", 2), foe=foe)), "item:once")
    _, again = _threw(document, "item:once")
    assert again.refused and "A turn holds no more of that" in again.lines[0] and _pack(document)["item:once"] == 1
    assert "item:once" not in offers.item_prices(document)


def test_a_bomb_is_thrown_at_someone_and_nowhere_else() -> None:
    document = _hero("item:sword", "item:flask")
    assert use_item(document["simulation_state"], "item:flask").lines == ["Throw the Fire Bomb at whom?"]
    assert thrown_at(document, "item:flask") is None and thrown_at(document, "item:sword", "troll") is None
    opened, done = _threw(document, "item:flask", "troll")
    assert not done.refused and _combat(opened)["active"] and "item:flask" not in _pack(opened)
    _, put_away = _threw(_met(_hero("item:sword", "item:axe")), "item:axe")
    assert put_away.refused and put_away.lines == ["Take your Throwing Axe in hand first."]


# -- what an item does at its price (action-points.md, 3) ------------------------------------------------------------------
@pytest.mark.parametrize("wounded", [False, True])
def test_a_sip_for_two_points_heals_half_of_what_one_for_four_does_wherever_it_is_drunk(wounded: bool) -> None:
    wound = ({"kind": "wounded", "attack_penalty": 1, "rests_left": 2},) if wounded else ()

    def healed(item_id: str) -> int:
        document = _hero("item:sword", item_id, hp=10, conditions=wound)
        outcome = use_item(document["simulation_state"], item_id)
        return reduce(document, outcome.changes)[0]["simulation_state"]["player_state"]["resources"]["hp"]["current"] - 10

    document = _hero("item:sword", "item:sip", "item:draught")["simulation_state"]
    rows = {row["item_id"]: row for row in document["player_state"]["inventory_state"]["items"]}
    assert (offers.item_price(document, rows["item:sip"]), offers.item_price(document, rows["item:draught"])) == (2, 4)
    assert healed("item:sip") == (3 if wounded else 7)  # 30% of 50 is 15, half of it for two points


# -- gathering, and what creatures leave (6) -------------------------------------------------------------------------------
@pytest.mark.parametrize(("ended", "found"), [("victory", 2), ("foe_fled", 2)])
def test_half_of_what_was_shot_is_found_when_the_hero_holds_the_field(ended: str, found: int) -> None:
    document = _hero("item:bow", ("ammo:arrow", 3))
    changes, lines = shots.gathered(document["simulation_state"], {"shots": {"arrow": 5, "light_round": 4}})
    document, _ = reduce(document, changes)
    assert _left(document) == 3 + found and lines == ["You gather 2 arrows."]


def test_one_arrow_is_not_found_and_a_fight_left_gives_none_back() -> None:
    simulation = _hero("item:bow")["simulation_state"]
    assert shots.gathered(simulation, {"shots": {"arrow": 1}}) == ([], [])
    document = _met(_hero("item:bow", ("ammo:arrow", 9)))
    document, _ = _do(document, "keep_striking")
    for key in range(2, 40):
        document, turn = _do(document, "flee", f"f{key}")
        if turn.ended:
            break
    assert turn.ended in {"fled", "defeat"} and _left(document) == 7


def test_a_creature_that_shoots_may_leave_a_few_of_its_shots_and_one_by_nature_none() -> None:
    archer = {"definition_id": "creature:archer", "name": "Archer", "kind": "humanoid", "ammunition": "arrow"}
    found = {loot.dropped("creature:archer", archer, "normal", lambda key, at=at: at)[0][0] for at in (0.01, 0.2, 0.5)}
    assert found <= {("ammo:arrow", count) for count in range(2, 9)} and len(found) > 1
    assert loot.dropped("creature:archer", archer, "normal", lambda _key: 1.0)[0] == []
    assert not any(item.startswith("ammo:") for item, _ in
                   loot.dropped("creature:archer", {**archer, "ammunition": ""}, "normal", lambda _key: 0.01)[0])


# -- gear in a fight (Q-648) -----------------------------------------------------------------------------------------------
def _session(document: dict[str, Any]) -> dict[str, Any]:
    return {**document, "manifest": {"campaign_id": "c", "session_id": "c"}}


def test_a_shield_taken_up_is_defence_at_once_and_costs_its_points() -> None:
    document = _met(_hero("item:sword", "item:shield"))
    hero = _combat(document)["participants"]["player"]
    before, left = int(hero["defense"]), _combat(document)["hero_turn"]["points_left"]
    armour = int(hero.get("armor") or 0)
    done = spent_in_a_fight(_session(document), equip_item(document["simulation_state"], "item:shield"))
    document, _ = reduce(document, done.changes)
    hero = _combat(document)["participants"]["player"]
    assert (int(hero["defense"]), int(hero.get("armor") or 0)) > (before, armour)
    assert left - _combat(document)["hero_turn"]["points_left"] == points.TAKE_IN_HAND


def test_what_is_in_hand_already_costs_nothing_and_the_rest_of_the_gear_waits() -> None:
    document = _met(_hero("item:sword", "item:ring", "item:bow"))
    simulation = document["simulation_state"]
    same = spent_in_a_fight(_session(document), equip_item(simulation, "item:sword"))
    assert same.refused and _combat(document)["hero_turn"]["points_left"] == points.BASE
    assert in_a_fight(simulation, "equip", "item:bow") == "" and in_a_fight(simulation, "use", "item:ring") == ""
    for verb, item_id in (("equip", "item:ring"), ("unequip", "item:sword"), ("drop", "item:ring"), ("give", "item:ring")):
        assert "There is no time for that in a fight" in in_a_fight(simulation, verb, item_id)
    rows = {row["item_id"]: row for row in simulation["player_state"]["inventory_state"]["items"]}
    assert pack_actions(simulation, rows["item:bow"]) == ("equip",) and pack_actions(simulation, rows["item:ring"]) == ()


def test_a_finer_one_of_the_same_name_is_the_one_meant() -> None:
    document = _hero("item:bow")
    simulation = document["simulation_state"]
    finer = gear_items.instance_row(simulation, gear_items.definition(simulation, "item:bow"), level=5)
    simulation["player_state"]["inventory_state"]["items"].append(finer)
    assert best_of_its_name(simulation, "item:bow") == best_of_its_name(simulation, finer["item_id"]) == finer["item_id"]
    planned = PlannedAction(mechanic="equip", target_id="item:bow", ticks=0, reason="")
    typed = resolve_turn(planned, _session(document), "I equip the Ash Bow.")
    assert typed is not None
    taken, _ = reduce(document, typed.changes)
    assert taken["simulation_state"]["player_state"]["inventory_state"]["equipment"]["main_hand"] == finer["item_id"]
    back = equip_item(taken["simulation_state"], "item:bow")  # the panel names the very piece
    assert back.changes and not back.refused


# -- what the player sees (9) ----------------------------------------------------------------------------------------------
def test_the_cards_say_what_a_shot_uses_and_the_count_is_marked_when_low() -> None:
    document = _met(_hero("item:bow", ("ammo:arrow", 14)))
    attack = next(card for card in fight_cards(document) if card.label.startswith("Attack"))
    assert attack.uses == "Uses 1 arrow (14 left)"
    seen = offers.view(document)["ammunition"]
    assert (seen["text"], seen["left"], seen["low"]) == ("Arrows · 14", 14, False)
    few = _met(_hero("item:bow", ("ammo:arrow", 5)))
    assert offers.view(few)["ammunition"]["low"] is True
    blade = _met(_hero("item:sword", ("ammo:arrow", 5)), beside=True)
    assert offers.view(blade)["ammunition"] == {} and all(not card.uses for card in fight_cards(blade))


def test_a_turn_ends_when_the_ability_just_used_was_all_that_was_left_to_do() -> None:
    """What the command used up is no longer something to do with the points it left."""
    from app.apps.rpg.rules.combat.fight import Command
    from app.apps.rpg.session.turn.fighting import fought

    document = _met(_hero("item:sword", foe={**SOFT, "hp": 400, "max_hp": 400}), beside=True)
    document["state"]["ability_tree"]["abilities"] = [{**SMITE, "points": 4}]
    document["state"]["ability_state"]["unlocked"] = [SMITE["ability_id"]]
    document = {**document, "manifest": {"campaign_id": "c", "session_id": "c"}}
    _combat(document)["hero_turn"]["points_left"] = 8
    _combat(document)["participants"][FOE]["hp"] = 400
    [price] = offers.ability_prices(document).values()
    blow = offers.blow_now(document["simulation_state"], _combat(document))[0]
    _combat(document)["hero_turn"]["points_left"] = price + min(price, blow - 1)  # enough for it twice, and for no blow
    played = fought(document, Command("ability", ability=ability_use.in_fight(SMITE), ability_name="Smite", cost=price))
    assert played is not None and not played[0].refused and not played[0].open


def test_on_the_map_getting_to_a_foe_costs_its_walk_and_a_charge_is_offered_only_when_it_is_near(
        monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.session.turn import fighting
    from tests.unit.rpg.test_fight_on_the_grid import BOW, _grid

    def cards(apart: int, **how: Any) -> dict[str, tuple[int | None, str]]:
        play = _grid((0, 4), (apart, 4), **how)
        monkeypatch.setattr(fighting, "ground_of", lambda *_: (play.field, None))
        return {card.action["slots"]["fight_move"]: (card.price, card.refused) for card in fight_cards(play.document)
                if card.action.get("slots", {}).get("fight_move") in {"close_in", "charge"}}

    assert cards(4) == {"close_in": (3, ""), "charge": (8, "")}
    assert cards(20) == {"close_in": (8, "")}  # as far as the points go, and too far to charge
    assert "charge" not in cards(4, holding=BOW)
    walled = ["..#...", "..#...", "..#..."]
    play = _grid((0, 1), (4, 1), rows=walled)
    monkeypatch.setattr(fighting, "ground_of", lambda *_: (play.field, None))
    assert not [card for card in fight_cards(play.document) if card.label.startswith(("Close in", "Charge"))]


def test_after_a_walk_the_cards_count_from_where_it_left_the_hero(monkeypatch: pytest.MonkeyPatch) -> None:
    """They are made before the turn is committed: the stored map still has the hero where they stood."""
    from app.apps.rpg.session.turn import local_map
    from app.apps.rpg.session.turn.fighting import way_event
    from app.apps.rpg.world import tactical_field, tactical_spatial
    from tests.support.rpg_grid import HERO
    from tests.unit.rpg.test_fight_on_the_grid import _grid

    play = _grid((0, 4), (7, 4))
    definition, before = play.field.definition, play.field.snapshot
    monkeypatch.setattr(local_map, "_existing", lambda *_: (definition, before))
    for module in (tactical_spatial, tactical_field):  # the drawn map's hero
        monkeypatch.setattr(module, "hero_on_map", lambda _campaign: HERO)
    walked = play.do("step", to=(4, 4))
    document = {**play.document, "manifest": {"session_id": before.campaign_id},
                "state": {**play.document["state"], "current_map_instance_id": before.map_instance_id}}

    def price(written: list[dict[str, Any]]) -> int | None:
        return next(card.price for card in fight_cards(document, written) if card.label.startswith("Close in"))

    event = way_event(before, walked.path, 4, "walk")
    assert price([event]) == 2
    monkeypatch.setattr(local_map, "_existing", lambda *_: None)  # a map this very turn made
    made = {"map_instance_id": before.map_instance_id, "snapshot": event["snapshot"], "definition": definition.model_dump(mode="json")}
    assert price([made]) == 2


def test_an_empty_pistol_with_rounds_in_the_pack_is_offered_a_reload() -> None:
    document, _ = _do(_met(_hero("item:snub", ("ammo:light_round", 9))), "keep_striking")
    if not _combat(document)["hero_turn"].get("points_left"):
        document, _ = _do(document, "end_turn", "2")
    [card] = [card for card in fight_cards(document) if card.label.startswith("Reload")]
    assert card.price == 3 and card.action["slots"] == {"fight_move": "reload"}


def test_an_ability_is_offered_on_the_foe_within_reach_and_by_name_when_several_stand() -> None:
    document = _met(_hero("item:sword"), beside=True)
    combat = _combat(document)
    beside = next(row for row in combat["participants"].values() if row.get("side") == "enemy")
    far = {**deepcopy(beside), "actor_id": "foe:far", "definition_id": "creature:rat", "name": "Rat", "engaged": []}
    combat["participants"] = {"foe:far": far, **combat["participants"]}
    offered = {card.label: card.action for card in fight_cards(document)}
    assert offered["Use Smite on the Troll"]["second_target_id"] == "creature:troll"
    assert "Use Smite" not in offered and "Use Smite on the Rat" not in offered
