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
from app.apps.rpg.narration.presentation.turn_outcome import DiceRoll
from app.apps.rpg.rules.player.requests import status
from app.apps.rpg.rules.politics import acts as H
from app.apps.rpg.rules.politics import government as P
from app.apps.rpg.rules.politics import sitting as V
from app.apps.rpg.rules.politics import succession as U
from app.apps.rpg.rules.politics import war as W
from app.apps.rpg.rules.politics.day import MESSENGER, close, own_office_words
from app.apps.rpg.rules.politics.told import (
    asked_of_rule,
    asked_of_shares,
    offices_read,
    polity_named,
    rule_told,
    shares_told,
    sittings_told,
    topic_of,
    war_told,
)
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _town
from tests.unit.rpg.test_politics_diplomacy import HAVEN, HAVEN_TOWN
from tests.unit.rpg.test_politics_war import WEEK, _at_war, _of
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.authorities import SOVEREIGN, law_authority_of, sovereign_of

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
    served = H.act(_sim(document), serve, turn_key="5", day=_day(document))
    assert "Its duties: none you are held to" in served.lines[0] and "It pays no wage." in served.lines[0]
    after = reduce(document, served.changes)[0]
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
    [word] = own_office_words(_sim(standing), _sim(reduce(standing, [filled])[0]))
    assert "you now hold the office of" in word and "Its duties: to vote on what comes before its sittings." in word
    assert "It pays no wage." in word


def test_an_office_its_world_left_empty_can_be_stood_for_and_the_first_place_asks_standing() -> None:
    """The Hollowmere playtest: a World Forge world's empty bench was never vacant, so no one could ever sit on it."""
    document = copy.deepcopy(_governed())
    row, simulation = _polity(document), _sim(document)
    row["offices"]["office:market-seat"]["holder"] = ""
    row["offices"]["office:ruler"] = {"title": "reeve", "kind": "ruler", "holder": "", "bloc": "bloc:traders",
                                      "succession": "elected", "eligibility": "member"}
    row["blocs"]["bloc:traders"]["members"] = ["npc:bran"]
    simulation["relationship_state"] = {"npc:bran": {"trust": 30}}
    assert U.fill(simulation, COUNCIL, _day(document)) == []  # nobody put forward: it stays empty
    seat, rule = (f"politics:stand:{COUNCIL}:office:{name}" for name in ("market-seat", "ruler"))
    assert seat in dict(H.choices(simulation)) and rule not in dict(H.choices(simulation))
    assert "well thought of by" in " ".join(rule_told(simulation))
    stood = reduce(document, H.act(simulation, seat, turn_key="5", day=_day(document)).changes)[0]
    [filled] = U.fill(_sim(stood), COUNCIL, _day(stood))
    assert (filled.office_id, filled.holder) == ("office:market-seat", "hero")
    stood = reduce(stood, [filled])[0]
    assert rule not in dict(H.choices(_sim(stood)))
    _sim(stood)["group_standing"] = {COUNCIL: 25}
    assert rule in dict(H.choices(_sim(stood)))  # from a seat to the first place


def test_every_post_says_its_duties_what_it_allows_and_its_pay_apart() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view
    from app.apps.rpg.rules import political_kits as K
    from app.apps.rpg.rules.politics import posts

    for kit in K.KITS.values():
        for form in kit.forms:
            row = {"kit": kit.id, "form": form, "name": "The Town", "offices": {
                kind: {"kind": kind, "title": kind, "holder": "hero"} for kind in ("ruler", "chair", "seat", "officer")}}
            for kind in row["offices"]:
                post = posts.post(row, kind)
                assert all(post.values()) and post["pay"] == "It pays no wage." and not any(ch.isdigit() for ch in str(post))
                assert ("vote" in post["duties"]) is (kind == "seat" and form != K.RULER)
                assert ("steward" in post["duties"]) is (kind in ("ruler", "chair"))
                assert ("host" in post["lets"]) is (kind == "ruler" and kit.id in ("feudal", "warlord", "clan", "imperial"))
    document = _ruled()
    [held] = player_session_view(document)["politics"]["posts"]
    assert held["office"] == "reeve" and held["polity"] == _polity(document)["name"]
    assert "posts" not in player_session_view(copy.deepcopy(_governed()))["politics"]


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
    assert [DiceRoll(**row).label for row in acted.rolls] == ["In the thick of it"] * 3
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
    plain = W._power(_sim(document), {**force, "tactic": ""}, town, day=day)
    assert W._power(_sim(document), force, town, day=day) == plain * 1250 // 1000
    assert W.tactic_of(force, day + 2) == ""  # an order counts for that night's close only


