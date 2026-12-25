"""What a power asks for and what it risks (docs/rpg/design/powers.md, sections 3 and 9): the things it needs, takes and
draws on, its uses, health paid for a pool that is short, and a power that turns on whoever used it."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules.combat import blows
from app.apps.rpg.rules.interactions.items import inventory_items
from app.apps.rpg.rules.party import member_powers
from app.apps.rpg.foundation.state.party_book import member
from app.apps.rpg.rules.powers import card, contract, risk, things
from app.apps.rpg.rules.rolls import Rolled
from tests.unit.rpg.test_companion_powers import DART, HUSH, _party, _used
from tests.unit.rpg.test_finding import _clue, _full, _power, _use
from tests.unit.rpg.test_foe_powers import MIRA, ONE, SPARK, STORM, Play, _hag, _met
from tests.unit.rpg.test_powers import SURE, _ability, _tree
from tests.unit.rpg.test_areas_and_exploration import SITE, _document as _wild, _folded

FOCUS = c.ItemAdded(item_id="item:focus", name="Ash Wand", quantity=1, gear={"kind": "focus"})
BONE = c.ItemAdded(item_id="item:bone", name="Knucklebones", quantity=3, definition_id="item:bone")
DECK = c.ItemAdded(item_id="item:deck", name="Deck", quantity=1, definition_id="item:deck", fields={"device_uses": 2})
SIGHT = _power(_clue("hidden_context"))


def _with(document: dict[str, Any], *items: c.ItemAdded, dangers: str = "as_the_world_says", **source: Any) -> dict[str, Any]:
    """The campaign with these things carried, and its magic written so."""
    simulation = document["simulation_state"]
    model = simulation.setdefault("world_model", {})
    model["powers"] = {"harm_kinds": [], **model.get("powers", {}), "sources": [{"source": "magic", "name": "Arcana", **source}]}
    simulation["campaign_rules"] = {**simulation.get("campaign_rules", {}), "settings": {"power_dangers": dangers}}
    return reduce(document, list(items))[0]


def _left(document: dict[str, Any], item_id: str) -> int:
    return sum(int(row.get("qty") or row.get("quantity") or 0) for row in inventory_items(document["simulation_state"])
               if row.get("item_id") == item_id or row.get("id") == item_id)


# -- what is written -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("row", "said"), [
    ({"had_by": ["gift"]}, "risk"), ({"had_by": ["luck"]}, "had_by"), ({"risk": "death"}, "risk"),
    ({"shows": "loud"}, "shows"), ({"had_by": ["gear"]}, "gear"), ({"takes": {"supply": "herb", "count": 9}}, "supply"),
    ({"uses": {"fight": 99}}, "uses"),
])
def test_an_answer_no_world_may_write_is_refused(row: dict[str, Any], said: str) -> None:
    errors = contract.power_errors(_tree(_ability(**row)))
    assert any(said in error for error in errors), errors


# -- things and uses -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("asks", "carried", "said"), [
    ({"needs": {"tool": "focus"}}, (), "needs something you don't have: focus"),
    ({"needs": {"tool": "focus"}}, (FOCUS,), ""),
    ({"takes": {"supply": "item:bone", "count": 2}}, (), "you have none"),
    ({"takes": {"supply": "item:bone", "count": 2}}, (BONE,), ""),
    ({"takes": {"device": "item:deck"}}, (), "needs something you don't have"),
    ({"takes": {"device": "item:deck"}}, (DECK,), ""),
])
def test_what_is_wanting_is_named_and_nothing_is_spent(asks: dict[str, Any], carried: tuple[c.ItemAdded, ...], said: str) -> None:
    document = _with(_full(_wild()), *carried)
    after, used = _use(document, {**SIGHT, **asks})
    if said:
        assert used.refused and said in " ".join(used.lines) and after is document
    else:
        assert not used.refused, used.lines


def test_a_find_with_nothing_there_gives_the_pool_back_and_keeps_what_was_used_up() -> None:
    document = _with(_full(_wild()), BONE, DECK)
    from app.apps.rpg.rules import exploration

    for found in exploration.hidden_here(document["simulation_state"]):
        document, _ = reduce(document, [c.SiteFound(location_id=found["id"])])
    after, used = _use(document, {**SIGHT, "takes": {"supply": "item:bone", "count": 2}, "uses": {"day": 1}})
    assert "Nothing is hidden here." in used.lines
    assert not [change for change in used.changes if isinstance(change, c.ResourcesChanged)] and _left(after, "item:bone") == 1
    after["state"]["ability_state"]["ready_at"] = {}
    assert "it comes back at dawn" in " ".join(_use(after, {**SIGHT, "uses": {"day": 1}})[1].lines)


def test_a_devices_uses_come_back_at_dawn_and_never_stack() -> None:
    document, ability = _with(_full(_wild()), DECK), {**SIGHT, "takes": {"device": "item:deck"}}
    for left in (1, 0):
        document, _ = reduce(document, things.payment(document["simulation_state"], ability))
        assert things.carried(document["simulation_state"], ability)["device_left"] == left
    assert "come back at dawn" in things.missing(document["simulation_state"], ability)
    row = next(row for row in inventory_items(document["simulation_state"]) if row.get("item_id") == "item:deck")
    with pytest.raises(ChangeRejected):
        reduce(document, [c.DeviceUsed(item_id="item:deck", gone=3, back_at=1)])
    dawn = row["device"]["back_at"]
    assert dawn % things.DAY == things.DAWN
    document["simulation_state"].setdefault("environment", {})["absolute_minutes"] = dawn
    assert things.carried(document["simulation_state"], ability)["device_left"] == 2


def test_the_card_says_what_it_asks_for() -> None:
    document = _with(_full(_wild()), BONE, risk="backlash")
    ability = {**_ability(), "takes": {"supply": "item:bone", "count": 2}, "uses": {"fight": 2}}
    said = card.card(document, ability)
    assert (said["takes"], said["supply_left"], said["uses_left"]) == (2, 3, 2) and "turns part of it on you" in said["risks"]
    assert "2" in card.words(document, ability)
    calm = _with(_full(_wild()), risk="backlash", dangers="none")
    assert not card.card(calm, ability).get("risks")


# -- beyond the pool -----------------------------------------------------------------------------------------------------
def test_a_pool_that_is_short_is_paid_in_health_only_where_its_source_lets_it() -> None:
    def dry(**source: Any) -> dict[str, Any]:
        document = _with(_folded(_full(_wild()), {**SITE, "difficulty": 30})[0], **source)
        for player in (document["simulation_state"]["player_state"], document["state"]["player"]):
            player["resources"]["mana"]["current"] = 3
        return document

    assert _use(dry(), SIGHT)[1].refused
    after, used = _use(dry(beyond_pool=True), SIGHT)
    assert [change.delta for change in used.changes if isinstance(change, c.HpChanged)] == [-6]  # two points short
    assert after["simulation_state"]["player_state"]["resources"]["mana"]["current"] == 0
    assert _use(dry(beyond_pool=True, dangers="none"), SIGHT)[1].refused
    mends = {**SIGHT, "effect_ops": [{"op": "resource_delta", "resource": "hp", "target": "self", "amount": 6}]}
    assert _use(dry(beyond_pool=True), mends)[1].refused  # health would pay for itself


# -- a power that turns --------------------------------------------------------------------------------------------------
@pytest.fixture
def ones(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(blows.rolls, "d20", lambda seed, **_more: Rolled(1))


def _turned(play: Play, user: str) -> list[dict[str, Any]]:
    return [row for row in play.combat["combat_log"] if row.get("kind") == "backlash" and row["actor_id"] == user]


def test_a_natural_one_turns_half_of_it_on_the_hero_and_never_below_one(ones: None) -> None:
    document = _met(SURE)
    document["simulation_state"]["world_model"]["powers"]["sources"][0]["risk"] = "backlash"
    document["simulation_state"]["player_state"].update(skills={"weaving": {"level": 1}})
    combat = document["simulation_state"]["combat_state"]
    power = contract.power_of(_ability())
    assert power is not None
    for health, left in ((400, None), (2, 1)):
        combat["participants"]["player"]["hp"] = health
        row = risk.backlash(document["simulation_state"], combat, "player", power, {"attack_roll": 1}, low=4, high=8, price=4)
        assert row is not None and row["damage_applied"] == health - combat["participants"]["player"]["hp"] > 0
        assert left is None or row["target_hp_after"] == left
    assert risk.backlash(document["simulation_state"], combat, "player", power, {"attack_roll": 2}, low=4, high=8, price=4) is None


@pytest.mark.parametrize("fields", [{"plain": True}, {"risk": "none"}])
def test_a_plain_power_and_one_that_says_it_risks_nothing_never_turn(fields: dict[str, Any]) -> None:
    document = _with(_met(SURE), risk="backlash")
    power = contract.power_of(_ability(**fields))
    assert power is not None and risk.of(document["simulation_state"], power) == contract.NO_RISK
    assert risk.of(document["simulation_state"], contract.power_of(_ability())) == "backlash"  # type: ignore[arg-type]
    calm = _with(_met(SURE), risk="backlash", dangers="none")
    assert risk.of(calm["simulation_state"], contract.power_of(_ability())) == contract.NO_RISK  # type: ignore[arg-type]


def test_a_foes_power_turns_on_it(ones: None) -> None:
    document = _with(_met(_hag(SPARK)), risk="backlash")
    play = Play(document)
    before = play.who(ONE)["hp"]
    for _turn in range(3):
        play.turn()
    rows = _turned(play, ONE)
    assert rows and play.who(ONE)["hp"] == before - sum(row["damage_applied"] for row in rows)


def test_a_companions_power_that_does_no_harm_is_drained_and_waits_for_dawn(ones: None) -> None:
    play = _party(SURE, HUSH)
    play.document = _with(play.document, risk="backlash")
    report = play.turn()
    assert [row["power_name"] for row in _used(report) if row.get("power")][:1] == ["Hush"]
    assert _turned(play, MIRA)[0]["drained"] is True
    assert member_powers.turned_on_them(play.document["simulation_state"], MIRA, "hush")
    assert not member_powers.turned_on_them(play.document["simulation_state"], MIRA, "fire_dart")


def test_a_companions_dart_turns_on_them(ones: None) -> None:
    play = _party(_hag(STORM), DART)
    play.document = _with(play.document, risk="backlash")
    health = play.who(MIRA)["hp"]
    play.turn()  # the storm is prepared
    play.turn()
    row = _turned(play, MIRA)[0]
    assert row["damage_applied"] > 0 and play.who(MIRA)["hp"] <= health - row["damage_applied"]


def test_a_companion_uses_up_what_the_party_carries_and_goes_without_when_it_is_gone() -> None:
    play = _party({**_hag(STORM), "max_hp": 900, "hp": 900}, {**DART, "takes": {"supply": "item:bone", "count": 2}})
    play.document = _with(play.document, BONE)
    names = [bool([row for row in _used(play.turn()) if row.get("power")]) for _turn in range(4)]
    assert names.count(True) == 1 and _left(play.document, "item:bone") == 1
    assert member(play.document["simulation_state"], MIRA)


def test_a_modern_world_may_call_its_training_mundane() -> None:
    training = [{"source": "mundane", "name": "Training", "had_by": ["gear"], "risk": "none", "shows": "open"}]
    assert not [error for error in contract.power_errors({**_tree(), "powers": training}) if "source" in error]
