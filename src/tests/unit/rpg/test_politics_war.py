"""War without the hero's scenes (docs/rpg/design/politics.md, sections 14 to 16; build step 8): a declaration and
both levies with their upkeep, a march at the kit's pace, a battle by the sum with its losses, retreat and legitimacy,
a siege's blockade closing the routes and the surrender to occupation, a rising that liberates, peace by score and a
white peace, captives vacating their office and ransomed, and the Politics setting's threshold for war."""
from __future__ import annotations

import copy
from unittest.mock import patch

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.economy import routes as economy_routes
from app.apps.rpg.rules.economy.markets import ECONOMY
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import relations as R
from app.apps.rpg.rules.politics import succession as U
from app.apps.rpg.rules.politics import war as W
from tests.unit.rpg.test_politics_day import COUNCIL, _town
from tests.unit.rpg.test_politics_diplomacy import HAVEN, HAVEN_TOWN, _day, _sim, _two
from app.apps.rpg.foundation.state.politics_book import watch_rows
from app.apps.rpg.foundation.state.authorities import LAW, law_authority_of, occupier_of, sovereign_of

WEEK = 7


def _linked(**kwargs) -> dict:
    """Two markets a day apart on the road."""
    document = _two(**kwargs)
    model = _sim(document)["world_model"][ECONOMY]
    town = _town(document)
    model["routes"] = {economy_routes.route_id(town, HAVEN_TOWN): {
        "a": min(town, HAVEN_TOWN), "b": max(town, HAVEN_TOWN), "days": 1, "regions": [], "roads": []}}
    return document


def _at_war() -> tuple[dict, list]:
    document = _linked(households=80)
    declared = W.declared(_sim(document), HAVEN, COUNCIL, "ambition", _day(document))
    return reduce(document, declared)[0], declared


def _forces(document: dict) -> dict:
    return _sim(document)["politics"].get("forces", {})


def _of(document: dict, polity: str) -> tuple[str, dict]:
    return next((fid, row) for fid, row in sorted(_forces(document).items()) if row["polity"] == polity)


def _war_day(document: dict, day: int, *, week_end: bool = False) -> tuple[dict, list]:
    changes, events = W.day(_sim(document), day=day, week=WEEK, week_end=week_end)
    return reduce(document, changes)[0], events


def test_a_declaration_raises_both_levies_with_their_upkeep() -> None:
    document, declared = _at_war()
    [war] = _sim(document)["politics"]["wars"].values()
    assert (war["a"], war["b"], war["aim"], war["place"]) == (HAVEN, COUNCIL, "conquest", _town(document))
    assert R.state_of(_sim(document), HAVEN, COUNCIL) == R.WAR
    _, attacker = _of(document, HAVEN)
    _, defender = _of(document, COUNCIL)
    assert (attacker["strength"], defender["strength"]) == (8, 2)  # 80 and 20 households, bands of ten
    assert attacker["orders"] == {"kind": "besiege", "target": _town(document), "objective": "capture"}
    upkeep = [row for key, row in _sim(document)["politics"]["obligations"].items() if key.startswith("upkeep:")]
    assert sorted(row["kind"] for row in upkeep) == ["payroll", "payroll"]


def test_a_force_marches_when_ready_at_its_kits_pace_and_besieges() -> None:
    document, _ = _at_war()
    day = _day(document)
    fid, _ = _of(document, HAVEN)
    for today in range(day, day + W.RAISE_DAYS):
        document, _ = _war_day(document, today)
        assert _forces(document)[fid]["at"] == HAVEN_TOWN  # raising
    document, _ = _war_day(document, day + W.RAISE_DAYS)
    assert _forces(document)[fid]["to"] == _town(document)
    assert _forces(document)[fid]["arrives"] == day + W.RAISE_DAYS + 2  # a day's road at a feudal host's pace 2


def test_a_battle_is_won_by_the_sum_with_losses_retreat_and_legitimacy() -> None:
    document, _ = _at_war()
    day = _day(document) + 5
    fid, attacker = _of(document, HAVEN)
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": _town(document), "ready": 0}
    document, events = _war_day(document, day)
    assert events[0]["kind"] == "battle" and events[0]["winner"] == HAVEN  # 8 bands of 3 against 2 of 2
    assert not any(row["polity"] == COUNCIL for row in _forces(document).values())  # routed: nowhere to go
    assert _forces(document)[fid]["strength"] == 8  # the loser lost 1 or 2 bands: a third of that is none
    [war] = _sim(document)["politics"]["wars"].values()
    assert war["won"] == {HAVEN: 1, COUNCIL: 0}
    assert G.causes_today(_sim(document), HAVEN, day + 1)["battle"] == [_town(document)]
    assert G.causes_today(_sim(document), COUNCIL, day + 1)["defeat"] == [_town(document)]
    ended = [key for key in _sim(document)["politics"]["obligations"] if key.startswith(f"upkeep:force:{COUNCIL}")]
    assert ended == []  # the routed force's upkeep ends with it


