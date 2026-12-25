"""A building work in words, and in the turn that brings it on (docs/rpg/design/building-and-places.md, sections 6.5,
13 and 14): who pays, whose hands are at it, what may be claimed of it, what the screen shows, and the turn over a
midnight that breaks and mends a town."""
from __future__ import annotations

from app.apps.rpg.edge.api.payloads.places_view import place_state
from app.apps.rpg.foundation.state import changes as c, coin_book as B
from app.apps.rpg.rules.economy import events, works as W
from app.apps.rpg.rules.inventions import fold_invention
from app.apps.rpg.rules.places import claims, known, works_told
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.session.turn.world_tick import clock_minute, world_tick
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_works import _opened

HOUSEHOLDS, TREASURY = f"households:{w.TOWN}", f"treasury:{w.TOWN}"


def _there(doc: dict, place: str = w.TOWN) -> dict:
    return w.made(doc, c.LocationChanged(location_id=place, location_name="There"))


def _begun(payer: str, hours: int, **more: object) -> tuple[dict, str]:
    """A repair of the barn in Starfall with some of it done, at ten in the morning of day 12."""
    doc, key, row = _opened(w.hurt(w.document(), w.BARN, "damaged"), payer, **more)
    doc = w.made(doc, c.BuildingRevised(work_id=key, row={**row, "done": hours, "brought": dict(row["needs"]["goods"])}))
    return w.at_minute(doc, 12 * w.DAY + 600), key


def test_who_pays_and_whose_hands_are_at_it() -> None:
    doc, _ = _begun(TREASURY, 20)
    work = works_told.told(w.sim(doc), w.BARN)
    assert (work["what"], work["pays"], work["at_work"]) == ("repairs", "the council", "a crew of hired hands")
    night = works_told.told(w.sim(w.at_minute(doc, 13 * w.DAY + 60)), w.BARN)
    assert night["at_work"] == "nobody just now"
    doc, _ = _begun(HOUSEHOLDS, 20, bee=True)
    work = works_told.told(w.sim(doc), w.BARN)
    assert work["pays"].startswith("nobody: the neighbours") and work["at_work"] == "a few of the neighbours"
    assert works_told.told(w.sim(_begun(B.HERO, 0)[0]), w.BARN)["pays"] == "you"
    assert works_told.told(w.sim(_begun(w.ORIK, 0)[0]), w.BARN)["pays"].startswith("Orik")
    assert works_told.told(w.sim(doc), w.HALL) == {}


def test_somebody_of_the_town_says_how_the_mending_stands() -> None:
    hurt = w.hurt(w.document(), w.BARN, "damaged")
    assert works_told.stands(w.sim(hurt), w.BARN) == "and nobody has begun to mend it"
    assert works_told.stands(w.sim(_begun(TREASURY, 1)[0]), w.BARN) == "and the work on it is barely begun"
    doc, key = _begun(TREASURY, 1)
    late = w.made(doc, c.BuildingRevised(work_id=key, row={**w.works(doc)[key], "late_since": 11, "late_for": W.COIN}))
    assert works_told.stands(w.sim(late), w.BARN) == "and the work on it is waiting for coin"


def test_the_story_may_not_finish_a_work_the_hero_cannot_know_of() -> None:
    doc, key = _begun(TREASURY, 1)
    done = "The Old Barn is finished at last."
    far = claims.facts(w.sim(doc))
    assert claims.claimed(done, far) and claims.claimed("The Old Barn is half built.", far)  # from the grove
    near = claims.facts(w.sim(_there(doc)))
    assert claims.claimed(done, near) and not claims.claimed("The Old Barn is half built.", near)
    row = w.works(doc)[key]
    ended = w.made(doc, c.BuildingClosed(work_id=key, row={**row, "state": W.DONE, "closed": 12, "cash": 0}),
                   c.PlaceConditionChanged(place_id=w.BARN, condition="sound", cause="repair", day=12))
    assert not claims.claimed(done, claims.facts(w.sim(_there(ended))))


