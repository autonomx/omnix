"""Crime and law, phase 3 (docs/rpg/design/crime-and-law.md, sections 6 and 12): places and who may be in them, locks,
trespass, strongboxes, floors and discoveries, on the starter town with a home and a smithy added."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import discover, law as L, locks, places as P, steal, strongbox, trespass
from app.apps.rpg.rules import routines, whose_place
from app.apps.rpg.rules.crime.consequences import crime_consequences
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.planning import PlannedAction

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "starter.json.gz"
SQUARE = "location:market-road:market-square"
FLAGON = "location:market-road:rusty-flagon"
HOME = "location:market-road:oriks-house"
SMITHY = "location:market-road:smithy"
ORIK, HILDE = "npc:orik", "npc:hilde"
TOWN = "faction:faction:market-road:town-council"
HAMMER = "item:iron-hammer"


def _place(place_id: str, name: str, services: list[str]) -> dict:
    return {"location_id": place_id, "name": name, "short_name": name.lower(), "aliases": [name.lower()],
            "description": name, "region_id": "region:market-road:town", "region_name": "Market Road",
            "deferred": False, "present_npcs": [], "services": services, "exits": {"market square": SQUARE},
            "environment": {"exposure": "indoor", "shelter": "sheltered"},
            "land": {"kind": "building", "setting": "plain", "terrain": "temperate"}}


def _person(npc_id: str, name: str, place: str) -> dict:
    return {"id": npc_id, "name": name, "role": "townsfolk", "description": name, "location_id": place,
            "species": "human", "personality": ["steady"], "speech_style": "plain", "goals": [], "relationships": {},
            "secrets": []}


def _town(doc: dict) -> dict:
    """The starter town with Orik's house (he sleeps there; out at the square by day) and Hilde's smithy (open 7 to
    18), each a road from the square, under the Town Council."""
    world = doc["simulation_state"]["world_model"]
    world["locations"][HOME] = _place(HOME, "Orik's House", [])
    world["locations"][SMITHY] = _place(SMITHY, "The Smithy", ["shop_goods"])
    world["npcs"][ORIK] = _person(ORIK, "Orik", HOME)
    world["npcs"][HILDE] = _person(HILDE, "Hilde", SMITHY)
    world["routines"] += [
        {"npc_id": ORIK, "schedule": [
            {"from_hour": 0, "to_hour": 7, "location_id": HOME, "activity": "asleep", "state": "asleep"},
            {"from_hour": 7, "to_hour": 19, "location_id": SQUARE, "activity": "hauling", "state": "awake"},
            {"from_hour": 19, "to_hour": 24, "location_id": HOME, "activity": "at supper", "state": "awake"}],
         "goals": []},
        {"npc_id": HILDE, "schedule": [
            {"from_hour": 0, "to_hour": 7, "location_id": FLAGON, "activity": "asleep upstairs", "state": "asleep"},
            {"from_hour": 7, "to_hour": 18, "location_id": SMITHY, "activity": "at the forge", "state": "awake"},
            {"from_hour": 18, "to_hour": 24, "location_id": FLAGON, "activity": "drinking", "state": "awake"}],
         "goals": []}]
    world["providers"][HILDE] = {"provider_id": HILDE, "provider_name": "Hilde", "aliases": ["hilde"],
                                 "location_id": SMITHY, "service_kinds": ["shop_goods"]}
    world["offers"][HILDE] = [{"offer_id": f"{HILDE}:hammer", "service_kind": "shop_goods", "provider_id": HILDE,
                               "provider_name": "Hilde", "label": "Iron Hammer", "price": {"gold": 0, "silver": 2,
                                                                                          "copper": 0},
                               "effects": {"items_added": [{"item_id": HAMMER, "name": "Iron Hammer", "quantity": 1,
                                                            "type": "tool"}]}}]
    world["routes"] += [{"id": "route:test:home", "from": SQUARE, "to": HOME, "travel_time": "2 minutes"},
                        {"id": "route:test:smithy", "from": SQUARE, "to": SMITHY, "travel_time": "3 minutes"}]
    world["locations"][SQUARE]["exits"].update({"orik's house": HOME, "the smithy": SMITHY})
    row = {"npc_ids": ["npc:aldric"], "group_id": "faction:market-road:town-council", "jail_id": "",
           "strictness": "normal", "corrupt": False}
    world["watch"] += [{**row, "location_id": HOME}, {**row, "location_id": SMITHY}]
    return doc


def _at(place: str = SQUARE, hour: float = 10, present: tuple[str, ...] = ()) -> dict:
    doc = _town(upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes()))))
    doc, _ = reduce(doc, [c.LocationChanged(location_id=place, location_name="Here"),
                          c.PresenceChanged(location_id=place, present_npc_ids=present)])
    doc["simulation_state"]["environment"]["absolute_minutes"] = int(hour * 60)
    return doc


def _sim(doc: dict) -> dict:
    return doc["simulation_state"]


def _of(changes, kind):
    return [change for change in changes if isinstance(change, kind)]


def _key(attempt, wanted) -> tuple[str, object]:
    for n in range(1, 300):
        got = attempt(str(n))
        if wanted(got):
            return str(n), got
    raise AssertionError("no such roll in 300 keys")


def test_a_shop_is_open_while_anyone_who_serves_there_is_at_work() -> None:
    # The Hollowmere playtest: the Charter Hall was locked from 17:00, its archivist at supper, its weigher at work.
    world = L.world_of(_sim(_at()))
    world["providers"][ORIK] = {"provider_id": ORIK, "location_id": SMITHY}
    days = {**routines.written_days(world), ORIK: [
        {"from_hour": 16, "to_hour": 21, "location_id": SMITHY, "state": "awake"},
        {"from_hour": 21, "to_hour": 6, "location_id": SMITHY, "state": "asleep"}]}
    assert P.hours(world, SMITHY, days=days) == ((7.0, 18.0), (16.0, 21.0))
    assert P.open_at(world, SMITHY, 20 * 60, days=days) and not P.open_at(world, SMITHY, 22 * 60, days=days)


def test_access_owners_and_hours_are_derived_from_routines_and_providers() -> None:
    world = L.world_of(_sim(_at()))
    assert whose_place.access(world, SQUARE) == "public" and whose_place.access(world, FLAGON) == "public"  # open air; an inn's room
    assert (whose_place.access(world, HOME), whose_place.owner_of(world, HOME)) == ("private", ORIK)
    assert (whose_place.access(world, SMITHY), whose_place.owner_of(world, SMITHY)) == ("shop", HILDE)
    assert P.hours(world, SMITHY) == ((7.0, 18.0),) and whose_place.owner_of(world, SQUARE) == ""
    assert P.has_strongbox(world, SMITHY) and P.has_strongbox(world, HOME) and not P.has_strongbox(world, SQUARE)
    world["locations"][FLAGON]["land"]["kind"] = "building"  # still an inn: its common room is anyone's
    assert whose_place.access(world, FLAGON) == "public"
    world["locations"][HOME]["land"]["kind"] = "site"  # a site is never anyone's to shut
    assert whose_place.access(world, HOME) == "public"
    world["locations"][HOME]["access"] = "restricted"
    assert whose_place.access(world, HOME) == "restricted"  # the world's word wins


def test_locks_follow_hours_and_households_and_a_key_opens_them() -> None:
    day, night = _sim(_at(hour=10)), _sim(_at(hour=20))
    assert P.locked(day, HOME) and not P.locked(night, HOME)  # Orik is out by day, at supper at home by night
    assert not P.locked(day, SMITHY) and P.locked(night, SMITHY)
    assert P.may_be_in(day, SMITHY) and not P.may_be_in(night, SMITHY) and not P.may_be_in(night, HOME)
    assert P.locked(day, P.strongbox_id(SMITHY))
    doc, _ = reduce(_at(hour=10), [c.ItemAdded(item_id="item:oriks-key", name="Orik's key", fields={"opens": HOME})])
    assert not P.locked(_sim(doc), HOME)


def test_going_in_where_the_hero_may_not_be_asks_first_and_a_lock_refuses() -> None:
    asked = trespass.entry(_sim(_at(hour=20)), HOME)
    assert asked is not None and "Orik's home" in asked.lines[0]
    assert asked.ask
    assert trespass.entry(_sim(_at(hour=20)), HOME, entering="sneak") is None
    locked = trespass.entry(_sim(_at(hour=10)), HOME, entering="open")
    assert locked is not None and "locked" in locked.lines[0] and not locked.ask
    assert trespass.entry(_sim(_at(hour=10)), SMITHY) is None  # a shop in its hours


def test_picking_a_lock_is_a_break_in_and_opens_it_until_the_owner_comes() -> None:
    doc = _at(hour=10)
    key, picked = _key(lambda k: locks.pick(_sim(doc), HOME, turn_key=k),
                       lambda got: any(isinstance(ch, c.LockOpened) for ch in got.changes))
    act = _of(picked.changes, c.ActCommitted)[0]
    assert act.kind == "break_in" and act.place_id == HOME and act.victim_id == ORIK and act.outcome == "done"
    assert _of(picked.changes, c.LockOpened)[0].until == 19 * 60  # Orik's day turns home at 19:00
    after, _ = reduce(doc, picked.changes)
    assert not P.locked(_sim(after), HOME)
    _, failed = _key(lambda k: locks.pick(_sim(doc), HOME, turn_key=k),
                     lambda got: not any(isinstance(ch, c.LockOpened) for ch in got.changes))
    assert _of(failed.changes, c.ActCommitted)[0].outcome == "failed"  # a try is a break-in, given or not
    assert locks.pick(_sim(doc), SMITHY, turn_key="x").refused  # open in its hours: no lock to pick


def test_going_in_openly_with_the_owner_home_is_warned_then_reported_on_the_next_turn() -> None:
    doc = _at(HOME, hour=20, present=(ORIK,))
    went = trespass.entered(_sim(doc), HOME, entering="open", turn_key="5")
    act = _of(went.changes, c.ActCommitted)[0]
    assert act.kind == "trespass" and act.decisions[0]["decision"] == "warn" and _of(went.changes, c.WarnedOff)
    assert "no business" in " ".join(went.lines)
    doc, _ = reduce(doc, went.changes)
    assert trespass.visit(_sim(doc))["warned"] and not trespass.still_there(_sim(doc), turn=5)[0]
    assert not trespass.still_there(_sim(doc), turn=6, going_to=SQUARE)[0]  # leaving now: nothing reported
    reported, said = trespass.still_there(_sim(doc), turn=6)
    assert _of(reported, c.ReportMade) and _of(reported, c.OffenceIdentified) and "watch" in said[0]
    left = trespass.leaving(_sim(doc), SQUARE)
    after, _ = reduce(doc, left)
    out, _ = crime_consequences(_sim(after), left, revision=9)
    assert any(isinstance(ch, c.MemoryNoted) and ch.event == "warned_off" for ch in out)
    assert any(isinstance(ch, c.RegardChanged) and ch.delta == -5 and ch.npc_id == ORIK for ch in out)
    assert not trespass.visit(_sim(after))


def test_a_witness_remembers_a_theft_as_what_they_saw_done() -> None:
    simulation = _sim(_at(SQUARE, hour=12))
    victim, witness = [npc for npc in simulation["world_model"]["npcs"]][:2]

    def told(outcome: str) -> list[str]:
        act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=victim,
                             day=0, minute=720, outcome=outcome, decisions=[{"npc_id": victim}, {"npc_id": witness}])
        out, _ = crime_consequences(simulation, [act], revision=1)
        return [change.text for change in _of(out, c.MemoryNoted)]

    mine, seen = told("done")
    assert mine.startswith("The hero stole ") and seen.startswith("I saw the hero steal ")
    assert told("failed")[1].startswith("I saw the hero try to steal ")


def test_asked_what_the_law_holds_against_them_the_hero_is_told_of_the_law_here() -> None:
    """The Hollowmere playtest: it was answered by how the groups regard the hero, two reports into a theft."""
    from app.apps.rpg.rules.player.requests import status

    def told(doc) -> str:
        return " ".join(status(_sim(doc), topics=("standing",)).lines)

    doc = _at(SQUARE, hour=12)
    assert "As far as you know, it holds nothing against you." in told(doc)
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="pickpocket", place_id=SQUARE, victim_id=ORIK, value=6,
                         day=0, minute=720, decisions=[])
    known = c.IncidentKnown(incident_id="inc:act:3:0", act_id="act:3:0", law_id=TOWN, kind="pickpocket", place_id=SQUARE,
                            victim_id=ORIK, value=6, how="reported", day=0)
    doc, _ = reduce(doc, [act, known, c.OffenceIdentified(incident_id="inc:act:3:0", law_id=TOWN, how="witness", day=0)])
    assert told(doc).startswith("Wanted by ") and " for picking a pocket" in told(doc)


def test_a_bribe_to_one_of_the_watch_who_has_not_stopped_the_hero_is_asked_about_first() -> None:
    """The Hollowmere playtest: a wanted hero's two silver "to look the other way" were taken as a present."""
    from app.apps.rpg.rules.crime import reach
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
    from app.apps.rpg.session.turn.corrections.trade import nothing_to_bribe
    from app.apps.rpg.session.turn.intent_line import Line

    from .test_crime_reach import ALDRIC, _wanted
    from .test_crime_reach import _at as _at_minute

    def read(doc, text: str, whom: str = ALDRIC):
        given = IntentCandidate(family="lend", target_id=whom, target_kind="person", confidence=0.9,
                                reason="model_reading", slots=ReadingSlots(finance="give", money="2 silver"))
        return nothing_to_bribe.apply(Line({}, _sim(doc), SceneView(()), text, [], [], [], readings=[given]))

    clean = _at_minute(SQUARE, present=(ALDRIC, ORIK))
    wanted = _wanted(clean)
    assert ALDRIC in reach.here_now(_sim(wanted), TOWN)
    asked = read(wanted, "I offer Aldric two silver to look the other way.")
    assert asked is not None and "nothing yet for the coin to buy off" in asked.question
    assert read(wanted, "I give Aldric two silver.") is None and read(clean, "I offer Aldric two silver to look the other way.") is None
    assert read(wanted, "I offer Orik two silver to look the other way.", ORIK) is None


