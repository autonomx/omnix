"""Coming back, step 4 (docs/rpg/design/npc-lives.md, section 8): the settlement left, what changed there among the
people the hero met, only what can be seen, and the card *Since you met*."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules.aspirations import back
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, _apply, _at, _document, _sim

DAY = 1440
GUILD, GROVE = "location:aurelia:wayfarer-guild", "location:aurelia:arrival-grove"
BRINDLE = "npc:brindle-gearwing"


def _standing(document: dict, place: str) -> dict:
    moved = copy.deepcopy(document)
    moved["simulation_state"]["player_state"]["location_id"] = place
    return moved


def _job(npc: str, what: str, since: int, keeper: str = "") -> c.WorkChanged:
    return c.WorkChanged(npc_id=npc, row={"what": what, "where": GUILD, "for": keeper or npc, "hours": [8, 17],
                                          "since": since, "undertaking": "", "replaces": [], "left": []})


def _away(days: int = 20) -> dict:
    """Left the village on day 1 at tick 5, and back on the road ``days`` later; Elyra was met at tick 2."""
    document = _apply(_document(), [c.SettlementLeft(settlement=SQUARE, day=1, minute=DAY, tick=5)])
    return _at(document, (1 + days) * DAY + 600)


def test_leaving_a_settlement_keeps_its_day_minute_and_tick_and_a_walk_within_it_keeps_nothing() -> None:
    there = _at(_standing(_document(), GUILD), 3 * DAY + 60)
    gone = _standing(there, GROVE)
    [left] = back.moved(_sim(there), _sim(gone))[0]
    assert (left.settlement, left.day, left.minute) == (SQUARE, 3, 3 * DAY + 60)
    assert back.moved(_sim(there), _sim(_standing(there, SQUARE))) == ([], [])


def test_back_after_fourteen_days_the_hero_sees_what_changed_among_people_they_met_and_only_that() -> None:
    document = _apply(_away(), [_job(ELARA, "stall", 10), _job(BRINDLE, "hand", 10, keeper=ELARA)])
    changes, lines = back.moved(_sim(document), _sim(_standing(document, GUILD)))
    [seen] = [ch for ch in changes if isinstance(ch, c.ChangesSeen)]
    assert seen.seen == [{"npc_id": ELARA, "what": "own_place", "since": 10}]  # Brindle wasn't met
    assert lines and lines[0].startswith("Since you were last here:") and "stall of their own" in lines[0]
    again = _apply(_standing(document, GUILD), changes)
    assert back.seen_on_return(_sim(again), SQUARE, 21) == []  # seen already
    soon = _apply(_away(days=10), [_job(ELARA, "stall", 5)])
    assert back.moved(_sim(soon), _sim(_standing(soon, GUILD))) == ([], [])  # away under 14 days
    before = _apply(_away(), [_job(ELARA, "stall", 1)])
    assert back.seen_on_return(_sim(before), SQUARE, 21) == []  # it was so when they left


def test_a_place_of_their_own_comes_before_other_work_one_thing_a_person_three_at_most() -> None:
    document = _away()
    met = document["simulation_state"]["hero_knowledge"]["entries"]
    for npc in (BRINDLE, MIRI, "npc:orik-stonewake", "npc:seraphine-valecourt"):
        met[npc] = {"kind": "met", "tick": 3}
    document = _apply(document, [_job(BRINDLE, "hand", 9, keeper=ELARA), _job(MIRI, "stall", 9),
                                 _job("npc:orik-stonewake", "hand", 9, keeper=ELARA), _job(ELARA, "stall", 9),
                                 _job("npc:seraphine-valecourt", "hand", 9, keeper=ELARA)])
    seen = back.seen_on_return(_sim(document), SQUARE, 21)
    assert len(seen) == 3 and [row["what"] for row in seen][:2] == ["own_place", "own_place"]
    assert len({row["npc_id"] for row in seen}) == 3


def test_since_you_met_is_what_the_hero_saw_and_was_told_newest_first() -> None:
    document = _apply(_away(), [_job(ELARA, "stall", 10)])
    changes, _ = back.moved(_sim(document), _sim(_standing(document, GUILD)))
    after = _apply(_standing(document, GUILD), changes)
    [card] = back.since_you_met(_sim(after), ELARA)
    assert card["how"] == "seen" and card["day"] == 10 and "stall" in card["text"]
    assert back.since_you_met(_sim(after), BRINDLE) == []


def test_what_was_seen_names_only_the_world_s_people_three_at_once() -> None:
    with pytest.raises(ChangeRejected):
        _apply(_document(), [c.ChangesSeen(settlement=SQUARE, seen=[{"npc_id": "npc:nobody", "what": "gone"}], day=3)])
    with pytest.raises(ChangeRejected):
        _apply(_document(), [c.ChangesSeen(settlement=SQUARE, seen=[{"npc_id": ELARA, "what": "pupil", "since": n}
                                                                    for n in range(4)], day=3)])


ROAD_TOWN = "location:aurelia:elsewhere"


def _leaves(npc: str, day: int, start: str = SQUARE, to: str = ROAD_TOWN) -> c.HomeMoved:
    return c.HomeMoved(npc_id=npc, settlement=to, from_settlement=start, day=day, cause={})


def _story(npc: str, events: list[dict]) -> c.LifeStoriesKept:
    """A life story of ``npc`` with turning points the hero hasn't heard of."""
    return c.LifeStoriesKept(day=1, open={"id": f"life:{npc}:1", "npc_id": npc, "since": 1, "events": events,
                                          "chapters": [{"n": 1, "day": 1, "told": []}]})