def test_a_siege_closes_the_routes_and_a_shortage_surrenders_the_place() -> None:
    document, _ = _at_war()
    day = _day(document) + 5
    town = _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    del _sim(document)["politics"]["forces"][defender_id]
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": town, "ready": 0, "strength": 1}
    document, _ = _war_day(document, day)
    assert W.blockaded(_sim(document)) == {town}
    world = _sim(document)["world_model"]
    [condition] = economy_routes.conditions(_sim(document), world, world[ECONOMY]).values()
    assert condition["open"] is False
    starving = copy.deepcopy(document)
    starving["simulation_state"]["world_economy"].setdefault("counters", {}).setdefault(town, {})["shortage"] = {
        "food": W.SURRENDER_DAYS}
    document, events = _war_day(starving, day + 1)
    assert events == [{"kind": "occupied", "place": town, "by": HAVEN, "how": "starved"}]
    assert (occupier_of(_sim(document), town), law_authority_of(_sim(document), town),
            sovereign_of(_sim(document), town)) == (HAVEN, HAVEN, COUNCIL)
    assert W.blockaded(_sim(document)) == set()
    assert G.causes_today(_sim(document), COUNCIL, day + 2)["occupied"] == [town]


def _occupied() -> dict:
    document, _ = _at_war()
    day = _day(document) + 5
    town = _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    document = reduce(document, [c.WarMoved(polity_id=COUNCIL, day=day, forces={defender_id: None},
                                            obligations_ended=[f"upkeep:{defender_id}"])])[0]
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": town, "ready": 0, "strength": 1}
    _sim(document)["world_economy"].setdefault("counters", {}).setdefault(town, {})["shortage"] = {"food": 9}
    document, _ = _war_day(document, day)
    return document


def test_a_rising_liberates_an_occupied_place() -> None:
    document = _occupied()
    town, day = _town(document), _day(document) + 6
    [war_id] = _sim(document)["politics"]["wars"]
    _sim(document)["politics"]["wars"][war_id]["occupied"][town]["took"] = 8  # one band left of eight: weak
    with patch("app.apps.rpg.foundation.core.determinism.rng_for") as rng:
        rng.return_value.randrange.return_value = 0
        document, events = _war_day(document, day, week_end=True)
    assert {"kind": "liberated", "place": town} in events
    assert occupier_of(_sim(document), town) == "" and law_authority_of(_sim(document), town) != HAVEN


def test_peace_by_score_cedes_the_place_and_sends_the_forces_home() -> None:
    document = _occupied()
    town, day = _town(document), _day(document) + 6
    [war_id] = _sim(document)["politics"]["wars"]
    _sim(document)["politics"]["wars"][war_id]["won"] = {HAVEN: 2, COUNCIL: 0}
    assert W.score(_sim(document)["politics"]["wars"][war_id], HAVEN) == 100
    document, _ = _war_day(document, day)
    [offer] = _sim(document)["politics"]["offers"].values()
    assert (offer["kind"], offer["to"], offer["aim"]) == ("peace", COUNCIL, "conquest")
    changes, said = R.answer(_sim(document), COUNCIL, day + 1)
    assert said == ["accepted peace"]
    document = reduce(document, changes)[0]
    assert sovereign_of(_sim(document), town) == HAVEN and occupier_of(_sim(document), town) == ""
    assert _forces(document) == {} and R.state_of(_sim(document), HAVEN, COUNCIL) == R.PEACE
    assert not any(key.startswith("upkeep:") for key in _sim(document)["politics"]["obligations"])


def test_a_white_peace_after_sixty_days_with_neither_side_past_half() -> None:
    document, _ = _at_war()
    day = _day(document) + W.WHITE_PEACE_DAYS
    document, _ = _war_day(document, day)
    [war] = _sim(document)["politics"]["wars"].values()
    assert war["state"] == "ended" and _forces(document) == {}


def test_a_captive_vacates_their_office_after_two_weeks_and_is_ransomed() -> None:
    document, _ = _at_war()
    day = _day(document)
    document = reduce(document, [c.WarMoved(polity_id=HAVEN, day=day, captives={"npc:bran": {
        "captor": HAVEN, "polity": COUNCIL, "since": day, "held_at": HAVEN_TOWN, "rank": "chair"}})])[0]
    assert U.vacancies(_sim(document), COUNCIL, day + 14) == []
    assert U.vacancies(_sim(document), COUNCIL, day + 15) == ["office:speaker"]
    book = _sim(document)["world_economy"]
    _sim(document)["world_economy"] = coin_book.transfer(book, coin_book.WORLD_START, A.treasury_of_polity(COUNCIL),
                                                         10 ** 6)
    [offered] = R.ransoms(_sim(document), HAVEN, day + 1)
    document = reduce(document, [offered])[0]
    changes, said = R.answer(_sim(document), COUNCIL, day + 2)
    assert said == ["accepted ransom"]
    document = reduce(document, changes)[0]
    assert _sim(document)["politics"].get("captives") == {}
    assert any(key.startswith("ransom:npc:bran") for key in _sim(document)["politics"]["obligations"])


