"""Setting fire to a building (docs/rpg/design/building-and-places.md, section 4.2): what it takes, the harm by the
roll's band, what it is worth to the law, who gets out, who finds it, what is told of it and what it makes of the hero."""
from __future__ import annotations

import pytest
from app.apps.rpg.edge.api.payloads.places_view import place_state
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.conduct.counting import conduct_moved
from app.apps.rpg.rules.crime import arson, discover, record as R
from app.apps.rpg.rules.crime.consequences import crime_consequences
from app.apps.rpg.rules.word.deeds import deeds, presence
from app.apps.rpg.session.turn.building import burning
from app.apps.rpg.session.turn.intent import CHECK_KINDS, valid_readings
from app.apps.rpg.session.turn.planning import plan_action
from app.apps.rpg.session.turn.scene import scene_of
from tests.unit.rpg import places_world as w

TORCH = c.ItemAdded(item_id="item:torch", name="Torch")
NIGHT, NOON = 12 * w.DAY + 120, 12 * w.DAY + 720


def _in(place: str = w.SMITHY, *more, minute: int = NOON, present: tuple[str, ...] = (), doc: dict | None = None) -> dict:
    doc = w.made(doc or w.document(), c.LocationChanged(location_id=place, location_name="There"),
                 c.PresenceChanged(location_id=place, present_npc_ids=present), *(more or (TORCH,)))
    return w.at_minute(doc, minute)


def _burn(doc: dict, band: str) -> arson.Burned:
    """The try whose roll comes out at ``band``: the turn's number is what seeds it."""
    tries = (arson.burn(w.sim(doc), turn_key=str(turn)) for turn in range(200))
    return next(done for done in tries if done.refused or done.record["band"] == band)


def _harm(done: arson.Burned) -> list[str]:
    return [row.condition for row in done.changes if isinstance(row, c.PlaceConditionChanged)]


def _act(done: arson.Burned) -> c.ActCommitted:
    return next(row for row in done.changes if isinstance(row, c.ActCommitted))


def _planned(doc: dict, target: str = "", fighting: bool = False):
    (reading,) = valid_readings([{"family": "burn", "target_id": target, "target_kind": "place" if target else "",
                                  "confidence": 1.0, "slots": {}}], scene_of(doc))
    return plan_action(reading, fighting=fighting)


def test_the_line_is_read_as_its_own_act_and_not_as_a_check() -> None:
    doc = _in()
    assert _planned(doc).mechanic == _planned(doc, w.SMITHY).mechanic == "burn"
    assert _planned(doc, fighting=True).mechanic != "burn"
    assert "burn" not in CHECK_KINDS


@pytest.mark.parametrize(("name", "burns"), [
    ("Torch", True), ("Oil Lantern", True), ("Box of Matches", True), ("Tinderbox", True), ("Flask of Oil", True),
    ("Lantern Bread", False), ("Electric Torch", False), ("Smoke Bomb", False), ("Rope", False)])
def test_what_a_fire_is_started_with(name: str, burns: bool) -> None:
    doc = _in(w.SMITHY, c.ItemAdded(item_id="item:thing", name=name))
    assert bool(arson.kindling(w.sim(doc))) == burns


@pytest.mark.parametrize(("doc", "said"), [
    (lambda: _in(w.TOWN), "no building here"),
    (lambda: _in(w.SMITHY, c.ItemAdded(item_id="item:rope", name="Rope")), "nothing to start a fire with"),
])
def test_what_it_takes(doc, said: str) -> None:
    done = arson.burn(w.sim(doc()), turn_key="1")
    assert done.refused and not done.changes and said in done.lines[0]


def test_only_the_building_the_hero_is_in_and_never_their_own() -> None:
    doc = _in()
    assert "You would have to be in" in arson.burn(w.sim(doc), w.BARN, turn_key="1").lines[0]
    assert not arson.burn(w.sim(doc), w.LOFT, turn_key="1").refused  # the loft over the smithy is the smithy
    doc["simulation_state"]["world_model"]["locations"][w.SMITHY]["owner_id"] = "player"
    assert "is your own" in arson.burn(w.sim(doc), turn_key="1").lines[0]


@pytest.mark.parametrize(("band", "after"), [("failure", []), ("cost", ["damaged"]), ("success", ["damaged"]),
                                             ("strong", ["shut"])])