def test_back_the_same_day_after_a_warning_the_household_calls_the_watch() -> None:
    doc, _ = reduce(_at(HOME, hour=20, present=(ORIK,)), [c.WarnedOff(place_id=HOME, day=0)])
    went = trespass.entered(_sim(doc), HOME, entering="open", turn_key="7")
    assert _of(went.changes, c.ActCommitted)[0].decisions[0]["decision"] == "call"
    assert _of(went.changes, c.OffenceIdentified)  # the call identifies it at once


def test_someone_coming_home_on_the_hero_notices_an_open_visit_and_not_a_strong_hidden_one() -> None:
    doc = _at(HOME, hour=18.5)
    for manner, band, noticed in (("open", "", True), ("hidden", "strong", False)):
        act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="trespass", place_id=HOME, victim_id=ORIK,
                             band=band, day=0, minute=18 * 60)
        there, _ = reduce(doc, [act, c.VisitChanged(visit={"place_id": HOME, "act_id": "act:3:0", "manner": manner,
                                                           "band": band, "warned": False})])
        came, lines = trespass.staying(_sim(there), before=18 * 60 + 50, after=19 * 60 + 10, turn=4)
        assert bool(_of(came, c.ActNoticed)) is noticed
        if noticed:
            assert _of(came, c.ActNoticed)[0].decision == "warn" and "Orik" in lines[0]
            after, _ = reduce(there, came)
            assert trespass.visit(_sim(after))["warned_turn"] == 4


