"""What a room of the hero's own is good for, and how it is ordered, drawn and shown (docs/rpg/design/building-and-places.md,
sections 9.1 and 9.3)."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state import changes as c, places_book as P
from app.apps.rpg.genesis.worlds.map_interior_authoring import _rooms_noted, noted
from app.apps.rpg.rules.crime import places as locks
from app.apps.rpg.rules.economy import carrying, property as own, works as W
from app.apps.rpg.rules.party.upkeep import party_upkeep
from app.apps.rpg.rules.places import bought, grounds, rooms
from app.apps.rpg.session.turn.building import owning
from app.apps.rpg.session.turn.intent import valid_readings
from app.apps.rpg.session.turn.planning import plan_action
from app.apps.rpg.session.turn.scene import scene_of
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_bought import _bought, _on, _raised
from tests.unit.rpg.test_building_orders import _act, _asking, _money
from tests.unit.rpg.test_building_told import _there
from tests.unit.rpg.test_building_turn import _house, _turn


@pytest.fixture(autouse=True)
def _fair(monkeypatch):
    monkeypatch.setattr(grounds, "stormy", lambda *_: False)


def _with(names: list[str], kind: str = "house") -> tuple[dict, str, str]:
    doc, key, place = _bought(kind)
    row = own.holdings(w.sim(doc))[key]
    return w.made(doc, c.HoldingChanged(holding_id=key, record={**row, "rooms": names}, profile=None)), key, place


def test_a_forge_works_where_it_stands_and_only_while_the_building_can_be_used() -> None:
    doc, _, place = _with(["forge"])
    assert "forge" not in own.own_stations(w.sim(_there(doc, w.GROVE)))
    inside = _there(doc, place)
    assert "forge" in own.own_stations(w.sim(inside))
    assert "forge" not in own.own_stations(w.sim(w.hurt(inside, place, P.SHUT)))


def test_a_stable_keeps_the_animals_and_one_vehicle_for_nothing(monkeypatch) -> None:
    monkeypatch.setattr(carrying, "_storage_fee", lambda *_: 5)
    doc, _, place = _with([rooms.STABLE])
    kinds = {"cart": {"upkeep": ""}, "cart2": {"upkeep": ""}, "mule": {"upkeep": "feed"}}
    from app.apps.rpg.rules import rides

    monkeypatch.setattr(rides, "ride_rows", lambda *_: [{"item_id": key, "name": key} for key in kinds])
    monkeypatch.setattr(rides, "ride_id_of", lambda row: row["item_id"])
    monkeypatch.setattr(rides, "definition_of", lambda _, key: kinds[key])
    monkeypatch.setattr(carrying, "night_place", lambda *_: w.TOWN)

    def paid(one: dict) -> int:
        changes, _ = carrying.daily(w.sim(one), from_day=13, to_day=13)
        return -sum(change.delta_copper for change in changes if isinstance(change, c.PurseChanged))

    assert paid(doc) == 5
    assert paid(w.hurt(doc, place, P.SHUT)) == 15


def test_one_member_waits_in_a_guest_room_without_minding_it() -> None:
    doc, _, place = _with([rooms.GUEST_ROOM])
    row = {"npc_id": "", "name": "A", "status": "active", "kind": "companion", "wage": 0, "joined_at": 0, "hp": 10,
           "max_hp": 10, "waiting_at": place, "waiting_since": 0}
    one = deepcopy(w.sim(doc))
    one["player_state"].setdefault("party_state", {})["companions"] = [{**row, "npc_id": npc} for npc in (w.ORIK, w.MIRI)]
    glad = min(w.ORIK, w.MIRI)
    assert rooms.guests(one) == {glad}
    changes, _ = party_upkeep(one, before=12 * w.DAY, after=13 * w.DAY)
    assert {change.npc_id for change in changes if isinstance(change, c.RegardChanged)} == {w.ORIK, w.MIRI} - {glad}


def test_the_heros_own_door_is_never_locked_to_them(monkeypatch) -> None:
    doc, key, place = _bought()
    monkeypatch.setattr(locks, "shut", lambda *_: True)
    monkeypatch.setattr(locks, "_holds", lambda *_: True)
    assert not locks.locked(w.sim(doc), place) and locks.let_in(w.sim(doc), place) == "household"
    row = own.holdings(w.sim(doc))[key]
    sold = w.made(doc, *own.ended(w.sim(doc), key, row, own.SOLD))
    assert locks.locked(w.sim(sold), place)


def test_a_house_is_ordered_with_its_rooms_and_has_them_when_it_is_done() -> None:
    doc = _asking()
    target = _house(doc)
    plain, more = (_turn(doc, target, **slots)[1].lines[0] for slots in ({}, {"build_rooms": "stable, throne room, forge"}))
    assert plain != more and "stable" in more and "forge" in more and "throne" not in more
    from tests.unit.rpg.test_building_orders import _done

    after, done = _turn(doc, target, build_rooms="stable", money="90000 copper")
    assert not done.refused, done.lines
    (work, _), = w.works(after).items()
    after = _done(after, work)[0]
    (_, row), = own.holdings(w.sim(after)).items()
    assert rooms.rooms_of(row) == [rooms.STABLE] and _money(doc)


def test_no_more_rooms_than_fit_and_none_while_something_is_built_there() -> None:
    doc, key, _ = _with(["stable", "forge"])
    doc, done = _act(doc, f"{rooms.ROOM}{key}:table", money="90000 copper")
    assert not done.refused
    assert _act(doc, f"{rooms.ROOM}{key}:workbench")[1].refused
    assert sum(row["kind"] == W.EXTEND for row in w.works(doc).values()) == 1
    full, key, _ = _with(["stable", "forge", "table"])
    assert _act(full, f"{rooms.ROOM}{key}:workbench")[1].lines[0].startswith("There is no space")


def test_the_design_is_noted_with_the_rooms_of_its_time() -> None:
    kept = noted("Make it darker", ["stable", "forge"])
    assert kept == "Make it darker [rooms: forge, stable]" and _rooms_noted(kept) == {"stable", "forge"}
    assert noted("Make it darker", []) == "Make it darker" and _rooms_noted("Make it darker") == frozenset()


def test_a_house_bought_in_a_turn_stands_on_a_lot_no_house_is_drawn_on() -> None:
    doc = _on(w.day_passed(_asking(), 12)[0], 12)
    (reading,) = valid_readings([{"family": "own", "target_id": "", "target_kind": "", "confidence": 1.0, "slots": {"holding": "buy_house"}}], scene_of(doc))
    done = owning(doc, plan_action(reading, fighting=False))
    after = w.made(doc, *done.changes)
    assert not done.refused, done.lines
    (place,) = _raised(after)
    assert own.holding_at(w.sim(after), place)[1]["kind"] == "house" and not bought.findable(w.sim(after))
