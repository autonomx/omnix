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
from app.apps.rpg.rules import whose_place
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
    from tests.support.rpg_fights import fight
    from app.apps.rpg.session.turn.asked import Asked
    from app.apps.rpg.session.turn.map_travel import map_travel

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,))))
    went = fight(_sim(doc), action="go_quietly", turn_key="t-quiet")
    doc, _ = reduce(doc, went.changes)
    refused = map_travel(Asked(doc, {"location_id": "location:market-road:rusty-flagon"})).answer()
    assert refused["status_code"] == 409 and "cells" in refused["detail"]


def test_going_quietly_where_the_law_has_no_cells_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support.rpg_fights import fight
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
    assert shut.lines[0].endswith("or wait: it opens at 07:00.")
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


# -- review round 2 ---------------------------------------------------------------------------------------------------


def _ring_identified() -> dict:
    from .test_crime_goods import ACT, _stolen
    from .test_crime_reach import ALDRIC
    from .test_crime_reach import _at as _at_minute

    doc = _stolen(_at_minute(SQUARE, present=(ALDRIC,)), known=True)
    doc, _ = reduce(doc, R.identify(_sim(doc), law_id=TOWN, incident_id=R.incident_of(ACT), kind="theft",
                                    how="witness", value=40))
    return doc


def test_paying_at_a_post_returns_the_stolen_thing_first_and_pays_only_the_base() -> None:
    from app.apps.rpg.rules.crime import dealings
    from app.apps.rpg.rules.interactions.items import inventory_items

    from .test_crime_goods import ACT, RING

    doc = _ring_identified()  # 180 owed: 100 base and 80 for the ring; the hero carries 100
    dealt = dealings.deal(_sim(doc), "law:pay", turn_key="9")
    assert not dealt.refused and _of(dealt.changes, c.ItemsReturned)
    doc, _ = reduce(doc, dealt.changes)
    case = L.cases(_sim(doc), TOWN)[R.incident_of(ACT)]
    assert case["status"] == "paid" and case["fine"]["remitted"] == 80 and case["fine"]["paid"] == 100
    assert not any(row.get("item_id") == RING for row in inventory_items(_sim(doc)))


def test_turning_yourself_in_with_the_thing_remits_its_value_part() -> None:
    from app.apps.rpg.rules.crime import dealings

    from .test_crime_goods import _stolen
    from .test_crime_reach import ALDRIC
    from .test_crime_reach import _at as _at_minute

    doc = _stolen(_at_minute(SQUARE, present=(ALDRIC,)))
    dealt = dealings.deal(_sim(doc), "law:confess", turn_key="9")
    assert [change.coins for change in _of(dealt.changes, c.FineRemitted)] == [80]
    combat = next(change.combat_state for change in dealt.changes if isinstance(change, c.CombatAdvanced))
    assert combat["toll"] == 100


def test_restitution_from_a_strongbox_remits_by_worth_not_by_count() -> None:
    from .test_crime_places import HILDE

    doc = _at(SMITHY, hour=22)
    act_id, hammer = "act:7:0", "item:iron-hammer!act:7:0"
    act = c.ActCommitted(act_id=act_id, law_id=TOWN, kind="theft", place_id=SMITHY, victim_id=HILDE, value=240,
                         outcome="done", taken=[
                             {"item_id": "coin", "quantity": 200, "source": "strongbox", "target": SMITHY,
                              "place_id": SMITHY, "value": 200},
                             {"item_id": hammer, "quantity": 1, "source": "strongbox", "target": SMITHY,
                              "place_id": SMITHY, "name": "Iron Hammer", "value": 40}])
    doc, _ = reduce(doc, [act, c.ItemAdded(item_id=hammer, name="Iron Hammer", fields={
        "stolen_from": SMITHY, "stolen_owner": HILDE, "act_id": act_id})])
    doc, _ = reduce(doc, R.reported(_sim(doc), act.model_dump()))
    back = R.settle_property(_sim(doc), law_id=TOWN)
    assert [change.coins for change in _of(back, c.FineRemitted)] == [80]  # the hammer's 40, twice; the coin owed
    doc, _ = reduce(doc, back)
    kept = strongbox.haul(_sim(doc), SMITHY)["items"][-1]
    assert kept["value"] == 40 and kept["returned"]
    doc["simulation_state"]["environment"]["absolute_minutes"] += 7 * 1440  # the next week's roll keeps it
    rolled = strongbox.filled(_sim(doc), SMITHY)
    assert any(row.get("returned") for row in _of(rolled, c.StrongboxRolled)[0].items)


def test_talking_the_watch_down_halves_the_fine_and_the_arrest_stands() -> None:
    from tests.support.rpg_fights import fight

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute
    from .test_crime_reach import _key as _key_t

    doc = _arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,)), kind="trespass", value=0))
    owed = L.legal_status(_sim(doc), TOWN).fine_due
    _sim(doc)["combat_state"]["participants"]["ally:wolf"] = {
        "actor_id": "ally:wolf", "name": "Wolf", "side": "ally", "status": "active", "hp": 9, "max_hp": 9, "summoned_by": "player"}
    _, turn = _key_t(lambda k: fight(_sim(doc), action="parley", turn_key=k),
                     lambda got: got is not None and not got.refused and _of(got.changes, c.FineRemitted))
    doc, _ = reduce(doc, turn.changes)
    combat = _sim(doc)["combat_state"]
    assert combat["active"] is True and combat["warned"] and combat["toll"] == owed - owed // 2
    wolf = combat["participants"]["ally:wolf"]  # the fight isn't over: whoever the hero called stays (fight-tactics.md, 12)
    assert (wolf["side"], wolf["status"]) == ("ally", "active")
    again = fight(_sim(doc), action="parley", turn_key="again")
    assert again is not None and again.refused and "warning" in again.lines[0]


