"""Grades and renown (guilds-and-fixers.md, section 5).

A ``certified`` ladder stores the hero's grade: renown passing a higher floor offers a promotion, taken at a keeper
(after its test where the grade has one); renown falling below the grade's floor demotes at once, however far. A
``reputed`` ladder reads the grade from renown, both ways, and its renown fades a little after two idle weeks.
Workers' grades are always read from renown. All integer arithmetic; halves round down.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import broker_book as B
from app.apps.rpg.foundation.state.changes import GradeChanged, PromotionOffered, PromotionWithdrawn, StateChange
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W

TEST_RETRY_DAYS = 3
FADE_IDLE_DAYS = 14
FADE_EVERY_DAYS = 7
CAN_HOLD_MOST = 4


def floors(row: Mapping[str, Any]) -> list[int]:
    return [int(grade.get("renown") or 0) for grade in W.grades(row)]


def index_of(row: Mapping[str, Any], grade_id: str) -> int:
    return next((index for index, grade in enumerate(W.grades(row)) if grade.get("id") == grade_id), -1)


def grade_id(row: Mapping[str, Any], index: int) -> str:
    grades = W.grades(row)
    return _s(grades[max(0, min(index, len(grades) - 1))].get("id")) if grades else ""


def label(row: Mapping[str, Any], index: int) -> str:
    grades = W.grades(row)
    return _s(grades[max(0, min(index, len(grades) - 1))].get("label")) if grades else ""


def graded(row: Mapping[str, Any], index: int, said: str) -> str:
    """A grade after the broker's own word for one: "rank: F", "street cred: known". A label that begins with the word
    says it once ("You register with the Adventurers' Guild: rank rank F.", a playtest)."""
    word, named = W.word(row, "grade"), label(row, index)
    alone = named[len(word):].strip() if word and named.casefold().startswith(f"{word.casefold()} ") else named
    return f"{said.format(word)} {alone}"


def read_index(row: Mapping[str, Any], renown: int) -> int:
    """The highest grade whose floor ``renown`` reaches."""
    reached = [index for index, floor in enumerate(floors(row)) if renown >= floor]
    return reached[-1] if reached else 0


def ceiling(row: Mapping[str, Any]) -> int:
    """Renown's most: the top grade's floor plus the width of the step below it."""
    values = floors(row)
    if len(values) < 2:
        return values[0] if values else 0
    return values[-1] + (values[-1] - values[-2])


def base(index: int) -> int:
    """A completed job's renown at a grade: 2 at the first, one more a grade."""
    return 2 + max(0, index)


def completed_renown(job_index: int, hero_index_when_taken: int) -> int:
    """A job above the hero's grade when taken earns half again (``base * 3 // 2``)."""
    amount = base(job_index)
    return amount * 3 // 2 if job_index > hero_index_when_taken else amount


def failed_renown(job_index: int) -> int:
    return -2 * base(job_index)


def level_index(row: Mapping[str, Any], level: int) -> int:
    """A job's grade from its level: the highest grade whose ``level`` is at or below it."""
    reached = [index for index, grade in enumerate(W.grades(row)) if int(grade.get("level") or 1) <= level]
    return reached[-1] if reached else 0


