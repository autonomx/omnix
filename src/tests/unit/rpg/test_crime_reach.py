"""Crime and law, phase 2 (docs/rpg/design/crime-and-law.md, sections 9 and 10): the law's reach and the cells, on
the starter town."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.crime import bribe, cells, dealings, law as L, reach, record as R
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "starter.json.gz"
SQUARE = "location:market-road:market-square"
FLAGON = "location:market-road:rusty-flagon"
TOWN = "faction:faction:market-road:town-council"
ALDRIC, TOMAS = "npc:aldric", "npc:tomas"


def _at(place: str = SQUARE, minute: int = 15 * 60, present: tuple[str, ...] = ()) -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    doc, _ = reduce(doc, [c.LocationChanged(location_id=place, location_name="Here"),
                          c.PresenceChanged(location_id=place, present_npc_ids=present)])
    doc["simulation_state"]["environment"]["absolute_minutes"] = minute
    return doc


def _sim(doc: dict) -> dict:
    return doc["simulation_state"]


def _purse(doc: dict) -> int:
    return copper_in(_sim(doc)["player_state"]["currency"])


def _wanted(doc: dict, kind: str = "theft", value: int = 30, place: str = SQUARE, n: int = 0) -> dict:
    incident = f"inc:test:{kind}:{n}"
    sim = _sim(doc)
    changes = [R.known(TOWN, incident, kind, place_id=place, day=L.today(sim), value=value),
               *R.identify(sim, law_id=TOWN, incident_id=incident, kind=kind, how="witness", value=value)]
    doc, _ = reduce(doc, changes)
    return doc


def _key(attempt, wanted) -> tuple[str, object]:
    for n in range(200):
        got = attempt(f"t{n}")
        if wanted(got):
            return f"t{n}", got
    raise AssertionError("no such roll in 200 keys")


def test_from_a_watch_house_they_are_there_in_seven_tenths_of_the_time(monkeypatch) -> None:
    from app.apps.rpg.rules.places import standing

    monkeypatch.setattr(standing, "stands_at", lambda _sim, place, kind, day=None: (place, kind) == (FLAGON, "watch_house"))
    assert reach.on_duty(_sim(_wanted(_at(FLAGON, present=(TOMAS,)))), TOWN, FLAGON) == [(4, ALDRIC)]


def test_a_call_with_no_guard_here_raises_an_alert_and_the_watch_arrives_on_the_tick() -> None:
    doc = _wanted(_at(FLAGON, present=(TOMAS,)))
    sim = _sim(doc)
    assert reach.on_duty(sim, TOWN, FLAGON) == [(5, ALDRIC)]  # at the square, five minutes away
    changes, lines, present = reach.alert(sim, TOWN, "inc:test:theft:0", turn_key="t1")
    [alerted] = changes
    assert not present and alerted.npc_ids == [ALDRIC] and alerted.arrives_at == L.now(sim) + reach.TICK
    doc, _ = reduce(doc, changes)
    assert reach.alerts_due(_sim(doc), after=L.now(sim) + 5) == ([], [])  # not yet
    arrived, said = reach.alerts_due(_sim(doc), after=alerted.arrives_at)
    assert [change.type for change in arrived] == ["presence_changed", "watch_arrived"] and "Aldric" in said[0]
    doc, _ = reduce(doc, arrived)
    assert reach.pending_here(_sim(doc))["npc_ids"] == [ALDRIC]
    # the hero's next turn there opens the arrest before anything else
    opened = reach.law_first(_sim(doc), turn_key="t2")
    assert opened is not None
    changes, lines, _ = opened
    assert isinstance(changes[0], c.ArrestOpened)
    combat = next(change for change in changes if isinstance(change, c.CombatAdvanced)).combat_state
    assert combat["law"] == TOWN and combat["toll"] == L.legal_status(_sim(doc), TOWN).fine_due
    doc, _ = reduce(doc, changes)
    assert not reach.pending_here(_sim(doc))


def test_an_alert_whose_hero_has_gone_closes_and_a_stale_pending_arrest_too() -> None:
    doc = _wanted(_at(FLAGON))
    sim = _sim(doc)
    changes, _, _ = reach.alert(sim, TOWN, "inc:test:theft:0", turn_key="t1")
    doc, _ = reduce(doc, [*changes, c.LocationChanged(location_id=SQUARE, location_name="Square")])
    closed, _ = reach.alerts_due(_sim(doc), after=changes[0].arrives_at)
    assert [change.type for change in closed] == ["alert_closed"]
    doc, _ = reduce(doc, closed)
    assert not _sim(doc)["law"].get(LB.ALERTS)


def test_a_wanted_hero_met_by_the_watch_is_stopped_once_a_day() -> None:
    doc = _wanted(_at(SQUARE, present=(ALDRIC,)))
    law_id, guards = reach.stop_due(_sim(doc))
    assert (law_id, guards) == (TOWN, [ALDRIC])
    opened = reach.law_first(_sim(doc), turn_key="t1")
    assert opened is not None and isinstance(opened[0][0], c.StopMade)
    doc, _ = reduce(doc, [opened[0][0]])
    assert reach.stop_due(_sim(doc)) == ("", [])


def test_word_of_an_offence_reaches_another_settlement_after_its_days() -> None:
    doc = _wanted(_at(SQUARE), place="location:market-road:northern-watch")
    sim = _sim(doc)
    assert L.legal_status(sim, TOWN, known_at=SQUARE).warrant == "clear"  # the watchtower is a day and more away
    case = next(iter(L.cases(sim, TOWN).values()))
    days = L.notice_days(sim, case, SQUARE)  # the law's notice (news-and-reputation.md, section 4)
    assert days >= 1
    sim["environment"]["absolute_minutes"] += days * L.MINUTES_PER_DAY
    assert L.legal_status(sim, TOWN, known_at=SQUARE).warrant == "wanted"


def test_a_killing_makes_the_watch_hostile_and_it_attacks_with_no_terms() -> None:
    doc = _wanted(_at(SQUARE, present=(ALDRIC,)), kind="killing", value=0)
    assert L.legal_status(_sim(doc), TOWN).watch == "hostile"
    opened = reach.law_first(_sim(doc), turn_key="t1")
    assert opened is not None
    combat = next(change for change in opened[0] if isinstance(change, c.CombatAdvanced)).combat_state
    assert combat["law"] == TOWN and not combat.get("toll")


def test_the_cells_hold_the_hero_their_things_and_let_them_out_when_served() -> None:
    doc = _wanted(_at(FLAGON), value=30)
    sim = _sim(doc)
    before = [row["item_id"] for row in sim["player_state"]["inventory_state"]["items"]]
    changes, lines = cells.jail(sim, TOWN, went_quietly=True)
    jailed = next(change for change in changes if isinstance(change, c.Jailed))
    assert jailed.place_id == SQUARE and jailed.escorted_to == SQUARE  # the flagon has no cells: escorted to the square
    due = L.legal_status(sim, TOWN).fine_due
    assert jailed.hours == max(cells.MIN_HOURS, due // L.meal(sim) + 1)
    doc, _ = reduce(doc, changes)
    sim = _sim(doc)
    assert sim["player_state"]["location_id"] == SQUARE and not sim["player_state"]["inventory_state"]["items"]
    assert [row["item_id"] for row in sim["law"][LB.HELD]] == before
    assert [key for key, _ in dealings.choices(sim)] == [
        "law:wait_day", "law:serve", "law:pick_lock", "law:slip_out",
        "law:persuade_turnkey", "law:deceive_turnkey"]  # whoever has the keys can be talked to (stealth-and-intrigue.md, 14)
    starved = {**sim, "survival": {**(sim.get("survival") or {}), "enabled": True, "hunger": 82, "thirst": 10,
                                   "fatigue": 70}}
    [fed] = [change for change in dealings.deal(starved, "law:serve", turn_key="t2").changes
             if isinstance(change, c.NeedsChanged)]  # plain food, water and the floor
    assert (fed.hunger, fed.thirst, fed.fatigue) == (cells.KEPT_AT - 82, 0, cells.KEPT_AT - 70)
    served = dealings.deal(sim, "law:serve", turn_key="t2")
    assert served.minutes == jailed.hours * 60 and not served.refused
    doc["simulation_state"]["environment"]["absolute_minutes"] += served.minutes
    doc, _ = reduce(doc, served.changes)
    sim = _sim(doc)
    assert not cells.held(sim) and L.legal_status(sim, TOWN).warrant == "clear"
    assert [row["item_id"] for row in sim["player_state"]["inventory_state"]["items"]] == before


def test_an_escape_is_an_offence_and_a_failed_one_adds_a_day() -> None:
    doc = _wanted(_at(SQUARE))
    changes, _ = cells.jail(_sim(doc), TOWN, went_quietly=True)
    doc, _ = reduce(doc, changes)
    until = cells.held(_sim(doc))["until"]
    _, failed = _key(lambda k: cells.escape(_sim(doc), "pick_lock", turn_key=k),
                     lambda got: not got.refused and any(isinstance(ch, c.Jailed) for ch in got.changes))
    after, _ = reduce(doc, failed.changes)
    assert cells.held(_sim(after))["until"] == until + cells.DAY
    assert cells.escape(_sim(after), "sneak", turn_key="again").refused  # one try a day
    _, out = _key(lambda k: cells.escape(_sim(doc), "sneak", turn_key=k),
                  lambda got: not got.refused and not any(isinstance(ch, c.Jailed) for ch in got.changes))
    escaped, _ = reduce(doc, out.changes)
    sim = _sim(escaped)
    assert not cells.held(sim) and sim["law"][LB.HELD]  # the things stay in the evidence chest
    assert any(row["kind"] == "escape" for row in L.open_offences(sim, TOWN))


def test_a_bribe_drops_one_offence_or_adds_bribery() -> None:
    doc = _wanted(_at(SQUARE, present=(ALDRIC,)))
    sim = _sim(doc)
    sim["world_model"]["watch"][0]["corrupt"] = True
    taken_key, taken = _key(lambda k: bribe.bribe(sim, TOWN, [ALDRIC], turn_key=k), lambda got: got.taken)
    doc2, _ = reduce(doc, taken.changes)
    assert L.cases(_sim(doc2), TOWN)[taken.incident_id]["status"] == "dropped"
    assert B.balanced(_sim(doc2)["world_economy"], _purse(doc2))
    _, refused = _key(lambda k: bribe.bribe(sim, TOWN, [ALDRIC], turn_key=k), lambda got: not got.taken and not got.refused)
    doc3, _ = reduce(doc, refused.changes)
    assert {row["kind"] for row in L.open_offences(_sim(doc3), TOWN)} == {"theft", "bribery"}


def test_turning_yourself_in_confesses_and_the_watch_here_arrests() -> None:
    doc = _at(SQUARE, present=(ALDRIC,))
    sim = _sim(doc)
    act = c.ActCommitted(act_id="act:t0:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=TOMAS, value=20,
                         day=L.today(sim), outcome="done")
    doc, _ = reduce(doc, [act])
    sim = _sim(doc)
    assert ("law:confess", "Turn yourself in") in dealings.choices(sim)
    dealt = dealings.deal(sim, "law:confess", turn_key="t1")
    identified = [change for change in dealt.changes if isinstance(change, c.OffenceIdentified)]
    assert [change.how for change in identified] == ["confessed"]
    assert any(isinstance(change, c.CombatAdvanced) for change in dealt.changes)


def test_with_nobody_of_the_watch_here_a_surrender_is_read_and_refused_with_the_reason() -> None:
    doc = _wanted(_at(FLAGON))
    sim = _sim(doc)
    assert reach.here_now(sim, TOWN) == []
    assert ("law:confess", "Turn yourself in") in dealings.readable(sim)
    assert not {"law:confess", "law:pay"} & {key for key, _ in dealings.choices(sim)}  # no card for it
    for target, said in (("law:confess", "There is nobody of the watch here to give yourself up to."),
                         ("law:pay", "There is nobody of the watch here to take your fines.")):
        dealt = dealings.deal(sim, target, turn_key="t1")
        assert dealt.refused and dealt.lines == [said] and dealt.changes == []
    clear = _sim(_at(FLAGON))
    assert dealings.readable(clear) == dealings.choices(clear)  # nothing to give oneself up for


def _arrested(doc: dict) -> dict:
    from app.apps.rpg.rules.crime.arrest import open_arrest

    opened = open_arrest(_sim(doc), TOWN, [ALDRIC], turn_key="t-arrest")
    assert opened is not None
    doc, _ = reduce(doc, opened[0])
    return doc


def test_going_quietly_at_an_arrest_is_the_cells_and_no_resisting() -> None:
    from app.apps.rpg.rules.combat.fight import fight

    doc = _arrested(_wanted(_at(SQUARE, present=(ALDRIC,))))
    assert ("law:go_quietly", "Go quietly") in dealings.choices(_sim(doc))
    went = fight(_sim(doc), action="go_quietly", turn_key="t-quiet")
    assert went is not None and not went.refused
    assert not any(isinstance(change, c.OffenceIdentified) for change in went.changes)  # no resisting
    jailed = next(change for change in went.changes if isinstance(change, c.Jailed))
    assert jailed.went_quietly and jailed.place_id == SQUARE
    doc, _ = reduce(doc, went.changes)
    assert cells.held(_sim(doc)) and _sim(doc)["combat_state"]["active"] is False


def test_a_bomb_thrown_at_the_watch_is_resisting() -> None:
    from app.apps.rpg.rules.combat.fight import fight

    doc = _arrested(_wanted(_at(SQUARE, present=(ALDRIC,))))
    thrown = fight(_sim(doc), action="throw", turn_key="t-bomb", thing="Fire Bomb", harm={"damage_min": 1, "damage_max": 1})
    assert thrown is not None and not thrown.refused
    doc, _ = reduce(doc, thrown.changes)
    assert "resisting" in {row["kind"] for row in L.open_offences(_sim(doc), TOWN)}


def test_a_bribe_at_an_arrest_that_drops_the_only_charge_ends_it() -> None:
    from app.apps.rpg.rules.combat.fight import fight

    doc = _wanted(_at(SQUARE, present=(ALDRIC,)))
    doc["simulation_state"]["world_model"]["watch"][0]["corrupt"] = True
    doc = _arrested(doc)
    _, turn = _key(lambda k: fight(_sim(doc), action="bribe", turn_key=k),
                   lambda got: any(isinstance(change, c.BribeTaken) for change in got.changes))
    doc, _ = reduce(doc, turn.changes)
    assert _sim(doc)["combat_state"]["active"] is False and L.legal_status(_sim(doc), TOWN).warrant == "clear"
    assert B.balanced(_sim(doc)["world_economy"], _purse(doc))


def test_beaten_by_the_watch_the_hero_wakes_in_the_cells() -> None:
    from app.apps.rpg.rules.combat.aftermath import taken_in

    doc = _arrested(_wanted(_at(SQUARE, present=(ALDRIC,))))
    combat = dict(_sim(doc)["combat_state"])
    changes, minutes, lines = taken_in(_sim(doc), combat, {})
    assert any(isinstance(change, c.Jailed) and not change.went_quietly for change in changes)
    assert combat["defeat"]["taken_in"] and "beats you down" in lines[0]


def test_the_tick_lets_the_hero_out_when_the_time_is_served() -> None:
    from app.apps.rpg.rules.crime.tick import law_tick

    doc = _wanted(_at(SQUARE))
    changes, _ = cells.jail(_sim(doc), TOWN, went_quietly=True)
    doc, _ = reduce(doc, changes)
    until = cells.held(_sim(doc))["until"]
    kept, told = law_tick(_sim(doc), before=until - 10, after=until)
    assert any(isinstance(change, c.Released) and change.served for change in kept) and told
    doc, _ = reduce(doc, kept)
    assert not cells.held(_sim(doc)) and L.legal_status(_sim(doc), TOWN).warrant == "clear"


def test_in_the_cells_only_their_choices_are_open_and_waiting_waits_out_the_day() -> None:
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    doc = _wanted(_at(SQUARE), value=600)  # a long stay
    changes, _ = cells.jail(_sim(doc), TOWN, went_quietly=True)
    doc, _ = reduce(doc, changes)
    gone = resolve_turn(PlannedAction(mechanic="travel", target_id="location:market-road:northern-road"), doc, "")
    assert gone is not None and gone.refused and [row.action["target_id"] for row in gone.choices][:2] == [
        "law:wait_day", "law:serve"]
    waited = resolve_turn(PlannedAction(mechanic="wait", ticks=1), doc, "")
    assert waited is not None and not waited.refused and waited.minutes == cells.DAY


def test_a_pending_arrest_opens_before_the_heros_action() -> None:
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    doc = _wanted(_at(SQUARE, present=(ALDRIC,)))
    doc, _ = reduce(doc, [c.WatchArrived(law_id=TOWN, place_id=SQUARE, npc_ids=[ALDRIC], since=L.now(_sim(doc)))])
    turn = resolve_turn(PlannedAction(mechanic="travel", target_id="location:market-road:northern-road"), doc, "")
    assert turn is not None and any(isinstance(change, c.ArrestOpened) for change in turn.changes)
    assert not any(isinstance(change, c.LocationChanged) for change in turn.changes)
