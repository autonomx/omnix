"""Where buildings meet stealth and intrigue (docs/rpg/design/building-and-places.md, section 15; stealth-and-intrigue.md,
sections 4, 7, 13 and 15): plots and somebody who takes the hero for another, a fire set in a guise, who is held in a
building, a ruin's door, and a court that has no house."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.crime import arson, court
from app.apps.rpg.rules.intrigue import doors
from app.apps.rpg.rules.places import clearing, gifts, orders as O, plots, spared
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_orders import LOTS, RICH
from tests.unit.rpg.test_building_dealings import _rich
from tests.unit.rpg.test_crime_places import HOME
from tests.unit.rpg.test_crime_reach import FLAGON, TOWN as LAW, _at, _sim
from tests.unit.rpg.test_intrigue_court import _bench
from tests.unit.rpg.test_intrigue_doors import dressed

LOOK, MINUTE = "look:covered:hood", 12 * w.DAY + 600
HOUSE = f"{O.OF_KIND['house']}3"


def _masked(doc: dict, *fooled: str, knows: tuple[str, ...] = ()) -> dict:
    return w.made(
        doc, c.GuiseMade(look=LOOK, kind="covered", words="a stranger in a hood", passes_for=[], items=["hood"],
                         hold="strong", day=12, minute=1),
        c.GuiseWorn(look=LOOK, name="", hold="strong", minute=1),
        *(c.GuiseLooked(npc_id=npc, look=LOOK, seen=seen, day=12)
          for people, seen in ((fooled, B.FOOLED), (knows, B.KNOWS)) for npc in people))


def _with(*people: str, hall: str = "ruined") -> dict:
    """The hero with coin among ``people`` in the town's square, its council house in ruins."""
    doc = _rich(w.document(), RICH)
    doc = w.hurt(doc, w.HALL, hall) if hall else doc
    doc = w.made(doc, c.LocationChanged(location_id=w.TOWN, location_name="There"),
                 c.PresenceChanged(location_id=w.TOWN, present_npc_ids=people))
    return w.at_minute(doc, MINUTE)


def _act(doc: dict, target: str, **more: str):
    return O.act(w.sim(doc), target, lots=LOTS, minute=MINUTE, **more)


@pytest.mark.parametrize("target", [f"{O.ASK}{w.TOWN}", HOUSE, f"{gifts.RAISE}{w.TOWN}:well"])
def test_a_person_sells_no_plot_and_takes_no_gift_from_somebody_they_take_for_another(target: str) -> None:
    doc = _with(w.BRINDLE)
    assert O.asker(w.sim(doc))[0] == w.TOWN and "would do that for" not in " ".join(_act(doc, target).lines)
    done = _act(_masked(doc, w.BRINDLE), target)
    assert done.refused and not done.changes and "They only know a stranger in a hood" in done.lines[0]
    offer = O.on_offer(w.sim(_masked(doc, w.BRINDLE)), LOTS)
    assert "They only know" in offer["why_not"] and not (offer["plots"] or offer["kinds"] or offer["gifts"])


def test_one_who_knows_the_hero_is_asked_before_one_who_does_not() -> None:
    first, second = sorted((w.BRINDLE, w.ORIK))
    doc = _with(first, second)
    assert plots.asked_of(w.sim(doc), w.TOWN)[1] == first
    assert plots.asked_of(w.sim(_masked(doc, first, knows=(second,))), w.TOWN)[1] == second
    assert not _act(_masked(doc, first, knows=(second,)), f"{O.ASK}{w.TOWN}").refused


def test_a_council_house_sells_in_the_heros_own_name() -> None:
    doc = w.made(_with(w.BRINDLE, hall=""), c.LocationChanged(location_id=w.HALL, location_name="Hall"),
                 c.PresenceChanged(location_id=w.HALL, present_npc_ids=(w.BRINDLE,)))
    masked = _masked(doc, w.BRINDLE)
    assert plots.asked_of(w.sim(masked), w.TOWN)[1] == "" and not _act(masked, f"{O.ASK}{w.TOWN}").refused


def test_a_fire_set_in_a_guise_is_the_guises() -> None:
    doc = w.made(w.document(), c.LocationChanged(location_id=w.SMITHY, location_name="Smithy"),
                 c.PresenceChanged(location_id=w.SMITHY, present_npc_ids=()), c.ItemAdded(item_id="item:torch", name="Torch"))
    done = arson.burn(w.sim(_masked(w.at_minute(doc, MINUTE))), turn_key="1")
    [act] = [one for one in done.changes if isinstance(one, c.ActCommitted)]
    assert act.guise and act.guise["look"] == LOOK


def _held(place: str, **row: object) -> dict:
    return w.made(w.document(), c.CaptiveTaken(npc_id=w.ORIK, place_id=place, since=900, by=w.BRINDLE, why="fled", **row))


def test_a_building_where_somebody_is_held_is_spared() -> None:
    assert w.BARN not in spared.needed(w.sim(w.document()))
    doc = _held(w.BARN)
    assert w.BARN in spared.needed(w.sim(doc)) and spared.spared(w.sim(doc), w.BARN, 12) == spared.QUEST
    freed = w.made(doc, c.CaptiveFreed(npc_id=w.ORIK, how="served"))
    assert w.BARN not in spared.needed(w.sim(freed))


def test_who_is_held_in_a_building_is_not_named_to_a_hero_who_does_not_know() -> None:
    said = {known: clearing.in_the_way(w.sim(_held(w.BARN, known=known)), w.BARN, MINUTE) for known in (False, True)}
    assert said[False] == "Somebody is inside." and said[True].startswith("Orik")


def test_a_ruin_has_no_door_to_be_fooled_at_and_no_roof() -> None:
    doc = dressed()
    assert doors.counts(_sim(doc), HOME) and weather.sheltered(_sim(doc), HOME)
    doc, _ = reduce(doc, [c.PlaceConditionChanged(place_id=HOME, condition="ruined", cause="fire", day=1)])
    assert not doors.counts(_sim(doc), HOME) and not weather.sheltered(_sim(doc), HOME)


@pytest.mark.parametrize(("condition", "sits"), [("damaged", True), ("shut", False), ("ruined", False)])
def test_no_court_sits_in_a_house_that_cannot_be_used(condition: str, sits: bool) -> None:
    doc = _bench(_at())
    assert court.sits(_sim(doc), LAW)
    doc, _ = reduce(doc, [c.PlaceConditionChanged(place_id=FLAGON, condition=condition, cause="fire", day=1)])
    assert bool(court.sits(_sim(doc), LAW)) is sits