def test_a_scouted_sally_fights_better_and_a_day_has_one_scene() -> None:
    document, _ = _at_war()
    day, town = _day(document) + 5, _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    politics = _sim(document)["politics"]
    politics["forces"][fid] = {**attacker, "at": town, "ready": 0, "strength": 1}
    del politics["forces"][defender_id]
    document = reduce(document, W.day(_sim(document), day=day, week=WEEK, week_end=False)[0])[0]
    _sim(document)["player_state"]["location_id"] = town
    sally = f"politics:siege:{town}:sally"
    with _rolls(1):
        plain = H.act(_sim(document), sally, turn_key="5", day=day + 1)
    with _rolls(20):
        scouted = H.act(_sim(document), f"politics:siege:{town}:scout", turn_key="5", day=day + 1)
    document = reduce(document, scouted.changes)[0]
    with _rolls(1):
        fought = H.act(_sim(document), sally, turn_key="6", day=day + 1)
    assert fought.changes[0].hero["battle"]["bonus_k"] > plain.changes[0].hero["battle"]["bonus_k"]
    document = reduce(document, fought.changes)[0]
    again = H.act(_sim(document), sally, turn_key="7", day=day + 1)
    assert again.refused and not again.changes


def test_a_siege_says_when_the_place_falls_and_what_the_hero_could_do() -> None:
    from app.apps.rpg.rules.politics import told

    document, _ = _at_war()
    day, town = _day(document) + 5, _town(document)
    fid, attacker = _of(document, HAVEN)
    defender_id, _ = _of(document, COUNCIL)
    politics = _sim(document)["politics"]
    politics["forces"][fid] = {**attacker, "at": town, "ready": 0, "strength": 1}
    del politics["forces"][defender_id]
    document = reduce(document, W.day(_sim(document), day=day, week=WEEK, week_end=False)[0])[0]
    _sim(document)["player_state"]["location_id"] = town
    assert told.topic_of("What can I do about the siege?") == "war"
    said = " ".join(told.war_told(_sim(document)))
    assert "under siege" in said and "join a sally" in said
    [seen] = told.soldiers_here(_sim(document), town)
    assert seen.startswith("10 soldiers of ") and " besiege " in seen
    # Taken without a battle: said as taken, by whom, its occupier once and with the law it holds.
    row = _sim(document)["politics"]["wars"][attacker["war"]]
    row.update(place=town, occupied={town: {"by": HAVEN, "since": day, "took": 1, "resistance": 0}})
    _sim(document)["politics"]["sieges"] = {}
    row["a"], row["b"] = HAVEN, COUNCIL
    said = " ".join(told.war_told(_sim(document)))
    assert "which it came for; no battle was fought for it" in said and "is occupied by" in said and "means to" not in said
    assert told._differs("Mill", [{"authority": "law", "holder": "the Haven"}, {"authority": "occupier", "holder": "the Haven"},
                                  {"authority": "market", "holder": "the guild"}]) == [
        "The Haven occupies Mill and holds its law.", "The guild holds its market."]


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
        or not law_authority_of(_sim(document), town)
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
    assert not sovereign_of(simulation, town)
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
    assert authority.authority[SOVEREIGN] == founded.polity_id  # and the law and market its kit takes (section 4)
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
    assert fief != COUNCIL and sovereign_of(_sim(after), place) == fief
    assert _sim(after)["politics"]["vassalages"][f"{COUNCIL}>{fief}"]["state"] == "active"
    assert not [offer_id for offer_id, _ in H.choices(_sim(after)) if offer_id.startswith("politics:grant:")]


