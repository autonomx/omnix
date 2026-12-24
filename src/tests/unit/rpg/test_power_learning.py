"""Powers that have to be found (docs/rpg/design/powers.md, section 9): teachers, writings, the way that is never lost, what
the hero knows of each, bonds that hold or don't, and the tools a path sets out with."""
from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.genesis.worlds.gear_kit import with_definitions
from app.apps.rpg.genesis.worlds.power_kit import PLAIN_USES, with_things
from app.apps.rpg.rules import acquaintance
from app.apps.rpg.rules.economy.staples import with_stalls
from app.apps.rpg.rules.economy import trade
from app.apps.rpg.rules.interactions import items
from app.apps.rpg.rules.interactions.gear_items import copper_of
from app.apps.rpg.rules.party import member_powers
from app.apps.rpg.rules.player import progression, services
from app.apps.rpg.rules.powers import bond, learning, things
from app.apps.rpg.rules.powers.world import with_powers
from tests.unit.rpg.test_powers import _ability, _tree

DAY = 24 * 60
SAGE = {"id": "sage", "name": "Orla", "location_id": "hill", "teaches_powers": ["quell"]}
NOTES = {"id": "item:notes", "name": "Quelling Notes", "type": "book", "teaches_powers": ["quell"]}


def _places() -> dict[str, Any]:
    def place(name: str, region: str, settlement: str, to: str) -> dict[str, Any]:
        return {"location_id": name.casefold(), "name": name, "region_id": region, "region_name": region.title(),
                "land": {"settlement": settlement}, "exits": {to: to}}
    return {"town": place("Town", "vale", "town", "hill"), "hill": place("Hill", "moor", "hill", "town")}


def _shop(who: str = "bookman", *, stock: int | None = None, restock: int = 1, price: int = 700) -> dict[str, Any]:
    offer = {"offer_id": "bookman:notes", "offer_key": "notes", "provider_id": who, "label": "Quelling Notes", "service_kind": "shop_goods",
             "price": {"copper": price}, "stock": stock, "restock_per_day": restock,
             "effects": {"items_added": [{"item_id": "item:notes", "name": "Quelling Notes", "quantity": 1, "type": "book"}]}}
    return {"providers": {who: {"provider_id": who, "provider_name": "Bram", "location_id": "hill", "service_kinds": ["shop_goods"]}},
            "offers": {who: [offer]}}


def _document(*people: dict[str, Any], here: str = "hill", shop: dict[str, Any] | None = None, wares: tuple[dict[str, Any], ...] = (),
              copper: int = 100_000, tier: int = 2, points: int = 9, day: int = 3, **ability: Any) -> dict[str, Any]:
    tree = _tree(_ability("Quell", **{"tier": tier, "had_by": ["study"], "ability_id": "quell", **ability}))
    world = {"npcs": {row["id"]: row for row in people}, "locations": _places(), "start_location_id": "town", "items": list(wares),
             "providers": dict((shop or {}).get("providers") or {}), "offers": dict((shop or {}).get("offers") or {})}
    world = with_powers(with_stalls(with_definitions(world)), tree)
    present = [row["id"] for row in people if row["location_id"] == here]
    return {"manifest": {}, "simulation_state": {
        "environment": {"absolute_minutes": day * DAY + 12 * 60}, "world_model": world, "campaign_rules": {},
        "player_state": {"level": 9, "unspent_points": points, "location_id": here, "growth": {}, "skills": {}, "stats": {},
                         "resources": {"hp": {"current": 30, "max": 30}, "stamina": {"current": 40, "max": 40}},
                         "inventory_state": {"items": [], "currency": {"copper": copper}}},
        "present_npc_state": {"location_id": here, "present_npc_ids": present}},
        "state": {"player": {"skills": {}}, "ability_tree": tree, "ability_state": {"unlocked": []}, "hotbar": {}}}


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _found(document: dict[str, Any]) -> bool:
    return learning.found(_sim(document), "quell")


def _needs(document: dict[str, Any]) -> dict[str, str]:
    return dict(progression.ability_needs(document, "quell"))


# -- which powers, and what the tree says ------------------------------------------------------------------------------------
@pytest.mark.parametrize(("ability", "asked"), [({}, True), ({"tier": 1}, False), ({"had_by": ["drill"]}, False), ({"had_by": ["gift"]}, False)])
def test_only_a_study_power_from_tier_two_has_to_be_found(ability: dict[str, Any], asked: bool) -> None:
    assert ("found" in _needs(_document(SAGE, **ability))) is asked


def test_a_campaign_begun_before_there_was_any_finding_asks_for_none() -> None:
    document = _document(SAGE)
    del _sim(document)["world_model"]["powers"][learning.TO_FIND]
    assert "found" not in _needs(document) and not learning.choices(_sim(document))


