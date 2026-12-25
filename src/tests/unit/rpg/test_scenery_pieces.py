"""A world's scenery is words from closed lists (docs/rpg/design/opening-screen.md, 2.4)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.places.scenery import GROUNDS
from app.apps.rpg.rules.places.scenery_pieces import MAX_PLACES, PIECES, checked_scenery, parts_of, pieces_for


def test_an_unknown_piece_is_the_plain_one_and_costs_the_rest_nothing():
    choice, findings = checked_scenery({"grounds": [
        {"ground": "hills", "skyline": "volcano lair", "trees": "pine", "colour": "teal"}]}, [])
    assert choice["grounds"] == {"hills": {"trees": "pine", "colour": "teal"}}
    assert findings == ["hills: skyline 'volcano lair' is drawn plain"]


def test_a_part_a_ground_has_no_use_for_is_left_out():
    choice, findings = checked_scenery({"grounds": [{"ground": "street", "roofs": "slate", "trees": "palm"},
                                                    {"ground": "room", "skyline": "peaks"}, {"ground": "moon"}]}, [])
    assert choice["grounds"] == {"street": {"roofs": "slate"}}
    assert len(findings) == 3


def test_only_the_worlds_own_places_have_pieces_of_their_own_and_not_too_many():
    places = [f"loc:{number}" for number in range(MAX_PLACES + 2)]
    choice, _ = checked_scenery({"places": [{"place_id": place, "skyline": "keep"} for place in ("loc:other", *places)]}, places)
    assert list(choice["places"]) == places[:MAX_PLACES]


def test_a_place_has_its_own_pieces_in_place_of_its_grounds():
    choice, _ = checked_scenery({"grounds": [{"ground": "hills", "trees": "pine", "skyline": "peaks"}],
                                 "places": [{"place_id": "loc:tor", "landmark": "stones", "roofs": "tile"}]}, ["loc:tor"])
    assert pieces_for(choice, "hills") == {"skyline": "peaks", "trees": "pine"}
    assert pieces_for(choice, "hills", "loc:elsewhere") == {"skyline": "peaks", "trees": "pine"}
    assert pieces_for(choice, "hills", "loc:tor") == {"landmark": "stones"}  # hills have no roofs


@pytest.mark.parametrize("choice", [None, {}, {"version": 2, "grounds": {"hills": {"trees": "pine"}}}, {"version": 1},
                                    {"version": 1, "grounds": {"hills": "pine"}, "places": []}, "pine"])
def test_no_choice_or_one_that_cannot_be_read_is_plain(choice):
    assert pieces_for(choice, "hills", "loc:tor") == {}


@pytest.mark.parametrize("answer", [{}, {"grounds": None, "places": "no"}, {"grounds": [None, 3, {"trees": "pine"}]}])
def test_an_answer_that_says_nothing_is_a_choice_of_the_plain_pieces(answer):
    choice, _ = checked_scenery(answer, [])
    assert choice == {"version": 1, "grounds": {}, "places": {}}


def test_the_plain_words_are_in_every_list_and_the_grounds_are_the_scenes_own():
    assert all(words[0] == "plain" for words in PIECES.values())
    assert parts_of("room") == parts_of("underground") == ()
    assert all(parts_of(ground) for ground in GROUNDS if ground not in ("room", "underground"))
    assert parts_of("street", "cyber") == () != parts_of("hills", "cyber")
