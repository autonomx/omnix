"""The political day (docs/rpg/design/politics.md, sections 8 to 11; build step 5): legitimacy from the day's
results, aggregated by kind and capped; the agenda from the world's signals; proposals selected by code; sittings
and votes by form; decisions in effect the next day through ``effective_laws``, relief paid as obligations; the
crackdown's strictness and curfew; the region's stability drawn toward its target; and a long turn still equal to
its days lived one at a time."""
from __future__ import annotations

import copy
import json

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import sitting as V
from app.apps.rpg.rules.politics.day import close
from tests.unit.rpg.test_day_scheduler import DAY, _at_midnight, _document, _lived, _saved
from app.apps.rpg.foundation.state.authorities import curfew_at

COUNCIL = "faction:market-road:town-council"


def _governed() -> dict:
    """The starter campaign with the Market Road's council, as a launch today gives it."""
    from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, _revision
    from app.apps.rpg.genesis.worlds.published_launch import _politics

    document = _at_midnight(_document("starter"))
    simulation = document["simulation_state"]
    _politics(simulation, dict(_revision(STARTER).canon or {}), day=document["runtime_state"]["day_turned"])
    return document


def _town(document: dict) -> str:
    [town] = G.ground_settlements(document["simulation_state"], COUNCIL)
    return town


def _short(document: dict, days: int) -> dict:
    """The town's food short for ``days``."""
    document = copy.deepcopy(document)
    book = document["simulation_state"]["world_economy"]
    book.setdefault("counters", {}).setdefault(_town(document), {})["shortage"] = {"food": days}
    return document


def _polity(document: dict) -> dict:
    return document["simulation_state"]["politics"]["polities"][COUNCIL]


def test_a_shortage_costs_legitimacy_by_kind_and_the_daily_cap_holds() -> None:
    document = _short(_governed(), 2)
    day = document["runtime_state"]["day_turned"]
    legitimacy, causes = G.moved(document["simulation_state"], COUNCIL, day)
    assert causes["kinds"] == {"scarcity": -2}  # civic weighs scarcity ×2, one settlement ×1
    assert legitimacy == 58
    from app.apps.rpg.rules import political_kits as K

    civic = K.KITS["civic"]
    assert G.effect(civic, "scarcity", 3) == -4  # three subjects ×2: a crisis, not three
    many = {"scarcity": ["a"], "unrest": ["a", "b"], "unpaid": ["x", "y", "z"]}
    from unittest.mock import patch

    with patch.object(G, "causes_today", return_value=many):
        assert G.moved(document["simulation_state"], COUNCIL, day)[0] == 60 + G.DAY_FLOOR


def test_the_matter_is_the_hardest_issue_and_code_selects_the_proposal() -> None:
    document = _short(_governed(), 4)
    simulation = document["simulation_state"]
    day = document["runtime_state"]["day_turned"]
    assert I.signals(simulation, COUNCIL, day)["scarcity"] == 40
    matter = I.matter(simulation, COUNCIL, day)
    assert matter["issue"] == "scarcity"
    assert matter["proposal"] == "relief"  # effect 3, and the civic kit's preference
    # an unaffordable proposal is never brought, whatever it scores
    poor = copy.deepcopy(simulation)
    book = poor["world_economy"]
    account = coin_book.treasury_of(COUNCIL)
    poor["world_economy"] = coin_book.transfer(book, account, coin_book.WORLD_START.replace("mint:", "sink:"),
                                               coin_book.cash_of(book, account))
    assert "relief" not in I.ranked(poor, COUNCIL, "scarcity")
    assert I.matter(_governed()["simulation_state"], COUNCIL, day) == {}  # nothing presses


def test_announced_three_days_before_then_decided_and_in_effect_the_next_day() -> None:
    from app.apps.rpg.rules.economy.market_trade import model_of

    document = _short(_governed(), 4)
    sitting = _polity(document)["next_sitting"]
    simulation = document["simulation_state"]
    changes, _ = close(simulation, day=sitting - 3)
    announced = [change for change in changes if isinstance(change, c.SittingAnnounced)]
    assert announced and announced[0].matter["issue"] == "scarcity" and announced[0].matter["sitting"] == sitting
    document, _ = reduce(document, changes)
    town = _town(document)
    tax_before = model_of(document["simulation_state"])["settlements"][town]["tax_k"]
    changes, _ = close(document["simulation_state"], day=sitting)
    [decided] = [change for change in changes if isinstance(change, c.PolicyDecided)]
    assert decided.decision["outcome"] == "passed" and decided.decision["proposal"] == "relief"
    assert decided.next_sitting > sitting and decided.obligations
    assert all(row["payer"] == coin_book.treasury_of(COUNCIL) and row["until"] == sitting + I.RELIEF_DAYS
               for row in decided.obligations.values())
    document, _ = reduce(document, changes)
    politics = document["simulation_state"]["politics"]
    assert "matter" not in politics["polities"][COUNCIL] and f"{sitting}:{COUNCIL}" in politics["decisions"]
    assert model_of(document["simulation_state"])["settlements"][town]["tax_k"] == tax_before  # relief sets no tax