def test_a_power_not_yet_found_is_refused_however_many_points_there_are() -> None:
    document = _document(SAGE)
    assert progression.spend(document, "ability:quell").refused
    assert _needs(document)["found"] == "a source to learn it from (somebody in Moor teaches this)"


# -- a teacher ---------------------------------------------------------------------------------------------------------------
def test_a_teacher_takes_a_price_and_hours_by_the_tier_and_a_point_is_still_spent() -> None:
    document = _document(SAGE)
    asked = learning.price(_sim(document)["world_model"], 2)
    assert asked == 2 * learning.price(_sim(document)["world_model"], 1)
    done = learning.learn(document, "learn:quell")
    assert not done.refused and done.minutes == 120
    after, _ = reduce(document, done.changes)
    assert _found(after) and services.purse_of(_sim(after)["player_state"]) == 100_000 - asked
    assert "found" not in _needs(after) and "quell" not in after["state"]["ability_state"]["unlocked"]
    assert learning.learn(after, "learn:quell").refused and not learning.choices(_sim(after))


def test_a_teachers_own_terms_are_kept() -> None:
    own = {**SAGE, "teaches_powers": [{"power": "quell", "price": 1000, "hours": 5}]}
    document = _document(own)
    done, meal = learning.learn(document, "learn:quell"), learning.price(_sim(document)["world_model"], 1) // 5
    assert done.minutes == 300 and done.detail["price"] == meal


@pytest.mark.parametrize(("document", "said"), [
    (_document(SAGE, copper=0), "asks"), (_document(SAGE, here="town"), "Nobody here teaches"),
    (_document({**SAGE, "teaches_powers": ["flight"]}), "Nobody here teaches"),
])
def test_no_money_and_no_teacher_each_say_so_and_take_nothing(document: dict[str, Any], said: str) -> None:
    done = learning.learn(document, "learn:quell")
    assert done.refused and not done.changes and said in done.lines[0]


def test_a_power_that_is_not_in_the_tree_is_never_taught() -> None:
    document = _document({**SAGE, "teaches_powers": ["flight"]})
    assert learning.learn(document, "learn:flight").refused and not learning.choices(_sim(document))


# -- a writing ---------------------------------------------------------------------------------------------------------------
def test_reading_a_writing_takes_an_hour_uses_it_up_and_serves_the_party() -> None:
    document = _document(shop=_shop(), wares=(NOTES,))
    document, _ = reduce(document, trade.bought_items(_sim(document), {"item_id": "item:notes", "quantity": 1}, label="Notes", count=2, offer_copper=9))
    simulation = _sim(document)
    row = next(row for row in items.inventory_items(simulation) if "Notes" in row["name"])
    assert learning.carried(simulation, "quell")
    used = items.use_item(simulation, row["item_id"])
    after, _ = reduce(document, used.changes)
    assert _found(after) and used.minutes == 60
    assert sum(int(row.get("qty") or 0) for row in items.inventory_items(_sim(after))) == 1  # one of the two is used up
    again = items.use_item(_sim(after), row["item_id"])
    assert not [change for change in again.changes if isinstance(change, (c.ItemRemoved, c.PowerFound))]


# -- always to be found ------------------------------------------------------------------------------------------------------
def _dead(document: dict[str, Any], *who: str) -> dict[str, Any]:
    document = copy.deepcopy(document)
    for npc_id in who:
        _sim(document)["world_model"]["npcs"][npc_id]["dead"] = True
    return document


def _stalls(document: dict[str, Any]) -> list[str]:
    return [stall for stall in ("stall:town", "stall:hill") if learning.for_sale(_sim(document), stall)]


def test_a_teacher_who_dies_leaves_a_writing_at_the_nearest_stall() -> None:
    document = _document(SAGE)
    assert _stalls(document) == []
    lost = _dead(document, "sage")
    assert _stalls(lost) == ["stall:hill"]
    assert learning.hint(_sim(lost), "quell") == "Provisions stall sells a writing of it, Hill"
    offer = learning.for_sale(_sim(lost), "stall:hill")[0]
    bought, _ = reduce(lost, trade.bought_items(_sim(lost), offer["effects"]["items_added"][0], label=offer["label"], count=1, offer_copper=9))
    assert _stalls(bought) == []  # they carry it
    row = next(row for row in items.inventory_items(_sim(bought)))
    read, _ = reduce(bought, items.use_item(_sim(bought), row["item_id"]).changes)
    assert _found(read) and _stalls(read) == []


