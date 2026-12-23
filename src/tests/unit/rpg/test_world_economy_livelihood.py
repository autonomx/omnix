"""The world economy, phase 5 (docs/rpg/design/world-economy.md, sections 13 and 14): livelihoods and crafting.

Work for a market's makers and its treasury at the market's wage; gathering raw materials at a site; an item made
from the hero's goods at a rented station; hauling contracts with a deposit, a fee and a forfeit; bounties paid by
the treasury of the settlement offering them.
"""
from __future__ import annotations

from copy import deepcopy
import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.economy import crafting, hauling, livelihood, market_trade, quotes, trade
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.player.requests import accept_quest
from app.apps.rpg.rules.quest.progress import _holds
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
CITY, VILLAGE = "location:aurelia:valecourt", "location:aurelia:starfall-village"


def _at(location: str) -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    return reduce(doc, [c.LocationChanged(location_id=location, location_name=location.rsplit(":", 1)[-1])])[0]


def _purse(doc: dict) -> int:
    return copper_in(doc["simulation_state"]["player_state"]["currency"])


def _balanced(doc: dict) -> bool:
    return B.balanced(doc["simulation_state"]["world_economy"], _purse(doc))


# -- work -------------------------------------------------------------------------------------------------------------

def test_the_hero_works_for_an_employer_here_at_the_markets_wage() -> None:
    doc = _at(CITY)
    simulation = doc["simulation_state"]
    openings = livelihood.openings(simulation)
    assert openings and all(row["hours"] == F.OPENING_HOURS for row in openings)
    assert any(row["employer"] == B.treasury_of(CITY) for row in openings)  # the council's repairs
    outcome = livelihood.work(simulation, 3, turn_key="t1")
    assert not outcome.refused and outcome.minutes == 180 and outcome.rolls
    strong = deepcopy(simulation)
    strong["player_state"].setdefault("stats", {})["strength"] = 18
    (die,) = livelihood.work(strong, 3, turn_key="t1").rolls
    assert die["terms"] == [{"label": "Strength", "value": 4}] and die["bonus"] == 4  # the die names its bonus
    done = next(change for change in outcome.changes if change.type == "work_done")
    paid = next(change for change in outcome.changes if change.type == "purse_changed")
    assert done.hours == 3 and paid.counterparty == done.employer_id and paid.delta_copper > 0
    hourly = livelihood.hourly_k(simulation, CITY)
    assert paid.delta_copper <= F.half_up(hourly * 3 * F.WORK_WELL_K, F.K * F.K)  # never more than a good day's
    after, _ = reduce(doc, outcome.changes)
    assert _balanced(after) and _purse(after) == _purse(doc) + paid.delta_copper
    assert livelihood.worked_today(after["simulation_state"]).get(done.employer_id) == 3
    # an employer takes a hand for at most OPENING_HOURS a day: the next shift goes elsewhere
    second = livelihood.work(after["simulation_state"], 3, turn_key="t2")
    assert next(change for change in second.changes if change.type == "work_done").employer_id != done.employer_id


def test_work_for_a_workplace_named_is_done_there_or_not_at_all() -> None:
    """The Vesper-9 playthrough: "I work four hours for the medicine makers" was worked for the brewers."""
    simulation = _at(CITY)["simulation_state"]
    assert livelihood.workplace_said("I work four hours for the medicine makers.") == "medicine"
    assert livelihood.workplace_said("I put in a shift at the brewery") == "drink"
    assert livelihood.workplace_said("I help with the council's repairs") == livelihood.COUNCIL
    assert not livelihood.workplace_said("I put in four hours of work for pay.")
    for row in livelihood.openings(simulation):
        workplace = livelihood.workplace_said(f"I work for {row['name']}")
        done = livelihood.work(simulation, 2, turn_key="t", workplace=workplace)
        assert f"for {row['name']}" in done.lines[0]
    refused = livelihood.work(_at(VILLAGE)["simulation_state"], 2, turn_key="t", workplace="stone")
    assert refused.refused and refused.lines[0] == "The quarrymen take on no hands here today."