def test_a_strongbox_is_locked_then_robbed_of_its_week_with_marked_things() -> None:
    doc = _at(SMITHY, hour=22)
    box = P.strongbox_id(SMITHY)
    assert steal.steal(_sim(doc), box, turn_key="1").refused
    doc, _ = reduce(doc, [c.LockOpened(target_id=box, until=23 * 60)])
    key, robbed = _key(lambda k: steal.steal(_sim(doc), box, turn_key=k),
                       lambda got: any(isinstance(ch, c.ItemAdded) for ch in got.changes))
    rolled = _of(robbed.changes, c.StrongboxRolled)[0]
    assert rolled.week == 0 and rolled.items
    added = _of(robbed.changes, c.ItemAdded)
    assert all(item.item_id.startswith(f"{HAMMER}!act:{key}:0") and item.fields["stolen_owner"] == HILDE
               for item in added)
    act = _of(robbed.changes, c.ActCommitted)[0]
    assert act.kind == "theft" and act.victim_id == HILDE and act.value > 0
    after, _ = reduce(doc, robbed.changes)
    assert strongbox.haul(_sim(after), SMITHY)["items"] == []
    again = steal.steal(_sim(after), box, turn_key="99")  # the same week: nothing more is rolled
    assert not _of(again.changes, c.StrongboxRolled)