def test_the_hero_knows_how_the_place_they_pay_for_stands() -> None:
    doc, _ = _begun(B.HERO, 1)
    assert works_told.paid_by_hero(w.sim(doc)) == [w.BARN]
    assert dict(known._paid_for(w.sim(doc))) == {w.BARN: "damaged"}
    assert works_told.paid_by_hero(w.sim(_begun(TREASURY, 1)[0])) == []


def test_the_screen_shows_the_work_where_the_hero_stands_and_no_sum() -> None:
    doc, _ = _begun(TREASURY, 1)
    said = place_state(w.sim(_there(doc, w.BARN)))
    assert said["condition"] == "damaged" and said["work"] == {"what": "repairs", "far": "barely begun", "pays": "the council"}


def test_the_report_leaves_out_what_goes_on_elsewhere() -> None:
    doc, key = _begun(TREASURY, 1)
    row = w.works(doc)[key]
    revised = c.BuildingRevised(work_id=key, row={**row, "done": 2})
    closed = c.BuildingClosed(work_id=key, row={**row, "state": W.ABANDONED, "closed": 12, "cash": 0})
    for change in (revised, closed):
        assert reported([change], before=doc, after=w.made(doc, change)) == []
        there = _there(doc)
        assert reported([change], before=there, after=w.made(there, change)) == [change]


def test_nobody_is_written_into_a_ruin_nor_sells_from_a_shut_shop() -> None:
    ruin = w.hurt(w.document(), w.BARN, "ruined")
    person = {"family": "person", "name": "Tamsin Reed", "description": "A ferrywoman.",
              "play": {"location_id": w.BARN, "role": "ferrywoman"}}
    assert "is a ruin" in fold_invention(ruin, person).refused
    assert not fold_invention(w.document(), person).refused
    charm = {"family": "item", "name": "Lantern Charm", "description": "A charm.",
             "play": {"type": "trinket", "seller_id": w.BRINDLE, "price_copper": 64}}
    assert "their place is shut" in fold_invention(w.hurt(w.document(), w.SMITHY, "shut"), charm).refused
    assert not fold_invention(w.document(), charm).refused


# -- in a turn --------------------------------------------------------------------------------------------------------
def _slept(doc: dict, minutes: int) -> tuple[dict, list, list[str]]:
    changes, _, told = world_tick(doc, minutes=minutes, turn_key=f"turn:{clock_minute(doc)}")
    return w.made(doc, *changes), changes, told


def test_a_turn_over_midnight_burns_a_house_and_puts_the_hero_out() -> None:
    doc = w.at_minute(_there(w.document(), w.SMITHY), 11 * w.DAY + 1320)
    doc["runtime_state"]["day_turned"] = 11
    key, row = events.record("fire", "settlement", w.TOWN, 12, "game_master")
    doc = w.made(doc, c.EconomicEventStarted(event_id=key, event={**row, "building": w.SMITHY}))
    after, changes, _ = _slept(doc, 240)
    [hit] = [change for change in changes if isinstance(change, c.PlaceConditionChanged)]
    assert hit.place_id == w.SMITHY and hit.day == 12 and w.balanced(after)
    known_now = w.sim(after)["place_works"]["hero_knows"]
    assert w.SMITHY in known_now  # they were in it
    here = w.sim(after)["current_location_id"]
    assert (here == w.SMITHY) == (hit.condition == "damaged")


def test_ten_days_in_one_turn_are_ten_days_one_by_one() -> None:
    doc = w.at_minute(w.hurt(w.hurt(w.document(), w.INN, "damaged"), w.SMITHY, "shut"), 13 * w.DAY)
    doc["runtime_state"]["day_turned"] = 13
    whole, changes, _ = _slept(doc, 10 * w.DAY)
    single = doc
    for _ in range(10):
        single, _, _ = _slept(single, w.DAY)
    assert any(isinstance(change, c.BuildingOpened) for change in changes)
    assert w.works(whole) == w.works(single) and w.balanced(whole)
    assert w.sim(whole)["place_works"] == w.sim(single)["place_works"]
