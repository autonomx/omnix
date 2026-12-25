"""The signs of creatures on the move, and how a creature's year is told (docs/rpg/design/living-nature.md, 3.5, 3.6;
scenario 5)."""
from __future__ import annotations

import copy
from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ambient_talk_topics as topics, ecology
from app.apps.rpg.rules.nature import ranges, signs
from tests.unit.rpg.test_nature_ranges import _on, _passage, DAY, ELK, SUMMER, WINTER
from tests.unit.rpg.test_enemy_habitats import _sim, WOLF

GOOSE = {**WOLF, "definition_id": "creature:goose", "name": "Goose", "regions": ["region:vale"], "habitats": {},
         "grounds": [{"seasons": ["winter"], "regions": ["region:north"]}]}


def _met(document: dict[str, Any], creature: str) -> dict[str, Any]:
    _sim(document).setdefault("ecology", {}).setdefault("bestiary", {})[creature] = {"met": 1}
    return document


def _went(document: dict[str, Any], place: str) -> dict[str, Any]:
    """The same game with the hero at another place."""
    after = copy.deepcopy(document)
    _sim(after)["location_id"] = _sim(after)["player_state"]["location_id"] = place
    return after


def _setting_out(creature: dict) -> int:
    return _passage(_sim(_on(0, creature)), creature, WINTER).sets_out


def _signs(day: int, creature: dict, *, met: bool = False, start: str = "loc:waste",
           to: str = "loc:wood") -> tuple[list, list[str]]:
    before = _on(day, creature, here=start)
    if met:
        _met(before, creature["definition_id"])
    return signs.on_arriving(_sim(before), _sim(_went(before, to)))


def test_coming_into_a_region_shows_one_on_the_move_by_name_only_where_it_is_known() -> None:
    day = _setting_out(ELK)
    changes, (line,) = _signs(day, ELK, met=True)
    assert line.startswith("The Elk is on the move toward the fields") and changes == [
        c.NatureSignTold(region_id="region:vale", day=day)]
    _changes, (line,) = _signs(day, ELK)
    assert "Elk" not in line and "tracks" in line and "toward the fields" in line


def test_its_going_shows_for_ten_days_and_nothing_does_out_of_season() -> None:
    gone = _setting_out(ELK) + ranges.PASSAGE_DAYS
    _changes, (line,) = _signs(gone + signs.SHOWN_AFTER - 1, ELK, met=True)
    assert line.startswith("The Elk has left these parts")
    for day in (gone + signs.SHOWN_AFTER, _setting_out(ELK) - 1, SUMMER + 5):
        assert _signs(day, ELK, met=True) == ([], [])


def test_a_sign_is_shown_once_a_day_and_only_on_coming_into_the_region() -> None:
    day = _setting_out(ELK)
    assert _signs(day, ELK, met=True, start="loc:meadow") == ([], [])  # the same region
    before = _met(_on(day, ELK, here="loc:waste"), ELK["definition_id"])
    told, _ = reduce(before, [c.NatureSignTold(region_id="region:vale", day=day)])
    assert signs.on_arriving(_sim(told), _sim(_went(told, "loc:wood"))) == ([], [])
    told, _ = reduce(before, [c.NatureSignTold(region_id="region:vale", day=day - 1)])
    assert signs.on_arriving(_sim(told), _sim(_went(told, "loc:wood")))[1]


def test_a_region_is_named_only_to_one_who_knows_a_place_there() -> None:
    day = _setting_out(GOOSE)
    _changes, (line,) = _signs(day, GOOSE, met=True, to="loc:meadow")
    assert line == "The Goose is on the move, as it is at this time of year."
    knows = _sim(_met(_on(day, GOOSE), GOOSE["definition_id"]))
    knows["visited_locations"] = ["loc:waste"]
    assert signs.goings(knows, "region:vale")[0].toward == "North"


def test_whereabouts_tells_a_met_creatures_year() -> None:
    summer = _on(SUMMER + 30, ELK)
    assert "winter" not in ecology.whereabouts(_sim(summer), ELK) and "winter" not in ecology.year_said(_sim(summer), WOLF)
    met = _sim(_met(summer, ELK["definition_id"]))
    assert "; in winter, to the fields" in ecology.whereabouts(met, ELK)
    assert ecology.year_said(met, ELK).endswith(" now; in winter, the fields")
    winter = _sim(_met(_on(WINTER + 30, ELK), ELK["definition_id"]))
    assert ecology.whereabouts(winter, ELK).startswith("It keeps to the fields; the rest of the year, to ")


def test_people_talk_of_it_while_it_goes() -> None:
    day = _setting_out(ELK)
    minute = day * DAY + 600
    assert topics.small_statement(_sim(_on(day, ELK)), "creatures", "loc:wood", minute) == "the Elk is on the move toward the fields"
    assert topics.small_statement(_sim(_on(SUMMER, ELK)), "creatures", "loc:wood", minute) == ""
