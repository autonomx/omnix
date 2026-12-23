"""The hero at war and in power (docs/rpg/design/politics.md, sections 16, 18 and 19; build step 9): a court's
choice, a standing order and the steward at a hero ruler's sitting, their veto and their seat; taking an office and
standing for one; a battle scene's bonus and a commanded host's tactics; scouting, a flank and an opened gate at a
siege; founding a rule of one's own; and the word that reaches a ruler away from their ground."""
from __future__ import annotations

import copy
from unittest.mock import patch

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.politics import acts as H
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import government as P
from app.apps.rpg.rules.politics import sitting as V
from app.apps.rpg.rules.politics import succession as U
from app.apps.rpg.rules.politics import war as W
from app.apps.rpg.rules.politics.day import MESSENGER, close
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _town
from tests.unit.rpg.test_politics_diplomacy import HAVEN, HAVEN_TOWN
from tests.unit.rpg.test_politics_war import WEEK, _at_war, _of

MATTER = {"issue": "crime", "proposal": "watch_up", "alternative": "crackdown"}


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _day(document: dict) -> int:
    return document["runtime_state"]["day_turned"]


def _ruled(form: str = "ruler") -> dict:
    """The council's town under a ruler's office the hero holds."""
    document = copy.deepcopy(_governed())
    row = _polity(document)
    row["form"] = form
    row["offices"]["office:ruler"] = {"title": "reeve", "kind": "ruler", "holder": "hero", "bloc": "bloc:traders",
                                      "succession": "elected", "eligibility": "member"}
    return document


def _rolls(value: int):
    return patch("app.apps.rpg.foundation.core.d20.deterministic_roll", return_value=value)


def test_a_hero_ruler_decides_by_court_then_standing_order_then_steward() -> None:
    document = _ruled()
    simulation, row = _sim(document), _polity(document)
    row["court"] = {"issue": "crime", "proposal": "crackdown", "day": 1}
    assert V.decide(simulation, COUNCIL, MATTER, 9).passed == "crackdown"
    row["court"] = {"issue": "crime", "proposal": "", "day": 1}  # neither
    assert V.decide(simulation, COUNCIL, MATTER, 9).passed == ""
    del row["court"]
    row["orders"] = {"crime": "watch_up"}
    assert V.decide(simulation, COUNCIL, MATTER, 9).passed == "watch_up"
    del row["orders"]
    steward = V.decide(simulation, COUNCIL, MATTER, 9).passed  # the traders' bloc and the day's legitimacy decide
    assert steward == V.decide(simulation, COUNCIL, MATTER, 9).passed


def test_the_hero_vetoes_by_their_choice_and_their_seat_abstains_unattended() -> None:
    document = _ruled("ruler_and_council")
    simulation, row = _sim(document), _polity(document)
    passed = V.decide(simulation, COUNCIL, {"issue": "crime", "proposal": "watch_up", "alternative": ""}, 9)
    assert passed.passed == "watch_up"  # the innkeepers lean +2 on a larger watch
    row["orders"] = {"crime": "crackdown"}
    assert V.decide(simulation, COUNCIL, {"issue": "crime", "proposal": "watch_up", "alternative": ""}, 9).vetoed \
        == "watch_up"
    seat = next(oid for oid, office in row["offices"].items() if office.get("kind") == "seat" and office.get("holder"))
    row["offices"][seat]["holder"] = "hero"
    del row["orders"]
    _, votes = V._council(simulation, row, "watch_up", "crime")
    assert seat not in votes  # absent with no order: abstains
    row["court"] = {"issue": "crime", "proposal": "watch_up", "day": 1}
    _, votes = V._council(simulation, row, "watch_up", "crime")
    assert votes[seat] == "for"