def test_an_owned_floor_is_the_owners_but_what_the_hero_drops_stays_the_heros() -> None:
    from app.apps.rpg.rules.interactions.items import drop_item, pick_up

    doc = _at(SMITHY, hour=10, present=(HILDE,))
    doc["simulation_state"].setdefault("world_items", {}).setdefault("by_location", {})[SMITHY] = [
        {"item_id": "item:tongs", "name": "Tongs", "qty": 1, "value": 30}]
    assert pick_up(_sim(doc), "item:tongs").refused
    doc, _ = reduce(doc, [c.ItemAdded(item_id="item:tongs", name="Tongs")])
    dropped = drop_item(_sim(doc), "item:tongs")
    assert _of(dropped.changes, c.ItemDropped)[0].owner == "hero"
    doc, _ = reduce(doc, dropped.changes)
    back = pick_up(_sim(doc), "item:tongs")
    assert not back.refused and _of(back.changes, c.ItemPickedUp)[0].owner == "hero"
    key, took = _key(lambda k: steal.steal(_sim(doc), "item:tongs", turn_key=k),
                     lambda got: any(isinstance(ch, c.ItemPickedUp) for ch in got.changes))
    picked = _of(took.changes, c.ItemPickedUp)[0]
    assert picked.new_item_id == f"item:tongs!act:{key}:0" and picked.owner == ""
    after, _ = reduce(doc, took.changes)
    ground = _sim(after)["world_items"]["by_location"][SMITHY]
    assert [row.get("owner") for row in ground] == ["hero"]  # the hero's own still lies there