def test_a_writing_sold_out_for_good_comes_back_only_while_nobody_teaches_it() -> None:
    gone = _document(shop=_shop(stock=0, restock=0), wares=(NOTES,))
    assert _stalls(gone) == ["stall:hill"]
    assert _stalls(_document(SAGE, shop=_shop(stock=0, restock=0), wares=(NOTES,))) == []
    assert _stalls(_document(shop=_shop(stock=0, restock=2), wares=(NOTES,))) == []  # tomorrow's stock is enough


def test_the_plain_writing_comes_the_dawn_after_the_last_way_went() -> None:
    document = _dead(_document(SAGE), "sage")
    _sim(document)["word"] = {"words": {"death:sage": {"day": 3}}}
    assert _stalls(document) == []
    _sim(document)["environment"]["absolute_minutes"] = 4 * DAY + 12 * 60
    assert _stalls(document) == ["stall:hill"]


# -- what is known of it -----------------------------------------------------------------------------------------------------
def test_the_hero_is_told_the_name_once_they_know_the_teacher() -> None:
    document = _document(SAGE)
    assert "Orla" not in learning.hint(_sim(document), "quell")
    met, _ = reduce(document, [c.EntryMet(entry_id="sage", kind="heard_of", source="somebody")])
    assert learning.hint(_sim(met), "quell") == "Orla teaches it, Hill"


def test_people_say_what_they_know_and_no_more(monkeypatch: pytest.MonkeyPatch) -> None:
    people = [{"id": who, "name": who.title(), "location_id": at} for who, at in (("near", "hill"), ("far", "town"), ("friend", "town"))]
    document = _document(SAGE, *people)
    monkeypatch.setattr(acquaintance, "knows", lambda _sim, who, of, **_: acquaintance.NAME if who == "friend" else 0)
    asked = [learning.TOPIC + "quell"]
    said, changes = learning.told_by(_sim(document), "friend", asked)
    assert "Orla teaches it" in said[0]["you_know"] and [change.entry_id for change in changes] == ["sage"]
    said, changes = learning.told_by(_sim(document), "near", asked)
    assert "somebody teaches it" in said[0]["you_have_only_heard"] and not changes
    said, changes = learning.told_by(_sim(document), "far", asked)
    assert "say so" in said[0]["you_know"] and not changes and "Orla" not in json.dumps(said)
    said, _ = learning.told_by(_sim(document), "sage", asked)
    assert said[0]["hours"] == 2


def test_asked_what_they_could_teach_with_no_power_named_a_teacher_names_theirs_and_its_price() -> None:
    document = _document(SAGE, {"id": "near", "name": "Near", "location_id": "hill"})
    assert learning.topics(_sim(document), "sage")[0][0] == learning.ANY
    said, _ = learning.told_by(_sim(document), "sage", [learning.ANY])
    assert said == learning.told_by(_sim(document), "sage", [learning.TOPIC + "quell"])[0] and said[0]["you_teach_it_for"]
    # one power asked for by name beside the general question is told once
    assert learning.told_by(_sim(document), "sage", [learning.ANY, learning.TOPIC + "quell"])[0] == said
    # asked of somebody else with the teacher in the room, they point to the teacher
    assert "Orla, who is here" in learning.told_by(_sim(document), "near", [learning.ANY])[0][0]["you_know"]
    nobody = _document({"id": "near", "name": "Near", "location_id": "hill"})
    assert "say so" in learning.told_by(_sim(nobody), "near", [learning.ANY])[0][0]["you_know"]


# -- bonds -------------------------------------------------------------------------------------------------------------------
def _bonded(monkeypatch: pytest.MonkeyPatch, *, standing: bool = True, trust: int = 0) -> None:
    from app.apps.rpg.rules.belief import acts, creeds
    from app.apps.rpg.rules.dialogue import disposition

    monkeypatch.setattr(acts, "in_good_standing", lambda _sim, creed: standing and creed == "hill")
    monkeypatch.setattr(creeds, "creed_of", lambda _sim, npc: "hill" if npc == "faithful" else "sun")
    monkeypatch.setattr(disposition, "trust_of", lambda _sim, _npc: trust)


@pytest.mark.parametrize(("needs", "standing", "trust", "said"), [
    ({"creed": "hill"}, True, 0, ""), ({"creed": "hill"}, False, 0, bond.UNANSWERED), ({"creed": "sun"}, True, 0, bond.UNANSWERED),
    ({"patron": "sage"}, True, 0, ""), ({"patron": "sage"}, True, -1, bond.NOT_LENT),
])
def test_a_lent_power_answers_while_its_bond_holds_and_never_says_why(monkeypatch, needs, standing, trust, said) -> None:
    _bonded(monkeypatch, standing=standing, trust=trust)
    ability = {"name": "Mercy", "needs": needs}
    assert things.missing(_sim(_document(SAGE)), ability) == said


