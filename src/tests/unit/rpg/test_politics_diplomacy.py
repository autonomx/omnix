"""Diplomacy and corporate governance (docs/rpg/design/politics.md, sections 8, 15 and 17; build step 7): the
diplomatic signals and their targets, offers answered by code at the receiver's sitting (tribute, vassalage, a sale
of sovereignty paid and then moved), embargo and lift as policy and relation, revocation, appeasement and weekly
vassal loyalty, a grant's runtime vassal; and a corporation's board by largest remainder, its weighted vote,
control, the share purchase and the week's dividend."""
from __future__ import annotations

import copy
from unittest.mock import patch

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.economy.markets import ECONOMY
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import corporate as O
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules.politics import polities as P
from app.apps.rpg.rules.politics import relations as R
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _town
from app.apps.rpg.foundation.state.authorities import sovereign_of

HAVEN = "polity:test:haven"
HAVEN_TOWN = "location:market-road:frost-haven"


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _day(document: dict) -> int:
    return document["runtime_state"]["day_turned"]


def _two(kit: str = "feudal", households: int = 80, legitimacy: int = 60) -> dict:
    """The council's town and, beside it in the north, Frost Haven: a second market under a polity of ``kit``."""
    document = _governed()
    world = _sim(document)["world_model"]
    settlements = world[ECONOMY]["settlements"]
    settlements[HAVEN_TOWN] = {**settlements[_town(document)], "anchor": HAVEN_TOWN, "households": households}
    record = P.authored({"name": "Frost Haven", "leader": "npc:aldric", "polity": {
        "kit": kit, "ground": [HAVEN_TOWN], "treasury": 900, "legitimacy": legitimacy}})
    _sim(document)["politics"]["polities"][HAVEN] = {**record, "next_sitting": _day(document) + 3}
    account = A.treasury_of_polity(HAVEN)  # as the launch opens a polity's treasury
    book = coin_book.opened(_sim(document)["world_economy"], coin_book.TREASURIES, account)
    book = coin_book.with_record(book, coin_book.TREASURIES, account,
                                 {**coin_book.record(book, account), coin_book.POLITY: True})
    for town_account in (coin_book.treasury_of(HAVEN_TOWN), coin_book.households_of(HAVEN_TOWN)):
        part = coin_book.TREASURIES if town_account.startswith(coin_book.TREASURY_PREFIX) else coin_book.HOUSEHOLDS
        book = coin_book.opened(book, part, town_account)  # as the economy opens a market's accounts
    _sim(document)["world_economy"] = coin_book.transfer(book, coin_book.WORLD_START, account, 900)
    return document


def _cash(document: dict, polity: str) -> int:
    return coin_book.cash_of(_sim(document)["world_economy"], A.treasury_of_polity(polity))


def test_neighbours_power_and_the_ambition_signal_name_their_target() -> None:
    document = _two(households=80)
    simulation = _sim(document)
    assert R.neighbours(simulation, COUNCIL) == [HAVEN]
    assert (R.power(simulation, COUNCIL), R.power(simulation, HAVEN)) == (5, 20)
    pressures, targets = R.signals(simulation, HAVEN)
    # feudal 0.7 x (50 x (20 - 5) / 20 + 0 for the council's 60 legitimacy + 10 for its larger treasury)
    assert (pressures["ambition"], targets["ambition"]) == (32, COUNCIL)
    assert "ambition" not in R.signals(simulation, COUNCIL)[0]  # civic, and the weaker
    _polity(document)["legitimacy"] = 20
    assert R.signals(simulation, HAVEN)[0]["ambition"] == 46  # + (60 - 20) / 2
    matter = I.matter(simulation, HAVEN, _day(document))
    assert matter["issue"] == "ambition" and matter["target"] == COUNCIL
    assert matter["proposal"] == "vassalage"  # effect 3: the feudal kit's best answer