def test_one_line_takes_several_things_and_says_which_it_could_not() -> None:
    from app.apps.rpg.rules.interactions.items import each_of, pick_up

    doc = _at(SMITHY, hour=10, present=(HILDE,))
    doc["simulation_state"].setdefault("world_items", {}).setdefault("by_location", {})[SMITHY] = [
        {"item_id": f"item:{name.lower()}", "name": name, "qty": 3, "value": 30, **owner}
        for name, owner in (("Page", {"owner": "hero"}), ("Receipt", {"owner": "hero"}), ("Tongs", {}))]
    took = each_of(pick_up, _sim(doc), "item:page", (("item:receipt", 2), ("item:tongs", 0)))
    assert [(row.item_id, row.quantity) for row in _of(took.changes, c.ItemPickedUp)] == [("item:page", 1), ("item:receipt", 2)]
    assert not took.refused and len(took.lines) == 3 and "Tongs" in took.lines[-1]
    assert each_of(pick_up, _sim(doc), "item:tongs", (("item:nothing", 0),)).refused


def test_an_unseen_break_in_is_found_when_the_owner_comes_home_anonymous() -> None:
    doc = _at(SQUARE, hour=10)
    act = c.ActCommitted(act_id="act:2:0", law_id=TOWN, kind="break_in", place_id=HOME, victim_id=ORIK,
                         band="success", outcome="done", day=0, minute=10 * 60)
    doc, _ = reduce(doc, [act])
    assert discover.discoveries(_sim(doc), before=10 * 60, after=12 * 60) == ([], [])  # Orik is out
    found, _ = discover.discoveries(_sim(doc), before=18 * 60 + 50, after=19 * 60 + 10)
    known = _of(found, c.IncidentKnown)[0]
    assert known.how == "discovered" and known.incident_id == "inc:act:2:0" and not _of(found, c.OffenceIdentified)
    word = _of(found, c.WordMade)[0].word  # the hero's deed, found: told unnamed (news-and-reputation.md, section 9)
    sent = _of(found, c.WordTransmitted)[0].transmission
    assert word["actor"] == "hero" and word["act"] == "offence" and sent["kind"] == "found" and not sent["named"]
    after, _ = reduce(doc, found)
    assert discover.discoveries(_sim(after), before=19 * 60, after=20 * 60) == ([], [])  # found once
    assert L.legal_status(_sim(after), TOWN).warrant == "clear"


def test_a_travel_turn_asks_first_and_going_in_anyway_is_the_act() -> None:
    from app.apps.rpg.session.turn.resolution import resolve_turn

    doc = _at(SQUARE, hour=20)
    asked = resolve_turn(PlannedAction(mechanic="travel", target_id=HOME), doc, "")
    assert asked.refused and [card.action.get("enter") for card in asked.choices] == ["open", "sneak"]
    went = resolve_turn(PlannedAction(mechanic="travel", target_id=HOME, entering="open"), doc, "")
    assert not went.refused and _of(went.changes, c.ActCommitted)[0].kind == "trespass"
    after, _ = reduce(doc, went.changes)
    assert trespass.visit(_sim(after))["place_id"] == HOME
    gone = resolve_turn(PlannedAction(mechanic="travel", target_id=SQUARE), after, "")
    assert any(isinstance(ch, c.VisitChanged) and ch.visit is None for ch in gone.changes)


def test_the_law_section_keeps_its_phase_three_parts() -> None:
    assert LB.PHASE_PARTS[3] == (LB.WARNED, LB.LOCKS, LB.HAULS)