def test_a_household_coming_home_together_warns_once_and_calls_no_one() -> None:
    doc = _at(HOME, hour=18.5)
    world = doc["simulation_state"]["world_model"]
    world["npcs"]["npc:orik2"] = _person("npc:orik2", "Orik2", HOME)
    world["routines"].append({**next(row for row in world["routines"] if row["npc_id"] == ORIK), "npc_id": "npc:orik2"})
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="trespass", place_id=HOME, victim_id=ORIK, day=0,
                         minute=18 * 60)
    doc, _ = reduce(doc, [act, c.VisitChanged(visit={"place_id": HOME, "act_id": "act:3:0", "manner": "open",
                                                     "band": "", "warned": False})])
    came, _ = trespass.staying(_sim(doc), before=18 * 60 + 50, after=19 * 60 + 10, turn=4)
    assert [change.decision for change in _of(came, c.ActNoticed)] == ["warn", "warn"]
    assert not _of(came, c.WatchAlerted) and not _of(came, c.OffenceIdentified)


def test_two_alerts_arriving_in_one_tick_both_stand_there() -> None:
    from .test_crime_reach import ALDRIC, TOMAS
    from .test_crime_reach import _at as _at_minute

    doc = _at_minute(SQUARE, present=())
    doc, _ = reduce(doc, [c.WatchAlerted(alert_id=f"alert:t:{n}", law_id=TOWN, place_id=SQUARE, incident_id=f"i{n}",
                                         npc_ids=[npc], arrives_at=15 * 60 + 5) for n, npc in ((1, ALDRIC), (2, TOMAS))])
    arrived, _ = reach.alerts_due(_sim(doc), after=15 * 60 + 10)
    assert set(_of(arrived, c.PresenceChanged)[-1].present_npc_ids) == {ALDRIC, TOMAS}


def test_an_anonymous_case_goes_cold_with_its_act() -> None:
    from app.apps.rpg.rules.crime.tick import compacted

    doc = _at(SQUARE, hour=10)
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ORIK, value=10,
                         outcome="done", taken=[{"item_id": "coin", "quantity": 10, "source": "pocket",
                                                 "target": ORIK, "place_id": SQUARE}])
    doc, _ = reduce(doc, [act, R.known(TOWN, R.incident_of("act:3:0"), "theft", act_id="act:3:0", how="discovered",
                                       place_id=SQUARE, victim_id=ORIK, value=10, day=0)])
    doc["simulation_state"]["environment"]["absolute_minutes"] = 7 * 1440
    swept = compacted(_sim(doc))
    assert [change.how for change in _of(swept, c.OffenceSettled)] == ["cold"]
    doc, _ = reduce(doc, swept)
    assert not L.state(_sim(doc)).get(LB.ACTS) and not L.cases(_sim(doc), TOWN)
    assert L.state(_sim(doc))[LB.HISTORY][TOWN]["summaries"][-1]["status"] == "cold"


def test_a_tick_crossing_two_weeks_recovers_two_weeks_of_standing() -> None:
    from app.apps.rpg.rules.crime.tick import recovered

    doc = _at(SQUARE)
    doc, _ = reduce(doc, [c.StandingLost(group_id="faction:market-road:town-council", delta=5)])
    two = recovered(_sim(doc), weeks=2)
    assert [change.delta for change in _of(two, c.StandingRecovered)] == [2]


# -- review round 3 ---------------------------------------------------------------------------------------------------


def _ring_owed_later(*others: str) -> tuple[dict, int]:
    """Orik's ring stolen at the square, Orik (and ``others``) to report it in two hours, and a trespass fine owed."""
    from .test_crime_reach import _wanted

    doc = _at(SQUARE, hour=10, present=("npc:aldric",))
    now = L.now(_sim(doc))
    ring = "item:silver-ring!ring"
    act = c.ActCommitted(act_id="act:test:ring", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ORIK,
                         value=40, outcome="done",
                         taken=[{"item_id": ring, "source": "floor", "place_id": SQUARE, "value": 40}],
                         decisions=[{"npc_id": npc, "decision": "report_later", "due": now + 120}
                                    for npc in (ORIK, *others)])
    doc, _ = reduce(doc, [act, c.ItemAdded(item_id=ring, name="Silver Ring", fields={
        "stolen_from": SQUARE, "stolen_owner": ORIK, "act_id": "act:test:ring", "value": 40})])
    doc = _wanted(doc, kind="trespass", value=0)
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=2000, reason="test", counterparty="mint:test")])
    return doc, now