def test_a_council_votes_by_its_members_and_a_ruler_may_veto_once() -> None:
    simulation = _governed()["simulation_state"]
    council = _polity({"simulation_state": simulation})
    passed, votes = V._council(simulation, council, "tax_up", "treasury")
    # the traders (-2 × 40) and the innkeepers (0) against, the old families (+1 × 25) for: it fails
    assert not passed and votes["office:market-seat"] == "against"
    passed, _ = V._council(simulation, council, "watch_up", "crime")
    assert passed  # the innkeepers lean +2 on a larger watch
    ruled = copy.deepcopy(simulation)
    row = ruled["politics"]["polities"][COUNCIL]
    row.update(form="ruler_and_council")
    row["offices"]["office:mayor"] = {"title": "mayor", "kind": "ruler", "holder": "npc:aldric",
                                      "bloc": "bloc:old-families", "succession": "elected", "eligibility": "member"}
    ruled.setdefault("npc_profiles", {})["npc:aldric"] = {"leanings": {"watch_up": -2}}  # a private leaning
    matter = {"issue": "crime", "proposal": "watch_up", "alternative": ""}
    assert V.decide(ruled, COUNCIL, matter, 9).vetoed == "watch_up"  # the council passed it; the mayor is against
    row["vetoed"] = "watch_up"
    returned = V.decide(ruled, COUNCIL, matter, 9)
    assert (returned.vetoed, returned.passed) == ("", "watch_up")  # it returns, and can't be vetoed twice


def test_a_decree_tie_is_the_one_seeded_roll() -> None:
    simulation = copy.deepcopy(_governed()["simulation_state"])
    row = simulation["politics"]["polities"][COUNCIL]
    row.update(form="ruler", blocs={"bloc:a": {"influence": 100, "stances": {}, "leanings": {}}})
    row["offices"] = {"office:ruler": {"kind": "ruler", "holder": "", "bloc": "bloc:a"}}
    matter = {"issue": "crime", "proposal": "watch_up", "alternative": ""}
    first = [V.decide(simulation, COUNCIL, matter, day).passed for day in range(20)]
    assert first == [V.decide(simulation, COUNCIL, matter, day).passed for day in range(20)]
    assert {"watch_up", ""} == set(first)  # both ways, by the day's roll


def test_a_crackdown_steps_the_law_up_and_sets_a_curfew_at_night_out_of_doors() -> None:
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime.curfew import night_of, out_after_curfew

    document = _governed()
    simulation = document["simulation_state"]
    square = "location:market-road:market-square"
    law = L.law_at(simulation, square)
    before = L.scale(simulation, law)
    assert I.law_places(simulation, COUNCIL) == [square, "location:market-road:rusty-flagon"]
    from app.apps.rpg.rules.politics.day import _policies

    document, _ = reduce(document, [c.PolicyDecided(
        polity_id=COUNCIL, day=1, decision={"outcome": "passed", "proposal": "crackdown"},
        policies=_policies(simulation, COUNCIL, I.PROPOSALS["crackdown"]), legitimacy=60, next_sitting=8)])
    simulation = document["simulation_state"]
    assert L.scale(simulation, law) == before * 1.5 and curfew_at(simulation, square)
    assert night_of(23 * 60) == 0 and night_of(DAY + 4 * 60) == 0 and night_of(12 * 60) is None
    simulation["state"] = simulation.get("state", {})
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    minute = (document["runtime_state"]["day_turned"] * DAY) + 23 * 60
    if here and curfew_at(simulation, here):
        acts = out_after_curfew(simulation, minute=minute)
        from app.apps.rpg.rules import weather

        outdoors = not weather.sheltered(simulation, here)
        assert bool(acts) == outdoors
    assert out_after_curfew(simulation, minute=minute - 12 * 60) == []  # by day


