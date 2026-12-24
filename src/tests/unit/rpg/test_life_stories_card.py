"""The cards of the life stories (docs/rpg/design/life-stories.md, sections 2 and 4): the chapters so far, the moves with
their costs, whom the player may follow, and nothing the hero hasn't heard."""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.economy import credit
from app.apps.rpg.rules.life_stories import card, opening, turns, who
from app.apps.rpg.rules.undertakings import giving
from tests.unit.rpg.test_life_stories_record import ALL, OWES, U, _begun, _fails, _heard, _hears, _trouble
from tests.unit.rpg.test_life_stories_turns import _campaign, _chosen, _following, _set, _turn, _written
from tests.unit.rpg.test_undertakings_law import TOMAS, _sim


@pytest.fixture(autouse=True)
def _everybody_reached(monkeypatch) -> None:
    monkeypatch.setattr(who, "reached", lambda simulation: set(ALL))
    monkeypatch.setattr(opening, "may", lambda simulation: set(ALL))
    monkeypatch.setattr(giving, "_here", lambda simulation: set(ALL))
    monkeypatch.setattr(credit, "_present", lambda simulation: sorted(ALL))


def _cards(document: dict) -> dict:
    return card.cards(_sim(document))


def _purse(document: dict, coins: int = 5000) -> dict:
    return _turn(document, c.PurseChanged(delta_copper=coins, reason="found", counterparty="outside"))[0]


def test_nobody_known_of_makes_no_card_and_one_heard_of_can_be_followed() -> None:
    document, _ = _turn(_campaign(), _trouble(), on=1)
    assert _cards(document) == {}
    document, _ = _turn(document, _heard())
    assert _cards(document) == {"stories": [], "can_follow": [TOMAS]}
    assert _cards(_set(document, life_stories="off")) == {}


def test_the_open_one_has_its_chapters_and_says_once_that_it_goes_on_without_them() -> None:
    document = _following()
    [story] = _cards(document)["stories"]
    assert (story["state"], story["life"]["who"]) == ("open", TOMAS) and story["life"]["name"]
    [first] = story["chapters"]
    assert first["writing"] and not first["title"] and not first["text"]
    [first] = _cards(_written(document)[0])["stories"][0]["chapters"]
    assert first["n"] == 1 and first["title"] and first["text"] and "writing" not in first
    assert story["notes"][0] == card.GOES_ON and card.NO_NEWS not in story["notes"]
    document, _ = _turn(document, on=4)
    assert card.NO_NEWS in _cards(document)["stories"][0]["notes"]
    document, _ = _turn(document, _begun(), _hears(on=5), on=5)
    document, _ = _turn(document, _fails(on=8), on=8)
    [story] = _cards(document)["stories"]
    assert [row["n"] for row in story["chapters"]] == [1, 2] and card.GOES_ON not in story["notes"]
    assert _cards(document)["can_follow"] == []


def test_its_moves_name_what_they_cost_and_only_what_the_purse_covers() -> None:
    poor = _cards(_following())["stories"][0]
    document = _purse(_following())
    rich = _cards(document)["stories"][0]
    assert card.PART_OF_IT in rich["notes"]
    assert {move["move"] for move in rich["moves"]} >= {"gift"}
    assert all(move["cost"] and move["label"] and move["trouble_id"] == OWES for move in rich["moves"])
    assert len(poor["moves"]) <= len(rich["moves"])
    move = next(one for one in rich["moves"] if one["move"] == "gift")
    done = giving.move(_sim(document), "gift", trouble_id=move["trouble_id"], target=move["target"],
                       money=move["money"], turn_key="t9")
    assert done.changes and not done.refused


def test_a_plan_is_on_it_only_as_far_as_the_hero_knows_it() -> None:
    document, _ = _turn(_following(), _begun(), on=2)
    assert _cards(document)["stories"][0]["plans"] == []
    document, _ = _turn(document, _hears(on=2))
    [plan] = _cards(document)["stories"][0]["plans"]
    assert plan["id"] == U and plan["title"] and "facts" not in plan
    document, _ = _turn(document, _fails(on=5), on=5)
    assert _cards(document)["stories"][0]["plans"] == []


