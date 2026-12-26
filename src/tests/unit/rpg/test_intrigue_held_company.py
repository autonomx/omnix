"""Somebody held and everything else that takes them for free (docs/rpg/design/stealth-and-intrigue.md, sections 15 and
16): joining, selling, the opening scene, the one who walks out with the hero, being taken twice, and the report."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.genesis.worlds.published_opening_state import _held, _not_held_elsewhere
from app.apps.rpg.rules.crime import cells
from app.apps.rpg.rules.economy import trade
from app.apps.rpg.rules.intrigue import captives, captives_taken, freeing
from app.apps.rpg.rules.party import join
from app.apps.rpg.rules.undertakings.view import reported

from tests.unit.rpg.test_crime_reach import ALDRIC, FLAGON, SQUARE, TOWN, _at, _sim
from tests.unit.rpg.test_intrigue_captives import CAVE, KAEL, MILL, MIRA, WAYS, _caught, _fled, _there
from tests.unit.rpg.test_intrigue_held_by_world import _launched
from app.apps.rpg.foundation.state.party_book import active_members


def _here(doc: dict, place: str, *present: str) -> dict:
    return reduce(_there(doc, place), [c.PresenceChanged(location_id=place, present_npc_ids=list(present))])[0]


def _kael(trust: int = 70) -> dict:
    """Kael, held at the mill, with the hero there and well thought of."""
    doc = _here(_launched(ransom=300), MILL, KAEL)
    return reduce(doc, [c.RegardChanged(npc_id=KAEL, name="Kael", delta=trust)])[0]


def _led() -> dict:
    doc = _kael()
    return reduce(doc, freeing.freed(_sim(doc), KAEL, "paid")[0])[0]


def test_nobody_joins_out_of_a_cell() -> None:
    doc = _kael()
    assert join.refusal(_sim(doc), KAEL) == "held"
    asked = join.join(_sim(doc), KAEL)
    assert not asked.changes and "held" in asked.lines[0]
    with pytest.raises(ChangeRejected):
        reduce(doc, [c.CompanionJoined(npc_id=KAEL, name="Kael")])


def test_the_one_led_out_who_joins_is_led_no_longer() -> None:
    doc = _led()
    assert captives.led(_sim(doc)) == KAEL
    doc = reduce(doc, join.bonded(_sim(doc), c.CompanionJoined(npc_id=KAEL, name="Kael")))[0]
    assert captives.led(_sim(doc)) == "" and [row["npc_id"] for row in active_members(_sim(doc))] == [KAEL]


def test_the_one_led_out_slips_away_when_the_watch_takes_the_hero() -> None:
    doc = _led()
    made, lines = cells.jail(_sim(doc), TOWN, went_quietly=True)
    assert "Kael slips away while they take you." in lines
    assert captives.led(_sim(reduce(doc, made)[0])) == ""


def test_a_seller_who_is_held_sells_nothing() -> None:
    doc = _at(SQUARE)
    seller = "npc:elara"
    stall = _here(doc, SQUARE, seller)

    def here(one: dict) -> list[str]:
        return [str(row.get("provider_id")) for row in trade.sellers_here(_sim(one))]

    assert seller in here(stall)
    held = reduce(stall, [c.CaptiveTaken(npc_id=seller, place_id=SQUARE, since=1, why="fact")])[0]
    assert seller not in here(_here(held, SQUARE, seller)) and seller not in here(_here(held, SQUARE))


def test_nobody_held_elsewhere_stands_in_the_opening_scene() -> None:
    doc = _at(FLAGON)
    sim = _sim(doc)
    people = sim["world_model"]["npcs"]
    people[KAEL]["captive"], people[MIRA]["captive"] = {"at": MILL}, {"at": FLAGON}
    session = {"simulation_state": sim, "runtime_state": {"current_scene": {"present_npc_ids": [KAEL, "npc:bran"]}},
               "setup_payload": {"starting_npc_ids": [KAEL, "npc:bran"], "opening": {"present_npc_ids": [KAEL]}}}
    sim["present_npc_state"] = {"location_id": FLAGON, "present_npc_ids": [KAEL, "npc:bran"]}
    _held(sim, minute=480)
    _not_held_elsewhere(session)
    assert sim["present_npc_state"]["present_npc_ids"] == ["npc:bran", MIRA]
    assert session["runtime_state"]["current_scene"]["present_npc_ids"] == ["npc:bran", MIRA]
    assert session["setup_payload"] == {"starting_npc_ids": ["npc:bran", MIRA], "opening": {"present_npc_ids": [MIRA]}}


def test_taken_again_the_first_captors_leave_the_world_with_the_old_row() -> None:
    doc = _here(_caught(), CAVE, MIRA, *WAYS)
    doc = reduce(doc, freeing.freed(_sim(doc), MIRA, "paid")[0])[0]
    assert MIRA not in captives.held(_sim(doc)) and WAYS[0] in _sim(doc)["world_model"]["npcs"]
    _sim(doc)["world_model"]["npcs"]["way:9"] = {"name": "Robber 9", "stranger": True, "roams": True}
    made, _ = captives_taken.taken(_sim(doc), _fled((WAYS[1], "way:9")), {"npc_id": MIRA, "name": "Mira", "level": 1})
    assert [type(change) for change in made] == [c.CaptorsGone, c.CaptiveTaken]
    after = _sim(reduce(doc, made)[0])
    assert {npc for npc in after["world_model"]["npcs"] if npc.startswith("way:")} == {WAYS[1], "way:9"}
    assert captives.is_held(after, MIRA) and captives.captors(after, captives.row_of(after, MIRA)) == [WAYS[1], "way:9"]


def test_the_watch_taking_them_after_the_road_did_leaves_no_captor_behind() -> None:
    doc = _here(_caught(), CAVE, MIRA, *WAYS)
    doc = _here(reduce(doc, freeing.freed(_sim(doc), MIRA, "paid")[0])[0], SQUARE, ALDRIC)
    made, _ = captives_taken.taken(_sim(doc), _fled((ALDRIC,), law=TOWN), {"npc_id": MIRA, "name": "Mira"})
    after = _sim(reduce(doc, made)[0])
    assert captives.row_of(after, MIRA)["why"] == "accomplice"
    assert not [npc for npc in after["world_model"]["npcs"] if npc.startswith("way:")]


def test_what_becomes_of_somebody_held_out_of_sight_isn_t_reported() -> None:
    doc = _there(_launched(ransom=300), FLAGON)
    ends = [c.PersonDied(npc_id=KAEL, cause="captivity", place=MILL, day=3, name="Kael"),
            c.CaptiveFreed(npc_id=KAEL, how="away", place_id=MILL)]
    for change in ends:
        assert reported([change], before=doc, after=reduce(doc, [change])[0]) == []
    # a companion's end is told, and not where it was
    lost = _caught()
    for change in ends:
        mine = change.model_copy(update={"npc_id": MIRA})
        [sent] = reported([mine], before=lost, after=reduce(lost, [mine])[0])
        assert MILL not in sent.model_dump().values()
    # and what the hero stands before is told whole
    there = _here(_launched(ransom=300), MILL, KAEL)
    assert reported([ends[1]], before=there, after=reduce(there, [ends[1]])[0]) == [ends[1]]


def test_two_freed_from_the_same_captors_and_taken_again_at_once_leave_none_behind() -> None:
    doc = _here(_caught(), CAVE, MIRA, *WAYS)
    doc = reduce(doc, freeing.freed(_sim(doc), MIRA, "paid")[0])[0]
    rows = _sim(doc)["intrigue"]["captives"]
    rows[KAEL] = {**rows[MIRA]}
    _sim(doc)["world_model"]["npcs"] |= {KAEL: {"name": "Kael"}, "way:9": {"name": "Robber 9", "stranger": True}}
    made = [change for npc in (MIRA, KAEL)
            for change in captives_taken.taken(_sim(doc), _fled(("way:9",)), {"npc_id": npc, "name": npc, "level": 1})[0]]
    after = _sim(reduce(doc, made)[0])
    assert [npc for npc in after["world_model"]["npcs"] if npc.startswith("way:")] == ["way:9"]
