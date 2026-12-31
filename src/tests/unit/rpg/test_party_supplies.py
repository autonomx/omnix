"""What a party eats and drinks over days, and the word when it runs short (docs/rpg/design/party.md, section 4;
rules/party/supplies.py). Health is read from the campaign, never only from what was said."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import MemberNeedsChanged, SuppliesNoted
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.party import supplies
from app.apps.rpg.session.turn.body import lived_through, members_said
from tests.unit.rpg.test_party_bond import DACE, INES, _document, _member, _simulation

STEP = 10
DAY = 24 * 60
TOWN = {"kind": "town", "size": "town", "setting": "plain", "terrain": "temperate", "settlement": "loc:square"}
ROAD = {"kind": "road", "setting": "plain", "terrain": "temperate"}


def _party(*, skins: int, bread: int, land: dict[str, Any], members: tuple[str, ...] = (DACE, INES),
           draughts: int | None = None) -> dict[str, Any]:
    simulation = _simulation(members=[_member(one) for one in members], profiles={}, trust=dict.fromkeys(members, 20))
    simulation["world_model"]["locations"]["loc:square"]["land"] = dict(land)
    full = survival.WATERSKIN_DRAUGHTS * skins
    simulation["survival"] = {"enabled": True, "waterskin": {
        "draughts": full if draughts is None else draughts, "quality": "clean"}}
    simulation["player_state"].setdefault("inventory_state", {})["items"] = [
        {"item_id": "item:waterskin", "name": "Waterskin", "quantity": skins},
        *([{"item_id": "item:bread", "name": "Bread", "quantity": bread, "category": "food"}] if bread else [])]
    return _document(simulation)


def _bread(document: dict[str, Any]) -> int:
    items = document["simulation_state"]["player_state"]["inventory_state"]["items"]
    return sum(int(item["quantity"]) for item in items if item["item_id"] == "item:bread")


def _three_days(document: dict[str, Any], *, fills: tuple[int, ...]) -> tuple[dict[str, Any], int, list[str], list[str]]:
    """Three days lived in short turns, the skins filled at ``fills`` (minutes of the day): the campaign after, the
    highest hunger or thirst of a companion, what they were said to feel, and the lines told."""
    now, highest, felt, told = 8 * 60, 0, [], []
    for turn in range(3 * DAY // STEP):
        before, asleep = document, not 6 * 60 <= now % DAY < 22 * 60
        lived = lived_through(document, minutes=STEP, stepped=0, needs="sleep" if asleep else "standard_turn",
                              changes=[], now=now, turn_key=f"t{turn}")
        document = reduce(document, lived.changes)[0]
        now += STEP
        if now % DAY in fills:
            filled = survival.provision(document["simulation_state"], "fill", turn_key=f"f{turn}", now=now)
            document = reduce(document, filled.changes)[0]
        if now % DAY == 6 * 60:  # a night's rest, which this test is not about
            document = reduce(document, [MemberNeedsChanged(npc_id=one, fatigue=-100)
                                         for one, *_ in survival.member_bodies(document["simulation_state"])])[0]
        felt += members_said(before, document)
        told += lived.lines
        highest = max(highest, *(max(needs["hunger"], needs["thirst"])
                                 for _, _, needs in survival.member_bodies(document["simulation_state"])))
    return document, highest, felt, told


@pytest.mark.parametrize("land", [TOWN, ROAD], ids=["town", "road"])
def test_companions_of_a_well_supplied_party_never_go_short_in_three_days(land: dict[str, Any]) -> None:
    start = _party(skins=3, bread=60, land=land)
    if land is ROAD:  # no free water: each day's water is carried
        start = _party(skins=12, bread=60, land=land)
    after, highest, felt, told = _three_days(start, fills=(12 * 60, 20 * 60) if land is TOWN else ())
    assert highest < survival.NEED_WARNING_AT
    assert not [line for line in felt if "hungry" in line or "thirst" in line]
    assert not [line for line in told if "Food" in line or "food" in line]
    # The hero and two companions eat the points three days ask of them, in meals of bread, and the pack is short by them.
    owed = 3 * 3 * supplies.a_days(start["simulation_state"], "hunger")
    a_bread = survival.edible(start["simulation_state"], "hunger")[0][1]["points"]
    assert abs((60 - _bread(after)) * a_bread - owed) <= 2 * survival.NEED_WARNING_AT
    if land is ROAD:
        drunk = 12 * survival.WATERSKIN_DRAUGHTS - survival.body_of(after["simulation_state"])["waterskin"]["draughts"]
        each = survival.waterskin_draught(start["simulation_state"])["points"]
        thirst = 3 * 3 * supplies.a_days(start["simulation_state"], "thirst")
        assert drunk > 0 and abs(drunk * each - thirst) <= 2 * survival.NEED_WARNING_AT


def test_a_party_that_runs_short_is_warned_once_when_low_and_once_when_gone_of_each() -> None:
    after, highest, _, told = _three_days(_party(skins=2, bread=10, land=ROAD), fills=())
    assert [line for line in told if "running low" in line and "Food" in line] == [
        "Food is running low: the pack holds less than a day's for your party."]
    assert [line for line in told if "running low" in line and "Water" in line] == [
        "Water is running low: there is little left to drink for your party."]
    assert told.count("Your party has no food left in the pack.") == 1
    assert told.count("Your party has nothing left to drink.") == 1
    assert _bread(after) == 0 and highest >= survival.NEED_WARNING_AT  # and then they do go short


def test_a_warning_comes_again_only_after_the_party_has_filled_up_past_it() -> None:
    dry = _party(skins=2, bread=60, land=TOWN, draughts=0)
    changes, lines = supplies.noted(dry["simulation_state"])
    assert changes == [SuppliesNoted(need="thirst", level="gone")]
    assert lines == ["Your party has nothing left to drink. There is water here for the taking."]
    told = reduce(dry, changes)[0]
    assert supplies.noted(told["simulation_state"]) == ([], [])
    told["simulation_state"]["survival"]["waterskin"]["draughts"] = 1  # a little more than nothing
    assert supplies.noted(told["simulation_state"]) == ([], [])
    told["simulation_state"]["survival"]["waterskin"]["draughts"] = 10
    changes, lines = supplies.noted(told["simulation_state"])
    assert changes == [SuppliesNoted(need="thirst", level="")] and lines == []
    filled = reduce(told, changes)[0]
    filled["simulation_state"]["survival"]["waterskin"]["draughts"] = 1
    assert supplies.noted(filled["simulation_state"])[1] == [
        "Water is running low: there is little left to drink for your party. There is water here for the taking."]


def test_one_full_skin_between_two_is_not_low_and_a_hero_alone_is_told_nothing() -> None:
    assert supplies.noted(_party(skins=1, bread=60, land=TOWN, members=(DACE,))["simulation_state"]) == ([], [])
    assert supplies.noted(_party(skins=1, bread=0, land=TOWN, members=(), draughts=0)["simulation_state"]) == ([], [])


def test_a_hero_with_a_full_skin_is_not_refused_at_the_well_while_a_companion_is_thirsty() -> None:
    document = _party(skins=1, bread=60, land=TOWN)
    assert survival.provision(document["simulation_state"], "fill", turn_key="t", now=600).refused
    document = reduce(document, [MemberNeedsChanged(npc_id=INES, thirst=20)])[0]
    filled = survival.provision(document["simulation_state"], "fill", turn_key="t", now=600)
    assert not filled.refused and filled.lines[-1] == "Ines drinks too."
    assert survival.member_bodies(reduce(document, filled.changes)[0]["simulation_state"])[1][2]["thirst"] == 0


def test_the_hero_is_told_who_travels_with_them_and_how_long_the_pack_feeds_them() -> None:
    """"Who is with me, and who do I have to feed?" was answered with what people say of the hero (the Hollowmere month)."""
    party = reduce(_party(skins=1, bread=60, land=TOWN), [MemberNeedsChanged(npc_id=INES, hunger=70)])[0]
    told = supplies.company_told(party["simulation_state"])
    assert told[0].startswith("With you: Dace") and "Ines (" in told[0] and "hungry" in told[0]
    assert told[1].startswith("The food you carry feeds all of you for about ")
    alone = supplies.company_told(_party(skins=1, bread=0, land=TOWN, members=())["simulation_state"])
    assert alone == ["Nobody travels with you.", "The food you carry won't feed you for a day."]
