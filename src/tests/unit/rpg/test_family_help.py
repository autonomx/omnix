"""What family and close friends give a hero in need (docs/rpg/improvements-after-vesper-9.md, 3), on the starter town's
Frost Haven: Bryn is the hero's mother and Tomas their brother, asleep under one roof; Elara, their sister, lives apart."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import rest, survival
from app.apps.rpg.rules.dialogue.plan import build_plan
from app.apps.rpg.rules.economy import market_trade, thrift, trade
from app.apps.rpg.rules.family import acts, help as H, offered
from app.apps.rpg.rules.intent.reading import SceneEntity, SceneView
from app.apps.rpg.session.turn.intent_help import help_asked
from app.apps.rpg.session.turn.suggestions import suggestions
from tests.unit.rpg.test_crime_reach import _at

HAVEN = "location:market-road:frost-haven"
TOWN = "location:market-road:frostpine-hollow"
MOTHER, BROTHER, SISTER = "npc:bryn", "npc:tomas", "npc:elara"
NOON, EVENING, NIGHT, DAWN = 12 * 60, 18 * 60, 22 * 60, 6 * 60
TIES = [{"id": "kin:m", "kind": "parent", "a": MOTHER, "b": "hero", "since": 0, "source": "made"},
        {"id": "kin:b", "kind": "sibling", "a": "hero", "b": BROTHER, "since": 0, "source": "made"},
        {"id": "kin:s", "kind": "sibling", "a": "hero", "b": SISTER, "since": 0, "source": "made"}]


def _day(npc_id: str, place: str, *, bed: str) -> dict[str, Any]:
    return {"npc_id": npc_id, "schedule": [
        {"from_hour": 0, "to_hour": 6, "location_id": bed, "activity": "asleep", "state": "asleep", "kind": "home"},
        {"from_hour": 6, "to_hour": 24, "location_id": place, "activity": "about", "state": "awake", "kind": "leisure"}]}


def _family(minute: int = NOON, *, day: int = 3, hunger: int = 70, coin: int = 0, here: tuple[str, ...] = (MOTHER, BROTHER, SISTER)) -> dict:
    doc = _at(HAVEN, day * 1440 + minute, here)
    sim = doc["simulation_state"]
    world = sim["world_model"]
    others = [row for row in world["routines"] if row["npc_id"] not in {MOTHER, BROTHER, SISTER, "npc:marta"}]
    world["routines"] = [*others, _day(MOTHER, HAVEN, bed=HAVEN), _day(BROTHER, HAVEN, bed=HAVEN),
                         _day(SISTER, HAVEN, bed="location:market-road:market-square")]
    sim["family"] = {"ties": {row["id"]: row for row in TIES}}
    sim["survival"] = {**sim["survival"], "hunger": hunger}
    purse = {"gold": 0, "silver": 0, "copper": coin}
    sim["player_state"]["currency"] = purse
    if "currency" in (carried := sim["player_state"].get("inventory_state") or {}):
        carried["currency"] = dict(purse)
    return doc


def _go_on(doc: dict, changes: list, *, to: int | None = None) -> dict:
    doc, _ = reduce(copy.deepcopy(doc), list(changes))
    if to is not None:
        doc["simulation_state"]["environment"]["absolute_minutes"] = to
    return doc


def _sim(doc: dict) -> dict:
    return doc["simulation_state"]


def _hunger(doc: dict) -> int:
    return int(survival.body_of(_sim(doc))["hunger"])


def _account(doc: dict) -> int:
    return B.cash_of(market_trade.book_of(_sim(doc)), B.households_of(TOWN))


def _stock(doc: dict) -> int:
    book, model = market_trade.book_of(_sim(doc)), market_trade.model_of(_sim(doc))
    foods = model["settlements"][TOWN]["accept"]["food"]
    return sum(int(count) for holder in book["holders"].values() for market in (holder.get("counts") or {}).values()
               for definition, count in market.items() if definition in foods)


def _all_coin(doc: dict) -> int:
    book = market_trade.book_of(_sim(doc))
    ledger = book["ledger"]
    return sum(int(row["amount"]) if isinstance(row, dict) else int(row) for row in (ledger.get(B.MINTED) or {}).values())


def test_at_noon_a_parent_offers_food_and_the_hero_eats_it() -> None:
    doc = _family()
    assert offered.meal_now(_sim(doc), MOTHER)
    [row] = offered.told(_sim(doc), MOTHER, "Good day, mother.")
    assert "food" in row["help_they_offer"] and "bed" not in row["help_they_offer"]
    plan = build_plan(_sim(doc), MOTHER, "Good day, mother.")
    assert plan is not None and any("help_they_offer" in fact for fact in plan.context()["common_knowledge"])
    account, stock, coin = _account(doc), _stock(doc), _all_coin(doc)
    eaten = acts.act(_sim(doc), MOTHER, "meal")
    assert not eaten.refused and "gives you" in eaten.lines[0]
    after = _go_on(doc, eaten.changes)
    assert _hunger(after) <= _hunger(doc) - 35
    assert _account(after) < account and _stock(after) < stock and _all_coin(after) == coin
    assert trade.purse(_sim(after)) == 0
    assert _sim(after)["family"]["helped"] == {MOTHER: {"meal": 3}}


def test_one_meal_a_day_from_one_household_and_a_sister_apart_still_helps() -> None:
    doc = _family()
    after = _go_on(doc, acts.act(_sim(doc), MOTHER, "meal").changes)
    _sim(after)["survival"]["hunger"] = 70
    for npc_id, said in ((MOTHER, "has fed you today already"), (BROTHER, "of the same household, has fed you")):
        again = acts.act(_sim(after), npc_id, "meal")
        assert again.refused and said in again.lines[0] and not again.changes
        assert "help_given_today" in offered.told(_sim(after), npc_id, "Hello.")[0]
    assert not acts.act(_sim(after), SISTER, "meal").refused
    tomorrow = _go_on(after, [], to=4 * 1440 + NOON)
    assert not acts.act(_sim(tomorrow), BROTHER, "meal").refused


def test_the_same_evening_a_bed_and_one_a_night() -> None:
    doc = _family()
    fed = _go_on(doc, acts.act(_sim(doc), MOTHER, "meal").changes, to=3 * 1440 + NIGHT)
    assert offered.bed_now(_sim(fed), MOTHER)
    assert "a bed for tonight" in offered.told(_sim(fed), MOTHER, "Good evening.")[0]["help_they_offer"]
    promised = acts.act(_sim(fed), MOTHER, "bed")
    assert not promised.refused and not promised.changes  # it reserves nothing
    slept = rest.rest(_sim(fed), "sleep")
    assert not slept.refused and slept.kind == "room" and "the bed" in slept.lines[0]
    assert [change for change in slept.changes if isinstance(change, c.HelpGiven)] == [c.HelpGiven(npc_id=MOTHER, what="bed", day=3)]
    late = _go_on(fed, slept.changes, to=4 * 1440 + 120)
    assert rest.rest(_sim(late), "sleep").kind != "room"  # a second bed the same night
    assert acts.act(_sim(late), SISTER, "bed").refused
    assert rest.rest(_sim(_go_on(late, [], to=4 * 1440 + NIGHT)), "sleep").kind == "room"


def test_a_bed_at_two_in_the_morning_is_the_day_befores() -> None:
    doc = _family(120, day=4)
    slept = rest.rest(_sim(doc), "sleep")  # both asleep by then: the bed is given all the same
    assert slept.kind == "room"
    evening = _go_on(doc, slept.changes, to=4 * 1440 + NIGHT)
    assert rest.rest(_sim(evening), "sleep").kind == "room"


def test_no_bed_by_day_or_where_nobody_close_sleeps() -> None:
    assert H.bed_here(_sim(_family(NOON))) == ({}, None)
    doc = _family(NIGHT)
    _sim(doc)["family"] = {}
    assert H.bed_here(_sim(doc)) == ({}, None)
    apart = _family(NIGHT)
    assert acts.act(_sim(apart), SISTER, "bed").lines == ["Elara has no bed to give you."]
    assert not acts.act(_sim(apart), SISTER, "meal").refused


@pytest.mark.parametrize("short", ["money", "food"])
def test_an_empty_account_or_market_gives_nothing_and_makes_nothing(short: str) -> None:
    doc = _family()
    economy = market_trade.book_of(_sim(doc))
    if short == "money":
        economy["households"][B.households_of(TOWN)]["cash"] = 0
    else:
        for holder in economy["holders"].values():
            holder["counts"] = {}
    refused = acts.act(_sim(doc), MOTHER, "meal")
    assert refused.refused and not refused.changes and "would feed you, but" in refused.lines[0]
    assert not offered.meal_now(_sim(doc), MOTHER)


def test_who_gives_nothing() -> None:
    doc = _family()
    _sim(doc)["relationship_state"] = {MOTHER: {"trust": -5}, "npc:mira": {"trust": 75}}
    assert acts.act(_sim(doc), MOTHER, "meal").refused
    assert acts.act(_sim(_family(120)), BROTHER, "meal").lines == ["Tomas is asleep."]
    assert H.close_to(_sim(doc), "npc:mira") and not H.close_to(_sim(doc), "npc:kael")
    assert not offered.meal_now(_sim(_family(coin=500)), MOTHER)  # who can pay is offered nothing
    assert not acts.act(_sim(_family(coin=500)), MOTHER, "meal").refused  # and may still ask


def test_a_stranger_and_the_stall_point_to_the_coarse_ration() -> None:
    doc = _family(coin=1)
    [row] = offered.told(_sim(doc), "npc:mira", "I'm hungry and have no money.")
    assert "coarse ration" in row["the_cheapest_food_here"]
    assert offered.told(_sim(doc), "npc:mira", "Nice weather.") == ()
    assert offered.told(_sim(_family(hunger=10)), "npc:mira", "I'm hungry.") == ()
    sold = trade.buy(_sim(doc), f"stall:{TOWN}:ration", f"stall:{TOWN}")
    assert sold is not None and sold.refused and "a coarse ration" in sold.lines[1]
    coarse = trade.buy(_sim(_family(coin=0)), f"stall:{TOWN}:coarse_ration", f"stall:{TOWN}")
    assert coarse is not None and coarse.refused and len(coarse.lines) == 1
    assert thrift.short_of_food(_sim(doc)) and thrift.short_of_bed(_sim(doc))


SCENE = SceneView(entities=(
    SceneEntity(entity_id=MOTHER, kind="person", names=("Captain Bryn", "Bryn"), here=True),
    SceneEntity(entity_id="npc:marta", kind="person", names=("Marta",), here=True)), focus_id=MOTHER)


@pytest.mark.parametrize("line,kin", [
    ("Could I have something to eat?", "meal"), ("I ask Bryn for some food.", "meal"), ("Can you spare a meal?", "meal"),
    ("Do you have anything to eat?", "meal"), ("Please feed me, mother.", "meal"), ("I accept her food.", "meal"),
    ("I eat with her.", "meal"), ("Can I sleep here tonight?", "bed"), ("I ask Bryn for a bed for the night.", "bed"),
    ("May I stay the night at your place?", "bed"), ("Do you have a spare bed?", "bed"),
    ("I'm hungry.", ""), ("How much is a meal?", ""), ("Where can I get something to eat?", ""),
    ("I buy a meal.", ""), ("I ask Marta for some food.", ""), ("Can I sleep with you?", ""),
    ("What did you eat today?", ""), ("I sleep until morning.", ""), ("I take the food from the stall and run.", ""),
    ("Bryn, could you spare some bread for me?", "meal"), ("Mother, may I eat with you?", "meal"), ("Give me something to eat, please.", "meal"),
    ("I ask Captain Bryn if I can have some food", "meal"), ("Would you share your supper with us?", "meal"), ("I need some food.", "meal"),
    ("I haven't eaten in two days. Do you have any food?", "meal"), ("Is there anything to eat here?", "meal"),
    ("May I have a bed for the night?", "bed"), ("Can you put me up for the night?", "bed"), ("I need somewhere to sleep", "bed"),
    ("Could you let me sleep on your floor tonight?", "bed"), ("I ask Bryn if I can stay the night", "bed"), ("I beg Bryn for a place to sleep.", "bed"),
    # food and beds given, carried, talked of or threatened for are the model's to read
    ("Bryn, do you know who poisoned the food?", ""), ("Do you have news about the food shipment?", ""), ("I give some bread to Bryn", ""),
    ("I share some food with Bryn", ""), ("Can I bring you some food, mother?", ""), ("Can you carry the food?", ""),
    ("Have you eaten breakfast?", ""), ("Bryn, can you help me find food for the village?", ""), ("Can we talk over dinner?", ""),
    ("I give some food to the beggar", ""), ("Do you like my bread?", ""), ("Give me your bread or I'll cut you", ""),
    ("Give me some bread or I'll cut you", ""), ("Is there trouble with the bread supply?", ""), ("Could you spare some food for the beggar?", ""),
    ("I ask Bryn for news of the food.", ""), ("I ask Bryn who took the bread.", ""), ("I eat with my knife.", ""), ("When I eat with you, I feel safe.", ""),
    ("Do you have some bread to deliver?", ""), ("Please don't give me any food.", ""), ("I take the food to the beggar.", ""),
    ("Can we stay here and watch the gate tonight?", ""), ("Do you have a bed bug problem?", ""), ("Can I stay here?", ""),
    ("Can you make the bed?", ""), ("Is there a bed of roses in the garden?", ""), ("Did you sleep here last night?", "")])
def test_what_a_line_asks_of_family(line: str, kin: str) -> None:
    reading = help_asked(_sim(_family()), SCENE, line, sure=0.9)
    assert (reading.slots.kin if reading else "") == kin
    assert reading is None or reading.target_id == MOTHER


ALONE = SceneView(entities=(SceneEntity(entity_id=MOTHER, kind="person", names=("Captain Bryn", "Bryn"), here=True),
                            SceneEntity(entity_id="npc:tom", kind="person", names=("Tom",), here=False)))


@pytest.mark.parametrize("line,kin", [
    ("I didn't ask you for food.", ""), ("I won't beg you for food!", ""), ("I can\u2019t ask you for food.", ""),
    ("I don't want to ask for food.", ""), ("I ask Bryn not to give me food.", ""), ("I'm not here to ask for a bed.", ""),
    ("I ask the innkeeper for some food.", ""), ("I ask Tom to give me some food.", ""), ("Tom, do you have any food?", ""),
    ("Should I ask the reeve for food?", ""), ("Did you ask the reeve for food?", ""), ("Could I share some food with you?", ""),
    ("We need food, medicine and blankets for the refugees.", ""), ("I look in the cupboard. Is there any food?", ""),
    ("I'll have dinner with Pell", ""), ("I take their food.", ""), ("The children ask for food.", ""), ("I ask my sister for food.", ""),
    ("I go to the tavern and ask the innkeeper for a bed for the night.", ""), ("If I ask you for food, will you be angry?", ""),
    ("I have no coin, could I have some food?", "meal"), ("I can't pay. Can you spare a meal?", "meal"), ("Could I ask you for some food?", "meal"),
    ("I sit down and ask her for something to eat.", "meal"), ("Ask Bryn for a bed for the night", "bed"), ("I ask politely for some food.", "meal"),
    ("I ask my mother for food.", "meal"), ("I need some food, please, mother", "meal"), ("Can I join you for dinner?", "meal"),
    ("Can't you spare some bread?", "meal"), ("Could you not give me a bed for the night?", "bed"),
    ("I have no money and need something to eat.", "meal"), ("I ask if there is any food.", "meal"),
    ("Why won't you give me some food?", ""), ("Why would you give me food?", ""),
    ("Do you have any food to spare?", "meal"), ("Do you have anything I could eat?", "meal"), ("Would you cook me a meal?", "meal"),
    ("I'd like something to eat.", "meal"), ("Do you think I could have some food?", "meal"), ("I ask mother for food and a bed.", "meal"),
    ("Last night I asked: could I have some food?", ""), ("Next week can I join you for dinner?", ""), ("Innkeeper, could I have some food?", ""),
    ("I ask her if I can have dinner with her daughter.", ""), ("The refugees are hungry and we need food.", ""),
    ("Is there food here that the soldiers missed?", ""), ("I'll have dinner with Oskar tonight, mother.", ""),
    ("We are hungry and we need food.", "meal"), ("I'll have dinner with you tonight, mother.", "meal"), ("Is there any food here that I could eat?", "meal"),
    ("You asked about the road, but could I have some food?", "meal"),
    ("Do you mind if I sleep here tonight?", "bed"), ("I need a place to stay tonight.", "bed"), ("Can I sleep by the fire tonight?", "bed"),
    ("Can I sleep in your spare room?", "bed"), ("Is there a bed free tonight?", "bed")])
def test_who_is_asked_and_whether_it_is_asked_at_all(line: str, kin: str) -> None:
    """The build's second review: refusals, others' requests and those put to somebody who isn't here are the model's to
    read; ordinary ways to ask are heard."""
    reading = help_asked(_sim(_family()), ALONE, line, sure=0.5)
    assert (reading.slots.kin if reading else "") == kin
    assert reading is None or reading.target_id == MOTHER


def test_another_act_the_model_is_sure_of_stands() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate

    home, away = _sim(_family()), _sim(_family())
    away["world_model"]["npcs"][MOTHER]["home_settlement_id"] = "location:nowhere"
    line = "I go to the tavern and ask for a bed."

    def read(simulation: dict, family: str, confidence: float, text: str = line) -> bool:
        row = IntentCandidate(family=family, confidence=confidence)
        return help_asked(simulation, ALONE, text, sure=0.5, readings=[row]) is not None

    assert not read(home, "move", 0.95) and not read(home, "steal", 0.6)
    assert read(home, "move", 0.3) and read(home, "talk", 0.95) and read(home, "buy", 0.9)
    assert read(home, "rest", 0.9, "Can I sleep here tonight?")


def test_an_innkeepers_guest_is_not_fed_by_the_brother_standing_by() -> None:
    """The build's third review: a line that names nobody is put to whom the model says, and a meal the purse covers is
    bought; a line that names the brother, or a purse too light, is his."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate

    def asked(line: str, reading: IntentCandidate, *, coin: int = 500, focus: str | None = None, home: str = "",
              seller: str = "npc:marta") -> bool:
        doc = _family(coin=coin)
        if home:
            _sim(doc)["world_model"]["npcs"][BROTHER]["location_id"] = home
        _sim(doc)["world_model"].setdefault("providers", {})[seller] = {"id": seller, "name": "Marta", "active": True}
        _sim(doc)["world_model"].setdefault("offers", {})[seller] = [
            {"offer_id": f"offer:{kind}", "label": kind, "service_kind": kind, "price": {"copper": 20}} for kind in ("meal", "lodging")]
        scene = SceneView((SceneEntity(BROTHER, "person", ("Tomas",), here=True), SceneEntity("npc:marta", "person", ("Marta",), here=True),
                           SceneEntity("offer:meal", "offer", ("Stew",), here=True)), focus_id=focus)
        return help_asked(_sim(doc), scene, line, sure=0.5, readings=[reading]) is not None

    stew, room, other = (IntentCandidate(family="buy", target_id=target, target_kind="offer", confidence=0.95)
                         for target in ("offer:meal", "offer:lodging", "offer:rope"))
    said = IntentCandidate(family="talk", target_id="npc:marta", target_kind="person", confidence=0.95)
    for line, reading in (("Could I have a meal, please?", stew), ("Can I get some supper?", stew), ("I'd like a bed for the night.", room),
                          ("Do you have a bed for the night?", room), ("Could I have some food?", said),
                          ("I sit at the counter and ask for a bed for the night.", said), ("Barkeep, do you have any food?", said)):
        assert not asked(line, reading), line
    assert asked("Could I have a meal, please?", stew, coin=0) and asked("Could I have a meal, please?", other)
    assert asked("Tomas, could I have a meal?", stew) and asked("Tomas, could I have a meal?", said)
    assert asked("Could I have a meal, please?", stew, focus=BROTHER)
    # The fourth review: talked with away from home he has nothing to give, and a purchase may name no ware.
    assert not asked("Could I have a meal, please?", stew, focus=BROTHER, home="location:nowhere")
    assert not asked("Could I have a meal, please?", IntentCandidate(family="buy", confidence=0.95))
    assert asked("Tomas, could I have a meal?", stew, home="location:nowhere")
    # The fifth review: a stall sells, and is no person.
    assert not asked("Could I have a meal, please?", IntentCandidate(family="buy", confidence=0.95), focus=BROTHER,
                     home="location:nowhere", seller="stall:location:inn:food")