def test_court_and_orders_are_acts_and_the_sitting_spends_the_court() -> None:
    document = _ruled()
    _polity(document)["matter"] = {**MATTER, "sitting": _polity(document)["next_sitting"]}
    offered = dict(H.choices(_sim(document)))
    decide = f"politics:decide:{COUNCIL}:crackdown"
    order = f"politics:order:{COUNCIL}:crime:watch_up"
    assert decide in offered and order in offered and f"politics:decide:{COUNCIL}:none" in offered
    for chosen in (decide, order):
        acted = H.act(_sim(document), chosen, turn_key="5", day=_day(document))
        document = reduce(document, acted.changes)[0]
    row = _polity(document)
    assert row["court"]["proposal"] == "crackdown" and row["orders"] == {"crime": "watch_up"}
    changes, _ = close(_sim(document), day=row["next_sitting"])
    [decided] = [change for change in changes if isinstance(change, c.PolicyDecided) and change.polity_id == COUNCIL]
    assert decided.decision["proposal"] == "crackdown"
    after = _polity(reduce(document, changes)[0])
    assert "court" not in after and after["orders"] == {"crime": "watch_up"}  # an order stands


def test_the_hero_serves_when_a_trusting_ruler_is_present_and_stands_with_a_bloc() -> None:
    document = copy.deepcopy(_governed())
    row = _polity(document)
    row["form"] = "ruler_and_council"
    row["offices"]["office:ruler"] = {"title": "reeve", "kind": "ruler", "holder": "npc:bran", "bloc": "bloc:traders"}
    row["offices"]["office:clerk"] = {"title": "clerk", "kind": "officer", "holder": "", "succession": "appointed",
                                      "eligibility": "member"}
    row["offices"]["office:clerk"]["vacant"] = True
    _sim(document)["relationship_state"] = {"npc:bran": {"trust": 40}}
    assert f"politics:serve:{COUNCIL}:office:clerk" not in dict(H.choices(_sim(document)))
    _sim(document)["relationship_state"] = {"npc:bran": {"trust": 60}}
    serve = f"politics:serve:{COUNCIL}:office:clerk"
    assert serve in dict(H.choices(_sim(document)))
    after = reduce(document, H.act(_sim(document), serve, turn_key="5", day=_day(document)).changes)[0]
    assert _polity(after)["offices"]["office:clerk"]["holder"] == "hero"

    standing = copy.deepcopy(_governed())
    seat = _polity(standing)["offices"]["office:market-seat"]
    _sim(standing)["world_model"]["npcs"][seat["holder"]]["dead"] = True
    _polity(standing)["blocs"]["bloc:traders"]["members"] = ["npc:bran"]
    _sim(standing)["relationship_state"] = {"npc:bran": {"trust": 30}}
    stand = f"politics:stand:{COUNCIL}:office:market-seat"
    assert stand in dict(H.choices(_sim(standing)))
    standing = reduce(standing, H.act(_sim(standing), stand, turn_key="5", day=_day(standing)).changes)[0]
    [filled] = U.fill(_sim(standing), COUNCIL, _day(standing))
    assert filled.holder == "hero"


def test_a_battle_scene_moves_the_heros_side() -> None:
    document, _ = _at_war()
    day = _day(document) + 5
    fid, attacker = _of(document, HAVEN)
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": _town(document), "ready": 0}
    _sim(document)["player_state"]["location_id"] = _town(document)
    side = f"politics:side:{COUNCIL}"
    assert side in dict(H.choices(_sim(document)))
    with _rolls(20):
        acted = H.act(_sim(document), side, turn_key="5", day=day)
    [moved] = acted.changes
    assert moved.hero["battle"] == {"place": _town(document), "side": COUNCIL, "bonus_k": 300, "day": day}
    assert len(acted.rolls) == 3
    _sim(document)["politics"]["hero"] = {"battle": {**moved.hero["battle"], "side": HAVEN, "bonus_k": -900}}
    changes, events = W.day(_sim(document), day=day, week=WEEK, week_end=False)
    assert events[0]["kind"] == "battle" and events[0]["winner"] == COUNCIL  # 8 bands at a tenth of their power