def test_the_law_returning_a_thing_it_did_not_know_of_sets_the_owners_report_aside() -> None:
    from app.apps.rpg.rules.crime import dealings

    doc, now = _ring_owed_later()
    dealt = dealings.deal(_sim(doc), "law:pay", turn_key="p1")
    assert _of(dealt.changes, c.ItemsReturned) and _of(dealt.changes, c.DecisionSetAside)
    doc, _ = reduce(doc, dealt.changes)
    ticked, _ = law_tick(_sim(doc), before=now, after=now + 200)
    doc, _ = reduce(doc, ticked)
    assert L.cases(_sim(doc), TOWN)[R.incident_of("act:test:ring")]["status"] == "returned"  # Orik's set aside
    assert L.legal_status(_sim(doc), TOWN).fine_due == 0


def test_the_law_returning_a_thing_another_will_still_report_leaves_only_the_base() -> None:
    from app.apps.rpg.rules.crime import dealings

    doc, now = _ring_owed_later("npc:mira")
    doc, _ = reduce(doc, dealings.deal(_sim(doc), "law:pay", turn_key="p1").changes)
    ticked, _ = law_tick(_sim(doc), before=now, after=now + 200)
    doc, _ = reduce(doc, ticked)
    fine = L.cases(_sim(doc), TOWN)[R.incident_of("act:test:ring")]["fine"]
    assert fine["assessed"] - fine["remitted"] == fine["base"]  # its value part remitted: never returned and paid


def test_there_is_no_slipping_past_an_arrest() -> None:
    from tests.support.rpg_fights import fight

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,))))
    for key in ("1", "2", "3"):
        tried = fight(_sim(doc), action="sneak", turn_key=key)
        assert tried is not None and tried.refused and "no slipping past" in tried.lines[0]


def test_a_line_that_is_no_move_of_an_arrest_is_told_the_laws_ways() -> None:
    from app.apps.rpg.rules.combat.ways_out import busy_said

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    simulation = _sim(_arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,)))))
    combat = simulation["combat_state"]
    said = busy_said({**combat, "payable": True, "talkable": True})
    assert "pay what you owe, go quietly, talk it down, strike" in said and "slip past" not in said
    assert "pay" not in busy_said({**combat, "payable": False})
    # and what it comes to: asked "what must I pay?", it named no sum (the Hollowmere playtest)
    assert "pay what you owe (1 silver, 2 copper), " in busy_said({**combat, "payable": True, "toll": 12}, simulation)
    assert "talk it down" not in busy_said({**combat, "talkable": True, "warned": True})
    assert "go quietly" in busy_said({**combat, "hunters": "hunt:1"})


def test_the_people_at_the_cells_do_not_arrive_when_the_hero_is_brought_there() -> None:
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolvers import outcome_lines
    from app.apps.rpg.session.turn.world_tick import world_tick

    from .test_crime_places import FLAGON
    from .test_crime_reach import _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _wanted(_at_minute(FLAGON), value=30)
    doc, _ = reduce(doc, cells.jail(_sim(doc), TOWN, went_quietly=True)[0])
    assert _sim(doc)["present_npc_state"]["present_npc_ids"]  # the square has its people
    _, _, seen = world_tick(doc, minutes=1, turn_key="t")
    assert not [line for line in seen if "arrives" in line]
    # A look from the cell tells the sentence left, and no path to take.
    looked = " ".join(outcome_lines(PlannedAction(mechanic="look"), doc))
    assert f"{cells.left_to_serve(_sim(doc)) // 60} hours are still to serve" in looked and "Paths lead" not in looked
    there = _sim(doc)["present_npc_state"]["present_npc_ids"][0]
    close = " ".join(outcome_lines(PlannedAction(mechanic="look", target_id=there), doc))
    assert "You look closely at" in close and "hours are still to serve" in close


def test_two_of_the_same_thing_from_a_strongbox_remit_and_keep_their_whole_worth() -> None:
    from .test_crime_places import HILDE

    doc = _at(SMITHY, hour=22)
    act_id, hammer = "act:1:0", "item:iron-hammer!act:1:0"
    row = {"item_id": hammer, "quantity": 1, "source": "strongbox", "target": SMITHY, "place_id": SMITHY,
           "name": "Iron Hammer", "value": 20}
    act = c.ActCommitted(act_id=act_id, law_id=TOWN, kind="theft", place_id=SMITHY, victim_id=HILDE, value=40,
                         outcome="done", taken=[row, dict(row)])
    doc, _ = reduce(doc, [act, *(c.ItemAdded(item_id=hammer, name="Iron Hammer", fields={
        "stolen_from": SMITHY, "stolen_owner": HILDE, "act_id": act_id}) for _ in range(2))])
    doc, _ = reduce(doc, R.reported(_sim(doc), act.model_dump()))
    back = R.settle_property(_sim(doc), law_id=TOWN)
    assert sum(change.coins for change in _of(back, c.FineRemitted)) == 80
    doc, _ = reduce(doc, back)
    assert strongbox.haul(_sim(doc), SMITHY)["items"][-1]["value"] == 40