def test_a_demanded_tribute_is_paid_by_the_weak_and_refused_by_the_strong() -> None:
    document = _two(households=80)
    day = _day(document)
    [offer] = R.carried(_sim(document), HAVEN, "demand_tribute", COUNCIL, day)[1]
    after = reduce(document, [offer])[0]
    changes, said = R.answer(_sim(after), COUNCIL, day + 1)
    assert said == ["accepted demand_tribute"]  # power 5 against 20
    [obligation] = changes[0].obligations.values()
    assert (obligation["payer"], obligation["payee"], obligation["every"]) == (
        A.treasury_of_polity(COUNCIL), A.treasury_of_polity(HAVEN), 7)
    paid = reduce(after, changes)[0]
    assert _sim(paid)["politics"]["offers"] == {}
    strong = _two(households=8)
    [offer] = R.carried(_sim(strong), HAVEN, "demand_tribute", COUNCIL, day)[1]
    changes, said = R.answer(_sim(reduce(strong, [offer])[0]), COUNCIL, day + 1)
    assert said == ["refused demand_tribute"]
    refused = reduce(reduce(strong, [offer])[0], changes)[0]
    assert R.state_of(_sim(refused), COUNCIL, HAVEN) == R.RIVAL


def test_an_accepted_vassalage_opens_dues_and_loyalty_moves_weekly() -> None:
    document = _two(households=80)
    _polity(document)["legitimacy"] = 40
    day = _day(document)
    [offer] = R.carried(_sim(document), HAVEN, "vassalage", COUNCIL, day)[1]
    after = reduce(document, [offer])[0]
    changes, said = R.answer(_sim(after), COUNCIL, day + 1)
    assert said == ["accepted vassalage"]
    assert [change.type for change in changes] == ["diplomacy_moved", "dues_opened"]
    sworn = reduce(after, changes)[0]
    assert R.liege_of(_sim(sworn), COUNCIL) == HAVEN
    _sim(sworn)["politics"]["polities"][HAVEN]["legitimacy"] = 30
    [moved] = R.weekly_loyalty(_sim(sworn), HAVEN, day + 7)
    assert moved.vassalages[f"{HAVEN}>{COUNCIL}"]["loyalty"] == 47  # a liege below 40
    low = reduce(sworn, [moved])[0]
    _sim(low)["politics"]["vassalages"][f"{HAVEN}>{COUNCIL}"]["loyalty"] = -10
    pressures, targets = R.signals(_sim(low), HAVEN)
    assert (pressures["loyalty"], targets["loyalty"]) == (30, COUNCIL)
    revoked = reduce(low, R.carried(_sim(low), HAVEN, "revoke", COUNCIL, day + 8)[1])[0]
    assert sovereign_of(_sim(revoked), _town(document)) == HAVEN
    assert _sim(revoked)["politics"]["vassalages"][f"{HAVEN}>{COUNCIL}"]["state"] == "ended"


def test_embargo_and_lift_act_as_policy_and_relation() -> None:
    document = _two()
    day = _day(document)
    policies, changes = R.carried(_sim(document), HAVEN, "embargo", COUNCIL, day)
    assert policies == {HAVEN_TOWN: {"embargo": [COUNCIL]}}
    decided = reduce(document, [c.PolicyDecided(polity_id=HAVEN, day=day, policies=policies, legitimacy=60,
                                                 next_sitting=day + 3), *changes])[0]
    assert R.state_of(_sim(decided), HAVEN, COUNCIL) == R.EMBARGO
    assert I.signals(_sim(decided), COUNCIL, day)["trade"] == 60
    assert I.matter(_sim(decided), COUNCIL, day)["target"] == HAVEN
    assert R.bringable(_sim(decided), HAVEN, "lift", "")
    policies, changes = R.carried(_sim(decided), HAVEN, "lift", "", day + 3)
    lifted = reduce(decided, [c.PolicyDecided(polity_id=HAVEN, day=day + 3, policies=policies, legitimacy=60,
                                              next_sitting=day + 6), *changes])[0]
    assert R.state_of(_sim(lifted), HAVEN, COUNCIL) == R.RIVAL and I.signals(_sim(lifted), COUNCIL, day)["trade"] == 0