def test_one_who_asks_about_paid_work_is_told_who_takes_on_hands_and_at_what_wage() -> None:
    simulation = _at(CITY)["simulation_state"]
    told = livelihood.told(simulation)
    openings = livelihood.openings(simulation)
    assert len(told) == len({(row["hours"], row["hourly_k"]) for row in openings})  # the same terms in one line
    assert all(line.startswith("Hands are wanted today for ") and " of work" in line and "for about" in line
               for line in told)
    assert all(any(row["name"] in line for line in told) for row in openings)


def test_one_who_lives_here_says_who_takes_on_hands_when_asked_for_work() -> None:
    from app.apps.rpg.rules.dialogue.plan import build_plan

    simulation = _at(CITY)["simulation_state"]
    here = next(iter(simulation["world_model"]["npcs"]))
    plan = build_plan(simulation, here, topics=["work"], text="Who takes on hands for a day's pay?")
    assert plan.context()["day_labour_here_today"] == list(livelihood.hands_wanted(simulation)) != []
    assert "day_labour_here_today" not in build_plan(simulation, here, topics=[], text="Good day.").context()


def test_work_stops_at_a_days_hours_and_is_refused_where_no_market_stands() -> None:
    doc = _at(CITY)
    for turn in range(F.WORK_HOURS_A_DAY // F.OPENING_HOURS + 2):
        outcome = livelihood.work(doc["simulation_state"], F.OPENING_HOURS, turn_key=f"t{turn}")
        if outcome.refused:
            break
        doc, _ = reduce(doc, outcome.changes)
    assert outcome.refused and "today" in outcome.lines[0]
    assert sum(livelihood.worked_today(doc["simulation_state"]).values()) == F.WORK_HOURS_A_DAY
    away = _at("location:aurelia:moonroot-ruins")
    assert livelihood.work(away["simulation_state"], 2, turn_key="t").refused


# -- gathering --------------------------------------------------------------------------------------------------------

def _at_a_mine() -> dict:
    doc = _at("location:aurelia:moonroot-ruins")
    place = doc["simulation_state"]["world_model"]["locations"]["location:aurelia:moonroot-ruins"]
    place["land"] = {**(place.get("land") or {}), "kind": "wild", "site": "mine"}
    return doc


def test_gathering_at_a_mine_finds_materials_once_a_day() -> None:
    doc = _at_a_mine()
    outcome = next(found for key in ("a", "b", "c", "d", "e", "f")
                   if not (found := livelihood.gather(doc["simulation_state"], turn_key=key, now=600)).refused
                   and any(change.type == "item_added" for change in found.changes))
    added = next(change for change in outcome.changes if change.type == "item_added")
    assert added.quantity in (F.GATHER_UNITS, F.GATHER_UNITS + 1) and outcome.minutes == F.GATHER_MINUTES
    doc, _ = reduce(doc, outcome.changes)
    again = livelihood.gather(doc["simulation_state"], turn_key="z", now=700)
    assert again.refused and "already today" in again.lines[0]
    city = _at(CITY)
    assert livelihood.gather(city["simulation_state"], turn_key="a", now=600).refused  # a town is no mine


# -- crafting ---------------------------------------------------------------------------------------------------------

def _with_a_tailor(doc: dict) -> dict:
    """A tailor in the city who rents a workbench (repairs), present with the hero."""
    simulation = doc["simulation_state"]
    world = simulation["world_model"]
    world["npcs"]["npc:tailor"] = {"name": "Tamsin", "role": "tailor", "location_id": CITY}
    world["providers"]["npc:tailor"] = {"provider_id": "npc:tailor", "provider_name": "Tamsin", "location_id": CITY,
                                        "service_kinds": ["repair"]}
    simulation["present_npc_state"] = {"location_id": CITY, "present_npc_ids": ["npc:tailor"]}
    return doc


def test_a_cloak_is_made_from_cloth_at_a_rented_workbench() -> None:
    doc = _at(CITY)
    made = crafting.recipe(doc["simulation_state"], "kit:travel-cloak")
    assert made["station"] == crafting.WORKBENCH and set(made["units"]) == {"cloth"}
    lacking = crafting.craft(doc["simulation_state"], "kit:travel-cloak", turn_key="t")
    assert lacking.refused and "you lack" in lacking.lines[0]
    bought = trade.buy(doc["simulation_state"], "goods:cloth", quantity=made["units"]["cloth"])
    assert bought is not None and bought.kind == "bought", bought
    doc, _ = reduce(doc, bought.changes)
    no_bench = crafting.craft(doc["simulation_state"], "kit:travel-cloak", turn_key="t")
    assert no_bench.refused and "workbench" in no_bench.lines[0]
    doc = _with_a_tailor(doc)
    outcome = crafting.craft(doc["simulation_state"], "kit:travel-cloak", turn_key="t")
    assert not outcome.refused and outcome.minutes == made["hours"] * 60, outcome.lines
    kinds = [change.type for change in outcome.changes]
    assert kinds[-2:] == ["purse_changed", "item_added"] and "item_removed" in kinds
    assert sum(term["value"] for term in outcome.rolls[0]["terms"]) == outcome.rolls[0]["bonus"]
    added = outcome.changes[-1]
    assert added.made and added.definition_id == "kit:travel-cloak"
    rent = -outcome.changes[-2].delta_copper
    assert rent == max(1, F.half_up(livelihood.hourly_k(doc["simulation_state"], CITY) * made["hours"]
                                    * F.STATION_RENT_K, F.K * F.K))
    after, _ = reduce(doc, outcome.changes)
    assert _balanced(after)
    goods = {row.get("definition_id") for row in after["simulation_state"]["player_state"]["inventory_state"]["items"]}
    assert "goods:cloth" not in goods
    # with a cloak carried, asked what can be made here the tailor's bench makes another; the goods it takes are said
    asked = crafting.craft(after["simulation_state"], "", turn_key="t")
    assert asked.refused and "Here you could make " in asked.lines[0] and " × " in asked.lines[0], asked.lines


def test_a_strong_craft_makes_the_piece_finer_and_a_unique_is_never_made() -> None:
    doc = _with_a_tailor(_at(CITY))
    bought = trade.buy(doc["simulation_state"], "goods:cloth", quantity=2)
    doc, _ = reduce(doc, bought.changes)
    rarities = set()
    for key in range(30):
        outcome = crafting.craft(doc["simulation_state"], "kit:travel-cloak", turn_key=f"k{key}")
        rarities.add(outcome.changes[-1].gear["rarity"])
    assert {"common", "uncommon"} <= rarities and rarities <= {"common", "uncommon"}  # never below common
    unique = dict(crafting.recipe(doc["simulation_state"], "kit:travel-cloak")["row"])
    unique["gear"] = {**unique["gear"], "unique": True}
    doc["simulation_state"]["world_model"]["items"].append({**unique, "id": "item:the-one-cloak"})
    assert crafting.recipe(doc["simulation_state"], "item:the-one-cloak").get("refused")


def test_bread_is_baked_at_an_inns_hearth() -> None:
    doc = _at(VILLAGE)
    made = crafting.recipe(doc["simulation_state"], "item:lantern-bread")
    assert made["station"] == crafting.HEARTH and set(made["units"]) == {"food"}
    doc["simulation_state"]["present_npc_state"] = {"location_id": VILLAGE,
                                                    "present_npc_ids": ["npc:orik-stonewake"]}
    doc["simulation_state"]["world_model"]["providers"]["npc:orik-stonewake"] = {
        "provider_id": "npc:orik-stonewake", "provider_name": "Orik", "location_id": VILLAGE, "service_kinds": []}
    assert crafting.station_here(doc["simulation_state"], crafting.HEARTH)["provider_id"] == "npc:orik-stonewake"


# -- hauling ----------------------------------------------------------------------------------------------------------

def _haul_ready() -> dict:
    """The hero in the village, its grain stall holding three times its target and the city's grain gone, a day's
    road between them."""
    doc = _at(VILLAGE)
    simulation = doc["simulation_state"]
    model, book = simulation["world_model"]["economy"], simulation["world_economy"]
    model["routes"] = {"route:x": {"a": VILLAGE, "b": CITY, "days": 1}}
    owner = f"holder:{VILLAGE}:food"
    book["holders"][owner]["counts"][VILLAGE]["goods:food"] = quotes.target(model, VILLAGE, "goods:food") * 3
    for holder in quotes.retail_holders(model, CITY, "goods:food"):
        book["holders"][holder]["counts"].setdefault(CITY, {})["goods:food"] = 0
    return doc


def _haul(doc: dict) -> dict:
    return next(row for row in doc["simulation_state"]["quest_state"]["quests"] if row.get("source") == hauling.SOURCE)


def test_a_merchant_offers_a_haul_and_delivering_it_pays_the_fee_and_returns_the_surety() -> None:
    doc = _haul_ready()
    start = _purse(doc)
    changes, lines = hauling.offers(doc["simulation_state"])
    # the haul is also an open opportunity a broker's board may list (guilds-and-fixers.md, 5)
    assert [change.type for change in changes] == ["opportunity_registered", "quest_offered"] and "Brindle" in lines[0]
    doc, _ = reduce(doc, changes)
    haul = _haul(doc)["haul"]
    assert haul["destination"] == CITY and haul["units"] > 0 and haul["fee"] >= F.half_up(
        livelihood.hourly_k(doc["simulation_state"], VILLAGE) * F.WORK_DAY_HOURS, F.K)
    assert _haul(doc)["deadline_hours"] == 24 + F.HAUL_SPARE_HOURS
    # which way it goes and by when (a trader told only the place sent the load the wrong way)
    assert "from here to there within" in _haul(doc)["hook"]
    model = doc["simulation_state"]["world_model"]["economy"]
    assert haul["deposit"] == hauling.surety(model, "goods:food", haul["units"]) >= max(  # no market pays more
        quotes.hero_sells(model, doc["simulation_state"]["world_economy"], market, "goods:food", haul["units"])
        for market in (VILLAGE, CITY))
    assert hauling.offers(doc["simulation_state"]) == ([], [])  # one haul open at a time
    taken = accept_quest(doc["simulation_state"], _haul(doc)["quest_id"])
    assert not taken.refused and [change.type for change in taken.changes] == [  # taken at the door: claimed (guilds-and-fixers.md, 5)
        "opportunity_claimed", "quest_status_changed", "contract_taken", "purse_changed", "market_goods_moved", "item_added"]
    doc, _ = reduce(doc, taken.changes)
    book = doc["simulation_state"]["world_economy"]
    assert _purse(doc) == start - haul["deposit"] and B.cash_of(book, haul["contract"]) == haul["deposit"]
    assert _balanced(doc)
    step = _haul(doc)["steps"][0]["all_of"]
    assert _holds(step[1], doc["simulation_state"], [], {})  # the load is in the pack
    assert not _holds({**step[1], "count": haul["units"] + 1}, doc["simulation_state"], [], {})
    doc = reduce(doc, [c.LocationChanged(location_id=CITY, location_name="Valecourt")])[0]
    buyer = quotes.retail_holders(doc["simulation_state"]["world_model"]["economy"], CITY, "goods:food")
    owner_cash = B.cash_of(doc["simulation_state"]["world_economy"], haul["owner"])
    settled, said = hauling.delivered(doc["simulation_state"], _haul(doc))
    assert "surety" in said and settled[-1].type == "contract_settled"
    doc, _ = reduce(doc, settled)
    book = doc["simulation_state"]["world_economy"]
    assert _purse(doc) == start + haul["fee"] and _balanced(doc)
    assert book["contracts"][haul["contract"]]["state"] == "delivered" and B.cash_of(book, haul["contract"]) == 0
    assert B.cash_of(book, haul["owner"]) > owner_cash  # the seller is paid for the load
    assert sum(quotes.count_of(book, holder, CITY, "goods:food") for holder in buyer) == haul["units"]


def test_a_haul_given_up_forfeits_the_surety_to_the_seller_and_an_untaken_offer_lapses() -> None:
    doc = _haul_ready()
    doc, _ = reduce(doc, hauling.offers(doc["simulation_state"])[0])
    later = {**doc["simulation_state"], "environment": {**doc["simulation_state"].get("environment", {}),
                                                         "absolute_minutes": 24 * 60 * (market_trade.today(doc["simulation_state"]) + 1)}}
    assert [change.status for change in hauling.offers(later)[0]] == ["expired"]  # a day on, no one took it
    doc, _ = reduce(doc, accept_quest(doc["simulation_state"], _haul(doc)["quest_id"]).changes)
    haul = _haul(doc)["haul"]
    owner_cash = B.cash_of(doc["simulation_state"]["world_economy"], haul["owner"])
    doc, _ = reduce(doc, [c.QuestStatusChanged(quest_id=_haul(doc)["quest_id"], status="abandoned", by_log=True)])
    changes, _ = hauling.offers(doc["simulation_state"])
    assert [change.type for change in changes] == ["contract_settled"] and changes[0].outcome == "forfeit"
    doc, _ = reduce(doc, changes)
    book = doc["simulation_state"]["world_economy"]
    assert B.cash_of(book, haul["owner"]) == owner_cash + haul["deposit"] and _balanced(doc)
    assert hauling.offers(doc["simulation_state"]) == ([], [])  # the week's haul for that grain is spent


def test_a_haul_is_refused_when_the_purse_cannot_stand_surety() -> None:
    doc = _haul_ready()
    doc, _ = reduce(doc, hauling.offers(doc["simulation_state"])[0])
    deposit = _haul(doc)["haul"]["deposit"]
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=-(_purse(doc) - deposit + 1))])
    taken = accept_quest(doc["simulation_state"], _haul(doc)["quest_id"])
    assert taken.refused and "surety" in taken.lines[0]