def test_a_companion_calls_on_their_own_creed_and_on_nobodys_patron(monkeypatch) -> None:
    _bonded(monkeypatch)
    simulation = _sim(_document(SAGE))
    assert bond.holds(simulation, {"needs": {"creed": "hill"}}, "faithful") and not bond.holds(simulation, {"needs": {"creed": "hill"}}, "other")
    assert not bond.holds(simulation, {"needs": {"patron": "sage"}}, "faithful")


def test_a_companion_learns_a_study_power_only_once_the_party_found_it() -> None:
    document = _document(SAGE)
    pal = {"npc_id": "pal", "name": "Pal", "role": "guard", "level": 9}
    _sim(document)["world_model"]["npcs"]["pal"] = {"id": "pal", "name": "Pal", "power_user": "magic"}

    def picks(of: dict[str, Any]) -> list[str]:
        return [power["ability_id"] for power in member_powers.open_to(_sim(of), pal, of["state"]["ability_tree"])]

    assert picks(document) == []
    assert picks(reduce(document, [c.PowerFound(ability_id="quell", at=1)])[0]) == ["quell"]


def test_a_named_thing_no_author_priced_costs_what_such_a_thing_is_worth() -> None:
    lens = {"id": "item:lens", "name": "Odd Lens", "type": "curio"}
    document = _document(SAGE, wares=(lens,), needs={"tool": "item:lens"})
    world, tree = _sim(document)["world_model"], document["state"]["ability_tree"]
    after, _pack = with_things(world, tree, path_id="", known=[], pack=[])
    offer = next(row for row in after["offers"]["stall:town"] if row["offer_key"] == "item:lens")
    assert copper_of(offer["price"]) > 10


# -- what a path sets out with -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("asks", "given"), [
    ({"needs": {"tool": "focus"}}, True), ({"takes": {"device": "item:deck"}}, True), ({"takes": {"device": "instrument"}}, True),
    ({"takes": {"supply": "herb", "count": 1}}, False),
])
def test_a_path_sets_out_with_its_tool_and_the_first_stall_always_sells_one(asks: dict[str, Any], given: bool) -> None:
    deck = {"id": "item:deck", "name": "Card Deck", "type": "tool", "device_uses": 4, "value": 30}
    document = _document(SAGE, wares=(deck,), **asks)
    world, tree = _sim(document)["world_model"], document["state"]["ability_tree"]
    ability = tree["abilities"][0]
    asked = (asks.get("needs") or {}).get("tool") or next(iter(asks["takes"].values()) if "takes" in asks else iter(()))
    for path, known in ((ability["path_id"], []), ("", [ability])):
        after, pack = with_things(world, tree, path_id=path, known=known, pack=[])
        assert [things.is_it(row, asked) for row in pack] == ([True] if given else [])
        if "device" in asks.get("takes", {}):
            assert pack[0]["device_uses"] == (4 if asked == "item:deck" else PLAIN_USES)
        assert not with_things(after, tree, path_id=path, known=known, pack=pack)[1]  # one is enough
    offers = [offer for offer in after["offers"]["stall:town"] if offer["offer_key"] not in {row["offer_key"] for row in world["offers"]["stall:town"]}]
    assert copper_of(offers[0]["price"]) > 1
    assert len(offers) == 1 and offers[0]["stock"] is None and after["offers"]["stall:hill"] == world["offers"]["stall:hill"]
    sold = {**_sim(document), "world_model": after}
    bought = trade.bought_items(sold, offers[0]["effects"]["items_added"][0], label="one", count=1, offer_copper=5)[0]
    assert things.is_it({"definition_id": bought.definition_id, "gear": bought.gear}, asked)
    assert with_things(world, tree, path_id="another", known=[], pack=[])[1] == []


def test_a_writing_looked_over_or_sold_says_what_it_teaches() -> None:
    from app.apps.rpg.session.turn.resolvers import _looked_at

    document = _document(shop=_shop(), wares=(NOTES,))
    simulation, world = _sim(document), _sim(document)["world_model"]
    offer = world["offers"]["bookman"][0]
    assert learning.offered_writing(simulation, offer) == "how Quell is done"
    assert learning.offered_writing(simulation, {"effects": {"items_added": [{"item_id": "item:bread"}]}}) == ""
    simulation["player_state"]["inventory_state"]["items"] = [{"item_id": "item:notes", "name": "Quelling Notes", "quantity": 1}]
    assert _looked_at(simulation, world, "item:notes") == (
        "You look over your Quelling Notes. It teaches how Quell is done, to whoever reads it through (an hour).")