def test_a_sale_of_sovereignty_is_paid_then_moves_the_ground() -> None:
    document = _two(kit="civic", households=8)
    day = _day(document)
    price = R.worth(_sim(document), HAVEN_TOWN)
    with patch.object(I, "signals", return_value={"treasury": 50}):
        offer = {"kind": "sovereignty_sale", "from": COUNCIL, "to": HAVEN, "day": day, "settlement": HAVEN_TOWN,
                 "price": price}
        made = reduce(document, [c.DiplomacyMoved(polity_id=COUNCIL, day=day, offers={"offer:x": offer})])[0]
        changes, said = R.answer(_sim(made), HAVEN, day + 1)
    assert said == ["accepted sovereignty_sale"]
    accepted = reduce(made, changes)[0]
    paid = copy.deepcopy(accepted)
    ledger = paid["simulation_state"]["world_economy"].setdefault("ledger", {}).setdefault("obligations", {})
    ledger[f"{day + 2}:sale:offer:x"] = {"day": day + 2, "id": "sale:offer:x", "result": "paid", "paid": price}
    moved = reduce(paid, R.sales_settled(_sim(paid), day + 2))[0]
    assert sovereign_of(_sim(moved), HAVEN_TOWN) == COUNCIL and _sim(moved)["politics"]["offers"] == {}


def test_a_grant_makes_a_runtime_vassal_sovereign_over_the_ground() -> None:
    document = _two()
    day = _day(document)
    assert R.granted(_sim(document), COUNCIL, "npc:mira", _town(document), day) == []  # civic: no grant
    changes = R.granted(_sim(document), HAVEN, "npc:mira", HAVEN_TOWN, day)
    granted = reduce(document, changes)[0]
    vassal = changes[0].polity_id
    assert sovereign_of(_sim(granted), HAVEN_TOWN) == vassal and R.liege_of(_sim(granted), vassal) == HAVEN
    assert _sim(granted)["politics"]["polities"][vassal]["offices"]["office:ruler"]["holder"] == "npc:mira"


def _corporation(shares: dict[str, int], board: int = 7) -> dict:
    document = _two(kit="corporate")
    _sim(document)["politics"]["polities"][HAVEN].update(shares=shares, board=board)
    return document


def test_the_board_is_apportioned_by_largest_remainder_and_control_is_a_majority() -> None:
    row = {"shares": {"npc:a": 45, "npc:b": 30, "npc:c": 15, HAVEN: 10}, "board": 7}
    assert O.voting(row, HAVEN) == {"npc:a": 45, "npc:b": 30, "npc:c": 15}  # treasury shares don't vote
    assert O.seats(row, HAVEN) == {"npc:a": 4, "npc:b": 2, "npc:c": 1}  # 3.5, 2.33, 1.17: the half goes first
    assert O.controller_of(row["shares"], HAVEN) == ""  # 45 of 90 voting is not more than half
    assert O.controller_of({"npc:a": 44, "npc:b": 46, HAVEN: 10}, HAVEN) == "npc:b"


def test_the_hero_buys_shares_and_with_them_control() -> None:
    document = _corporation({"npc:bran": 60, "npc:mira": 40})
    offered = dict(__import__("app.apps.rpg.rules.politics.acts", fromlist=["choices"]).choices(_sim(document)))
    assert f"politics:shares:{HAVEN}:npc:bran" in offered  # Bran is at the inn with the hero
    moved = O.bought(_sim(document), HAVEN, "npc:bran")
    assert moved[0].delta_copper == -O.asking(_sim(document), HAVEN, "npc:bran") * 60
    after = reduce(document, moved[1:])[0]
    assert _sim(after)["politics"]["polities"][HAVEN]["shares"] == {"hero": 60, "npc:mira": 40}
    assert _sim(after)["politics"]["polities"][HAVEN]["controller"] == "hero"


def test_a_weighted_board_vote_and_the_weeks_dividend() -> None:
    document = _corporation({"npc:bran": 60, "npc:mira": 40})
    simulation = _sim(document)
    row = simulation["politics"]["polities"][HAVEN]
    simulation["npc_profiles"] = {"npc:bran": {"stances": {"scarcity": 2}}, "npc:mira": {"stances": {"scarcity": -2}}}
    assert O.board_vote(simulation, row, HAVEN, "relief", "scarcity") == (
        True, {"npc:bran": "for", "npc:mira": "against"})  # 60 shares against 40
    row["causes"] = {"week_cash": _cash(document, HAVEN) - 400}
    [paid] = O.dividend(simulation, HAVEN, _day(document))
    amounts = sorted(row["amount"] for row in paid.obligations.values())
    assert amounts == [80, 120]  # half of the week's 400, by voting share