def test_a_commanded_host_flanks_only_after_scouting_and_a_charge_costs_double() -> None:
    document, _ = _at_war()
    day = _day(document) + 5
    fid, attacker = _of(document, HAVEN)
    town = _town(document)
    defender_id, defender = _of(document, COUNCIL)
    politics = _sim(document)["politics"]
    politics["forces"][fid] = {**attacker, "at": town, "ready": 0, "commander": "hero"}
    politics["sieges"] = {f"siege:{town}": {"place": town, "by": fid, "since": day}}
    _sim(document)["player_state"]["location_id"] = town
    flank = f"politics:tactic:{fid}:flank"
    assert flank in dict(H.choices(_sim(document)))
    assert H.act(_sim(document), flank, turn_key="5", day=day).refused
    with _rolls(20):
        scouted = H.act(_sim(document), f"politics:siege:{town}:scout", turn_key="5", day=day)
    document = reduce(document, scouted.changes)[0]
    acted = H.act(_sim(document), flank, turn_key="6", day=day)
    assert not acted.refused
    document = reduce(document, acted.changes)[0]
    assert W.tactic_of(_sim(document)["politics"]["forces"][fid], day) == "flank"
    force = _sim(document)["politics"]["forces"][fid]
    plain = W._power(_sim(document), {**force, "tactic": ""}, town, walled_bonus=False, day=day)
    assert W._power(_sim(document), force, town, walled_bonus=False, day=day) == plain * 1250 // 1000
    assert W.tactic_of(force, day + 2) == ""  # an order counts for that night's close only


def test_an_opened_gate_gives_the_place_that_night_and_is_sabotage() -> None:
    document, _ = _at_war()
    day = _day(document) + 5
    town = _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    politics = _sim(document)["politics"]
    politics["forces"][fid] = {**attacker, "at": town, "ready": 0, "strength": 1}
    del politics["forces"][defender_id]
    document, events = reduce(document, W.day(_sim(document), day=day, week=WEEK, week_end=False)[0])[0], None
    assert W.blockaded(_sim(document)) == {town}
    _sim(document)["player_state"]["location_id"] = town
    acted = H.act(_sim(document), f"politics:siege:{town}:gate", turn_key="7", day=day + 1)
    kinds = [type(change).__name__ for change in acted.changes]
    assert "HeroPoliticsMoved" in kinds
    assert any(isinstance(change, c.ActCommitted) and change.kind == "sabotage" for change in acted.changes) \
        or not A.law_authority_of(_sim(document), town)
    document = reduce(document, acted.changes)[0]
    _, events = W.day(_sim(document), day=day + 1, week=WEEK, week_end=False)
    assert {"kind": "occupied", "place": town, "by": HAVEN, "how": "gate"} in events


def test_founding_needs_the_hold_the_sworn_the_support_and_the_capital() -> None:
    document = copy.deepcopy(_governed())
    town = _town(document)
    _polity(document)["ground"] = []
    simulation = _sim(document)
    simulation["player_state"]["location_id"] = town  # the inn is a site; a rule is founded in a settlement
    people = sorted(simulation["world_model"]["npcs"])[:6]
    for npc in people:
        simulation["world_model"]["npcs"][npc]["location_id"] = town
        simulation["world_model"]["npcs"][npc].pop("home_location_id", None)
    assert not A.sovereign_of(simulation, town)
    day = _day(document)
    [held] = P.held(simulation, day)
    document = reduce(document, [held])[0]
    simulation = _sim(document)
    assert simulation["politics"]["hero"]["holding"] == {"place": town, "since": day}
    assert P.held(simulation, day + 1) == []
    found = f"politics:found:{town}:{P.founding_kits(simulation)[0]}"
    assert found in dict(H.choices(simulation))
    refused = H.act(simulation, found, turn_key="5", day=day + 1)
    assert refused.refused and "week" in refused.lines[0]
    simulation["relationship_state"] = {npc: {"trust": 60} for npc in people}
    with patch("app.apps.rpg.rules.economy.trade.purse", return_value=10**9):
        acted = H.act(simulation, found, turn_key="5", day=day + P.HOLD_DAYS)
    assert not acted.refused, acted.lines
    founded, treasury, authority, *watch, paid = acted.changes
    assert isinstance(founded, c.PolityFounded) and isinstance(treasury, c.TreasuryRequested)
    assert authority.authority[A.SOVEREIGN] == founded.polity_id  # and the law and market its kit takes (section 4)
    assert all(isinstance(change, c.WarMoved) and change.watch_overlay for change in watch)
    assert paid.delta_copper == -P.capital(simulation)
    ruler = next(row for row in founded.polity["offices"].values() if row["kind"] == "ruler")
    assert ruler["holder"] == "hero"