def test_who_governs_and_how_an_office_is_come_by_are_told() -> None:
    asked = ("Who governs here?", "Which corporations and councils hold power here?", "How could I get an office with Helix?",
             "What offices do I hold?", "Do I hold any office?", "Who runs this city?", "What does my office as councillor let me do?", "What does my seat on the Bench let me do, and what is the council deciding?", "What is the council deciding?", "How do I use my council seat?", "What can I vote on?",
             "How much would you ask for your ten shares in Helix, Selene?", "Would you sell me your shares?", "What are the shares worth?", "Are any offices open here?", "Who makes the laws here?", "Who is at war with whom?",
             "What news is there of the war?", "How is the war going?", "How goes the war?", "Who's winning?")
    assert all(asked_of_rule(text) for text in asked), [text for text in asked if not asked_of_rule(text)]
    other = ("Who runs this bar?", "How do I get to the clinic office?", "Who governs here.", "What power cells do you sell?",
             "Have you seen the councillor?", "How much for the seat by the window?", "What did you do before the war?", "What happened in the old war?",
             "Who shares this room with you?", "Do you share your bread?", "What do I see from my seat in the corner?", "Does my seat on the coach cost more?")
    assert not any(asked_of_rule(text) for text in other), [text for text in other if asked_of_rule(text)]
    simulation = copy.deepcopy(_sim(_governed()))
    for item in (item for row in simulation["politics"]["polities"].values() for item in row["offices"].values()):
        item["holder"] = item.get("holder") or "npc:elara"
    told = " ".join(rule_told(simulation))
    assert "governs" in told and "next sits" in told and "stands open" not in told
    row = simulation["politics"]["polities"][next(iter(simulation["politics"]["polities"]))]
    office = next(item for _, item in sorted(row["offices"].items()) if item["kind"] == "seat")
    office.update(holder="", vacant=True, succession="elected")
    assert f"The office of {office['title']} in {row['name']} stands open" in " ".join(rule_told(simulation))
    office_id = next(key for key, item in row["offices"].items() if item is office)
    row["backed"] = {office_id: {"candidate": "hero", "day": 1}}
    told = " ".join(rule_told(simulation))
    assert f"You stand for the office of {office['title']} in {row['name']}" in told and "stands open" not in told
    assert not any(option[0].startswith("politics:stand:") for option in P.offers(simulation, set()))  # stood for once
    office.update(holder="hero", vacant=False)
    [own] = [line for line in rule_told(simulation) if line.startswith("You hold the office")]
    assert own.startswith(f"You hold the office of {office['title']} in {row['name']}: a vote at its sittings")
    assert rule_told({"world_model": {}}) == ["No one could tell you of any government here."]


def test_a_council_seat_votes_by_the_heros_choice_before_the_sitting() -> None:
    """The playtest: a hero elected to a council had no way to vote in it, and its seat abstained for good."""
    document = _governed()
    row = _polity(document)
    row["matter"] = {**MATTER, "sitting": row["next_sitting"]}
    assert not [option for option in H.choices(_sim(document)) if option[0].startswith("politics:decide:")]
    row["offices"]["office:market-seat"]["holder"] = "hero"
    offered = dict(H.choices(_sim(document)))
    vote = f"politics:decide:{COUNCIL}:crackdown"
    assert offered[vote].startswith("Vote for ") and offered[f"politics:decide:{COUNCIL}:none"].startswith("Vote against it all")
    acted = H.act(_sim(document), vote, turn_key="5", day=_day(document))
    assert acted.lines == ["Your vote is given; it is counted at the sitting."]
    document = reduce(document, acted.changes)[0]
    _, votes = V._council(_sim(document), _polity(document), "crackdown", "crime")
    assert votes["office:market-seat"] == "for"
    told = " ".join(rule_told(_sim(document)))
    assert "before it now: " in told and "(you vote for " in told
    before = copy.deepcopy(document)
    _sim(document)["politics"]["decisions"] = {"9:x": {"day": _day(document), "polity": COUNCIL, "issue": "crime",
                                                       "outcome": "passed", "proposal": "crackdown", "votes": votes}}
    from app.apps.rpg.rules.politics.day import own_office_words

    assert any("Your vote was for it." in line for line in own_office_words(_sim(before), _sim(document)))
    assert "Today: " in (told := " ".join(rule_told(_sim(document)))) and "decides on" in told
    assert asked_of_rule("What did the council decide?") and asked_of_rule("How did the board vote?")
    for line in ("What will the Wardens decide at their sitting today?", "I look at what the Wardens will decide at their sitting."):
        assert asked_of_rule(line) and topic_of(line) == "sittings", line
    assert not asked_of_rule("I look at what the innkeeper has on the board.") and not asked_of_rule("I decide to skip the sitting.")


def test_a_question_of_the_war_or_a_sitting_is_answered_with_that_alone() -> None:
    """The playtest: "How goes the war?" and "What did Helix's board decide?" each got the whole of who governs here,
    and the army due the next day was in neither."""
    assert [topic_of(text) for text in ("How goes the war?", "What did the council decide?", "Who governs here?",
                                        "What are the shares worth?", "What can I vote on?")] == [
        "war", "sittings", "rule", "shares", "rule"]
    document = _governed()
    simulation = _sim(document)
    row = _polity(document)
    assert polity_named(simulation, f"What did {row['name']}'s council decide?") == COUNCIL
    assert polity_named(simulation, "What did they decide?") == ""
    told = " ".join(sittings_told(simulation, COUNCIL))
    assert "that anyone remembers decided anything" in told and f"{row['name'][1:]} next sits" in told and "governs" not in told
    assert war_told(simulation) == ["No one who governs here is at war."]
    from app.apps.rpg.rules import routines

    location = routines.hero_location(simulation)
    here = settlement_of(simulation["world_model"], location) or location
    simulation["politics"]["polities"]["faction:foe"] = {"name": "The Foe", "offices": {}}
    simulation["politics"]["wars"] = {"war:1": {"a": "faction:foe", "b": sovereign_of(simulation, here), "state": "on",
                                                "place": here, "since": 1}}
    simulation["politics"]["forces"] = {"force:1": {"polity": "faction:foe", "war": "war:1", "at": "", "to": here,
                                                    "arrives": _day(document) + 1, "strength": 9}}
    told = " ".join(war_told(simulation))
    assert "is at war with The Foe" in told and "A force of The Foe, 90 strong, is on the road here and arrives tomorrow." in told
    assert "governs" not in told