# -- bounties ---------------------------------------------------------------------------------------------------------

def test_a_bounty_is_paid_by_its_settlements_treasury_within_its_cash() -> None:
    doc = _at(CITY)
    simulation = doc["simulation_state"]
    treasury = B.treasury_of(CITY)
    cash = B.cash_of(simulation["world_economy"], treasury)
    payer, can_pay = livelihood.bounty_payer(simulation, "npc:nobody", cash)
    assert payer == treasury and can_pay
    assert livelihood.bounty_payer(simulation, "npc:nobody", cash + 1) == (treasury, False)
    quest = {"payer": treasury, "giver_id": "npc:x"}
    # no one else pays a faction's bounty: what its treasury lacks is not minted
    assert market_trade.reward_paid(simulation, quest, cash + 5) == [(treasury, cash)]
    # two bounties of one treasury ending in one step share its cash
    spent: dict[str, int] = {}
    first = market_trade.reward_paid(simulation, quest, cash - 3, spent)
    second = market_trade.reward_paid(simulation, quest, cash - 3, spent)
    assert first == [(treasury, cash - 3)] and second == [(treasury, 3)]
    assert market_trade.reward_paid(simulation, quest, 10, spent) == []
    # A village keeps no tax: its market town a road away pays for the creatures on its roads, within its cash; with
    # none that can, the bounty is the world's (a council that raises nothing is never broke).
    village = _at(VILLAGE)
    simulation = village["simulation_state"]
    assert B.cash_of(simulation["world_economy"], B.treasury_of(VILLAGE)) == 0
    assert livelihood.bounty_payer(simulation, "npc:nobody", cash) == ("", True)  # no road links them here
    simulation["world_model"]["economy"]["routes"] = {"route:x": {"a": VILLAGE, "b": CITY, "days": 1}}
    assert livelihood.bounty_payer(simulation, "npc:nobody", cash) == (treasury, True)
    assert livelihood.bounty_payer(simulation, "npc:nobody", cash + 1) == ("", True)


# -- the turn ---------------------------------------------------------------------------------------------------------

def test_a_work_turn_runs_through_the_pipeline_and_a_craft_without_a_thing_asks_what() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn import TurnRequest, plan_action, run_planned_turn
    from app.apps.rpg.session.turn.resolution import resolve_turn

    doc = _at(CITY)
    reading = IntentCandidate(family="work", confidence=1.0, slots=ReadingSlots(quantity=3))
    planned = plan_action(reading)
    assert planned.mechanic == "work"
    resolved = resolve_turn(planned, doc, "I find work for three hours")
    assert resolved is not None and resolved.minutes == 180 and resolved.rolls
    result = run_planned_turn(doc, request=TurnRequest(kind="player_text", session_id="s:work", text="I work"),
                              planned=planned, reading=reading, resolution=resolved)
    after = result["session"]
    assert _purse(after) > _purse(doc) and _balanced(after)
    assert sum(livelihood.worked_today(after["simulation_state"]).values()) == 3
    asked = plan_action(IntentCandidate(family="craft", confidence=1.0))
    assert asked.mechanic == "craft" and not asked.target_id
    told = resolve_turn(asked, doc, "What can I make here?")
    assert told is not None and told.refused and told.lines[0].startswith("What would you make?")