def test_two_returns_to_one_offer_put_both_back_on_its_stock() -> None:
    from .test_crime_places import HAMMER, HILDE

    doc = _at(SMITHY, hour=10)
    offer = f"{HILDE}:hammer"
    doc["simulation_state"]["world_model"]["offers"][HILDE][0].update(stock=3, restock_per_day=0)
    changes: list = [c.StockTaken(offer_id=offer, remaining=1, day=0)]  # two hammers taken from its three
    for n in (1, 2):
        stolen = f"{HAMMER}!act:{n}:0"
        changes += [c.ActCommitted(act_id=f"act:{n}:0", law_id=TOWN, kind="theft", place_id=SMITHY,
                                   victim_id=HILDE, value=20, outcome="done",
                                   taken=[{"item_id": stolen, "quantity": 1, "source": "offer", "target": offer,
                                           "place_id": SMITHY}]),
                    c.ItemAdded(item_id=stolen, name="Iron Hammer", fields={
                        "stolen_from": SMITHY, "stolen_owner": HILDE, "act_id": f"act:{n}:0"})]
    doc, _ = reduce(doc, changes)
    back = R.settle_property(_sim(doc), law_id=TOWN)
    assert [change.remaining for change in _of(back, c.StockTaken)] == [2, 3]


def test_a_case_closed_returned_is_not_confessed() -> None:
    from app.apps.rpg.rules.crime import dealings

    doc = _at(SQUARE)
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ORIK, value=10,
                         outcome="done")
    doc, _ = reduce(doc, [act, R.known(TOWN, R.incident_of("act:3:0"), "theft", act_id="act:3:0",
                                       how="discovered", place_id=SQUARE, victim_id=ORIK, value=10, day=0)])
    assert dealings.unconfessed(_sim(doc), TOWN)
    doc, _ = reduce(doc, [c.OffenceSettled(law_id=TOWN, incident_ids=[R.incident_of("act:3:0")], how="returned")])
    assert dealings.unconfessed(_sim(doc), TOWN) == []


# -- review round 4 ---------------------------------------------------------------------------------------------------


def test_a_thing_given_back_before_the_law_knows_is_neither_found_missing_nor_confessed() -> None:
    from app.apps.rpg.rules.crime import dealings
    from app.apps.rpg.rules.interactions.items import inventory_items

    from .test_crime_goods import ACT, RING, _stolen

    doc = _stolen(_at(SQUARE, hour=10))  # unseen: nobody decided anything
    ring = next(row for row in inventory_items(_sim(doc)) if row.get("item_id") == RING)
    back = R.given_back(_sim(doc), {**ring, "qty": 1}, ORIK)
    assert back is not None and [change.how for change in _of(back, c.OffenceSettled)] == ["returned"]
    doc, _ = reduce(doc, back)
    now = L.now(_sim(doc))
    found, _ = law_tick(_sim(doc), before=now, after=now + 48 * 60)
    assert not _of(found, c.IncidentKnown)
    assert dealings.unconfessed(_sim(doc), TOWN) == [] and R.incident_of(ACT) in L.cases(_sim(doc), TOWN)


def test_giving_back_part_of_a_theft_keeps_the_owners_report() -> None:
    from app.apps.rpg.rules.interactions.items import inventory_items

    doc = _at(SQUARE, hour=10)
    now = L.now(_sim(doc))
    rows = [{"item_id": f"item:{name}!act:2:0", "source": "floor", "place_id": SQUARE, "value": 20}
            for name in ("ring", "comb")]
    act = c.ActCommitted(act_id="act:2:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ORIK, value=40,
                         outcome="done", taken=rows,
                         decisions=[{"npc_id": ORIK, "decision": "report_later", "due": now + 120}])
    doc, _ = reduce(doc, [act, *(c.ItemAdded(item_id=row["item_id"], name="Thing", fields={
        "stolen_from": SQUARE, "stolen_owner": ORIK, "act_id": "act:2:0"}) for row in rows)])
    ring = next(row for row in inventory_items(_sim(doc)) if row.get("item_id") == rows[0]["item_id"])
    back = R.given_back(_sim(doc), {**ring, "qty": 1}, ORIK)
    assert not _of(back, c.DecisionSetAside) and not _of(back, c.OffenceSettled)
    assert [change.coins for change in _of(back, c.FineRemitted)] == [40]  # the ring's half of the value part


def test_goods_that_fetch_less_than_the_fines_do_not_pay_them() -> None:
    from app.apps.rpg.rules.economy.markets import economy_of
    from app.apps.rpg.rules.economy.trade import purse
    from app.apps.rpg.rules.crime import arrest

    from .test_crime_reach import _at as _at_minute

    haven, law = "location:market-road:frost-haven", "faction:faction:market-road:northern-watch"
    doc = _at_minute(haven)
    incident = "inc:test:assault"
    doc, _ = reduce(doc, [R.known(law, incident, "assault", place_id=haven, day=0),
                          *R.identify(_sim(doc), law_id=law, incident_id=incident, kind="assault", how="witness")])
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=-purse(_sim(doc)), reason="test", counterparty="sink:test")])
    due = L.legal_status(_sim(doc), law).fine_due
    base = economy_of(_sim(doc)["world_model"])["goods"]["goods:food"]["base"]
    doc, _ = reduce(doc, [c.ItemAdded(item_id="goods:food", name="Food", quantity=-(-due // base),
                                      definition_id="goods:food", gear={"kind": "goods"})])
    assert not arrest.can_pay(_sim(doc), law, due)  # worth it at base, not at the market's bid


def test_an_arrest_for_an_assault_offers_no_talk_and_does_not_name_one() -> None:
    from app.apps.rpg.rules.combat.exchange_lines import describe_combat_exchange
    from app.apps.rpg.session.turn.fight_cards import fight_cards

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,)), kind="assault", value=0))
    combat = _sim(doc)["combat_state"]
    assert combat["talkable"] is False
    said = " ".join(describe_combat_exchange({"reason": "combat_confronted", "combat_state": combat}))
    assert "go quietly" in said and "talk" not in said and "slip" not in said
    labels = [card.label for card in fight_cards(doc)]
    assert "Talk it down" not in labels and "Slip past" not in labels
    quietly = next(card for card in fight_cards(doc) if card.label == "Go quietly")
    assert quietly.command == "I go quietly." and quietly.action["target_id"] == "law:go_quietly"
    combat["blooded"] = True
    assert "Go quietly" in [card.label for card in fight_cards(doc)]  # at any point, blows or none