def _event(kind: str, npc: str, how: str, day: int, **more) -> dict:
    return {"id": f"{kind}:{npc}:{how}:{day}", "kind": kind, "how": how, "day": day, "of": npc, "who": [npc], "ids": [],
            "cause": {}, "hero": {}, **more}


def test_somebody_who_moved_away_isnt_there_any_more_and_nobody_says_why() -> None:
    document = _apply(_away(), [_leaves(ELARA, 10), _leaves(BRINDLE, 10)])
    changes, lines = back.moved(_sim(document), _sim(_standing(document, GUILD)))
    [seen] = [ch for ch in changes if isinstance(ch, c.ChangesSeen)]
    assert seen.seen == [{"npc_id": ELARA, "what": "moved", "since": 10}]  # Brindle wasn't met
    assert lines[0].endswith("doesn't live here any more.")
    after = _apply(_standing(document, GUILD), changes)
    assert back.seen_on_return(_sim(after), SQUARE, 21) == []
    [card] = back.since_you_met(_sim(after), ELARA)
    assert "doesn't live in " in card["text"] and "here" not in card["text"]
    home = _apply(document, [_leaves(ELARA, 15, ROAD_TOWN, SQUARE)])
    assert back.seen_on_return(_sim(home), SQUARE, 21) == []  # back again before the hero was


def test_of_two_moves_the_one_from_here_is_shown_where_a_story_kept_it() -> None:
    twice = [_leaves(ELARA, 10), _leaves(ELARA, 12, ROAD_TOWN, "location:aurelia:further")]
    assert back.seen_on_return(_sim(_apply(_away(), twice)), SQUARE, 21) == []  # the game keeps the latest alone
    kept = _story(ELARA, [_event("home", ELARA, "moved", 10, left=SQUARE, to=ROAD_TOWN),
                          _event("home", ELARA, "moved", 12, left=ROAD_TOWN, to="location:aurelia:further")])
    assert back.seen_on_return(_sim(_apply(_away(), [*twice, kept])), SQUARE, 21) == [
        {"npc_id": ELARA, "what": "moved", "since": 10}]


def test_what_the_last_return_had_no_room_for_is_offered_at_the_next() -> None:
    document = _apply(_away(), [_job(ELARA, "stall", 1)])
    assert back.seen_on_return(_sim(document), SQUARE, 21) == []  # it was so before the hero left again
    waits = _apply(document, [_story(ELARA, [_event("work", ELARA, "stall", 1)])])
    assert back.seen_on_return(_sim(waits), SQUARE, 21) == [{"npc_id": ELARA, "what": "own_place", "since": 1}]
    heard = _apply(document, [_story(ELARA, [_event("work", ELARA, "stall", 1, learned={"day": 3, "how": "saw"})])])
    assert back.seen_on_return(_sim(heard), SQUARE, 21) == []