def test_war_waits_for_its_pressure_and_never_comes_when_calm() -> None:
    document = _linked(households=80)
    simulation = _sim(document)
    simulation["politics"]["polities"][COUNCIL]["legitimacy"] = 10
    pressing = R.signals(simulation, HAVEN)[0]["ambition"]
    assert pressing == 50  # 0.7 x (37 + 25 + 10)
    assert not R.bringable(simulation, HAVEN, "war", COUNCIL)  # Usual: at 60
    settings = simulation.setdefault("campaign_rules", {}).setdefault("settings", {})
    settings["politics"] = "turbulent"
    assert R.bringable(simulation, HAVEN, "war", COUNCIL)  # Turbulent: at 45
    settings["politics"] = "calm"
    assert not R.bringable(simulation, HAVEN, "war", COUNCIL)


def test_a_peace_accepted_at_a_sitting_holds_through_the_same_close() -> None:
    """The close reads what its sittings decided: the war's forces stay home, its sieges lifted, and the ceded town's
    law and watch go to the new sovereign by its kit (section 4)."""
    from app.apps.rpg.rules.politics import day as D
    from app.apps.rpg.rules import political_kits as K

    document = _occupied()
    town, day = _town(document), _day(document) + 6
    [war_id] = _sim(document)["politics"]["wars"]
    _sim(document)["politics"]["wars"][war_id]["won"] = {HAVEN: 2, COUNCIL: 0}
    document, _ = _war_day(document, day)
    _sim(document)["politics"]["polities"][COUNCIL]["next_sitting"] = day + 1
    for force in _forces(document).values():
        force["supply"] = 5  # the war's day would write it back, refilled, had it read the state before the peace
    changes, _ = D.close(_sim(document), day=day + 1)
    document = reduce(document, changes)[0]
    assert sovereign_of(_sim(document), town) == HAVEN
    assert _forces(document) == {} and not _sim(document)["politics"].get("sieges") and not W.blockaded(_sim(document))
    kit = K.KITS[_sim(document)["politics"]["polities"][HAVEN]["kit"]]
    if LAW in kit.takes:
        assert law_authority_of(_sim(document), town) == HAVEN
        assert {row["group_id"] for row in watch_rows(_sim(document)) if row.get("location_id") == town} <= {HAVEN}


def test_a_siege_is_lifted_when_its_war_ends() -> None:
    document, _ = _at_war()
    day, town = _day(document) + 5, _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    del _sim(document)["politics"]["forces"][defender_id]
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": town, "ready": 0, "strength": 1}
    document, _ = _war_day(document, day)
    assert W.blockaded(_sim(document)) == {town}
    document, _ = _war_day(document, _day(document) + W.WHITE_PEACE_DAYS)
    assert W.blockaded(_sim(document)) == set()


def _besieged(strength: int, morale: int = W.MORALE) -> tuple[dict, str, str, int]:
    document, _ = _at_war()
    day, town = _day(document) + 5, _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    del _sim(document)["politics"]["forces"][defender_id]
    _sim(document)["politics"]["forces"][fid] = {
        **attacker, "at": town, "ready": 0, "strength": strength, "morale": morale,
        "orders": {"kind": "hold", "target": town, "objective": "capture"}}
    document, _ = _war_day(document, day)
    return document, town, fid, day


def _sally(document: dict, town: str, day: int, bonus: int = 300) -> None:
    _sim(document)["politics"]["hero"] = {"battle": {"place": town, "side": COUNCIL, "bonus_k": bonus, "day": day}}


def test_a_sally_costs_the_besiegers_bands_heart_and_a_day_and_is_counted_once() -> None:
    document, town, fid, day = _besieged(10)
    _sally(document, town, day + 1)
    document, events = _war_day(document, day + 1)
    assert events == [{"kind": "sallied", "place": town, "by": HAVEN}]
    force = _forces(document)[fid]
    assert force["strength"] < 10 and force["morale"] == W.MORALE - W.SALLY_MORALE
    siege = _sim(document)["politics"]["sieges"][f"siege:{town}"]
    assert siege["since"] == day + 1
    document, events = _war_day(document, day + 2)  # yesterday's sally is still on the record
    assert events == [] and _forces(document)[fid]["strength"] == force["strength"]
    _, events = _war_day(document, day + W.HOLD_DAYS)
    assert events == []  # a day later than it would have fallen
    _, events = _war_day(document, day + W.HOLD_DAYS + 1)
    assert events == [{"kind": "occupied", "place": town, "by": HAVEN, "how": "held"}]