def test_the_harm_goes_by_the_band_and_never_ruins_a_sound_building(band: str, after: list[str]) -> None:
    done = _burn(_in(), band)
    act = _act(done)
    assert _harm(done) == after and done.minutes == 10
    assert (act.kind, act.place_id, act.victim_id) == ("burn", w.SMITHY, w.BRINDLE)
    assert act.outcome == ("done" if after else "failed") and bool(act.value) == bool(after)


def test_a_spared_building_is_damaged_at_worst() -> None:
    doc = _in(w.INN)  # the one inn of the town
    assert _harm(_burn(doc, "strong")) == ["damaged"]
    assert _act(_burn(doc, "strong")).victim_id == w.ORIK  # nobody owns it on paper: its keeper is wronged
    again = _burn(_in(w.INN, doc=w.hurt(w.document(), w.INN, "damaged")), "strong")
    assert _harm(again) == [] and _act(again).value == 0 and "put out before" in " ".join(again.lines)


def test_the_damage_is_paid_once_on_top_of_the_fine() -> None:
    sim = w.sim(_in())
    one, two = (arson.damage_cost(sim, w.SMITHY, "sound", to) for to in ("damaged", "shut"))
    assert 0 < one < two and arson.damage_cost(sim, w.SMITHY, "damaged", "shut") == two - one
    assert _act(_burn(_in(), "strong")).value == two
    assert (R.SEVERITY["burn"], R.BASE_MEALS["burn"], R.VALUE_TIMES["burn"]) == (4, 40, 1)


def test_whoever_sleeps_there_wakes_and_gets_out() -> None:
    doc = _in(w.INN, minute=NIGHT, present=(w.ORIK, w.BRINDLE), doc=w.document())
    world = doc["simulation_state"]["world_model"]
    world["routines"] = [row for row in world["routines"] if row["npc_id"] != w.BRINDLE] + [
        {"npc_id": w.BRINDLE, "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": w.INN,
                                            "activity": "sleeping", "state": "asleep"}]}]
    said = " ".join(_burn(doc, "success").lines)
    assert "wakes and gets out." in said and "Brindle" in said
    assert "wakes" not in " ".join(_burn(doc, "failure").lines)


def test_the_turn_puts_the_hero_and_everybody_out_of_a_building_that_is_shut() -> None:
    doc = _in()
    for turn in range(200):
        doc = w.made(doc, c.TurnCounted(turn_count=turn))
        done = burning(doc, _planned(doc))
        if done.action_result["band"] == "strong":
            break
    after = w.sim(w.made(doc, *done.changes))
    assert after["place_works"]["conditions"][w.SMITHY]["condition"] == "shut"
    assert after["location_id"] != w.SMITHY
    assert done.minutes >= 10 and done.paced and done.needs == "standard_turn"
    assert not any("arson" in str(row) or "hero" in str(row) for row in place_state(after).get("notices", []))


def test_a_refused_try_takes_no_time() -> None:
    done = burning(_in(w.TOWN), _planned(_in(w.TOWN)))
    assert done.refused and not done.minutes and len(done.changes) == 1


def test_those_who_saw_it_hold_it_against_the_hero_and_those_who_did_not_find_it() -> None:
    doc = _in(present=(w.BRINDLE,))
    done = _burn(doc, "cost")
    assert "saw it" in " ".join(done.lines) and any(row["decision"] for row in _act(done).decisions)
    unseen = _in()
    quiet = _burn(unseen, "success")
    after = w.made(unseen, *quiet.changes)
    found, _ = discover.discoveries(w.sim(after), before=NOON + 5, after=NOON + 125)
    known = [row for row in found if isinstance(row, c.IncidentKnown)]
    assert known and (known[0].how, known[0].kind, known[0].place_id) == ("discovered", "burn", w.SMITHY)
    word = [row for row in found if isinstance(row, c.WordMade)]
    assert word and word[0].word["act"] == "burned" and word[0].word["subjects"] == [w.SMITHY]


def test_what_it_makes_of_the_hero() -> None:
    doc = _in(present=(w.BRINDLE,))
    done = _burn(doc, "cost")
    after = w.made(doc, *done.changes)
    counted, _ = conduct_moved(w.sim(after), done.changes, before=w.sim(doc))
    assert any("set_fire" in str(row) for row in counted)
    told, _ = deeds(w.sim(after), done.changes, seen=presence(w.sim(doc)), revision=1)
    assert any(getattr(row, "word", {}).get("act") == "burned" for row in told)
    assert any("fire" in str(row) for row in crime_consequences(w.sim(after), done.changes, revision=1)[0])