def test_the_heros_own_meal_eaten_at_home_is_their_own() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate

    def asked(line: str, target: str | None) -> bool:
        row = IntentCandidate(family="use_item", target_id=target, target_kind="item" if target else None, confidence=0.95)
        return help_asked(_sim(_family()), ALONE, line, sure=0.5, readings=[row]) is not None

    assert not asked("I eat the meal.", "item:ration") and not asked("I eat the supper", "item:ration")
    assert asked("I eat the meal.", None) and asked("I eat your supper", "item:ration") and asked("I eat with her.", "item:ration")


def test_the_cards_of_a_hero_in_need() -> None:
    def cards(doc: dict) -> list[str]:
        return [row.label for row in suggestions(doc)]

    assert "Eat with Captain Bryn" in cards(_family())
    assert not any(label.startswith(("Eat with", "Sleep in", "Ask Captain Bryn")) for label in cards(_family(coin=500, hunger=10)))
    assert any(label.startswith("Sleep in the bed Captain Bryn") for label in cards(_family(NIGHT)))


def test_a_hero_they_take_for_somebody_else_is_offered_nothing_of_theirs() -> None:
    from app.apps.rpg.rules.intrigue import state as S
    from tests.unit.rpg.test_intrigue_law import _hooded

    masked = _hooded(_family(NIGHT), seen=S.B.FOOLED, who=(MOTHER, BROTHER, SISTER))
    assert H.bed_here(_sim(masked)) == ({}, None)
    dined = _hooded(_family(NOON), seen=S.B.FOOLED, who=(MOTHER, BROTHER, SISTER))
    assert not offered.meal_now(_sim(dined), MOTHER) and offered.meal_now(_sim(_family(NOON)), MOTHER)
    assert acts.act(_sim(dined), MOTHER, "meal").refused
    known = _hooded(_family(NIGHT), seen=S.B.KNOWS, who=(MOTHER, BROTHER, SISTER))
    assert H.bed_here(_sim(known))[1] is not None