def test_the_town_map_marks_a_home_and_a_shut_shop_with_their_locks() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.world.map_condition import shut_markers

    objects = [SimpleNamespace(id=f"obj:{n}", x=100 * n, y=100, location_id=place)
               for n, place in enumerate((HOME, SMITHY, SQUARE), 1)]
    definition = SimpleNamespace(objects=tuple(objects))  # what the marks read of a town's map
    visible = {item.id for item in objects}
    by_day = {m.object_id: m.label for m in shut_markers(definition, _sim(_at(hour=10)), visible)}
    assert by_day == {"obj:1": "Private, locked"}  # the smithy open, the square anyone's
    by_night = {m.object_id: m.label for m in shut_markers(definition, _sim(_at(hour=20)), visible)}
    assert by_night == {"obj:1": "Private", "obj:2": "Shut, locked"}  # Orik home and awake: shut, not locked


def test_a_strongbox_coin_comes_from_its_owners_account_and_the_book_stays_balanced() -> None:
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.foundation.state.sections import copper_in

    doc = _at(SMITHY, hour=22)
    doc["simulation_state"]["world_model"]["locations"][SMITHY]["owner_id"] = "npc:elara"  # a holder of the market
    box = P.strongbox_id(SMITHY)
    doc, _ = reduce(doc, [c.LockOpened(target_id=box, until=23 * 60)])
    robbed = steal.steal(_sim(doc), box, turn_key="4")
    rolled = _of(robbed.changes, c.StrongboxRolled)[0]
    assert rolled.coins > 0 and rolled.owner_account
    paid = _of(robbed.changes, c.PurseChanged)[0]
    assert paid.delta_copper == rolled.coins and paid.counterparty == strongbox.account(SMITHY)
    after, _ = reduce(doc, robbed.changes)
    purse = copper_in(_sim(after)["player_state"]["currency"])
    assert B.balanced(_sim(after)["world_economy"], purse) and strongbox.coin_in(_sim(after), SMITHY) == 0


def test_an_unseen_act_from_before_word_is_found_as_the_towns_talk_not_the_heros_deed() -> None:
    doc = _at(SQUARE, hour=10)
    act = c.ActCommitted(act_id="act:2:0", law_id=TOWN, kind="break_in", place_id=HOME, victim_id=ORIK,
                         band="success", outcome="done", day=0, minute=10 * 60)
    doc, _ = reduce(doc, [act])
    _sim(doc)["word"] = {"records": {"upgraded": True, "day": 1, "people_before": [], "dead_before": []}}
    found, _ = discover.discoveries(_sim(doc), before=18 * 60 + 50, after=19 * 60 + 10)
    word = _of(found, c.WordMade)[0].word  # an upgraded campaign: no word for the past (news-and-reputation.md, 15)
    assert word["actor"] == "" and word["act"] == "told" and not word["incident"] and not _of(found, c.WordTransmitted)


def test_a_clumsy_try_costs_the_trust_of_the_awake_only() -> None:
    from app.apps.rpg.rules.checks import check

    def noticed(doc: dict, kind: str) -> tuple[list[str], str]:
        for key in range(200):
            tried = check(_sim(doc), kind, turn_key=f"t{key}", difficulty=30)
            if tried.band == "failure":
                return [change.npc_id for change in tried.changes if isinstance(change, c.RegardChanged)], " ".join(tried.lines)
        raise AssertionError("no failure in 200 keys")

    for kind in ("pick_lock", "sneak"):
        assert noticed(_at(SQUARE, hour=12, present=(ORIK,)), kind)[0] == [ORIK]
        assert noticed(_at(HOME, hour=27, present=(ORIK,)), kind)[0] == []  # asleep: nothing seen
    assert "no one here is awake" in noticed(_at(HOME, hour=27, present=(ORIK,)), "sneak")[1]


def test_a_clumsy_try_costs_a_parent_s_trust_nothing(monkeypatch) -> None:
    """The Hollowmere playthrough: the hero's mother and brother thought less of them for a sneak past the wardens."""
    from app.apps.rpg.foundation.state import kin
    from app.apps.rpg.rules.checks import check

    monkeypatch.setattr(kin, "kin_of", lambda simulation, who: {ORIK: {"close": True}} if who == "hero" else {})
    doc = _at(SQUARE, hour=12, present=(ORIK,))
    tried = next(one for key in range(200)
                 if (one := check(_sim(doc), "sneak", turn_key=f"t{key}", difficulty=30)).band == "failure")
    assert not [change for change in tried.changes if isinstance(change, c.RegardChanged)]
