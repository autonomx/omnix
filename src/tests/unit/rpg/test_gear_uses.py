"""Things used up and tools (docs/rpg/design/gear-and-items.md, sections 6 and 8): the effect list at five tiers, how
an effect is found, nothing used up for nothing, boosts on checks and in time, tools' help and the focus."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.interactions import gear_uses
from app.apps.rpg.rules.interactions.gear_items import derived, make
from app.apps.rpg.rules.interactions.items import use_item
from tests.unit.rpg.test_gear import _aurelia
from tests.unit.rpg.test_gear_properties import _wearing


@pytest.mark.parametrize(("effect", "key", "tiers"), [
    ("heal", "share", [30, 40, 50, 65, 80]),
    ("restore:mana", "share", [40, 50, 60, 70, 80]),
    ("boost:notice", "amount", [2, 2, 3, 4, 5]),
    ("throw", "damage_max", [6, 7, 7, 8, 9]),
])
def test_each_effect_has_its_amount_at_all_five_tiers(effect: str, key: str, tiers: list[int]) -> None:
    assert [gear_uses.amounts(effect, rarity)[key]
            for rarity in ("common", "uncommon", "rare", "epic", "legendary")] == tiers


@pytest.mark.parametrize(("name", "effect_text", "kind", "found"), [
    ("Blue Draught", "restores mana", "potion", "restore:mana"),
    ("Clear Tonic", "sharpens the senses for a while", "potion", "boost:notice"),
    ("Willow Bark", "cures fever", "herb", "cure:sick"),
    ("Red Potion", "", "potion", "heal"),
    ("Glow Potion", "glows faintly in the dark", "potion", ""),
    ("Lantern Bread", "restores stamina", "food", "nourish"),
    ("Fire Bomb", "bursts into flame", "bomb", "throw"),
])
def test_an_effect_is_found_from_the_kind_then_the_words(name: str, effect_text: str, kind: str, found: str) -> None:
    assert gear_uses.derive(kind=kind, name=name, effect=effect_text).get("effect", "") == found
    assert gear_uses.derive(kind=kind, name=name, effect=effect_text, authored={"effect": "heal"})["effect"] == "heal"


def _carrying(document: dict, row: dict) -> tuple[dict, str]:
    simulation = document["simulation_state"]
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    added = make(simulation, row["id"])
    document, _ = reduce(document, [added])
    return document, added.item_id


def _pool(document: dict, name: str) -> dict:
    return document["simulation_state"]["player_state"]["resources"][name]


def test_nothing_is_used_up_for_nothing() -> None:
    document = _aurelia()
    for row in ({"id": "item:red", "name": "Red Potion", "type": "potion"},
                {"id": "item:bark", "name": "Willow Bark", "type": "herb", "effect": "cures fever"},
                {"id": "item:bomb", "name": "Fire Bomb", "type": "bomb"}):
        document, held = _carrying(document, row)
        outcome = use_item(document["simulation_state"], held)
        assert outcome.refused and not outcome.changes, (row["name"], outcome.lines)
    hp = _pool(document, "hp")
    assert hp["current"] == hp["max"]  # the potion was refused at full health


def test_a_potion_heals_by_its_tier_in_a_minute() -> None:
    document = _aurelia()
    document, held = _carrying(document, {"id": "item:red", "name": "Red Potion", "type": "potion", "rarity": "rare"})
    hp = _pool(document, "hp")
    hp["current"] = 1
    outcome = use_item(document["simulation_state"], held)
    healed = next(change for change in outcome.changes if isinstance(change, c.HpChanged))
    assert healed.delta == min(hp["max"] - 1, max(10, hp["max"] * 50 // 100)) and outcome.minutes == 1


def test_a_restore_fills_its_pool_and_is_kept_when_the_pool_is_full() -> None:
    document = _aurelia()
    document, held = _carrying(document, {"id": "item:blue", "name": "Blue Draught", "type": "potion",
                                          "effect": "restores mana"})
    mana = _pool(document, "mana")
    assert use_item(document["simulation_state"], held).refused
    mana["current"] = 0
    outcome = use_item(document["simulation_state"], held)
    assert c.ResourcesChanged(mana=max(1, mana["max"] * 40 // 100), reason="used Blue Draught") in outcome.changes


def test_a_boost_runs_an_hour_helps_its_check_and_a_weaker_one_is_kept() -> None:
    from app.apps.rpg.rules.checks import check

    document = _aurelia()
    before = check(document["simulation_state"], "notice", turn_key="t").record["bonus"]
    document, tonic = _carrying(document, {"id": "item:tonic", "name": "Clear Tonic", "type": "potion",
                                           "rarity": "rare", "effect": "sharpens the senses for a while"})
    document, weak = _carrying(document, {"id": "item:weak", "name": "Weak Tonic", "type": "potion",
                                          "effect": "sharpens the senses for a while"})
    outcome = use_item(document["simulation_state"], tonic)
    gained = next(change for change in outcome.changes if isinstance(change, c.EffectGained))
    assert (gained.kind, gained.amount) == ("boost:notice", 3)
    document, _ = reduce(document, outcome.changes)
    simulation = document["simulation_state"]
    assert check(simulation, "notice", turn_key="t").record["bonus"] == before + 3
    assert use_item(simulation, weak).refused  # +2 against a running +3
    passed = survival.elapse(simulation, now=gained.expires_at - 1, minutes=5, activity="rest", turn_key="t")
    assert c.EffectEnded(kind="boost:notice") in passed.changes
    assert survival.effect_label({"kind": "boost:notice", "amount": 3}) == "Notice +3"


def test_a_cure_ends_sickness() -> None:
    document = _aurelia()
    document, bark = _carrying(document, {"id": "item:bark", "name": "Willow Bark", "type": "herb",
                                          "effect": "cures fever"})
    sick = survival.effect_gained(document["simulation_state"], "sick", now=0)
    document, _ = reduce(document, sick)
    outcome = use_item(document["simulation_state"], bark)
    assert c.EffectEnded(kind="sick") in outcome.changes


def test_three_sources_for_one_check_add_the_best_of_each() -> None:
    from app.apps.rpg.rules.checks import check

    document = _aurelia()
    before = check(document["simulation_state"], "pick_lock", turn_key="t").record["bonus"]
    for row in ({"id": "item:picks", "name": "Lockpicks", "type": "tool"},
                {"id": "item:fine", "name": "Fine Lockpicks", "type": "tool", "rarity": "rare"}):
        document, _ = _carrying(document, row)
    document, _ = _wearing(document, {"id": "item:ring", "name": "Burglar Ring", "type": "ring", "rarity": "uncommon"})
    tried = check(document["simulation_state"], "pick_lock", turn_key="t")
    assert tried.record["bonus"] == before + 3 + 2  # section 5's example: +3 from tools and +2 worn
    assert "You try to pick the lock, with your Fine Lockpicks and Burglar Ring" in tried.lines[0]


def test_a_focus_held_raises_mana() -> None:
    document = _aurelia()
    document, focus = _wearing(document, {"id": "item:focus", "name": "Focus Crystal", "type": "tool"})
    simulation = document["simulation_state"]
    assert simulation["player_state"]["inventory_state"]["equipment"]["tool"] == focus
    assert survival.factors(survival.body_of(simulation), simulation)["mana"] == 110


def test_version_32_keeps_a_boosts_amount() -> None:
    from app.apps.rpg.session.upgrades.gear import upgrade_effect_amounts

    document = {"simulation_state": {"survival": {"effects": [
        {"kind": "boost:notice", "expires_at": 90, "amount": 3, "extra": 1}, {"kind": "sick", "expires_at": 5}]}}}
    assert upgrade_effect_amounts(document)["simulation_state"]["survival"]["effects"] == [
        {"kind": "boost:notice", "expires_at": 90, "amount": 3}, {"kind": "sick", "expires_at": 5}]