def test_a_ruler_away_hears_by_messenger() -> None:
    document = _ruled()
    _sim(document)["player_state"]["location_id"] = "location:far-away"  # out of the ground it rules
    sitting = _polity(document)["next_sitting"]
    with patch("app.apps.rpg.rules.politics.issues.matter", return_value={**MATTER}):
        _, lines = close(_sim(document), day=sitting - 3)
    assert any(line.startswith(MESSENGER) and "steward" in line for line in lines)


def test_a_matter_without_an_alternative_offers_each_choice_once() -> None:
    document = _ruled()
    _polity(document)["matter"] = {**MATTER, "alternative": "", "sitting": _polity(document)["next_sitting"]}
    ids = [offer_id for offer_id, _ in H.choices(_sim(document))]
    assert len(ids) == len(set(ids)) and f"politics:decide:{COUNCIL}:none" in ids


def test_a_ruler_present_grants_an_office_holder_a_fief() -> None:
    document = copy.deepcopy(_governed())
    row = _polity(document)
    row["kit"], row["form"], row["seat"] = "feudal", "ruler", _town(document)
    row["offices"]["office:ruler"] = {"title": "lord", "kind": "ruler", "holder": "npc:bran", "bloc": "bloc:traders"}
    row["offices"]["office:clerk"] = {"title": "steward", "kind": "officer", "holder": "hero"}
    _sim(document)["relationship_state"] = {"npc:bran": {"trust": 60}}
    assert not [offer_id for offer_id, _ in H.choices(_sim(document)) if offer_id.startswith("politics:grant:")]
    settlements = _sim(document)["world_model"]["economy"]["settlements"]  # a second market in the council's ground
    settlements[HAVEN_TOWN] = {**settlements[_town(document)], "anchor": HAVEN_TOWN}
    book = _sim(document)["world_economy"]
    for account, part in ((coin_book.treasury_of(HAVEN_TOWN), coin_book.TREASURIES),
                          (coin_book.households_of(HAVEN_TOWN), coin_book.HOUSEHOLDS)):
        book = coin_book.opened(book, part, account)  # as the economy opens a market's accounts
    _sim(document)["world_economy"] = book
    [grant] = [offer_id for offer_id, _ in H.choices(_sim(document)) if offer_id.startswith("politics:grant:")]
    assert grant == f"politics:grant:{COUNCIL}:{HAVEN_TOWN}"
    acted = H.act(_sim(document), grant, turn_key="5", day=_day(document))
    after = reduce(document, acted.changes)[0]
    [(fief, _)] = P.rules(_sim(after))
    place = grant.removeprefix(f"politics:grant:{COUNCIL}:")
    assert fief != COUNCIL and A.sovereign_of(_sim(after), place) == fief
    assert _sim(after)["politics"]["vassalages"][f"{COUNCIL}>{fief}"]["state"] == "active"
    assert not [offer_id for offer_id, _ in H.choices(_sim(after)) if offer_id.startswith("politics:grant:")]
