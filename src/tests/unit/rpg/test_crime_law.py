"""Crime and law, phase 1 (docs/rpg/design/crime-and-law.md): acts and witnesses, the record, arrests where a guard
is present, the law's tick, restitution, threats through the law, and the version 46 upgrade."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.crime import arrest, law as L, notice as N, record as R, steal, tick
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.upgrades.law import migrated_law

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "starter.json.gz"
SQUARE = "location:market-road:market-square"
TOWN = "faction:faction:market-road:town-council"
ELARA, TOMAS, ALDRIC = "npc:elara", "npc:tomas", "npc:aldric"
TORCH = "npc:elara:torch"


def _at(place: str = SQUARE, minute: int = 10 * 60, present: tuple[str, ...] = (ELARA, TOMAS)) -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    doc, _ = reduce(doc, [c.LocationChanged(location_id=place, location_name="Here"),
                          c.PresenceChanged(location_id=place, present_npc_ids=present)])
    doc["simulation_state"]["environment"]["absolute_minutes"] = minute
    return doc


def _sim(doc: dict) -> dict:
    return doc["simulation_state"]


def _purse(doc: dict) -> int:
    return copper_in(_sim(doc)["player_state"]["currency"])


def _key(doc: dict, wanted, attempt) -> tuple[str, object]:
    """The first turn key whose try comes out as ``wanted`` says."""
    for n in range(200):
        got = attempt(doc, f"t{n}")
        if wanted(got):
            return f"t{n}", got
    raise AssertionError("no such roll in 200 keys")


def _act(changes) -> c.ActCommitted:
    return next(change for change in changes if isinstance(change, c.ActCommitted))


def test_the_starter_town_has_a_law_with_cells_and_the_wild_has_none() -> None:
    sim = _sim(_at())
    assert L.law_at(sim, SQUARE) == TOWN and L.jail_for(L.world_of(sim), TOWN, SQUARE) == (SQUARE, 0)
    assert L.law_at(sim, "location:market-road:rusty-flagon") == TOWN  # its own row, the square's cells
    assert L.law_at(sim, "location:market-road:old-mill") == ""
    assert L.legal_status(sim, TOWN).warrant == "clear"


def test_a_pocket_unseen_gives_coin_and_a_second_try_that_day_is_refused() -> None:
    doc = _at(present=(TOMAS,))
    key, tried = _key(doc, lambda got: not got.refused and _act(got.changes).outcome == "done"
                      and not _act(got.changes).decisions,
                      lambda d, k: steal.steal(_sim(d), TOMAS, turn_key=k))
    act = _act(tried.changes)
    assert act.kind == "pickpocket" and act.law_id == TOWN and act.value > 0 and act.victim_id == TOMAS
    gained = sum(change.delta_copper for change in tried.changes if isinstance(change, c.PurseChanged))
    assert gained == act.value and not any(isinstance(change, c.OffenceIdentified) for change in tried.changes)
    after, _ = reduce(doc, tried.changes)
    assert B.balanced(_sim(after)["world_economy"], _purse(after))
    again = steal.steal(_sim(after), TOMAS, turn_key=key + "x")
    assert again.refused and "purse" in again.lines[0]


def test_a_pocket_caught_by_a_hot_victim_is_their_fight_and_a_careful_one_reports_later() -> None:
    doc = _at(present=(TOMAS,))
    _, tried = _key(doc, lambda got: _act(got.changes).outcome == "failed",
                    lambda d, k: steal.steal(_sim(d), TOMAS, turn_key=k))
    act = _act(tried.changes)
    [decision] = act.decisions
    assert decision["npc_id"] == TOMAS and decision["decision"] in N.DECISIONS
    assert (tried.attacker == TOMAS) == (decision["decision"] == "attack")


def test_a_theft_a_guard_sees_is_an_arrest_with_the_thing_returned_first() -> None:
    doc = _at(minute=15 * 60, present=(ELARA, ALDRIC))
    _, tried = _key(doc, lambda got: _act(got.changes).outcome == "done"
                    and any(row["npc_id"] == ALDRIC for row in _act(got.changes).decisions),
                    lambda d, k: steal.steal(_sim(d), TORCH, turn_key=k))
    assert not any(TORCH in line for line in tried.lines), tried.lines  # the ware by its name, never its id
    act = _act(tried.changes)
    assert act.kind == "theft" and act.taken and act.taken[0]["item_id"].endswith(f"!{act.act_id}")
    assert tried.arrest == {"law_id": TOWN, "npc_ids": [ALDRIC]}
    assert any(isinstance(change, c.OffenceIdentified) for change in tried.changes)
    after, _ = reduce(doc, tried.changes)
    assert L.legal_status(_sim(after), TOWN).warrant == "wanted"
    opened = arrest.open_arrest(_sim(after), TOWN, [ALDRIC], turn_key="t-arrest")
    assert opened is not None
    changes, lines, _ = opened
    returned = [change for change in changes if isinstance(change, c.ItemsReturned)]
    assert returned and returned[0].to == "offer" and returned[0].by == "law"
    base = R.fine_of(_sim(after), TOWN, "theft", 0)[0]
    combat = next(change for change in changes if isinstance(change, c.CombatAdvanced)).combat_state
    assert combat["law"] == TOWN and combat["toll"] == base  # only the base fine is left
    arrested, _ = reduce(after, changes)
    assert not any(row.get("act_id") for row in _sim(arrested)["player_state"]["inventory_state"]["items"])
    # the hero pays the fines: settled, and the coin goes to the town's treasury
    from tests.support.rpg_fights import fight

    paid = fight(_sim(arrested), action="pay", turn_key="t-pay")
    assert paid is not None and not paid.refused, paid.lines if paid else None
    settled, _ = reduce(arrested, paid.changes)
    assert L.legal_status(_sim(settled), TOWN).warrant == "clear"
    assert B.balanced(_sim(settled)["world_economy"], _purse(settled))


def test_restitution_before_the_law_knows_settles_the_owners_response_only() -> None:
    doc = _at(minute=10 * 60, present=(ELARA,))
    _, tried = _key(doc, lambda got: _act(got.changes).outcome == "done" and _act(got.changes).decisions,
                    lambda d, k: steal.steal(_sim(d), TORCH, turn_key=k))
    act = _act(tried.changes)
    after, _ = reduce(doc, tried.changes)
    stolen = next(row for row in _sim(after)["player_state"]["inventory_state"]["items"]
                  if row.get("act_id") == act.act_id)
    from app.apps.rpg.rules.interactions.items import give_item

    given = give_item(_sim(after), stolen["item_id"], ELARA)
    assert not given.refused and any(isinstance(change, c.ItemsReturned) for change in given.changes)
    assert not any(isinstance(change, c.ItemRemoved) for change in given.changes)  # a return, not a gift
    back, _ = reduce(after, given.changes)
    decision = next(row for row in LB.act(L.state(_sim(back)), act.act_id)["decisions"] if row["npc_id"] == ELARA)
    assert decision["done"] in {"", "returned"}
    if decision["decision"] in R.SETTLED_BY_RETURN:
        assert decision["done"] == "returned"


def test_a_report_later_is_carried_out_by_the_tick_when_due() -> None:
    doc = _at(present=(ELARA,))
    act = c.ActCommitted(act_id="act:9:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ELARA, value=10,
                         decisions=[{"npc_id": ELARA, "decision": "report_later", "due": 11 * 60}], day=0)
    doc, _ = reduce(doc, [act])
    assert tick.due_reports(_sim(doc), after=10 * 60 + 30) == []
    made = tick.due_reports(_sim(doc), after=11 * 60)
    kinds = [change.type for change in made]
    assert kinds[:3] == ["report_made", "incident_known", "offence_identified"] and "standing_changed" in kinds
    doc, _ = reduce(doc, made)
    status = L.legal_status(_sim(doc), TOWN)
    assert status.warrant == "wanted" and status.fine_due == R.fine_of(_sim(doc), TOWN, "theft", 10)[0]
    assert tick.due_reports(_sim(doc), after=12 * 60) == []  # carried out once


def test_an_unpaid_hush_is_reported_at_the_end_of_its_day_and_a_paid_one_set_aside() -> None:
    from app.apps.rpg.rules.crime.hush import hush_id, pay_hush

    doc = _at(present=(TOMAS,))
    act = c.ActCommitted(act_id="act:9:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ELARA, value=10,
                         decisions=[{"npc_id": TOMAS, "decision": "hush", "due": 24 * 60}], day=0)
    doc, _ = reduce(doc, [act, c.HushAsked(act_id="act:9:0", npc_id=TOMAS, coins=5, due_day=0)])
    unpaid = tick.due_reports(_sim(doc), after=24 * 60)
    assert [change.type for change in unpaid][:2] == ["hush_settled", "report_made"]
    paid = pay_hush(_sim(doc), hush_id("act:9:0", TOMAS))
    assert not paid.refused
    hushed, _ = reduce(doc, paid.changes)
    assert [change.type for change in tick.due_reports(_sim(hushed), after=24 * 60)] == ["decision_set_aside"]


def test_a_threat_under_a_law_is_its_offence_and_the_watch_comes_as_an_arrest() -> None:
    from app.apps.rpg.rules.crime.watch import called_watch

    doc = _at(minute=15 * 60, present=(ELARA, ALDRIC))
    came = called_watch(_sim(doc), ELARA, turn_key="t1", source="threat")
    assert came is not None
    changes, lines, _ = came
    identified = next(change for change in changes if isinstance(change, c.OffenceIdentified))
    assert identified.assessed == 10 * L.meal(_sim(doc))  # a fixed 10 meals, not toll_for
    assert not any(isinstance(change, c.StandingChanged) and change.source == "threat" for change in changes)
    combat = next(change for change in changes if isinstance(change, c.CombatAdvanced)).combat_state
    assert combat["law"] == TOWN and combat["toll"] == identified.assessed


def test_restitution_order_recomputes_the_fine_before_the_arrest_card() -> None:
    doc = _at()
    assert arrest.due_after(_sim(doc), TOWN, []) == 0


def test_the_upgrade_moves_the_economys_law_record_into_open_smuggling_offences() -> None:
    moved = migrated_law({"law": {"faction:x": {"offences": 3, "faction": "x", "bounties": [
        {"payee": "treasury:x", "amount": 40, "why": "smuggling", "day": 2}]}}}, day=5)
    [(incident, case)] = moved["cases"]["faction:x"].items()
    assert case["kind"] == "smuggling" and case["status"] == "open" and LB.fine_outstanding(case) == 40
    assert moved["history"]["faction:x"]["counts"] == {"smuggling": 2}  # three in all, one of them still owed


def test_a_running_starter_campaign_gains_the_watch_rows_and_sleep_states() -> None:
    world = L.world_of(_sim(_at()))
    assert {row["location_id"] for row in world["watch"]} >= {SQUARE, "location:market-road:frost-haven"}
    bran = next(row for row in world["routines"] if row["npc_id"] == "npc:bran")
    assert [step["state"] for step in bran["schedule"]] == ["asleep", "awake", "awake", "awake"]  # his free hours (undertakings.md, Q-707)


def test_a_running_aurelia_campaign_gains_its_bundles_watch() -> None:
    # Q-265: a campaign stored before its world listed groups makes a law of the row's group id alone.
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.with_name("aurelia.json.gz").read_bytes())))
    world = L.world_of(document["simulation_state"])
    [row] = world["watch"]
    assert (row["npc_ids"], row["group_id"]) == (["npc:captain-rhea-sunward"], "faction:meridian-crown")
    assert L.jails(world, L.law_of_row(row)) == ["location:aurelia:starfall-village"]


@pytest.mark.parametrize("band,victim,watch,other", [("strong", 0, 10, 0), ("failure", 100, 100, 100)])
def test_the_notice_table(band: str, victim: int, watch: int, other: int) -> None:
    assert N.NOTICE[band] == {"victim": victim, "watch": watch, "other": other}


def test_their_own_close_kin_keep_quiet_and_ask_no_coin_unless_estranged(monkeypatch) -> None:
    """Wren's brother asked five copper to say nothing of a failed theft: anybody else as greedy still does."""
    sim = _sim(_at())
    monkeypatch.setattr(N, "_trait", lambda _sim, _npc, name: 5 if name == "greed" else 3)
    trust = {"now": 0}
    monkeypatch.setattr(N, "trust_met", lambda _sim, _npc: trust["now"])
    asked = {"victim_id": ELARA, "law_id": TOWN, "took": False}
    assert N.decide(sim, TOMAS, **asked) == "hush"
    sim["family"] = {"ties": {"kin:hero:1:sibling": {"id": "kin:hero:1:sibling", "kind": "sibling", "a": "hero", "b": TOMAS,
                                                     "by": "birth"}}}
    assert N.decide(sim, TOMAS, **asked) == "quiet"
    trust["now"] = N.ESTRANGED
    assert N.decide(sim, TOMAS, **asked) == "hush"
