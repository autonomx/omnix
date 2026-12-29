"""The condition of the world's buildings and who reads it (docs/rpg/design/building-and-places.md, section 3)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules import consequences, occupation, rest, routines, weather
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.rules import whose_place
from app.apps.rpg.rules.places import known as K
from app.apps.rpg.rules.undertakings import view

from .places_world import (
    BARN, BRINDLE, CITY, DAY, GROVE, GUILD, HALL, INN, LOFT, MIRI, ORIK, SMITHY, TOWN, at_minute, document,
    hurt, made, sim)
from app.apps.rpg.foundation.state.place_condition import any_hurt, condition_of


def _at(doc: dict, place: str) -> dict:
    return made(doc, c.LocationChanged(location_id=place))


# -- the row and the steps ----------------------------------------------------------------------------------------------


def test_a_place_with_no_row_is_sound_and_a_room_takes_its_building_s() -> None:
    doc = document()
    assert condition_of(sim(doc), SMITHY) == "sound" and not any_hurt(sim(doc))
    burnt = hurt(doc, SMITHY, "shut")
    assert condition_of(sim(burnt), LOFT) == "shut"
    assert condition_of(sim(hurt(burnt, LOFT, "damaged")), LOFT) == "shut"
    assert condition_of(sim(hurt(doc, LOFT, "ruined")), SMITHY) == "sound"
    whole = made(burnt, c.PlaceConditionChanged(place_id=SMITHY, condition="sound", cause="repair", day=9))
    assert not any_hurt(sim(whole)) and condition_of(sim(whole), LOFT) == "sound"


def test_the_same_condition_and_an_unknown_place_are_refused() -> None:
    doc = hurt(document(), SMITHY, "damaged")
    with pytest.raises(ChangeRejected):
        hurt(doc, SMITHY, "damaged")
    with pytest.raises(ChangeRejected):
        hurt(doc, "loc:t:nowhere", "damaged")


def test_what_a_building_is() -> None:
    state = sim(document())
    assert whose_place.is_building(state, SMITHY) and whose_place.is_building(state, GUILD)
    assert not whose_place.is_building(state, TOWN) and not whose_place.is_building(state, GROVE)
    assert C.buildings_of(state, TOWN) == sorted([SMITHY, LOFT, INN, HALL, BARN, GUILD])


# -- the readers --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("condition", "closed"), [("damaged", False), ("shut", True), ("ruined", True)])
def test_sellers_and_services_close_with_their_place(condition: str, closed: bool) -> None:
    state = sim(hurt(document(), SMITHY, condition))
    assert (BRINDLE in consequences.closed_providers(state)) is closed
    assert ORIK not in consequences.closed_providers(state)
    assert not any(provider.startswith(("stall:", "holder:")) for provider in consequences.closed_providers(state))


def test_a_closed_holder_keeps_its_stock_and_sells_nothing() -> None:
    doc = document()
    holders = doc["simulation_state"]["world_model"]["economy"]["holders"]
    holders[BRINDLE] = {**holders[BRINDLE], "deals": ["goods:tools"], "share": {"goods:tools": 3}, "positions": 1}
    before = market_trade.model_of(sim(doc))["holders"]
    after = market_trade.model_of(sim(hurt(doc, SMITHY, "shut")))["holders"]
    assert BRINDLE in before and before[BRINDLE].get("deals")
    assert after[BRINDLE]["shut"] is True and not after[BRINDLE]["deals"] and not after[BRINDLE]["positions"]
    assert {key: row for key, row in after.items() if key != BRINDLE} == {
        key: row for key, row in before.items() if key != BRINDLE}


def test_who_may_be_in_a_place_that_is_shut_or_ruined() -> None:
    doc = document()
    assert P.may_be_in(sim(doc), HALL)
    shut = sim(hurt(doc, HALL, "shut"))
    assert not P.may_be_in(shut, HALL) and P.locked(shut, HALL)
    ruin = sim(hurt(doc, SMITHY, "ruined"))
    assert P.may_be_in(ruin, SMITHY) and not P.locked(ruin, SMITHY)


def test_a_room_in_a_broken_inn_rests_one_band_less_and_a_shut_one_rents_none() -> None:
    doc = _at(document(), INN)
    assert rest._rooms_for_rent(sim(doc), INN)[1]
    assert rest._rooms_for_rent(sim(hurt(doc, INN, "shut")), INN) == ([], "", ())
    assert rest._rooms_for_rent(sim(hurt(doc, INN, "damaged")), INN)[1]


def test_a_ruin_is_outdoors() -> None:
    doc = document()
    assert weather.sheltered(sim(doc), BARN)
    assert weather.sheltered(sim(hurt(doc, BARN, "shut")), BARN)
    assert not weather.sheltered(sim(hurt(doc, BARN, "ruined")), BARN)


def test_the_description_says_it_in_one_line_and_an_author_s_own_goes_first() -> None:
    doc = document()
    assert consequences.place_lines(sim(doc), HALL) == []
    assert consequences.place_lines(sim(hurt(doc, HALL, "ruined")), HALL) == [
        "A burnt shell: two walls and what is left of the floor."]
    told = hurt(doc, HALL, "ruined", cause="author", line="Roots have it now.")
    assert consequences.place_lines(sim(told), HALL) == ["Roots have it now."]


# -- its people ---------------------------------------------------------------------------------------------------------


def _where(doc: dict, npc: str, hour: int, day: int = 3) -> routines.Whereabouts:
    return routines.whereabouts(sim(doc), day * DAY + hour * 60)[npc]


def test_the_people_of_a_ruin_stand_at_the_market_by_day_and_sleep_with_others() -> None:
    doc = document()
    burnt = hurt(doc, SMITHY, "ruined")
    assert _where(doc, BRINDLE, 10).location_id == SMITHY
    by_day, by_night = _where(burnt, BRINDLE, 10), _where(burnt, BRINDLE, 3)
    assert (by_day.location_id, by_day.activity) == (TOWN, C.DISPLACED)
    assert by_night.location_id == "" and by_night.activity == C.DISPLACED
    assert _where(burnt, BRINDLE, 21) == _where(doc, BRINDLE, 21)
    assert _where(burnt, ORIK, 10) == _where(doc, ORIK, 10)
    assert _where(hurt(doc, SMITHY, "damaged"), BRINDLE, 10) == _where(doc, BRINDLE, 10)


def test_somebody_put_in_a_place_that_burned_comes_back_when_it_is_whole() -> None:
    doc = document()
    burnt = hurt(doc, GUILD, "ruined")
    moved = made(burnt, *C.turned_out(sim(burnt), [GUILD], 3 * DAY + 600))
    assert _where(moved, MIRI, 10).location_id == TOWN
    whole = made(moved, c.PlaceConditionChanged(place_id=GUILD, condition="sound", cause="repair", day=9))
    assert _where(whole, MIRI, 10).location_id == GUILD


def test_a_workplace_shut_sixty_days_leaves_its_keeper_out_of_work() -> None:
    doc = hurt(document(), SMITHY, "shut")
    assert occupation.work_of(sim(doc), BRINDLE) is not None

    assert occupation.work_of(sim(at_minute(doc, (2 + occupation.SHUT_DAYS) * DAY)), BRINDLE) is not None
    later = at_minute(doc, (3 + occupation.SHUT_DAYS) * DAY)
    assert occupation.work_of(sim(later), BRINDLE) is None


# -- what the hero knows ------------------------------------------------------------------------------------------------


def test_the_hero_sees_every_building_of_the_town_they_are_in_and_none_elsewhere() -> None:
    away, here = _at(document(), CITY), _at(document(), TOWN)
    burnt = c.PlaceConditionChanged(place_id=SMITHY, condition="ruined", cause="fire", day=1)
    assert not K.learned(sim(away), sim(made(away, burnt)), [burnt])
    after = made(here, burnt)
    (seen,) = K.learned(sim(here), sim(after), [burnt])
    assert set(seen.places) == {SMITHY} and seen.places[SMITHY]["condition"] == "ruined"
    known = made(after, seen)
    assert K.known_condition(sim(known), SMITHY) == "ruined" == K.known_condition(sim(known), LOFT)
    assert not K.learned(sim(known), sim(known), [])


def test_leaving_keeps_the_minute_and_coming_back_to_a_sound_place_clears_the_row() -> None:
    doc = _at(hurt(document(), SMITHY, "shut"), TOWN)
    doc = made(doc, *K.learned(sim(doc), sim(doc), []))
    away = _at(doc, CITY)
    (left,) = K.learned(sim(doc), sim(away), [])
    assert set(left.left) == {TOWN} and not left.places
    away = made(away, left, c.PlaceConditionChanged(place_id=SMITHY, condition="sound", cause="repair", day=9))
    assert K.known_condition(sim(away), SMITHY) == "shut"
    back = _at(away, TOWN)
    (seen,) = K.learned(sim(away), sim(back), [])
    assert seen.seen_sound == (SMITHY,)
    assert K.known_condition(sim(made(back, seen)), SMITHY) == "sound"


def test_on_the_road_the_hero_sees_nothing_of_where_they_are_going() -> None:
    doc = _at(hurt(document(), SMITHY, "shut"), TOWN)
    assert not K.learned(sim(doc), sim(doc), [], hero_at="")
    assert K.learned(sim(doc), sim(doc), [], hero_at=TOWN)


def test_the_report_tells_what_the_hero_knows_and_not_the_rest() -> None:
    doc = document()
    burnt = c.PlaceConditionChanged(place_id=SMITHY, condition="ruined", cause="fire", day=1)
    known = c.PlaceConditionKnown(places={SMITHY: {"condition": "ruined", "minute": 5}}, left={TOWN: 4})
    shown = view.reported([burnt, known, c.PlaceConditionKnown(left={TOWN: 9})], before=doc, after=doc)
    assert [change.type for change in shown] == ["place_condition_known"] and not shown[0].left