def test_a_plan_of_theirs_stands_on_it_until_the_hero_learns_that_it_is_for_something_else() -> None:
    document, _ = _turn(_following(), _trouble(of="trouble:other", kind="wants_out", about=""), on=2)
    document, _ = _turn(document, _begun(of="trouble:other"), on=2)
    document, _ = _turn(document, _hears(fact="who", value=TOMAS), on=2)
    assert [plan["id"] for plan in _cards(document)["stories"][0]["plans"]] == [U]
    document, _ = _turn(document, _hears(value="trouble:other"), on=2)
    assert _cards(document)["stories"][0]["plans"] == []


def test_the_record_itself_is_not_sent() -> None:
    document, _ = _turn(_following(), _begun(), on=2)
    document, _ = _turn(document, _fails(on=5), on=5)  # nobody has told them of it
    sent = json.dumps(_cards(document))
    assert U not in sent and OWES not in json.dumps(_cards(_following())["stories"][0]["chapters"])
    for private in ("events", "deeds", "opened", "base", "ids", "troubles", "told"):
        assert f'"{private}"' not in sent


def test_those_put_aside_and_those_over_are_kept_to_read() -> None:
    document = _following()
    left = _chosen(document, turns.stop(_sim(document)))
    shown = _cards(left)
    [aside] = shown["stories"]
    assert aside["state"] == "aside" and len(aside["chapters"]) == 1 and "moves" not in aside
    assert shown["can_follow"] == [TOMAS]
    document, _ = _turn(document, c.TroubleSettled(trouble_id=OWES, how="paid", day=4), on=4)
    document, _ = _turn(document, on=40)
    assert not turns.book_of(_sim(document))[B.OPEN]
    [over] = _cards(document)["stories"]
    assert over["chapters"][0]["writing"]  # its last chapter came with the end, and isn't written yet
    [over] = _cards(_written(document)[0])["stories"]
    assert over["state"] == "over" and len(over["chapters"]) == 1 and over["chapters"][0]["text"]


def test_what_the_hero_did_in_an_earlier_chapter_is_still_looked_back_on_once_it_is_over() -> None:
    document, _ = _turn(_purse(_following()), on=2)
    document, _ = _turn(document, *giving.move(_sim(document), "gift", trouble_id=OWES, target=TOMAS, turn_key="t1",
                                               money="5 copper").changes, _begun(), _hears(on=2), on=2)
    document, _ = _turn(document, _fails(on=4), on=4)
    before = _cards(document)["stories"][0]["chapters"]
    assert len(before) == 2
    document, _ = _turn(document, *giving.move(_sim(document), "gift", trouble_id=OWES, target=TOMAS, turn_key="t2",
                                               money="all of it").changes, on=8)
    document, _ = _turn(document, on=11)
    book = turns.book_of(_sim(document))
    assert book[B.OVER][-1]["sides"] == ["for"]


def test_the_player_view_carries_them_and_nothing_when_there_is_none() -> None:
    document = _following()
    view = player_session_view(document)
    assert view["life_stories"]["stories"][0]["life"]["who"] == TOMAS
    assert '"deeds"' not in json.dumps(view["life_stories"])
    assert "life_stories" not in (view.get("simulation_state") or {})
    assert "life_stories" not in player_session_view(_campaign())


def test_one_that_made_room_is_there_to_read_with_what_came_last() -> None:
    document = _following()
    book = turns.book_of(_sim(document))
    row = {**book[B.OPEN], "closed": True, "end": "room", "day": 3, "last": {**book[B.OPEN]["chapters"][0], "n": 2, "end": "room"}}
    row.pop("chapters")
    document = _turn(document, c.LifeStoriesKept(day=3, open={}, over=[row]))[0]
    [over] = _cards(document)["stories"]
    assert over["state"] == "over" and over["chapters"][0]["writing"] and TOMAS in _cards(document)["can_follow"]
    document, lines = _written(document)
    assert _cards(document)["stories"][0]["chapters"][0]["text"]
    assert len(lines) == 1 and "new chapter" in lines[0]  # it is not the last: they can be followed again