def test_before_one_of_the_watch_the_fines_and_turning_oneself_in_are_cards() -> None:
    from app.apps.rpg.session.turn.stealth_cards import law_cards

    from .test_crime_reach import ALDRIC, _wanted
    from .test_crime_reach import _at as _at_minute

    clear = _at_minute(SQUARE, present=(ALDRIC,))
    assert not law_cards(_sim(clear), held=False)
    doc, _ = reduce(_wanted(clear), [c.PurseChanged(delta_copper=5000, reason="test", counterparty="faucet:test")])
    cards = {card.label: card for card in law_cards(_sim(doc), held=False)}
    assert cards["Pay your fines"].command == "I pay my fines."
    assert cards["Turn yourself in"].command == "I turn myself in."


# -- review round 5 ---------------------------------------------------------------------------------------------------


def _ring_and_comb() -> tuple[dict, list[str]]:
    """A ring and a comb taken from Orik (20 each), Orik to report it in two hours."""
    doc = _at(SQUARE, hour=10)
    now = L.now(_sim(doc))
    ids = [f"item:{name}!act:2:0" for name in ("ring", "comb")]
    act = c.ActCommitted(act_id="act:2:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ORIK, value=40,
                         outcome="done", taken=[{"item_id": item, "source": "floor", "place_id": SQUARE, "value": 20}
                                                for item in ids],
                         decisions=[{"npc_id": ORIK, "decision": "report_later", "due": now + 120}])
    doc, _ = reduce(doc, [act, *(c.ItemAdded(item_id=item, name="Thing", fields={
        "stolen_from": SQUARE, "stolen_owner": ORIK, "act_id": "act:2:0"}) for item in ids)])
    return doc, ids


def _give(doc: dict, item_id: str) -> list:
    from app.apps.rpg.rules.interactions.items import inventory_items

    row = next(row for row in inventory_items(_sim(doc)) if row.get("item_id") == item_id)
    return R.given_back(_sim(doc), {**row, "qty": 1}, ORIK) or []


def test_a_thing_sold_keeps_the_theft_from_being_whole_when_the_rest_goes_back() -> None:
    doc, (ring, comb) = _ring_and_comb()
    doc, _ = reduce(doc, [c.ItemRemoved(item_id=comb, quantity=1)])  # the comb sold, dropped or given away
    back = _give(doc, ring)
    assert not _of(back, c.OffenceSettled) and not _of(back, c.DecisionSetAside)
    doc, _ = reduce(doc, back)
    law = R.settle_property(_sim(doc), law_id=TOWN)
    assert law == []  # nothing left to hand over, and nothing set aside


def test_a_theft_given_back_in_two_returns_is_whole_on_the_second() -> None:
    doc, (ring, comb) = _ring_and_comb()
    first = _give(doc, ring)
    assert not _of(first, c.DecisionSetAside)
    doc, _ = reduce(doc, first)
    assert L.state(_sim(doc))[LB.ACTS]["act:2:0"]["returned"] == {ring: 1}
    second = _give(doc, comb)
    assert [change.how for change in _of(second, c.OffenceSettled)] == ["returned"] and _of(second, c.DecisionSetAside)
    reduce(doc, second)


def test_an_arrest_reads_the_live_record_for_its_cards() -> None:
    from app.apps.rpg.session.turn.fight_cards import fight_cards

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _arrested(_wanted(_at_minute(SQUARE, present=(ALDRIC,))))
    assert "Talk it down" in [card.label for card in fight_cards(doc)]
    doc = _wanted(doc, kind="assault", value=0, n=1)  # a report carried out mid-arrest: past talking now
    labels = [card.label for card in fight_cards(doc)]
    assert "Talk it down" not in labels
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=-copper(doc), reason="test", counterparty="sink:test")])
    assert not any(label.startswith("Pay the fine") for label in [card.label for card in fight_cards(doc)])


def copper(doc: dict) -> int:
    from app.apps.rpg.rules.economy.trade import purse

    return purse(_sim(doc))