def test_a_sally_driven_back_changes_nothing_and_one_against_a_failing_host_lifts_the_siege() -> None:
    document, town, fid, day = _besieged(10, morale=30)
    _sally(document, town, day + 1, bonus=-200)
    document, events = _war_day(document, day + 1)
    assert events == [] and _forces(document)[fid]["strength"] == 10
    _sally(document, town, day + 2)
    document, events = _war_day(document, day + 2)
    assert [event["kind"] for event in events] == ["sallied", "lifted"]
    assert W.blockaded(_sim(document)) == set()
    assert fid not in _forces(document) or _forces(document)[fid]["at"] != town


def test_a_siege_is_lifted_when_its_force_is_gone() -> None:
    document, _ = _at_war()
    day, town = _day(document) + 5, _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    del _sim(document)["politics"]["forces"][defender_id]
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": town, "ready": 0, "strength": 1}
    document, _ = _war_day(document, day)
    del _sim(document)["politics"]["forces"][fid]
    document, _ = _war_day(document, day + 1)
    assert W.blockaded(_sim(document)) == set()


def test_two_levies_of_one_polity_on_one_day_both_stand() -> None:
    document = _linked(households=80)
    sim, day = _sim(document), _day(document)
    levy = W.raised(sim, COUNCIL, day)
    declared = W.declared(sim, HAVEN, COUNCIL, "ambition", day)
    document = reduce(document, [levy, *declared])[0]
    assert sum(1 for row in _forces(document).values() if row["polity"] == COUNCIL) == 2


def test_a_won_town_liberated_has_its_sovereigns_law_back() -> None:
    from app.apps.rpg.rules import political_kits as K

    document = _linked(households=80)
    town, day = _town(document), _day(document)
    document = reduce(document, A.won(_sim(document), town, HAVEN, K.KITS["feudal"].takes, day))[0]
    assert law_authority_of(_sim(document), town) == HAVEN
    run = W._Day(_sim(document), day)
    run.wars["war:x"] = {"a": COUNCIL, "b": HAVEN, "state": "on"}
    W._occupy(run, town, COUNCIL, "", "gate")
    document = reduce(document, [c.WarMoved(polity_id=COUNCIL, day=day, **{p: dict(r) for p, r in run.patch.items() if r}),
                                 *run.authority])[0]
    assert law_authority_of(_sim(document), town) == COUNCIL
    run = W._Day(_sim(document), day + 1)
    W._liberated(run, "war:x", town)
    document = reduce(document, [c.WarMoved(polity_id=COUNCIL, day=day, **{p: dict(r) for p, r in run.patch.items() if r}),
                                 *run.authority])[0]
    assert law_authority_of(_sim(document), town) == HAVEN and occupier_of(_sim(document), town) == ""
    assert {row["group_id"] for row in watch_rows(_sim(document)) if row.get("location_id") == town} <= {HAVEN}


def test_an_occupation_ends_when_its_garrison_is_gone() -> None:
    document = _occupied()
    town = _town(document)
    assert occupier_of(_sim(document), town) == HAVEN
    _sim(document)["politics"]["forces"].clear()
    document, events = _war_day(document, _day(document) + 6)
    assert {"kind": "left", "place": town} in events and occupier_of(_sim(document), town) == ""


def test_a_levy_without_a_war_is_no_more_than_its_treasury_keeps_and_goes_home() -> None:
    document = _linked(households=80)
    sim, day = _sim(document), _day(document)
    treasury = sim["world_economy"]["treasuries"].setdefault(A.treasury_of_polity(HAVEN), {})
    treasury["cash"] = 3 * W.LEVY_DAYS * W._band_upkeep(sim)
    assert (W.levy_bands(sim, HAVEN), W.levy_bands(sim, HAVEN, at_war=True)) == (3, 8)
    sim["politics"]["polities"][HAVEN]["kit"] = "corporate"  # it hires, whatever ground it holds
    assert W.levy_bands(sim, HAVEN, at_war=True) == 3
    sim["politics"]["polities"][HAVEN]["kit"] = "feudal"
    document = reduce(document, [W.raised(sim, HAVEN, day)])[0]
    fid, force = _of(document, HAVEN)
    assert force["strength"] == 3
    last = force["ready"] + W.LEVY_DAYS
    document, _ = _war_day(document, last - 1)
    assert fid in _forces(document)
    document, _ = _war_day(document, last)
    assert fid not in _forces(document) and f"upkeep:{fid}" not in _sim(document)["politics"]["obligations"]