def hero_index(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """The hero's grade at a broker (-1 when not a member): stored on a certified ladder, read on a reputed one."""
    broker_id = _s(row.get("id"))
    if not S.is_member(simulation, broker_id):
        return -1
    if W.certified(row):
        found = index_of(row, _s(S.record(simulation, broker_id).get(B.GRADE)))
        return max(0, found)
    return read_index(row, S.renown(simulation, broker_id))


def worker_index(row: Mapping[str, Any], worker: Mapping[str, Any]) -> int:
    value = worker.get(B.RENOWN)
    return read_index(row, int(value) if isinstance(value, int) else 0)


def can_hold(index: int) -> int:
    """How many jobs the hero may hold through a broker: 1 at the first grade, one more every two grades, at most 4."""
    return min(CAN_HOLD_MOST, 1 + max(0, index) // 2)


def may_take(simulation: Mapping[str, Any], row: Mapping[str, Any], job_index: int) -> bool:
    """A member takes jobs at their grade and below, and one above; a non-member only open jobs (the lowest)."""
    index = hero_index(simulation, row)
    if index < 0:
        return row.get("open_jobs") is not False and job_index == 0
    return job_index <= index + 1


def words(row: Mapping[str, Any], renown: int, index: int) -> str:
    """Renown to the next grade in words, never the numbers (section 17): "close to E", "well short of E"."""
    values = floors(row)
    if index + 1 >= len(values):
        return f"at the top, {label(row, index)}"
    step = max(1, values[index + 1] - values[index])
    gone = (renown - values[index]) * 4 // step
    near = label(row, index + 1)
    return ("close to " if gone >= 3 else "halfway to " if gone >= 2 else "on the way to " if gone >= 1
            else "far from ") + near


def after(simulation: Mapping[str, Any], row: Mapping[str, Any], renown_after: int, *,
          index_before: int | None = None) -> list[StateChange]:
    """A certified ladder's answer to the hero's renown now (section 5): a fall to the highest grade it reaches (one
    change, however far), an offered promotion it no longer reaches withdrawn, a promotion offered for the next grade
    when it passes that grade's floor. A reputed ladder stores nothing."""
    broker_id = _s(row.get("id"))
    if not W.certified(row) or not S.is_member(simulation, broker_id):
        return []
    current = hero_index(simulation, row) if index_before is None else index_before
    reached = read_index(row, renown_after)
    record = S.record(simulation, broker_id)
    offered = _d(record.get(B.PROMOTION))
    out: list[StateChange] = []
    if reached < current:
        out.append(GradeChanged(broker_id=broker_id, grade=grade_id(row, reached), why="fell"))
        if offered:
            out.append(PromotionWithdrawn(broker_id=broker_id))
        return out
    if offered and index_of(row, _s(offered.get("grade"))) > reached:
        out.append(PromotionWithdrawn(broker_id=broker_id))
        offered = {}
    if reached > current and not offered:
        upper = W.grades(row)[current + 1]
        passed = _d(_d(record.get(B.TESTS)).get(_s(upper.get("id")))).get("passed") is True
        out.append(PromotionOffered(broker_id=broker_id, grade=_s(upper.get("id")),
                                    test=upper.get("test") is True and not passed))
    return out


def promotion_ready(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """The grade an offered promotion would give now ("" when none can be taken): offered, its test passed."""
    offered = _d(S.record(simulation, _s(row.get("id"))).get(B.PROMOTION))
    return _s(offered.get("grade")) if offered and offered.get("passed") is True else ""


def test_due(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> str:
    """The grade whose test the hero may take now ("" for none): an offered promotion's untested grade, unless a
    failed try is less than three days old (section 5)."""
    offered = _d(S.record(simulation, _s(row.get("id"))).get(B.PROMOTION))
    if not offered or offered.get("passed") is True:
        return ""
    grade = _s(offered.get("grade"))
    tried = _d(_d(S.record(simulation, _s(row.get("id"))).get(B.TESTS)).get(grade))
    if tried and tried.get("passed") is False and day < int(tried.get("day") or 0) + TEST_RETRY_DAYS:
        return ""
    return grade


def faded(row: Mapping[str, Any], record: Mapping[str, Any], day: int) -> int | None:
    """A reputed ladder's renown after idle weeks (Q-317): -1 a week after two weeks without a job, never below the
    grade's floor by fading alone; None when it doesn't fade today."""
    if W.certified(row) or record.get(B.MEMBER) is not True:
        return None
    renown = int(record.get(B.RENOWN) or 0)
    worked = record.get(B.WORKED_AT)
    since = int(worked) if isinstance(worked, int) else int(record.get(B.JOINED_AT) or 0)
    last = record.get(B.FADED_AT)
    if day - since < FADE_IDLE_DAYS or (isinstance(last, int) and day - last < FADE_EVERY_DAYS):
        return None
    floor = floors(row)[read_index(row, renown)]
    return renown - 1 if renown - 1 >= floor else None


def member_at(simulation: Mapping[str, Any], broker_id: str, grade: str = "") -> bool:
    """The ``member`` quest condition (section 14): a member of the broker, at ``grade`` or above when it names one."""
    row = W.broker(simulation, broker_id)
    if not row or not S.is_member(simulation, broker_id):
        return False
    return not grade or hero_index(simulation, row) >= index_of(row, grade)


__all__ = ["CAN_HOLD_MOST", "member_at", "TEST_RETRY_DAYS", "after", "base", "can_hold", "ceiling", "completed_renown",
           "failed_renown", "faded", "floors", "grade_id", "hero_index", "index_of", "label", "level_index",
           "may_take", "promotion_ready", "read_index", "test_due", "worker_index", "words"]
