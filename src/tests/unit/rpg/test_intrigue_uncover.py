"""A covered face before a guard on duty (stealth-and-intrigue.md, section 5): asked to uncover, and what refusing brings."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.intrigue import state as S, uncover
from .test_crime_reach import ALDRIC, TOMAS, _at, _sim
from .test_intrigue_law import LOOK, _hooded, _of


def _asked(doc: dict, applied: list | None = None) -> tuple[dict, list, list[str]]:
    changes, lines = uncover.asked(_sim(doc), applied or [])
    return reduce(doc, changes)[0], changes, lines


def test_a_guard_asks_a_covered_face_to_uncover_and_nobody_else_does() -> None:
    doc, changes, lines = _asked(_hooded(_at(present=(ALDRIC, TOMAS)), who=()))
    [looked] = changes
    assert (looked.npc_id, looked.seen) == (ALDRIC, B.WARY) and "Take that off your face" in lines[0]
    assert S.worn(_sim(doc)) == LOOK
    assert uncover.asked(_sim(_hooded(_at(present=(TOMAS,)), who=())), []) == ([], [])


def test_still_covered_on_a_later_turn_the_guard_sees_who_it_is() -> None:
    doc, _, _ = _asked(_hooded(_at(present=(ALDRIC,)), who=()))
    doc, changes, lines = _asked(doc)
    assert [change.reason for change in _of(changes, c.GuiseDropped)] == ["uncovered"] and "pull it off" in lines[0]
    assert not S.worn(_sim(doc)) and S.looked(_sim(doc), ALDRIC, LOOK)["seen"] == B.KNOWS


def test_uncovering_answers_it_and_a_guard_who_knows_doesnt_ask() -> None:
    doc, _, _ = _asked(_hooded(_at(present=(ALDRIC,)), who=()))
    bare = reduce(doc, [c.GuiseDropped(look=LOOK, reason="taken_off")])[0]
    assert uncover.asked(_sim(bare), []) == ([], [])
    assert uncover.asked(_sim(_hooded(_at(present=(ALDRIC,)), seen=B.KNOWS)), []) == ([], [])


def test_put_on_again_before_the_same_guard_is_asked_again_and_not_pulled_off() -> None:
    doc, _, _ = _asked(_hooded(_at(present=(ALDRIC,)), who=()))
    on = c.GuiseMade(look=LOOK, kind="covered", words="a stranger", items=["hood"], hold="strong", day=1, minute=1)
    _, changes, _ = _asked(doc, [on])
    assert not _of(changes, c.GuiseDropped)
