"""Following somebody (stealth-and-intrigue.md, section 11), on the crime tests' town."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.intrigue import following, hiding
from app.apps.rpg.session.turn.hidden import PLAIN_SIGHT
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from .test_crime_places import FLAGON, ORIK, SQUARE, _of, _sim
from .test_intrigue_hiding import there

ELARA, TOMAS = "npc:elara", "npc:tomas"


def after(doc: dict[str, Any], npc: str, wanted: Any):
    """A leg whose turn comes out as ``wanted``: the rolls go by the turn's count."""
    for count in range(1, 120):
        tried = reduce(doc, [c.TurnCounted(turn_count=count)])[0]
        got = resolve_turn(PlannedAction(mechanic="stealth", target_id=f"follow:{npc}", reason="follow"), tried, "")
        assert got is not None
        done = reduce(tried, got.changes)[0]
        if wanted(got, _sim(done)):
            return got, _sim(done)
    raise AssertionError("no such leg")


def test_whoever_goes_nowhere_soon_and_whoever_is_not_here_cannot_be_followed() -> None:
    sim = _sim(there(SQUARE, 10))
    assert following.follow(sim, ELARA, turn_key="t").refused  # six hours yet at the square
    assert following.follow(sim, "npc:nobody", turn_key="t").refused
    assert following.sets_out(_sim(there(SQUARE, 18.5)), ELARA) == (FLAGON, 30)


def test_a_leg_done_well_arrives_with_them_and_hidden() -> None:
    doc = there(SQUARE, 18.5)
    got, sim = after(doc, ELARA, lambda one, now: bool(_of(one.changes, c.HeroHid)))
    assert sim["location_id"] == FLAGON and hiding.concealed(sim).place_id == FLAGON
    assert got.minutes >= 30 and not _of(got.changes, c.RegardChanged)
    assert len(_of(got.changes, c.TurnCounted)) == 1


def test_a_leg_at_a_cost_arrives_in_plain_sight() -> None:
    got, sim = after(there(SQUARE, 18.5), ELARA, lambda one, now: any("in plain sight" in line for line in one.lines))
    assert sim["location_id"] == FLAGON and hiding.concealed(sim) is None and PLAIN_SIGHT not in got.lines


def test_one_who_notices_stays_and_trusts_the_hero_less() -> None:
    got, sim = after(there(SQUARE, 18.5), ELARA, lambda one, now: any("thinks better" in line for line in one.lines))
    [regard] = _of(got.changes, c.RegardChanged)
    assert (regard.npc_id, regard.delta, regard.reason) == (ELARA, following.FOLLOWED_TRUST, "followed")
    assert sim["location_id"] == SQUARE and got.minutes < 30


def test_at_a_door_the_hero_may_not_pass_they_learn_which_and_stay() -> None:
    got, sim = after(there(SQUARE, 18.5), ORIK, lambda one, now: any("where you may not go" in line for line in one.lines))
    assert sim["location_id"] == SQUARE and any("Orik's House" in line for line in got.lines)
    assert not _of(got.changes, c.ActCommitted)


def test_where_nothing_hides_one_the_follower_stands_in_plain_sight(monkeypatch) -> None:
    """Scenario 15: nobody knows they were followed, and the hero is told how they stand."""
    from app.apps.rpg.rules.crime import notice

    monkeypatch.setattr(notice, "cover", lambda *args, **more: 0)
    got, sim = after(there(SQUARE, 18.5), ELARA, lambda one, now: PLAIN_SIGHT in one.lines)
    assert sim["location_id"] == FLAGON and hiding.concealed(sim) is None and not _of(got.changes, c.RegardChanged)


def test_caution_a_crowd_and_company_count() -> None:
    sim = _sim(there(SQUARE, 18.5))
    base = following.difficulty(sim, ELARA)
    assert base in {11, 13, 15}
    assert L.now(sim) == int(18.5 * 60)