def test_an_arrest_names_pay_only_when_the_hero_can_pay() -> None:
    from app.apps.rpg.rules.combat.exchange_lines import describe_combat_exchange

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _wanted(_at_minute(SQUARE, present=(ALDRIC,)))
    poor, _ = reduce(doc, [c.PurseChanged(delta_copper=-copper(doc), reason="test", counterparty="sink:test")])
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=2000, reason="test", counterparty="mint:test")])
    for case, named in ((doc, True), (poor, False)):
        combat = _sim(_arrested(case))["combat_state"]
        said = " ".join(describe_combat_exchange({"reason": "combat_confronted", "combat_state": combat}))
        assert ("pay," in said) is named and "go quietly" in said


# -- review round 6 ---------------------------------------------------------------------------------------------------


def _escaped() -> dict:
    """Jailed by the town for a theft, then slipped out unseen: the hero's things left in the evidence chest."""
    from app.apps.rpg.rules.crime import cells

    from .test_crime_reach import ALDRIC, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _wanted(_at_minute(SQUARE, present=(ALDRIC,)))
    jailed, _ = cells.jail(_sim(doc), TOWN, went_quietly=True)
    doc, _ = reduce(doc, jailed)
    _, out = _key(lambda key: cells.escape(_sim(doc), "sneak", turn_key=key),
                  lambda got: not got.refused and not _of(got.changes, c.Jailed))
    doc, _ = reduce(doc, out.changes)
    return doc


def test_paying_off_an_escape_gives_back_the_evidence_chest() -> None:
    from app.apps.rpg.rules.crime import dealings

    doc = _escaped()
    assert L.state(_sim(doc))[LB.HELD] and all(row[LB.HELD_BY] == TOWN for row in L.state(_sim(doc))[LB.HELD])
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=100000, reason="test", counterparty="mint:test")])
    assert "law:reclaim" not in dict(dealings.choices(_sim(doc)))  # still wanted: the chest stays
    paid = dealings.deal(_sim(doc), "law:pay", turn_key="pay")
    assert not paid.refused and _of(paid.changes, c.HeldReturned)
    doc, _ = reduce(doc, paid.changes)
    assert not L.state(_sim(doc)).get(LB.HELD)
    from app.apps.rpg.rules.interactions.items import inventory_items

    assert not any(LB.HELD_BY in row for row in inventory_items(_sim(doc)))  # back in the pack unmarked


def test_a_cleared_record_lets_the_hero_reclaim_the_chest_at_the_post() -> None:
    from app.apps.rpg.rules.crime import dealings

    doc = _escaped()
    open_ids = [row["incident_id"] for row in L.open_offences(_sim(doc), TOWN)]
    doc, _ = reduce(doc, [c.OffenceSettled(law_id=TOWN, incident_ids=open_ids, how="paid")])
    assert dict(dealings.choices(_sim(doc)))["law:reclaim"] == "Reclaim your things"
    got = dealings.deal(_sim(doc), "law:reclaim", turn_key="r")
    assert _of(got.changes, c.HeldReturned)
    doc, _ = reduce(doc, got.changes)
    assert "law:reclaim" not in dict(dealings.choices(_sim(doc)))


def test_an_escape_is_not_undone_by_the_guard_on_duty_next_turn() -> None:
    doc = _escaped()
    assert reach.law_first(_sim(doc), turn_key="next") is None


def test_a_failed_escape_leaves_only_waiting_on_offer_that_day() -> None:
    from app.apps.rpg.rules.crime import cells, dealings

    from .test_crime_reach import ALDRIC, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _wanted(_at_minute(SQUARE, present=(ALDRIC,)))
    jailed, _ = cells.jail(_sim(doc), TOWN, went_quietly=True)
    doc, _ = reduce(doc, jailed)
    assert {"law:pick_lock", "law:slip_out"} <= set(dict(dealings.choices(_sim(doc))))
    _, out = _key(lambda key: cells.escape(_sim(doc), "sneak", turn_key=key),
                  lambda got: not got.refused and bool(_of(got.changes, c.Jailed)))
    doc, _ = reduce(doc, out.changes)
    offered = set(dict(dealings.choices(_sim(doc))))
    assert "law:wait_day" in offered and not offered & {"law:pick_lock", "law:slip_out"}
    from app.apps.rpg.rules.party.deeds import deeds_in

    assert "went_quietly" not in {deed.kind for deed in deeds_in(_sim(doc), out.changes)}  # the stay, not a new one


def test_a_hostile_watch_cannot_be_talked_down() -> None:
    from app.apps.rpg.rules.crime import arrest

    from .test_crime_reach import ALDRIC, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _wanted(_at_minute(SQUARE, present=(ALDRIC,)))
    assert arrest.talkable(_sim(doc), TOWN)
    doc, _ = reduce(doc, [c.StandingChanged(group_id=L.group_of(TOWN), delta=-90, source="test")])
    assert arrest.hostile(_sim(doc), TOWN) and not arrest.talkable(_sim(doc), TOWN)


