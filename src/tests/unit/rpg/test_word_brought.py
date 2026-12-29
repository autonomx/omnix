"""Word brought by travellers (docs/rpg/design/living-world.md, section 3; section 12's unit gates)."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.word import brought as B
from app.apps.rpg.rules.word import day as D
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T

DAY = 1440
NOW = 10


def _place(name: str, settlement: str = "", kind: str = "town") -> dict:
    return {"name": name, "kind": kind, "land": {"settlement": settlement}}


def _world() -> dict:
    return {
        "locations": {"millbrook": _place("Millbrook", "millbrook"), "mill": _place("The Mill", "millbrook", "building"),
                      "ashford": _place("Ashford", "ashford"), "hills": _place("Hill Towns", "hills"),
                      "road": _place("The North Road", "", "road")},
        "routes": [{"id": "route:m-a", "from": "millbrook", "to": "ashford", "travel_time": "2 days"},
                   {"id": "route:a-h", "from": "ashford", "to": "hills", "travel_time": "3 days"},
                   {"id": "route:m-r", "from": "millbrook", "to": "road", "travel_time": "2 hours"}],
        "npcs": {"npc:carter": {"name": "Ned the carter", "location_id": "millbrook"},
                 "npc:smith": {"name": "Tam the smith", "location_id": "millbrook"}},
    }


def _document(day: int = NOW, **simulation) -> dict:
    return {"manifest": {"id": "c", "schema_version": 54},
            "state": {"player": {"name": "Asha"}, "word_heard": []},
            "simulation_state": {"rng_seed": 7, "world_model": _world(), "environment": {"absolute_minutes": day * DAY},
                                 "player_state": {"location_id": "road"}, "word": S.empty(), **simulation}}


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _deed(sim: dict, word_id: str, weight: int = 1, *, origin: str = "millbrook", day: int = NOW,
          named: bool = True) -> c.WordMade:
    row = R.word_row(word_id=word_id, act="robbed", day=day, minute=day * DAY, source="seen", actor="npc:smith",
                     place=origin, settlement=origin)
    return R.made(row, [T.transmission(sim, kind="release", origin=origin, day=day, weight=weight, named=named,
                                       start_band="here")])


def _with(document: dict, *changes) -> dict:
    document, _ = reduce(document, list(changes))
    return document


def _caravan(caravan_id: str, *, departed: int, arrives: int, state: str = "travelling", ended: int | None = None,
             at: str = "", origin: str = "millbrook", destination: str = "ashford") -> dict:
    return {caravan_id: {"origin": origin, "destination": destination, "route": "route:m-a", "departed": departed,
                         "arrives": arrives, "state": state, **({"ended": ended} if ended is not None else {}),
                         **({"at": at} if at else {}), "loss_day": None}}


def _set_caravans(document: dict, rows: dict, *, through: int | None) -> dict:
    sim = _sim(document)
    sim["world_economy"] = {"caravans": rows}
    if through is not None:
        sim["word"]["brought_through"] = through
    return document


def _brought(changes) -> list[c.WordTransmitted]:
    return [change for change in changes if isinstance(change, c.WordTransmitted)
            and change.transmission.get("kind") == B.KIND]


# -- the band and the cut-in --------------------------------------------------------------------------------------

def test_band_is_the_worse_of_one_step_down_and_the_journey() -> None:
    assert B.brought_band("here", 1) == "near"
    assert B.brought_band("here", 9) == "far"  # a nine-day caravan brings far, as weight would have
    assert B.brought_band("near", 0) == "far"


def test_the_cut_in_day_is_read_as_done() -> None:
    """The first reading sets ``brought_through`` to the day and reads nothing on or before it."""
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1"))
    _set_caravans(document, _caravan("caravan:1", departed=NOW, arrives=NOW + 2), through=None)
    changes = B.caravans(_sim(document), day=NOW)
    assert changes == [c.WordCaravansRead(through=NOW)]
    document = _with(document, *changes)
    assert S.section(_sim(document))[S.BROUGHT_THROUGH] == NOW and not S.part(_sim(document), S.CARGO)
    # the caravan that left on the cut-in day has no cargo and brings nothing on arriving
    _set_caravans(document, _caravan("caravan:1", departed=NOW, arrives=NOW + 2, state="arrived", ended=NOW + 2,
                                     at="ashford"), through=None)
    assert not _brought(B.caravans(_sim(document), day=NOW + 2))


# -- a caravan's cargo ----------------------------------------------------------------------------------------------

def test_a_caravan_takes_its_cargo_at_departure_and_brings_it_to_its_destination_alone() -> None:
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1"))
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 3), through=NOW)
    read = B.caravans(_sim(document), day=NOW + 1)
    assert [type(change) for change in read] == [c.WordCaravansRead]
    assert read[0].taken["caravan:1"]["words"][0]["word"] == "w:1"
    document = _with(document, *read)
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 3, state="arrived", ended=NOW + 3,
                                     at="ashford"), through=None)
    told = B.caravans(_sim(document), day=NOW + 3)
    sent = _brought(told)
    assert len(sent) == 1 and sent[0].transmission["reach"] == {"ashford": NOW + 3}
    assert sent[0].transmission["carrier"] == "caravan:caravan:1"
    document = _with(document, *told)
    assert "caravan:1" not in S.part(_sim(document), S.CARGO)
    row = S.word(_sim(document), "w:1")
    assert Tl.telling(row, "ashford", NOW + 3)["band"] == "near"
    assert not Tl.telling(row, "hills", NOW + 30)  # reaches its destination alone


def test_a_word_told_after_the_departure_is_not_brought() -> None:
    document = _document()
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 3), through=NOW)
    document = _with(document, *B.caravans(_sim(document), day=NOW + 1))
    document = _with(document, _deed(_sim(document), "w:late", day=NOW + 2))
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 3, state="arrived", ended=NOW + 3,
                                     at="ashford"), through=None)
    assert not _brought(B.caravans(_sim(document), day=NOW + 3))


def test_a_caravan_longer_than_sixty_days_still_brings_its_word() -> None:
    """Without the cargo the word would be dropped on the road (Q-425); the cargo keeps it."""
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1"))
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 50, arrives=NOW + 130), through=NOW + 49)
    document = _with(document, *B.caravans(_sim(document), day=NOW + 50))
    for day in (NOW + 80, NOW + 120):  # past the clock, but kept by the cargo
        changes, _ = D.daily(_sim(document), day=day)
        assert not any(isinstance(change, c.WordDropped) and "w:1" in change.word_ids for change in changes)
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 50, arrives=NOW + 130, state="arrived",
                                     ended=NOW + 130, at="ashford"), through=None)
    changes, _ = D.daily(_sim(document), day=NOW + 130)
    assert _brought(changes)
    document = _with(document, *changes)
    # a brought arrival restarts the clock: kept 60 days at its destination, and no longer
    assert B.clock_runs(S.word(_sim(document), "w:1"), NOW + 190)
    assert not B.clock_runs(S.word(_sim(document), "w:1"), NOW + 191)


def test_no_word_is_pinned_for_ever() -> None:
    """A word past its clock at a departure, or with its three brought transmissions used, is taken by no cargo."""
    document = _document()
    document = _with(document, _deed(_sim(document), "w:old"))
    assert not B.candidates(_sim(document), "millbrook", NOW + 61, most=6)
    document = _with(document, _deed(_sim(document), "w:used", day=NOW + 1))
    for index in range(3):
        document = _with(document, c.WordTransmitted(word_id="w:used", transmission={
            "kind": B.KIND, "carrier": f"person:{index}", "origin": "millbrook", "day": NOW + 1, "weight": 1,
            "named": True, "start_band": "near", "reach": {"hills": NOW + 1}, "days": {"hills": 5}}))
    assert "w:used" not in {item["word"] for item in B.candidates(_sim(document), "millbrook", NOW + 2, most=6)}


def test_a_brought_telling_is_never_brought_on() -> None:
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1"))
    document = _with(document, *B.bring(_sim(document), origin="millbrook", destination="ashford", day=NOW,
                                        journey_days=2, carrier="person:npc:carter", most=2))
    assert S.word(_sim(document), "w:1")["transmissions"][-1]["kind"] == B.KIND
    assert not B.candidates(_sim(document), "ashford", NOW, most=6)


def test_nothing_brought_where_the_destination_has_it_as_well() -> None:
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1", weight=2))  # weight 2 reaches Ashford by itself
    assert not B.bring(_sim(document), origin="millbrook", destination="ashford", day=NOW + 2, journey_days=2,
                       carrier="person:npc:carter", most=2)


def test_a_cargo_taken_and_told_in_one_catch_up_reading_is_brought_not_dropped() -> None:
    """The reading runs before the drop and passes it the cargo: no WordTransmitted and WordDropped of one word."""
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1"))
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 50, arrives=NOW + 90, state="arrived",
                                     ended=NOW + 90, at="ashford"), through=NOW + 5)
    changes, _ = D.daily(_sim(document), day=NOW + 100)
    assert _brought(changes)
    assert not any(isinstance(change, c.WordDropped) and "w:1" in change.word_ids for change in changes)
    read = next(change for change in changes if isinstance(change, c.WordCaravansRead))
    assert not read.taken  # never stored
    _with(document, *changes)  # the tick is not refused


def test_a_caravan_come_home_brings_nothing_and_clears_its_cargo() -> None:
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1"))
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 3), through=NOW)
    document = _with(document, *B.caravans(_sim(document), day=NOW + 1))
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 9, state="arrived", ended=NOW + 9,
                                     at="millbrook"), through=None)
    changes = B.caravans(_sim(document), day=NOW + 9)
    assert not _brought(changes) and changes[0].cleared == ["caravan:1"]


def test_a_lost_caravans_word_is_released_on_the_day_it_was_due() -> None:
    document = _document()
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 6), through=NOW)
    document = _with(document, *B.caravans(_sim(document), day=NOW + 1))
    _set_caravans(document, _caravan("caravan:1", departed=NOW + 1, arrives=NOW + 6, state="lost", ended=NOW + 3),
                  through=None)
    changes = B.caravans(_sim(document), day=NOW + 3)
    made = next(change for change in changes if isinstance(change, c.WordMade))
    assert made.word["id"] == "caravan_lost:caravan:1" and made.due[0]["day"] == NOW + 6
    assert "never came" in made.word["text"]
    document = _with(document, *changes)
    _sim(document)["world_economy"] = {"caravans": {}}  # pruned before it was due
    released, _ = D.daily(_sim(document), day=NOW + 6)
    assert any(isinstance(change, c.WordTransmitted) and change.word_id == "caravan_lost:caravan:1"
               for change in released)


# -- people moved and travellers -----------------------------------------------------------------------------------

def test_a_person_moved_brings_two_words_from_where_they_were() -> None:
    document = _document()
    for index in range(3):
        document = _with(document, _deed(_sim(document), f"w:{index}", day=NOW - index))
    sent = B.moved(_sim(document), "npc:carter", "ashford", day=NOW)
    assert [change.word_id for change in sent] == ["w:0", "w:1"]  # the newest first, at most two
    assert all(change.transmission["reach"] == {"ashford": NOW} for change in sent)
    assert not B.moved(_sim(document), "npc:carter", "mill", day=NOW)  # within its own settlement: nothing


def test_what_a_person_or_a_traveller_brings_is_chosen_from_all_that_is_new_there() -> None:
    document = _document()
    for index in range(B.CARGO_MOST):  # the origin's most notable, which the destination and the hero have already
        document = _with(document, _deed(_sim(document), f"big:{index}", 3))
        document = _with(document, c.WordTransmitted(word_id=f"big:{index}", transmission=T.transmission(
            _sim(document), kind="release", origin="ashford", day=NOW, weight=3, named=True, start_band="here")),
            c.WordHeard(word_id=f"big:{index}", band="here", named=True, day=NOW, settlement="millbrook", how="there"))
    document = _with(document, _deed(_sim(document), "small", 1))
    assert [change.word_id for change in B.moved(_sim(document), "npc:carter", "ashford", day=NOW)] == ["small"]
    heard, _ = B.traveller_tells(_sim(document), place="road", toward="millbrook")
    assert [change.word_id for change in heard if isinstance(change, c.WordHeard)] == ["small"]
    # a caravan's cargo is still packed at its departure, before what its destination will have is known
    assert len(B.candidates(_sim(document), "millbrook", NOW, most=B.CARGO_MOST)) == B.CARGO_MOST


def test_a_traveller_tells_the_hero_without_a_transmission() -> None:
    document = _document()
    document = _with(document, _deed(_sim(document), "w:1"))
    heard, lines = B.traveller_tells(_sim(document), place="road", toward="millbrook")
    assert [change.how for change in heard if isinstance(change, c.WordHeard)] == ["traveller"]
    assert lines and not any(isinstance(change, c.WordTransmitted) for change in heard)
    document = _with(document, *heard)
    assert S.heard(_sim(document), "w:1")["how"] == "traveller"


def test_a_traveller_brings_the_hero_no_news_of_what_the_hero_did_by_name() -> None:
    """The Hollowmere playtest: "They bring word: You did a service for the captain (yesterday)", told to the one who did it."""
    def told(**row: object) -> list[str]:
        document = _document()
        made = _deed(_sim(document), "w:mine")
        mine = R.word_row(word_id="w:mine", act="robbed", day=NOW, minute=NOW * DAY, source="seen", actor=S.HERO,
                          place="millbrook", settlement="millbrook")
        document = _with(document, R.made({**mine, **row}, made.word["transmissions"]))
        return B.traveller_tells(_sim(document), place="road", toward="millbrook")[1]

    assert told() == []
    assert told(true=False)  # a lie told of the hero is news to them, and they may deny it
