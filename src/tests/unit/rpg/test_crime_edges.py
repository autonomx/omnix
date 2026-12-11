"""Crime and law at its edges (docs/rpg/design/crime-and-law.md): an act recorded once a tick however many see to it, a
settled case kept while its act is live, a strongbox robbed again after its things went back, no report with no one
to sell to, map travel and the cells, a shop shut by the time the road gets there, posts sharing one purse, the
watch standing among those the tick moved, and the law book's bookkeeping."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import law as L, places as P, reach, record as R, steal, strongbox, trespass
from app.apps.rpg.rules.crime.tick import law_tick

from .test_crime_places import HOME, ORIK, SMITHY, SQUARE, TOWN, _at, _key, _of, _person, _sim


def _incidents(changes) -> list[str]:
    return [change.incident_id for change in _of(changes, c.IncidentKnown)]


def test_a_killing_seen_now_and_reported_later_is_known_once_in_its_tick() -> None:
    doc = _at(SQUARE, hour=10)
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="killing", place_id=SQUARE, victim_id="npc:nobody",
                         day=0, minute=10 * 60, outcome="done",
                         decisions=[{"npc_id": ORIK, "decision": "report_later", "due": 11 * 60}])
    there, _ = reduce(doc, [act])
    ticked, _ = law_tick(_sim(there), before=10 * 60, after=12 * 60, turn=4)
    assert _incidents(ticked).count(R.incident_of("act:3:0")) <= 1
    reduce(there, ticked)  # the reducer refuses an incident known twice


def test_a_whole_household_coming_home_on_the_hero_records_the_trespass_once() -> None:
    doc = _at(HOME, hour=18.5)
    world = doc["simulation_state"]["world_model"]
    for n in (2, 3):
        npc = f"npc:orik{n}"
        world["npcs"][npc] = _person(npc, f"Orik{n}", HOME)
        world["routines"].append({"npc_id": npc, "goals": [], "schedule": [
            {"from_hour": 0, "to_hour": 7, "location_id": HOME, "activity": "asleep", "state": "asleep"},
            {"from_hour": 7, "to_hour": 19, "location_id": SQUARE, "activity": "hauling", "state": "awake"},
            {"from_hour": 19, "to_hour": 24, "location_id": HOME, "activity": "at supper", "state": "awake"}]})
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="trespass", place_id=HOME, victim_id=ORIK, day=0,
                         minute=18 * 60)
    there, _ = reduce(doc, [act, c.VisitChanged(visit={"place_id": HOME, "act_id": "act:3:0", "manner": "open",
                                                       "band": "", "warned": False})])
    came, _ = trespass.staying(_sim(there), before=18 * 60 + 50, after=19 * 60 + 10, turn=4)
    assert len(_incidents(came)) <= 1 and len(_of(came, c.OffenceIdentified)) <= 1
    reduce(there, came)


def test_a_week_turning_keeps_a_settled_case_whose_act_is_still_live() -> None:
    doc = _at(SQUARE, hour=20)
    doc["simulation_state"]["environment"]["absolute_minutes"] = 6 * 1440 + 20 * 60
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ORIK, day=6,
                         minute=6 * 1440 + 20 * 60, outcome="done", value=10,
                         decisions=[{"npc_id": "npc:mira", "decision": "report_later", "due": 7 * 1440 + 8 * 60},
                                    {"npc_id": "npc:aldric", "decision": "arrest", "due": 6 * 1440 + 20 * 60}])
    doc, _ = reduce(doc, [act, *R.reported(_sim(doc), act.model_dump())])
    doc, _ = reduce(doc, [c.OffenceSettled(law_id=TOWN, incident_ids=[R.incident_of("act:3:0")], how="paid")])
    turned, _ = law_tick(_sim(doc), before=6 * 1440 + 20 * 60, after=7 * 1440 + 60, turn=5)
    doc, _ = reduce(doc, turned)
    doc["simulation_state"]["environment"]["absolute_minutes"] = 7 * 1440 + 60
    later, _ = law_tick(_sim(doc), before=7 * 1440 + 60, after=7 * 1440 + 9 * 60, turn=6)  # Mira's report falls due
    doc, _ = reduce(doc, later)
    assert L.open_offences(_sim(doc), TOWN) == []  # paid once is paid: the late report does not reopen it


def test_a_strongbox_whose_things_went_back_can_be_robbed_again() -> None:
    doc = _at(SMITHY, hour=22)
    box = P.strongbox_id(SMITHY)
    doc, _ = reduce(doc, [c.LockOpened(target_id=box, until=23 * 60)])
    _, robbed = _key(lambda k: steal.steal(_sim(doc), box, turn_key=k),
                     lambda got: any(isinstance(change, c.ItemAdded) for change in got.changes))
    doc, _ = reduce(doc, robbed.changes)
    doc, _ = reduce(doc, R.settle_property(_sim(doc)))
    assert strongbox.haul(_sim(doc), SMITHY)  # back in the box, as things a theft can add again
    steal.steal(_sim(doc), box, turn_key="99")  # no crash on the returned rows


def test_no_one_here_to_sell_to_reports_nothing() -> None:
    from app.apps.rpg.rules.economy.trade import sell

    from .test_crime_goods import RING, _stolen

    doc = _stolen(_at(SQUARE), known=True)
    outcome = sell(_sim(doc), RING)
    assert outcome is not None and outcome.refused
    assert not _of(outcome.changes, c.OffenceIdentified)


def test_map_travel_is_refused_in_the_cells() -> None:
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.session.turn.run import _map_travel_turn

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,))))
    went = fight(_sim(doc), action="go_quietly", turn_key="t-quiet")
    doc, _ = reduce(doc, went.changes)
    refused = _map_travel_turn(None, doc, {"location_id": "location:market-road:rusty-flagon"})
    assert refused["status_code"] == 409 and "cells" in refused["detail"]


def test_going_quietly_where_the_law_has_no_cells_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.crime import cells

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,))))
    monkeypatch.setattr(cells, "jail", lambda *args, **kwargs: ([], []))
    went = fight(_sim(doc), action="go_quietly", turn_key="t-quiet")
    assert went is not None and went.changes == [] and "no cells" in went.lines[0]


def test_a_shop_shut_by_the_time_the_road_gets_there_asks_first() -> None:
    sim = _sim(_at(SQUARE, hour=17.9))
    assert trespass.entry(sim, SMITHY) is None  # open now
    shut = trespass.entry(sim, SMITHY, arrives=18 * 60 + 10)
    assert shut is not None and "locked by the time you get there" in shut.lines[0]
    assert trespass.entry(sim, SMITHY, arrives=17 * 60 + 58) is None  # still open when the hero gets there


def test_the_posts_take_from_one_purse() -> None:
    doc = _at(SQUARE)
    incident = "inc:test:smuggling:0"
    sim = _sim(doc)
    doc, _ = reduce(doc, [R.known(TOWN, incident, "smuggling", place_id=SQUARE, day=0, value=30),
                          *R.identify(sim, law_id=TOWN, incident_id=incident, kind="smuggling", how="witness",
                                      value=30)])
    offences = L.open_offences(_sim(doc), TOWN)
    taken, paid, _ = R.collect(_sim(doc), TOWN, offences, place_id=SQUARE, goods=False, purse_left=0)
    assert paid == 0 and not _of(taken, c.FinePaid)


def test_the_watch_arriving_stands_among_those_the_tick_brought() -> None:
    from .test_crime_reach import ALDRIC, TOMAS
    from .test_crime_reach import _at as _at_minute

    doc = _at_minute(SQUARE, present=())
    doc, _ = reduce(doc, [c.WatchAlerted(alert_id="alert:t:0", law_id=TOWN, place_id=SQUARE, incident_id="",
                                         npc_ids=[ALDRIC], arrives_at=15 * 60 + 5)])
    came = [c.PresenceChanged(location_id=SQUARE, present_npc_ids=[TOMAS])]
    arrived, _ = reach.alerts_due(_sim(doc), after=15 * 60 + 10, pending=came)
    standing = _of(arrived, c.PresenceChanged)[0].present_npc_ids
    assert TOMAS in standing and ALDRIC in standing


def test_bounties_posted_the_same_day_under_two_laws_keep_both_counts() -> None:
    other = "faction:faction:market-road:quarry-guild"
    section: dict = {}
    for law in (TOWN, other, TOWN):
        section = LB.bounty_posted({**section, LB.BOUNTIES: {}}, c.BountyPosted(
            law_id=law, bounty_id=f"bounty:{law}:0:1", amount=200, from_account="treasury", day=0, incident_ids=[]))
    assert section[LB.SEQ] == {f"{other}:0": 1, f"{TOWN}:0": 2}