def test_a_place_its_world_says_is_indoors_is_indoors_for_the_curfew_and_the_narrator() -> None:
    """A club authored ``exposure: indoor`` on no building land: the weather kept off it, but the narrator told wind and
    morning light there, and a curfew would have caught whoever sat in it."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.curfew import out_after_curfew
    from app.apps.rpg.rules.politics.day import _policies
    from app.apps.rpg.session.scene_telling import moment

    document = _governed()
    square = I.law_places(document["simulation_state"], COUNCIL)[0]
    document, _ = reduce(document, [c.PolicyDecided(
        polity_id=COUNCIL, day=1, decision={"outcome": "passed", "proposal": "crackdown"},
        policies=_policies(document["simulation_state"], COUNCIL, I.PROPOSALS["crackdown"]), legitimacy=60,
        next_sitting=8)])
    simulation = document["simulation_state"]
    simulation["player_state"]["location_id"] = square
    assert routines.hero_location(simulation) == square and curfew_at(simulation, square)
    minute = document["runtime_state"]["day_turned"] * DAY + 23 * 60
    place = simulation["world_model"]["locations"][square]
    place["environment"] = {"exposure": "outdoor"}
    assert moment(simulation)["indoors"] is False and out_after_curfew(simulation, minute=minute)
    place["environment"] = {"exposure": "indoor"}
    assert moment(simulation)["indoors"] is True and out_after_curfew(simulation, minute=minute) == []


def test_the_region_stability_drifts_a_step_toward_its_target() -> None:
    from app.apps.rpg.world.causal_runtime import _stability_drift

    state = {"cells": {"region:a": {"target_kind": "region", "values": {"political_stability": 40.0}},
                       "region:b": {"target_kind": "region", "values": {"political_stability": 70.0}}}}
    deltas = {row.target_id: (row.operation, row.value) for row in _stability_drift(state, {"region:a": 60.0,
                                                                                            "region:b": 69.5}, 4)}
    assert deltas == {"region:a": ("increase", 1.0), "region:b": ("decrease", 0.5)}
    targets = G.stability_targets(_governed()["simulation_state"])
    assert targets == {f"region:market-road:{name}": 60.0 for name in ("north", "quarry", "town", "trade-road")}
    # 0.5 × 60 + 30 each: nothing occupied or in unrest


def test_a_tick_that_draws_the_stability_replays_and_the_history_stays_bounded() -> None:
    """A history that no longer replays is kept whole, so the campaign grew by every tick of a governed region."""
    from app.apps.rpg.world.causal_runtime import (
        MAX_KEPT_EVENTS,
        advance_causal_runtime,
        bootstrap_causal_runtime,
        replay_causal_events,
    )

    region = "region:march"
    runtime = bootstrap_causal_runtime({
        "present_day_state": {"state": {region: {"political_stability": 60}}},
        "pressure_plan": {"pressures": [{
            "pressure_id": "pressure:unrest:march", "name": "Unrest", "summary": "The march is restless.",
            "severity": 50.0, "trend": "volatile", "escalation_threshold": 90.0, "resolution_threshold": 15.0,
            "next_tick_delta": {"target_id": region, "dimension": "political_stability", "operation": "decrease",
                                "value": 1.0}, "levers": []}]}})
    for tick in range(1, MAX_KEPT_EVENTS + 6):
        runtime, emitted = advance_causal_runtime(runtime, tick=tick, stability_targets={region: 5.0})
        assert any(delta.source_kind == "politics" for delta in emitted[0].deltas) and emitted[0].tick == tick
    assert len(runtime["events"]) == MAX_KEPT_EVENTS
    assert replay_causal_events(runtime["initial_state"], runtime["events"]) == runtime["state"]


def test_a_long_turn_with_politics_equals_its_days_one_at_a_time() -> None:
    start = _governed()
    once, changes = _lived(start, 10 * DAY)
    stepped = start
    for _ in range(10):
        stepped, _ = _lived(json.loads(json.dumps(stepped)), DAY)
    assert _saved(once) == _saved(stepped)
    assert any(isinstance(change, c.PolicyDecided) for change in changes)  # the council sat


def _unheld(document: dict) -> dict:
    """The council as World Forge writes one: its offices name nobody, and a person's own row names their group."""
    document = copy.deepcopy(document)
    _polity(document)["offices"] = {
        "office:captain": {"title": "Captain of the Watch", "kind": "ruler", "holder": "", "succession": "appointed",
                           "eligibility": "seat_holder"},
        "office:speaker": {"title": "speaker of the council", "kind": "chair", "holder": "", "succession": "elected",
                           "eligibility": "seat_holder"}}
    document["simulation_state"]["world_model"]["npcs"]["npc:aldric"]["group_id"] = COUNCIL
    return document


def test_an_office_nobody_ever_held_is_the_one_member_the_world_calls_by_its_title() -> None:
    from app.apps.rpg.rules.politics import succession

    document = _unheld(_governed())
    simulation = document["simulation_state"]
    day = document["runtime_state"]["day_turned"]
    assert "npc:aldric" in succession.members(simulation, COUNCIL)
    assert succession.titled(simulation, COUNCIL) == {"office:captain": "npc:aldric"}  # nobody is called the speaker
    [filled] = [row for row in succession.fill(simulation, COUNCIL, day) if row.how == succession.TITLED]
    assert (filled.office_id, filled.holder) == ("office:captain", "npc:aldric")
    after, _ = reduce(document, [filled])
    assert _polity(after)["offices"]["office:captain"]["holder"] == "npc:aldric"

    # two it could mean seat nobody, and an office somebody has held is filled by its succession
    two = copy.deepcopy(document)
    two["simulation_state"]["world_model"]["npcs"]["npc:bryn"]["group_id"] = COUNCIL
    assert succession.titled(two["simulation_state"], COUNCIL) == {}
    held = copy.deepcopy(document)
    _polity(held)["offices"]["office:captain"]["last_holder"] = "npc:bran"
    assert succession.titled(held["simulation_state"], COUNCIL) == {}
