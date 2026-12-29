"""Crime and law, phase 4 (docs/rpg/design/crime-and-law.md, sections 11 and 14): bounties on the hero, their reserve
and how they close, hunters on the road, pardons, and wanted people the hero takes in."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as book
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.fight import FightTurn
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.crime import bounties as B, cells, dealings, hunters as H, law as L, record as R, wanted as W
from app.apps.rpg.rules.crime.consequences import crime_consequences
from app.apps.rpg.rules.crime.tick import law_tick
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.trade import purse
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.foundation.state.law_book import BOUNTY_HUNTERS

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "starter.json.gz"
SQUARE = "location:market-road:market-square"
ROAD = "location:market-road:brushland"
FAR = "location:market-road:the-glimmerdeep"
TOWN = "faction:faction:market-road:town-council"
OUTLAW = "npc:outlaw"


def _at(place: str = SQUARE, hour: float = 10) -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    doc, _ = reduce(doc, [c.LocationChanged(location_id=place, location_name="Here"),
                          c.PresenceChanged(location_id=place, present_npc_ids=())])
    doc["simulation_state"]["environment"]["absolute_minutes"] = int(hour * 60)
    return doc


def _sim(doc: dict) -> dict:
    return doc["simulation_state"]


def _of(changes, kind):
    return [change for change in changes if isinstance(change, kind)]


def _offence(doc: dict, kind: str, n: int, *, value: int = 0, place: str = SQUARE, day: int = 0) -> dict:
    incident = f"inc:test:{kind}:{n}"
    sim = _sim(doc)
    known = R.known(TOWN, incident, kind, place_id=place, value=value, day=day)
    doc, _ = reduce(doc, [known])
    doc, _ = reduce(doc, R.identify(_sim(doc), law_id=TOWN, incident_id=incident, kind=kind, how="caught",
                                    value=value))
    del sim
    return doc


def _apply(doc: dict, changes) -> dict:
    doc, _ = reduce(doc, list(changes))
    return doc


def _meal(doc: dict) -> int:
    return L.meal(_sim(doc))


def _balanced(doc: dict) -> bool:
    sim = _sim(doc)
    return not market_trade.active(sim) or book.balanced(market_trade.book_of(sim), purse(sim))


def _key(attempt, wanted) -> tuple[str, object]:
    for n in range(1, 400):
        got = attempt(str(n))
        if wanted(got):
            return str(n), got
    raise AssertionError("no such roll in 400 keys")


def test_a_killing_posts_a_bounty_of_a_hundred_meals_reserved_from_the_treasury() -> None:
    doc = _offence(_at(), "killing", 1)
    changes, lines = B.postings(_sim(doc))
    posted = _of(changes, c.BountyPosted)
    assert len(posted) == 1 and posted[0].amount == B.KILLING_MEALS * _meal(doc)
    assert posted[0].bounty_id == f"bounty:{TOWN}:0:1" and "price" in lines[0]
    doc = _apply(doc, changes)
    record = B.open_record(_sim(doc), TOWN)
    assert record["amount"] == posted[0].amount and L.legal_status(_sim(doc), TOWN).bounty == "active"
    assert L.cases(_sim(doc), TOWN)["inc:test:killing:1"]["bounty"] == posted[0].bounty_id
    assert _balanced(doc)
    reserve = book.cash_of(market_trade.book_of(_sim(doc)), posted[0].bounty_id)
    assert not market_trade.active(_sim(doc)) or reserve == posted[0].amount
    assert B.postings(_sim(doc)) == ([], [])  # one open record; its offences are covered


def test_small_offences_wait_until_forty_meals_are_outstanding_then_post_twice_the_fine() -> None:
    doc = _offence(_at(), "trespass", 1)
    assert B.postings(_sim(doc)) == ([], [])
    doc = _offence(doc, "theft", 2, value=30 * _meal(doc))  # 5 meals and twice the value: past 40
    changes, _ = B.postings(_sim(doc))
    posted = _of(changes, c.BountyPosted)[0]
    due = L.fine_due(L.open_offences(_sim(doc), TOWN))
    assert posted.amount == 2 * due and sorted(posted.incident_ids) == ["inc:test:theft:2", "inc:test:trespass:1"]


def test_a_second_offence_open_a_week_and_a_second_smuggling_post_too() -> None:
    doc = _offence(_offence(_at(), "trespass", 1), "trespass", 2)
    assert B.postings(_sim(doc)) == ([], [])
    doc["simulation_state"]["environment"]["absolute_minutes"] += 7 * L.MINUTES_PER_DAY
    posted = _of(B.postings(_sim(doc))[0], c.BountyPosted)[0]
    assert posted.amount == B.MIN_MEALS * _meal(doc)  # at least 20 meals
    smuggled = _offence(_offence(_at(), "smuggling", 1, value=50 * _meal(doc)), "smuggling", 2,
                        value=10 * _meal(doc))
    posted = _of(B.postings(_sim(smuggled))[0], c.BountyPosted)[0]
    assert posted.amount == 60 * _meal(doc)  # the goods' worth


def test_a_later_killing_raises_the_bounty_once_and_a_clear_warrant_withdraws_it() -> None:
    doc = _offence(_at(), "theft", 1, value=20 * _meal(_at()))  # 45 meals owed: a bounty of 90
    doc = _apply(doc, B.postings(_sim(doc))[0])
    first = B.open_record(_sim(doc), TOWN)
    assert first["amount"] == 90 * _meal(doc)
    doc = _offence(doc, "killing", 2)
    changes, lines = B.postings(_sim(doc))
    withdrawn, posted = _of(changes, c.BountyWithdrawn), _of(changes, c.BountyPosted)
    assert withdrawn[0].how == "raised" and withdrawn[0].bounty_id == first["bounty_id"] and "raised" in lines[0]
    assert posted[0].amount == B.KILLING_MEALS * _meal(doc) and posted[0].bounty_id.endswith(":2")
    doc = _apply(doc, changes)
    doc = _offence(doc, "killing", 3)
    assert B.postings(_sim(doc)) == ([], [])  # raised once: already a killing's
    open_ids = [row["incident_id"] for row in L.open_offences(_sim(doc), TOWN)]
    doc = _apply(doc, [c.OffenceSettled(law_id=TOWN, incident_ids=open_ids, how="pardoned")])
    changes, _ = B.postings(_sim(doc))
    assert [(w.how, w.bounty_id) for w in _of(changes, c.BountyWithdrawn)] == [("cleared", posted[0].bounty_id)]
    doc = _apply(doc, changes)
    assert not B.open_record(_sim(doc), TOWN) and _balanced(doc)
    assert not book.part_of(market_trade.book_of(_sim(doc)), posted[0].bounty_id)  # the emptied reserve removed


def test_the_tick_posts_and_customs_only_laws_and_the_cells_post_none() -> None:
    doc = _offence(_at(), "killing", 1)
    minute = L.now(_sim(doc))
    changes, told = law_tick(_sim(doc), before=minute, after=minute + 10)
    assert _of(changes, c.BountyPosted) and any("price" in line for line in told)
    jailed = _apply(doc, cells.jail(_sim(doc), TOWN, went_quietly=True)[0])
    assert cells.held(_sim(jailed)) and B.postings(_sim(jailed)) == ([], [])


def test_the_first_detention_closes_the_record_paid_to_hunters_or_withdrawn() -> None:
    doc = _offence(_at(), "killing", 1)
    doc = _apply(doc, B.postings(_sim(doc))[0])
    bounty = B.open_record(_sim(doc), TOWN)["bounty_id"]
    taken, lines = cells.jail(_sim(doc), TOWN, went_quietly=True, hunters=True)
    assert [p.bounty_id for p in _of(taken, c.BountyPaid)] == [bounty] and "hunters hand you over" in lines[-1]
    paid = _apply(doc, taken)
    assert L.bounty_record(_sim(paid), TOWN)["status"] == "paid" and _balanced(paid)
    assert B.postings(_sim(paid)) == ([], [])  # the killing stays open, covered: no second reward
    walked, _ = cells.jail(_sim(doc), TOWN, went_quietly=True)
    assert [(w.how, w.bounty_id) for w in _of(walked, c.BountyWithdrawn)] == [("detained", bounty)]
    assert _balanced(_apply(doc, walked))


def test_an_escape_renews_the_pursuit_at_once() -> None:
    doc = _offence(_at(), "killing", 1)
    doc = _apply(doc, B.postings(_sim(doc))[0])
    doc = _apply(doc, cells.jail(_sim(doc), TOWN, went_quietly=True, hunters=True)[0])
    key, out = _key(lambda k: cells.escape(_sim(doc), "pick_lock", turn_key=k),
                    lambda got: any(isinstance(ch, c.Released) and not ch.served for ch in got.changes)
                    and not any(isinstance(ch, c.Jailed) for ch in got.changes))
    posted = _of(out.changes, c.BountyPosted)
    assert len(posted) == 1 and posted[0].amount == B.KILLING_MEALS * _meal(doc)
    escape = f"inc:act:{key}:escape"
    assert escape in posted[0].incident_ids and "inc:test:killing:1" in posted[0].incident_ids
    escaped = _apply(doc, out.changes)
    assert B.open_record(_sim(escaped), TOWN)["bounty_id"] == posted[0].bounty_id


def _hunted(place: str = ROAD) -> dict:
    doc = _offence(_at(), "killing", 1)
    doc = _apply(doc, B.postings(_sim(doc))[0])
    return _apply(doc, [c.LocationChanged(location_id=place, location_name="Here"),
                        c.PresenceChanged(location_id=place, present_npc_ids=())])


def test_hunters_ride_the_laws_roads_and_bring_the_hero_in() -> None:
    doc = _hunted()
    assert H.reach(L.world_of(_sim(doc)), TOWN) == {"region:market-road:town", "region:market-road:trade-road"}
    assert H.chance(_sim(doc), B.KILLING_MEALS * _meal(doc)) == 25
    key, law_id = _key(lambda k: H.due(_sim(doc), turn_key=k), bool)
    assert law_id == TOWN
    assert H.due(_sim(_hunted(FAR)), turn_key=key) == ""  # beyond the law's roads
    changes, lines, _ = H.met(_sim(doc), TOWN, turn_key=key)
    opened = _of(changes, c.EncounterOpened)[0]
    assert opened.encounter["kind"] == BOUNTY_HUNTERS and opened.encounter["law_id"] == TOWN and "bounty hunters" in lines[0]
    doc = _apply(doc, changes)
    sim = _sim(doc)
    combat = sim["combat_state"]
    assert combat["active"] is True and combat["law"] == TOWN and combat["hunters"].startswith("bounty:")
    names = dict(dealings.choices(sim))
    assert names["law:go_quietly"] == "Surrender"
    # offered only to greedy hunters, and only when the purse holds their price (never offered and then refused)
    assert ("law:bribe" in names) == (H.greediest(sim) >= H.GREEDY and purse(sim) >= H.price(sim, TOWN))
    if H.greediest(sim) >= H.GREEDY:
        rich = _apply(doc, [c.PurseChanged(delta_copper=H.price(sim, TOWN), reason="test", counterparty="mint:test")])
        assert "law:bribe" in dict(dealings.choices(_sim(rich)))
    assert fight(sim, action="pay", turn_key="t").refused  # hunters ask no toll
    surrendered = fight(sim, action="go_quietly", turn_key="t")
    assert _of(surrendered.changes, c.Jailed) and _of(surrendered.changes, c.BountyPaid)
    after = _apply(doc, surrendered.changes)
    assert L.bounty_record(_sim(after), TOWN)["status"] == "paid" and _balanced(after)


def test_hunters_take_a_bribe_from_a_greedy_one_and_leave_the_hero_be_for_a_fortnight() -> None:
    doc = _hunted()
    key, _ = _key(lambda k: H.due(_sim(doc), turn_key=k), bool)
    doc = _apply(doc, H.met(_sim(doc), TOWN, turn_key=key)[0])
    doc["simulation_state"]["wayside"]["encounter"]["greed"] = {"x": 2}
    assert fight(_sim(doc), action="bribe", turn_key="t").refused
    doc["simulation_state"]["wayside"]["encounter"]["greed"] = {"x": 5}
    doc = _apply(doc, [c.PurseChanged(delta_copper=200 * _meal(doc), reason="test", counterparty="mint:test")])
    paid = fight(_sim(doc), action="bribe", turn_key="t")
    assert not paid.refused
    coin = _of(paid.changes, c.PurseChanged)[0]
    assert coin.delta_copper == -(B.KILLING_MEALS * _meal(doc) // 2) and coin.counterparty == "sink:bribes"
    off = _of(paid.changes, c.HuntersBribed)[0]
    assert off.until == L.now(_sim(doc)) + H.OFF_DAYS * L.MINUTES_PER_DAY
    after = _apply(doc, paid.changes)
    assert B.open_record(_sim(after), TOWN)  # the record stands
    assert all(H.due(_sim(after), turn_key=str(n)) == "" for n in range(60))  # bribed off


def test_losing_to_hunters_is_the_cells_and_pays_them() -> None:
    doc = _hunted()
    key, _ = _key(lambda k: H.due(_sim(doc), turn_key=k), bool)
    doc = _apply(doc, H.met(_sim(doc), TOWN, turn_key=key)[0])
    doc = _apply(doc, [c.HpChanged(delta=-95)])
    doc["simulation_state"]["combat_state"]["participants"]["player"]["hp"] = 5
    for n in range(40):
        turn = fight(_sim(doc), action="defend", turn_key=f"lose:{n}")
        doc = _apply(doc, turn.changes)
        if _of(turn.changes, c.Jailed):
            assert _of(turn.changes, c.BountyPaid) and "hunters beat you down" in " ".join(turn.lines)
            return
    raise AssertionError("the hunters never brought the hero down")


def _outlaw(doc: dict, *, alive_only: bool, place: str = SQUARE) -> dict:
    world = _sim(doc)["world_model"]
    world["npcs"][OUTLAW] = {"id": OUTLAW, "name": "Vell", "role": "outlaw", "description": "A wanted outlaw.",
                             "location_id": place, "species": "human", "personality": [], "speech_style": "plain",
                             "goals": [], "relationships": {}, "secrets": [],
                             "wanted_by": {"law_id": TOWN, "reward_meals": 30, "alive_only": alive_only}}
    return doc


def _beaten(doc: dict) -> dict:
    """The outlaw yielded in a fight the hero just won, here."""
    here = routines.hero_location(_sim(doc))
    doc = _apply(doc, [c.PresenceChanged(location_id=here, present_npc_ids=(OUTLAW,))])
    doc["simulation_state"]["combat_state"] = {
        "active": False, "ended_reason": "enemy_side_defeated", "encounter_id": "combat:test",
        "participants": {OUTLAW: {"npc_id": OUTLAW, "side": "enemy", "kind": "person", "hp": 0,
                                  "status": "yielded"}}}
    return doc


def test_wanted_people_are_on_the_board_and_fighting_them_is_no_assault() -> None:
    doc = _outlaw(_at(), alive_only=True)
    sim = _sim(doc)
    assert W.wanted(sim) == [OUTLAW] and W.terms(sim, OUTLAW)["reward_meals"] == 30
    assert dict(dealings.choices(sim))["law:board"] == "Read the wanted board"
    empty = _sim(_at())  # nobody on it: no card, and an answer to a player who asks
    assert "law:board" not in dict(dealings.choices(empty)) and "law:board" in dict(dealings.readable(empty))
    assert dealings.deal(empty, "law:board", turn_key="1").lines == ["The board at the post lists no one wanted."]
    read = dealings.deal(sim, "law:board", turn_key="1")
    assert any("Vell" in line and "alive." in line for line in read.lines)
    from app.apps.rpg.rules.crime.acts import assault, killing

    assert assault(sim, OUTLAW, turn_key="1") == ([], [])
    assert _of(killing(sim, OUTLAW, turn_key="1"), c.ActCommitted)  # alive only: finishing is a killing
    dead_or_alive = _sim(_outlaw(_at(), alive_only=False))
    assert killing(dead_or_alive, OUTLAW, turn_key="1") == []


TOMAS, ELARA, ALDRIC = "npc:tomas", "npc:elara", "npc:aldric"


def _in_the_square(*others: str, victim: str = TOMAS, asleep: str = "") -> dict:
    """The market square at ten, with ``victim`` and ``others`` there, and ``asleep`` sleeping there."""
    doc = _at()
    if asleep:
        world = _sim(doc)["world_model"]
        world["routines"] = [*(row for row in world["routines"] if row["npc_id"] != asleep), {
            "npc_id": asleep, "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": SQUARE, "state": "asleep"}]}]
    return _apply(doc, [c.PresenceChanged(location_id=SQUARE, present_npc_ids=(victim, *others))])


def _opened(doc: dict, *, target: str = "Tomas", **more) -> FightTurn:
    turn = fight(_sim(doc), action=more.pop("action", "attack"), target_ref=target, turn_key="7", **more)
    assert turn is not None and not turn.refused, turn
    return turn


def test_attacking_a_townsperson_is_an_assault_the_watch_knows_of_when_a_guard_saw_it() -> None:
    from app.apps.rpg.rules.crime.reach import law_first

    doc = _in_the_square(ELARA, ALDRIC)
    turn = _opened(doc)
    changes = turn.changes
    act, = _of(changes, c.ActCommitted)
    assert (act.kind, act.law_id, act.victim_id, act.outcome) == ("assault", TOWN, TOMAS, "done")
    assert {row["npc_id"]: row["decision"] for row in act.decisions}[ALDRIC] == "arrest"
    assert TOMAS not in {row["npc_id"] for row in act.decisions}  # in the fight: they decide nothing
    assert len(_of(changes, c.OffenceIdentified)) == 1
    assert "Captain Aldric saw the attack." in " ".join(turn.lines)
    assert sorted(row.npc_id for row in _of(changes, c.RegardChanged) if row.reason == "saw_an_attack") == [ALDRIC, ELARA]
    doc = _apply(doc, changes)
    status = L.legal_status(_sim(doc), TOWN)
    assert status.warrant == "wanted" and status.fine_due == 20 * _meal(doc)

    assert _sim(doc)["combat_state"]["charged"] is True and law_first(_sim(doc), turn_key="8") is None  # still fighting
    again = fight(_sim(doc), action="attack", target_ref="Tomas", turn_key="8")
    assert again is not None and _of(again.changes, c.ActCommitted) == []  # one fight, one charge

    _sim(doc)["combat_state"].update(active=False, ended_reason="enemy_side_defeated")
    stopped = law_first(_sim(doc), turn_key="9")
    assert stopped is not None and _of(stopped[0], c.StopMade)  # and once it is over the watch stops the hero


def test_an_assault_no_guard_saw_waits_for_whoever_reports_it() -> None:
    doc = _in_the_square(ELARA)
    changes = _opened(doc).changes
    act, = _of(changes, c.ActCommitted)
    assert act.kind == "assault" and [row["npc_id"] for row in act.decisions] == [ELARA]
    assert _of(changes, c.OffenceIdentified) == []
    assert L.legal_status(_sim(_apply(doc, changes)), TOWN).warrant != "wanted"


def test_an_attack_is_an_assault_however_it_is_made() -> None:
    from app.apps.rpg.rules.ability_use import FightEffect

    for more in ({"action": "charge"}, {"action": "throw", "thing": "Firepot", "harm": {"damage_min": 1, "damage_max": 2}},
                 {"action": "ability", "ability": FightEffect(strikes=True), "ability_name": "Heavy Blow"}):
        act, = _of(_opened(_in_the_square(ELARA), **more).changes, c.ActCommitted)
        assert act.kind == "assault", more


def test_no_assault_where_the_hero_did_not_open_the_fight_on_a_townsperson_under_a_law() -> None:
    begun = _in_the_square(ALDRIC)
    assert _of((theirs := _opened(begun, action="confront", started_by_them=True)).changes, c.ActCommitted) == []
    met = fight(_sim(_apply(begun, theirs.changes)), action="attack",
                target_ref="Tomas", turn_key="8")
    assert met is not None and _of(met.changes, c.ActCommitted) == []  # self-defence
    stranger = _in_the_square(ALDRIC)
    _sim(stranger)["world_model"]["npcs"][TOMAS]["stranger"] = "encounter:1"
    assert _of(_opened(stranger).changes, c.ActCommitted) == []  # someone met on the road
    wanted = _outlaw(_in_the_square(ALDRIC, victim=OUTLAW), alive_only=True)
    assert _of(_opened(wanted, target="Vell").changes, c.ActCommitted) == []
    lawless = _at(FAR)
    _sim(lawless)["world_model"]["npcs"][TOMAS]["location_id"] = FAR
    lawless = _apply(lawless, [c.PresenceChanged(location_id=FAR, present_npc_ids=(TOMAS,))])
    assert L.law_at(_sim(lawless), FAR) == "" and _of(_opened(lawless).changes, c.ActCommitted) == []


def test_an_assault_wakes_whoever_slept_there_and_they_think_of_it_as_anyone_awake_does() -> None:
    from app.apps.rpg.rules import people_memory

    doc = _in_the_square(ELARA, asleep=ELARA)
    changes = _opened(doc).changes
    act, = _of(changes, c.ActCommitted)
    assert [row["npc_id"] for row in act.decisions] == [ELARA]
    assert [row.npc_id for row in _of(changes, c.RegardChanged) if row.reason == "saw_an_attack"] == [ELARA]
    kept = people_memory.witnessed(_sim(_apply(doc, changes)), changes, revision=2)
    assert (ELARA, people_memory.SAW_ATTACK) in [(row.npc_id, row.event) for row in kept]


def test_a_killing_under_a_law_wakes_whoever_reports_it_and_they_keep_it_as_a_witness_does() -> None:
    from app.apps.rpg.rules import people_memory
    from app.apps.rpg.rules.family.news import news_of
    from app.apps.rpg.rules.word.deeds import presence

    doc = _at()
    people = _sim(doc)["world_model"]["npcs"]
    victim, sleeper, kin = "npc:victim", "npc:elara", "npc:tomas"
    people[victim] = {"id": victim, "name": "Vell", "location_id": SQUARE,
                      "kin": [{"id": "kin:v-t", "tie": "sibling", "with": kin}]}
    days = [row for row in _sim(doc)["world_model"]["routines"] if row["npc_id"] != sleeper]
    _sim(doc)["world_model"]["routines"] = [*days, {"npc_id": sleeper, "schedule": [
        {"from_hour": 0, "to_hour": 24, "location_id": SQUARE, "state": "asleep"}]}]
    doc = _apply(doc, [c.PresenceChanged(location_id=SQUARE, present_npc_ids=(victim, sleeper))])
    _sim(doc)["combat_state"] = {
        "active": False, "ended_reason": "enemy_side_defeated", "encounter_id": "combat:test",
        "participants": {victim: {"npc_id": victim, "side": "enemy", "kind": "person", "hp": 0, "status": "yielded"}}}
    assert presence(_sim(doc))["awake"] == [victim]
    turn = fight(_sim(doc), action="attack", target_ref="Vell", turn_key="1")
    act, = _of(turn.changes, c.ActCommitted)
    assert act.kind == "killing" and [row["npc_id"] for row in act.decisions] == [sleeper]
    assert [row.npc_id for row in _of(turn.changes, c.RegardChanged) if row.reason == "saw_an_attack"] == [sleeper]
    after = _sim(_apply(doc, turn.changes))
    seen = presence(after)
    assert seen["awake"] == []
    kept = people_memory.witnessed(after, turn.changes, revision=2, seen=seen)
    assert (sleeper, people_memory.SAW_KILLING) in [(row.npc_id, row.event) for row in kept]
    sent, = _of(news_of(after, turn.changes, seen=seen), c.KinNewsSent)
    assert [(row["to"], row["blamed"]) for row in sent.records] == [(kin, True)]


def test_a_wanted_person_taken_in_follows_the_hero_to_the_cells_for_the_reward() -> None:
    doc = _beaten(_outlaw(_at(ROAD), alive_only=True, place=ROAD))
    offered = dict(dealings.choices(_sim(doc)))
    assert offered[f"law:take_in:{OUTLAW}"] == "Take in Vell"
    taken = dealings.deal(_sim(doc), f"law:take_in:{OUTLAW}", turn_key="1")
    assert _of(taken.changes, c.EscortChanged)[0].npc_id == OUTLAW
    doc = _apply(doc, taken.changes)
    assert "law:deliver" not in dict(dealings.choices(_sim(doc)))  # not at a post of the law
    doc = _apply(doc, [c.LocationChanged(location_id=SQUARE, location_name="Square")])
    minute = L.now(_sim(doc))
    assert routines.whereabouts(_sim(doc), minute)[OUTLAW].location_id == SQUARE  # with the hero
    assert dict(dealings.choices(_sim(doc)))["law:deliver"] == "Hand over Vell"
    before = purse(_sim(doc))
    handed = dealings.deal(_sim(doc), "law:deliver", turn_key="2")
    delivered = _of(handed.changes, c.PersonDelivered)[0]
    assert (delivered.npc_id, delivered.alive, delivered.place_id) == (OUTLAW, True, SQUARE)
    doc = _apply(doc, handed.changes)
    assert purse(_sim(doc)) == before + 30 * _meal(doc) and _balanced(doc)
    assert not W.escort(_sim(doc)) and W.wanted(_sim(doc)) == []
    assert routines.whereabouts(_sim(doc), minute)[OUTLAW] == routines.Whereabouts(SQUARE, "held")
    from app.apps.rpg.rules.quest.progress import _holds

    assert _holds({"deliver_person": OUTLAW}, _sim(doc), handed.changes, {})


def test_one_wanted_dead_or_alive_is_claimed_at_a_post_once() -> None:
    doc = _outlaw(_at(), alive_only=False)
    doc["simulation_state"]["world_model"]["npcs"][OUTLAW]["dead"] = True
    assert dict(dealings.choices(_sim(doc)))[f"law:claim:{OUTLAW}"] == "Claim the reward for Vell"
    claimed = dealings.deal(_sim(doc), f"law:claim:{OUTLAW}", turn_key="1")
    assert _of(claimed.changes, c.PersonDelivered)[0].alive is False
    doc = _apply(doc, claimed.changes)
    assert f"law:claim:{OUTLAW}" not in dict(dealings.choices(_sim(doc)))


def test_a_pardon_quest_done_settles_every_open_offence_and_the_bounty_is_withdrawn() -> None:
    doc = _offence(_offence(_at(), "killing", 1), "theft", 2, value=10)
    doc = _apply(doc, B.postings(_sim(doc))[0])
    quest = {"quest_id": "quest:pardon", "title": "A pardon", "status": "active", "pardon": TOWN}
    doc["simulation_state"].setdefault("quest_state", {}).setdefault("quests", []).append(quest)
    done = [c.QuestStatusChanged(quest_id="quest:pardon", status="completed")]
    out, _ = crime_consequences(_sim(doc), done, revision=1)
    settled = _of(out, c.OffenceSettled)[0]
    assert settled.how == "pardoned" and sorted(settled.incident_ids) == ["inc:test:killing:1", "inc:test:theft:2"]
    doc = _apply(doc, out)
    assert L.legal_status(_sim(doc), TOWN).warrant == "clear"
    assert _of(B.postings(_sim(doc))[0], c.BountyWithdrawn)[0].how == "cleared"
    assert LB.OPEN == "open"


def test_a_journey_onto_the_laws_road_meets_its_hunters(monkeypatch) -> None:
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    doc = _hunted(SQUARE)
    northern = "location:market-road:northern-road"
    monkeypatch.setattr(H, "MOST_CHANCE", 100)
    monkeypatch.setattr(H, "BASE_CHANCE", 100)
    went = resolve_turn(PlannedAction(mechanic="travel", target_id=northern), doc, "")
    opened = _of(went.changes, c.EncounterOpened)
    assert opened and opened[0].encounter["kind"] == BOUNTY_HUNTERS
    after, _ = reduce(doc, went.changes)
    assert _sim(after)["combat_state"]["hunters"] and routines.hero_location(_sim(after)) == northern


def test_publication_checks_a_wanted_persons_terms() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.genesis.worlds.world_play_sections import _wanted_by_ok

    sections = SimpleNamespace(watch=[SimpleNamespace(group_id="faction:market-road:town-council")])
    assert _wanted_by_ok({"law_id": TOWN, "reward_meals": 30, "alive_only": False}, sections)
    assert not _wanted_by_ok({"law_id": TOWN, "reward_meals": 0}, sections)
    assert not _wanted_by_ok({"law_id": "faction:faction:nobody", "reward_meals": 30}, sections)
    assert not _wanted_by_ok({"law_id": TOWN, "reward_meals": True}, sections)


def test_a_private_bounty_is_an_avengers_own_price_ridden_for_from_their_region() -> None:
    """family.md, section 5: a feud's avenger who can pay posts a price with no incident, from their own account;
    its hunters bring no cells and take no bribe, and its end gives the reserve back."""
    from app.apps.rpg.rules.economy.market_trade import person_account

    doc = _at()
    sim = _sim(doc)
    meal = _meal(doc)
    avenger = next(npc for npc in sorted(sim["world_model"]["npcs"])
                   if person_account(sim, npc)[1] >= B.MIN_MEALS * meal)
    account, cash = person_account(sim, avenger)
    posted = B.private_posted(sim, avenger)
    assert [(change.law_id, change.from_account, change.incident_ids) for change in posted] == [
        (B.private_law(avenger), account, [])]
    assert posted[0].amount == min(B.PRIVATE_MEALS * meal, cash)
    doc = _apply(doc, posted)
    assert B.private_posted(_sim(doc), avenger) == []  # one open at a time
    assert B.postings(_sim(doc)) == ([], [])  # never one of the law's records
    doc = _apply(doc, [c.LocationChanged(location_id=ROAD, location_name="Here"),
                       c.PresenceChanged(location_id=ROAD, present_npc_ids=())])
    region = sim["world_model"]["locations"][sim["world_model"]["npcs"][avenger]["location_id"]]["region_id"]
    assert region in H.private_reach(L.world_of(_sim(doc)), B.private_law(avenger))
    key, law_id = _key(lambda k: H.due(_sim(doc), turn_key=k), bool)
    assert law_id == B.private_law(avenger)
    changes, lines, _ = H.met(_sim(doc), law_id, turn_key=key)
    assert "blood debt" in lines[0]
    met = _apply(doc, changes)
    combat = _sim(met)["combat_state"]
    assert combat["active"] is True and not combat.get("law") and not combat.get("hunters")
    assert not H.bribable(_sim(met), law_id)
    before = book.cash_of(market_trade.book_of(_sim(doc)), account)
    withdrawn = _apply(doc, B.private_withdrawn(_sim(doc), avenger))
    assert book.cash_of(market_trade.book_of(_sim(withdrawn)), account) == before + posted[0].amount
    assert _balanced(withdrawn)