def test_the_heros_board_seats_vote_by_their_will_and_their_control_names_them_chief() -> None:
    document = _corporation({"hero": 60, "npc:mira": 40})
    simulation = _sim(document)
    row = simulation["politics"]["polities"][HAVEN]
    simulation["npc_profiles"] = {"npc:mira": {"stances": {"scarcity": 2}}}
    assert O.board_vote(simulation, row, HAVEN, "relief", "scarcity") == (True, {"hero": "abstains", "npc:mira": "for"})
    row["orders"] = {"scarcity": "tax_cut"}
    assert O.board_vote(simulation, row, HAVEN, "relief", "scarcity") == (False, {"hero": "against", "npc:mira": "for"})
    assert O.named_chief(simulation, row, HAVEN) == "hero"


def test_mirrored_tribute_offers_answered_on_one_day_owe_one_tribute() -> None:
    """Each sitting reads the ones before it in the close: a tribute offered and one demanded between the same two
    polities, both sitting on one day, make one obligation, never a rejected duplicate."""
    from app.apps.rpg.rules.politics import day as D

    document = _two(households=80)
    sim, day = _sim(document), _day(document)
    sim["politics"]["offers"] = {
        f"offer:tribute:{COUNCIL}:{HAVEN}": {"kind": "tribute", "from": COUNCIL, "to": HAVEN, "day": day - 7},
        f"offer:demand_tribute:{HAVEN}:{COUNCIL}": {"kind": "demand_tribute", "from": HAVEN, "to": COUNCIL,
                                                    "day": day - 7}}
    for pid in (HAVEN, COUNCIL):
        sim["politics"]["polities"][pid]["next_sitting"] = day
    with patch.object(R, "_accepts", return_value=True):
        changes, _ = D.close(sim, day=day)
    after = reduce(document, changes)[0]
    tributes = [row for row in _sim(after)["politics"]["obligations"].values() if row.get("why") == "tribute"]
    assert len(tributes) == 1 and tributes[0]["payer"] == A.treasury_of_polity(COUNCIL)


def test_one_answer_takes_one_liege_and_sells_a_settlement_once() -> None:
    document = _two(households=80)
    sim, day, town = _sim(document), _day(document), _town(document)
    sim["politics"]["polities"]["polity:third"] = copy.deepcopy(sim["politics"]["polities"][HAVEN])
    sim["politics"]["offers"] = {
        "offer:a": {"kind": "vassalage", "from": HAVEN, "to": COUNCIL, "day": day},
        "offer:b": {"kind": "vassalage", "from": "polity:third", "to": COUNCIL, "day": day},
        "offer:c": {"kind": "sovereignty_sale", "from": HAVEN, "to": COUNCIL, "settlement": town, "price": 5, "day": day},
        "offer:d": {"kind": "sovereignty_sale", "from": "polity:third", "to": COUNCIL, "settlement": town, "price": 5,
                    "day": day}}
    with patch.object(R, "_accepts", return_value=True):
        changes, said = R.answer(sim, COUNCIL, day)
    assert sorted(said) == ["accepted sovereignty_sale", "accepted vassalage", "refused sovereignty_sale",
                            "refused vassalage"]
    vassalages = [key for change in changes if isinstance(change, c.DiplomacyMoved) for key in change.vassalages]
    assert vassalages == [f"{HAVEN}>{COUNCIL}"]


def test_a_ruler_announces_its_matter_before_every_sitting() -> None:
    """A ruler sits every three days: it announces the day after a sitting, two days ahead."""
    from app.apps.rpg.rules.politics import day as D

    document = _two(households=80)
    day = _day(document)
    row = _sim(document)["politics"]["polities"][HAVEN]
    assert row["form"] == "ruler" and row["sits"] == 3
    seen = []
    with patch.object(I, "matter", return_value={"issue": "crime", "proposal": "watch_up", "alternative": ""}):
        for today in range(day, day + 14):
            changes, _ = D.close(_sim(document), day=today)
            seen += [type(change).__name__ for change in changes if getattr(change, "polity_id", "") == HAVEN
                     and isinstance(change, (c.SittingAnnounced, c.PolicyDecided, c.PolicyVetoed))]
            document = reduce(document, changes)[0]
    decided = seen.count("PolicyDecided") + seen.count("PolicyVetoed")
    assert decided >= 4 and seen.count("SittingAnnounced") >= decided
