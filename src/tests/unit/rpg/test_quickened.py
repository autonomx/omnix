"""Points from what is worn, what is installed and what quickens (docs/rpg/design/action-points.md, 2, Q-662): +1 and +1
at most, +2 for three of the hero's turns from the next one, the largest alone, and only where an author says so."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import AugmentInstalled, AugmentRemoved, EffectEnded, EffectGained
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.rules import ability_use, survival
from app.apps.rpg.rules.combat import hero_turn, quickened
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.interactions import gear_cards, gear_properties, gear_uses
from app.apps.rpg.rules.interactions.gear_items import derived, make
from app.apps.rpg.rules.interactions.items import use_item
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.acts.powers import use_ability
from tests.unit.rpg.test_ability_trees import _cyber_raw
from tests.unit.rpg.test_action_points import SOFT, _combat, _do, _foe_document, _met
from tests.unit.rpg.test_gear import _aurelia
from tests.unit.rpg.test_gear_properties import _wearing

HARD = {**SOFT, "defense": 90, "hp": 400, "max_hp": 400, "damage_min": 1, "damage_max": 1, "accuracy": -30}
DRUG = {"id": "item:quick", "name": "Quick Draught", "type": "potion", "use": {"effect": "boost:points"}, "points": 2}
SURGE = {"ability_id": "surge", "name": "Surge", "effect_ops": [{"op": "quicken", "amount": 1}], "cooldown_turns": 0}


def _given(document: dict[str, Any], row: dict[str, Any]) -> tuple[dict[str, Any], str]:
    model = document["simulation_state"]["world_model"]
    model["items"] = [*model.get("items", []), {**row, "gear": derived(model, row)}]
    added = make(document["simulation_state"], row["id"])
    return reduce(document, [added])[0], added.item_id


def _takes(document: dict[str, Any], item_id: str, key: str) -> tuple[dict[str, Any], Any]:
    """The drug taken in a fight, as the session does it: used up first, then its turn in the fight."""
    used = use_item(document["simulation_state"], item_id)
    assert not used.refused, used.lines
    after, _ = reduce(document, used.changes)
    turn = fight(after["simulation_state"], action="pass", turn_key=key, cost=2, said=used.lines,
                 quickens=quickened.gains(used.changes))
    assert turn is not None and not turn.refused, turn
    return reduce(after, turn.changes)[0], turn


def _most(document: dict[str, Any]) -> int:
    return hero_turn.most(_combat(document))


def _ends_turn(document: dict[str, Any], key: str) -> tuple[dict[str, Any], Any]:
    return _do(document, "end_turn", key)


def test_a_drug_counts_from_the_next_turn_for_three_turns_and_then_ends() -> None:
    document, drug = _given(_met(HARD, hp=50), {**DRUG, "rarity": "rare"})
    assert _most(document) == 8
    document, turn = _takes(document, drug, "1")
    assert _most(document) == 8 and hero_turn.left(_combat(document)) == 6  # nothing for the turn it was taken in
    seen, ended = [], []
    for number in range(2, 7):
        document, turn = _ends_turn(document, str(number))
        ended += [number for change in turn.changes if change == EffectEnded(kind=quickened.KIND)]
        seen.append(_most(document))
    assert seen == [10, 10, 10, 8, 8] and ended == [5]
    assert not survival.boost(document["simulation_state"], "points") and "quickened" not in _combat(document)


def test_the_largest_alone_counts_and_as_strong_a_one_is_kept() -> None:
    document, weak = _given(_met(HARD), {**DRUG, "id": "item:weak"})
    document, again = _given(document, {**DRUG, "id": "item:weak2"})
    document, strong = _given(document, {**DRUG, "id": "item:strong", "rarity": "epic"})
    document, _ = _takes(document, weak, "1")
    refused = use_item(document["simulation_state"], again)
    assert refused.refused and not refused.changes and "already quickens" in refused.lines[0]
    document, _ = _takes(document, strong, "2")
    assert _most(_ends_turn(document, "3")[0]) == 10  # two, not three


def test_one_taken_before_a_fight_waits_an_hour_for_it_and_ends_with_the_fight_it_was_used_in() -> None:
    document, drug = _given(_foe_document({**SOFT, "hp": 1, "max_hp": 1}), DRUG)
    document, _ = reduce(document, use_item(document["simulation_state"], drug).changes)
    met, _ = _do(document, "confront", "0")
    assert _most(met) == 9 and hero_turn.record(_combat(met))["parts"][-1] == ["quickened", 1]
    won, turn = _do(met, "attack", "1")
    if not turn.ended:
        won, turn = _do(won, "attack", "1")
    assert turn.ended == "victory" and EffectEnded(kind=quickened.KIND) in turn.changes
    assert not survival.boost(won["simulation_state"], "points")
    late = document["simulation_state"].setdefault("environment", {})
    late["absolute_minutes"] = int(late.get("absolute_minutes") or 0) + 61
    assert _most(_do(document, "confront", "0")[0]) == 8


def test_an_ability_quickens_as_a_drug_does_and_never_with_it() -> None:
    effect = ability_use.in_fight(SURGE)
    assert effect.quickens == 1 and not effect.strikes and ability_use.acts_in_a_fight(SURGE)
    document = _met(HARD)
    spent = ability_use.spend(document, SURGE)
    assert EffectGained(kind="boost:points", expires_at=60, amount=1) in spent and quickened.gains(spent)
    after, _ = reduce(document, spent)
    document, _ = _do(after, "ability", "1", ability=effect, ability_name="Surge", cost=4, quickens=True)
    assert _most(document) == 8
    ready = {**document, "state": {**document["state"], "ability_state": {}}}
    assert "already quickens you" in ability_use.not_ready(ready, SURGE)
    assert _most(_ends_turn(document, "2")[0]) == 9


CAMP = {"ability_id": "camp", "name": "Make Camp", "cooldown_turns": 4,
        "effect_ops": [{"op": "resource_delta", "target": "self", "resource": "stamina", "amount": 12}]}


@pytest.mark.parametrize(("have", "given"), [(10, 12), (93, 7), (100, 0)])
def test_stamina_comes_back_in_a_fight_up_to_the_most_the_pool_holds(have: int, given: int) -> None:
    document = _met(HARD)
    document["state"].update(ability_tree={"abilities": [CAMP]}, ability_state={"unlocked": ["camp"]})
    document["simulation_state"]["player_state"]["resources"]["stamina"] = {"current": have, "max": 100}
    done = use_ability(PlannedAction(mechanic="ability", target_id="camp", ticks=1), document, document["simulation_state"])
    assert done is not None and done.refused is (given == 0)
    if given:
        after, _ = reduce(document, done.changes)
        assert after["simulation_state"]["player_state"]["resources"]["stamina"]["current"] == have + given
        assert f"{given} stamina comes back to you." in done.lines and hero_turn.left(_combat(after)) == 4
        assert "not ready" in ability_use.not_ready(after, CAMP)
    else:
        assert done.lines == ["You lack nothing Make Camp would give back."]


def test_worn_pieces_give_one_together_and_only_when_their_author_says_so() -> None:
    document = _aurelia()
    ring = {"id": "item:ring", "name": "Plain Ring", "type": "ring", "rarity": "uncommon", "properties": ["points"]}
    document, _ = _wearing(document, ring)
    before = hero_turn.parts(document["simulation_state"])
    assert ("gear", 1) in before
    document, _ = _wearing(document, {**ring, "id": "item:cloak", "name": "Plain Cloak", "type": "cloak"})
    assert hero_turn.parts(document["simulation_state"]) == before
    words = {"gear_words": {"property_words": {"plain": "points"}}}
    assert "points" not in str(derived(words, {**ring, "properties": []}))
    assert all("points" not in [name for name, _ in gear_properties.derive(
        kind="ring", rarity="legendary", unique=False, name="Band", seed=str(seed)).properties] for seed in range(60))
    assert gear_cards.property_text("points", 1) == ("quickness", "a point more in every turn of a fight")


@pytest.mark.parametrize(("kind", "holds"), [("ring", True), ("heavy_armour", True), ("shield", True), ("cloak", True),
                                             ("blade", False), ("potion", False), ("lockpicks", False)])
def test_what_may_carry_points(kind: str, holds: bool) -> None:
    assert gear_properties.allowed(kind, "points") is holds


def test_what_is_installed_gives_one_however_many_there_are_and_takes_it_with_it() -> None:
    document = _foe_document()
    for name in ("reflex", "wire"):
        document, _ = reduce(document, [AugmentInstalled(augment_id=name, points=1)])
    assert hero_turn.parts(document["simulation_state"]) == [("base", 8), ("augments", 1)]
    document, _ = reduce(document, [AugmentRemoved(augment_id="reflex")])
    assert ("augments", 1) in hero_turn.parts(document["simulation_state"])
    document, _ = reduce(document, [AugmentRemoved(augment_id="wire"), AugmentInstalled(augment_id="eye")])
    growth = document["simulation_state"]["player_state"]["growth"]
    assert growth["augments"] == ["eye"] and "augment_points" not in growth


def test_what_an_author_may_write_of_them() -> None:
    assert gear_uses.amounts("boost:points", "common")["amount"] == 1 and gear_uses.amounts("boost:points", "epic")["amount"] == 2
    assert gear_uses.derive(kind="potion", name="Quick Points", effect="quickens for a while").get("effect") != "boost:points"
    for data in ({"items": [{"properties": ["points"]}]}, {"use": {"effect": "boost:points"}}, {"effect_ops": [{"op": "quicken"}]}):
        assert bundle_version(data) == 4
    assert bundle_version({"items": [{"properties": ["keen"]}], "use": {"effect": "boost:notice"}}) == 2
    raw = _cyber_raw()
    raw["augments"][0]["points"] = 1
    quick = next(row for row in raw["abilities"] if row["ability_id"] == "smooth_talk")
    quick["effect_ops"] = [{"op": "quicken", "dimension": "position", "amount": 1}]
    tree, errors = growth_tree.checked_tree(raw, source="world")
    assert errors == [] and tree["augments"][0]["points"] == 1
    quick["effect_ops"][0]["amount"], raw["augments"][0]["points"] = 2, 2
    assert growth_tree.checked_tree(raw, source="world")[1] == [
        "augment smartlink: points is 1 (a point more in every turn of a fight), or left out",
        "ability smooth_talk: a tier 1 quicken amount is 1"]