def test_beaten_by_the_watch_is_sentenced_with_the_fights_own_charges(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.combat import aftermath
    from app.apps.rpg.rules.crime import cells

    seen: list = []
    monkeypatch.setattr(cells, "jail", lambda simulation, law_id, **kwargs: (seen.append(kwargs), ([], []))[1])
    charge = c.OffenceIdentified(law_id=TOWN, incident_id="inc:resist", assessed=50, how="witness")
    combat = {"law": TOWN, "participants": {"player": {"actor_id": "player", "hp": 0, "max_hp": 20}}}
    aftermath.taken_in(_sim(_at(SQUARE)), combat, {}, [charge])
    assert seen and seen[0]["pending"] == (charge,)


def test_a_wanted_person_who_dies_on_the_way_is_not_handed_over_alive() -> None:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import wanted as W

    from .test_crime_bounties import OUTLAW, _beaten, _outlaw
    from .test_crime_bounties import _at as _at_hour

    from app.apps.rpg.rules.crime import dealings

    doc = _beaten(_outlaw(_at_hour(SQUARE), alive_only=False))
    doc, _ = reduce(doc, dealings.deal(_sim(doc), f"law:take_in:{OUTLAW}", turn_key="1").changes)
    assert W.deliverable(_sim(doc)) == OUTLAW
    _sim(doc)["world_model"]["npcs"][OUTLAW]["dead"] = True  # died of their wounds on the road
    assert W.deliverable(_sim(doc)) == "" and W.claimable(_sim(doc)) == [OUTLAW]
    assert routines.whereabouts(_sim(doc), L.now(_sim(doc)))[OUTLAW].location_id == ""


def test_a_thing_put_down_in_an_unowned_building_stays_the_heros() -> None:
    from app.apps.rpg.rules.interactions.items import drop_item

    haven = "location:market-road:frost-haven"
    doc = _at(haven)
    doc, _ = reduce(doc, [c.ItemAdded(item_id="item:cup", name="Cup", fields={})])
    assert whose_place.building(_sim(doc)["world_model"], haven) and not whose_place.owner_of(_sim(doc)["world_model"], haven)
    dropped = _of(drop_item(_sim(doc), "item:cup").changes, c.ItemDropped)
    assert dropped[0].owner == "hero"
    outside = _at(SQUARE)
    outside, _ = reduce(outside, [c.ItemAdded(item_id="item:cup", name="Cup", fields={})])
    assert _of(drop_item(_sim(outside), "item:cup").changes, c.ItemDropped)[0].owner == ""


def test_giving_back_a_theft_no_member_saw_is_no_party_deed() -> None:
    from app.apps.rpg.rules.party.deeds import deeds_in

    doc, (ring, _) = _ring_and_comb()  # an act with no companions on it
    back = [change for change in _give(doc, ring) if isinstance(change, c.ItemsReturned)]
    assert back and "returned" not in {deed.kind for deed in deeds_in(_sim(doc), back)}


# -- review round 7 ---------------------------------------------------------------------------------------------------


def test_another_laws_stay_keeps_the_escaped_from_laws_chest() -> None:
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.interactions.items import inventory_items

    watch_post = "location:market-road:northern-watch"
    other = "faction:faction:market-road:northern-watch"
    doc = _escaped()
    town_kept = len(L.state(_sim(doc))[LB.HELD])
    doc, _ = reduce(doc, [c.LocationChanged(location_id=watch_post, location_name="Watch"),
                          c.PresenceChanged(location_id=watch_post, present_npc_ids=()),
                          c.ItemAdded(item_id="item:rope", name="Rope", fields={})])
    incident = "inc:watch:trespass:1"
    doc, _ = reduce(doc, [R.known(other, incident, "trespass", place_id=watch_post, day=L.today(_sim(doc))),
                          *R.identify(_sim(doc), law_id=other, incident_id=incident, kind="trespass", how="caught")])
    jailed, _ = cells.jail(_sim(doc), other, went_quietly=True)
    doc, _ = reduce(doc, jailed)
    assert {row[LB.HELD_BY] for row in L.state(_sim(doc))[LB.HELD]} == {TOWN, other}
    out, _ = cells.released(_sim(doc))
    doc, _ = reduce(doc, out)
    chest = L.state(_sim(doc))[LB.HELD]
    assert len(chest) == town_kept and {row[LB.HELD_BY] for row in chest} == {TOWN}  # the town's stay put
    assert [row.get("item_id") for row in inventory_items(_sim(doc))] == ["item:rope"]  # the watch's came back


def test_a_watch_bribe_is_offered_only_when_the_purse_holds_its_price() -> None:
    from app.apps.rpg.rules.crime import dealings

    from .test_crime_reach import ALDRIC, _arrested, _wanted
    from .test_crime_reach import _at as _at_minute

    doc = _wanted(_at_minute(SQUARE, present=(ALDRIC,)))
    doc["simulation_state"]["world_model"]["watch"][0]["corrupt"] = True
    doc = _arrested(doc)
    assert "law:bribe" in dict(dealings.choices(_sim(doc)))
    broke, _ = reduce(doc, [c.PurseChanged(delta_copper=-copper(doc), reason="test", counterparty="sink:test")])
    assert "law:bribe" not in dict(dealings.choices(_sim(broke)))


def test_a_wanted_person_who_died_on_the_way_frees_the_hero_to_take_in_another() -> None:
    import copy

    from app.apps.rpg.rules.crime import dealings, wanted as W

    from .test_crime_bounties import OUTLAW, _beaten, _outlaw
    from .test_crime_bounties import _at as _at_hour

    doc = _beaten(_outlaw(_at_hour(SQUARE), alive_only=True))
    doc, _ = reduce(doc, dealings.deal(_sim(doc), f"law:take_in:{OUTLAW}", turn_key="1").changes)
    world = _sim(doc)["world_model"]
    world["npcs"][OUTLAW]["dead"] = True  # killed on the road: alive only, so nothing to hand over or claim
    second = "npc:outlaw2"
    world["npcs"][second] = {**copy.deepcopy(world["npcs"][OUTLAW]), "id": second, "name": "Rusk", "dead": False}
    doc, _ = reduce(doc, [c.PresenceChanged(location_id=SQUARE, present_npc_ids=(second,))])
    doc["simulation_state"]["combat_state"] = {
        "active": False, "ended_reason": "enemy_side_defeated", "encounter_id": "combat:t2",
        "participants": {second: {"npc_id": second, "side": "enemy", "kind": "person", "hp": 0, "status": "yielded"}}}
    assert W.takeable(_sim(doc)) == [second]
    taken = dealings.deal(_sim(doc), f"law:take_in:{second}", turn_key="2")
    doc, _ = reduce(doc, taken.changes)
    assert W.escort(_sim(doc))["npc_id"] == second


# -- review round 8 ---------------------------------------------------------------------------------------------------


def test_paying_off_the_record_at_an_arrest_gives_back_the_evidence_chest() -> None:
    from tests.support.rpg_fights import fight

    from .test_crime_reach import ALDRIC

    doc = _escaped()
    doc["simulation_state"]["environment"]["absolute_minutes"] += 1440  # the next day, back in the square
    doc, _ = reduce(doc, [c.LocationChanged(location_id=SQUARE, location_name="Square"),
                          c.PresenceChanged(location_id=SQUARE, present_npc_ids=(ALDRIC,)),
                          c.PurseChanged(delta_copper=100000, reason="test", counterparty="mint:test")])
    stopped = reach.law_first(_sim(doc), turn_key="stop")
    assert stopped is not None
    doc, _ = reduce(doc, stopped[0])
    doc["simulation_state"]["player_state"]["skills"] = {"reflexes": {"name": "Reflexes", "role": "defense", "level": 1, "xp": 0}}
    turn = fight(_sim(doc), action="pay", turn_key="pay")
    assert not turn.refused and _of(turn.changes, c.HeldReturned)
    # nor is a fine paid a turn on guard: it trained the hero's defence (the Hollowmere playtest)
    assert not _of(turn.changes, c.SkillProgressed) and "practice" not in " ".join(turn.lines)
    doc, _ = reduce(doc, turn.changes)
    assert not L.open_offences(_sim(doc), TOWN) and not L.state(_sim(doc)).get(LB.HELD)


def test_restitution_does_not_reach_into_another_laws_chest() -> None:
    from app.apps.rpg.rules.crime import cells

    from .test_crime_goods import ACT, _stolen
    from .test_crime_reach import ALDRIC
    from .test_crime_reach import _at as _at_minute

    watch_post = "location:market-road:northern-watch"
    other = "faction:faction:market-road:northern-watch"
    doc = _stolen(_at_minute(SQUARE, present=(ALDRIC,)))  # a ring stolen under the town's law
    doc, _ = reduce(doc, [c.LocationChanged(location_id=watch_post, location_name="Watch"),
                          c.PresenceChanged(location_id=watch_post, present_npc_ids=())])
    incident = "inc:watch:trespass:1"
    doc, _ = reduce(doc, [R.known(other, incident, "trespass", place_id=watch_post, day=L.today(_sim(doc))),
                          *R.identify(_sim(doc), law_id=other, incident_id=incident, kind="trespass", how="caught")])
    jailed, _ = cells.jail(_sim(doc), other, went_quietly=True)  # the ring into the watch's chest
    doc, _ = reduce(doc, jailed)
    assert any(row.get("act_id") == ACT for row in L.state(_sim(doc))[LB.HELD])
    assert R.stolen_held(_sim(doc), law_id=TOWN) == []  # the town can't take it from the watch's chest
    assert R.settle_property(_sim(doc), law_id=TOWN) == []
    doc, _ = reduce(doc, cells.released(_sim(doc))[0])
    assert [held for _, held in R.stolen_held(_sim(doc), law_id=TOWN)] == [False]  # in the pack again: in reach


def test_the_hunters_name_a_bribe_only_when_they_would_take_one(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.crime import hunters

    from .test_crime_bounties import _hunted

    doc = _hunted()
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=hunters.price(_sim(doc), TOWN), reason="test",
                                         counterparty="mint:test")])
    for greedy, named in ((0, True), (99, False)):  # every hunter greedy enough, then none
        monkeypatch.setattr(hunters, "GREEDY", greedy)
        _, lines, _ = hunters.met(_sim(doc), TOWN, turn_key="met")
        said = " ".join(lines)
        assert ("bribe them" in said) is named and "pay" not in said
    monkeypatch.setattr(hunters, "GREEDY", 0)
    broke, _ = reduce(doc, [c.PurseChanged(delta_copper=-copper(doc), reason="test", counterparty="sink:test")])
    assert "bribe them" not in " ".join(hunters.met(_sim(broke), TOWN, turn_key="met")[1])