def test_shares_are_told_with_their_price_and_the_seats_they_give() -> None:
    """The playtest: a holder asked the price of her shares said only that they were no question of price."""
    assert all(asked_of_shares(text) for text in ("How much would you ask for your shares?", "What does my board seat let me do?",
                                                  "What are my shares worth?"))
    document = _governed()
    row = _polity(document)
    npc = next(iter(_sim(document)["world_model"]["npcs"]))
    row.update(kit="corporate", shares={npc: 60, "hero": 40})
    _sim(document)["present_npc_state"] = {"present_npc_ids": [npc]}
    sold, held = shares_told(_sim(document))
    assert "holds 60 of" in sold and "would sell them for" in sold
    assert "You hold 40 of" in held and "3 of its board's 7 seats, with a vote at its sittings" in held
    del row["shares"]
    assert shares_told(_sim(document)) == ["No one here has shares to sell."]


def test_the_hero_is_told_of_an_office_the_day_gave_or_took() -> None:
    """The playtest: elected councillor in the night, the hero slept on and was never told."""
    document = _governed()
    office = _polity(document)["offices"]["office:market-seat"]
    post = f"{office['title']} in {_polity(document)['name']}"
    held = copy.deepcopy(document)
    _polity(held)["offices"]["office:market-seat"]["holder"] = "hero"
    [taken] = own_office_words(_sim(document), _sim(held))
    assert taken.startswith(f"Word is sent to you: you now hold the office of {post}. Its duties: ")
    assert own_office_words(_sim(held), _sim(held)) == []
    [lost] = own_office_words(_sim(held), _sim(document))
    assert lost.startswith(f"Word is sent to you: you are no longer {post}; ")
    stood = copy.deepcopy(document)
    _polity(stood)["offices"]["office:market-seat"]["holder"] = ""
    _polity(stood)["backed"] = {"office:market-seat": {"candidate": "hero", "day": 1}}
    [beaten] = own_office_words(_sim(stood), _sim(document))
    assert beaten.endswith(f" is now {post}, the office you stood for.")


def test_a_question_names_the_heros_office_by_its_title() -> None:
    document = _governed()
    simulation = _sim(document)
    office = next(item for _, item in sorted(_polity(document)["offices"].items()) if item["kind"] == "seat")
    office.update(title="Gate-Captains' Bench", holder="hero", vacant=False)
    mine = "What can I do as a member of the Gate-Captains\u2019 Bench?"
    assert asked_of_rule(offices_read(simulation, mine)) and topic_of(offices_read(simulation, mine)) == "rule"
    decided = "What did the Gate-Captains' Bench decide?"
    assert topic_of(offices_read(simulation, decided)) == "sittings" and polity_named(simulation, decided) == COUNCIL
    assert not asked_of_rule(offices_read(simulation, "Where is the Gate-Captains' Bench?"))
    office["title"] = "Chair"
    assert offices_read(simulation, "What can I do with this chair?") == "What can I do with this chair?"
    told = " ".join(status(simulation, ("standing",)).lines)
    assert f"You hold the office of Chair in {_polity(document)['name']}" in told


def test_a_vote_for_something_not_before_the_council_is_asked_back_with_what_is() -> None:
    """Play 2026-12-29: "I vote for paying the bounty" was "I couldn't tell what you mean to do"."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate
    from app.apps.rpg.session.turn.corrections import people
    from app.apps.rpg.session.turn.intent_line import Line

    document = _governed()
    row = _polity(document)
    row["matter"] = {**MATTER, "sitting": row["next_sitting"]}
    row["offices"]["office:market-seat"]["holder"] = "hero"

    def read(text: str, sure: float) -> object:
        vote = IntentCandidate(family="politics", target_id=f"politics:decide:{COUNCIL}:crackdown", target_kind="politics",
                               confidence=sure, reason="model_reading")
        return people.vote_not_before_it.apply(Line(document, _sim(document), None, text, [], [], [], readings=[vote]))

    asked = read("I vote for paying the bounty", 0.3)
    assert "Do you vote for " in asked.question and asked.question.endswith("or against it all?")
    assert read("I vote for the crackdown", 0.9) is None
    assert read("I speak up for paying the bounty", 0.3) is None
