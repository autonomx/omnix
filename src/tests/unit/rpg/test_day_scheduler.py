"""The world's day scheduler (docs/rpg/design/politics.md, section 10; build step 3): the turn cut at midnights, the
turn-over once a day guarded by ``day_turned``, the causal runtime on a calendar of hours with a high-water mark, and
the equivalence gate: one turn of ``n`` days, midnight to midnight, gives the world that ``n`` one-day turns give."""
from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.causal_turn_runtime import causal_tick
from app.apps.rpg.session.turn.world_tick import clock_minute, world_tick
from app.apps.rpg.session.upgrades.day_scheduler import upgrade_day_scheduler

FIXTURES = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5"
DAY = 24 * 60


def _document(name: str) -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress((FIXTURES / f"{name}.json.gz").read_bytes())))


def _saved(document: dict) -> dict:
    return json.loads(json.dumps(document))


def _lived(document: dict, minutes: int) -> tuple[dict, list]:
    changes, _, _ = world_tick(document, minutes=minutes, turn_key=f"turn:{clock_minute(document)}")
    return reduce(document, changes)[0], changes


def _at_midnight(document: dict) -> dict:
    minute = clock_minute(document)
    return _lived(document, (minute // DAY + 1) * DAY - minute)[0] if minute % DAY else document


def _day_turned(document: dict) -> int:
    return document["runtime_state"]["day_turned"]


@pytest.mark.parametrize(("world", "days"), [("aurelia", 1), ("aurelia", 3), ("aurelia", 10), ("vesper", 3),
                                             ("starter", 3)])
def test_one_turn_of_n_days_equals_n_turns_of_one_day(world: str, days: int) -> None:
    start = _at_midnight(_document(world))
    once, _ = _lived(start, days * DAY)
    stepped = start
    for _ in range(days):
        stepped, _ = _lived(json.loads(json.dumps(stepped)), DAY)  # a save and load between the short turns
    assert _saved(once) == _saved(stepped)  # as stored (a tuple the runtime made in memory is a list once saved)
    assert _day_turned(once) == clock_minute(once) // DAY == clock_minute(start) // DAY + days
    economy = once["simulation_state"].get("world_economy")
    if economy:
        assert economy["last_day"] == _day_turned(once)


def test_the_turn_over_runs_once_at_each_midnight_crossed() -> None:
    start = _at_midnight(_document("aurelia"))
    day = clock_minute(start) // DAY
    half, first = _lived(start, DAY // 2)
    assert not [change for change in first if isinstance(change, c.DayBegan)]  # no midnight crossed
    ending, second = _lived(half, DAY // 2)  # ends exactly on the next midnight: it crosses it
    assert [change.day for change in second if isinstance(change, c.DayBegan)] == [day + 1]
    assert sum(isinstance(change, c.EconomyAdvanced) for change in second) == 1
    _, third = _lived(ending, 60)  # starts on it: the midnight is not crossed again
    assert not [change for change in third if isinstance(change, c.DayBegan)]
    _, long = _lived(start, 3 * DAY)
    days = [change.day for change in long if isinstance(change, c.DayBegan)]
    assert days == [day + 1, day + 2, day + 3]
    assert [(change.from_day, change.to_day) for change in long if isinstance(change, c.EconomyAdvanced)] == [
        (day + 1, day + 1), (day + 2, day + 2), (day + 3, day + 3)]  # one per day, never merged
    assert all(change.reported().holders == {} for change in long if isinstance(change, c.EconomyAdvanced))


def test_day_began_is_refused_out_of_turn() -> None:
    document = _document("aurelia")
    mark = _day_turned(document)
    assert reduce(document, [c.DayBegan(day=mark + 1)])[0]["runtime_state"]["day_turned"] == mark + 1
    for wrong in (mark, mark + 2):
        with pytest.raises(ChangeRejected):
            reduce(document, [c.DayBegan(day=wrong)])


def test_the_upgrade_marks_the_clocks_day_and_hour() -> None:
    document = {"simulation_state": {"environment": {"absolute_minutes": 3 * DAY + 600}},
                "runtime_state": {"causal_applied_turn_keys": ["turn:1", "turn:2"]}}
    upgraded = upgrade_day_scheduler(document)
    assert upgraded["runtime_state"] == {"day_turned": 3, "causal_applied_hour": 3 * 24 + 10}
    assert upgrade_day_scheduler(upgraded) == upgraded  # idempotent


def test_causal_ticks_follow_the_calendar_and_never_repeat_an_hour() -> None:
    start = _at_midnight(_document("aurelia"))
    if not start["simulation_state"].get("causal_world_runtime"):
        pytest.skip("the fixture keeps no causal runtime")
    once, changes = _lived(start, 2 * DAY)
    ticked = [change for change in changes if isinstance(change, c.WorldTicked) and change.runtime]
    marks = [change.runtime["causal_applied_hour"] for change in ticked]
    assert marks == sorted(marks) and len(set(marks)) == len(marks)
    for hour in (marks[-1], marks[0]):  # an hour at or before the mark is never ticked again
        assert causal_tick(once, turn_key="again", turn=0, hour=hour)["applied"] is False
    assert causal_tick(once, turn_key="next", turn=0, hour=marks[-1] + 1)["applied"] is True


def test_a_thirty_day_turn_stays_within_budget() -> None:
    start = _at_midnight(_document("aurelia"))
    began = time.perf_counter()
    _lived(start, 30 * DAY)
    assert time.perf_counter() - began < 60  # the latency gate's first reading: a 30-day jump (Q-375)
