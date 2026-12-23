"""What damages the world's buildings by itself, and what is spared (docs/rpg/design/building-and-places.md, sections 4,
5 and 13): fires by the size of the settlement and the setting, a town taken by storm, a siege, and the word of it."""
from __future__ import annotations

from copy import deepcopy

from app.apps.rpg.foundation.state import changes as c, places_book as B
from app.apps.rpg.rules import settings
from app.apps.rpg.rules.economy import events, market_trade
from app.apps.rpg.rules.places import causes, works_told
from app.apps.rpg.rules.places.causes import FIRE, WAR
from app.apps.rpg.rules.places.spared import HERO, KEPT, LAST, QUEST, spared
from app.apps.rpg.rules.places.works import places_day
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.rules.word.world import places_word
from tests.unit.rpg import places_world as w

DAY = 12


def _fire(doc: dict, day: int = DAY, **event: object) -> dict:
    key, row = events.record("fire", "settlement", w.TOWN, day, "chance")
    return w.made(doc, c.EconomicEventStarted(event_id=key, event={**row, **event}))


def _politics(doc: dict, **parts: dict) -> dict:
    doc = deepcopy(doc)
    section = w.sim(doc).setdefault("politics", {})
    for name, rows in parts.items():
        section[name] = {**(section.get(name) or {}), **rows}
    return doc


# -- a fire's chance --------------------------------------------------------------------------------------------------
def test_a_fire_breaks_out_as_often_as_the_size_and_the_setting_say() -> None:
    for size, days in events.FIRE_DAYS.items():
        broke = [sum(events.breaks_out(size, f"m{market}", day, 7, develop) for market in range(20) for day in range(1000))
                 for develop in (0, 50, 100)]
        assert broke[0] == 0 and abs(broke[2] - 20_000 / days) < 5 * (20_000 / days) ** 0.5 and broke[1] < broke[2]
    assert not events.breaks_out("hamlets", "m", 1, 7, 100)


def test_the_setting_is_read_at_any_moment_and_costs_a_hardcore_campaign_nothing() -> None:
    doc = w.document()
    assert settings.amount(w.sim(doc), "settlements_develop") == 100
    setting = next(row for row in settings.SETTINGS if row.key == "settlements_develop")
    assert [option.value for option in setting.options] == ["off", "slow", "normal"] and setting.harder == 0


# -- a cause's day ----------------------------------------------------------------------------------------------------
def test_a_fire_begins_where_the_game_master_said_and_harms_one_building_of_a_village() -> None:
    doc = _fire(w.document(), building=w.SMITHY)
    [hit] = causes.hits(w.sim(doc), DAY)
    assert (hit.settlement, hit.cause, hit.count, hit.first) == (w.TOWN, FIRE, 1, w.SMITHY)
    [change] = causes.damage(w.sim(doc), DAY)
    assert (change.place_id, change.cause, change.day) == (w.SMITHY, FIRE, DAY)
    assert causes.damage(w.sim(doc), DAY) == [change]  # the same day always comes out the same
    assert causes.damage(w.sim(doc), DAY + 1) == []  # a fire burns on its first day


def test_a_place_mended_or_burnt_today_is_left_alone() -> None:
    doc = _fire(w.document(), building=w.SMITHY)
    picked = causes.damage(w.sim(doc), DAY, mended=[w.SMITHY])
    assert w.SMITHY not in {change.place_id for change in picked}
    burnt = w.made(doc, c.PlaceConditionChanged(place_id=w.SMITHY, condition="damaged", cause="author", day=DAY))
    assert w.SMITHY not in {change.place_id for change in causes.damage(w.sim(burnt), DAY)}


def test_a_stormed_town_loses_buildings_the_day_after_and_one_that_opened_its_gate_none() -> None:
    def war(how: str) -> dict:
        return _politics(w.document(), wars={"war:x": {"a": "p", "b": "q", "occupied": {
            w.TOWN: {"by": "p", "since": DAY - 1, "how": how}}}})

    [hit] = causes.hits(w.sim(war("stormed")), DAY)
    assert (hit.settlement, hit.cause, hit.by, hit.count) == (w.TOWN, WAR, "p", 1)
    assert causes.hits(w.sim(war("stormed")), DAY + 1) == []
    for how in ("gate", "held", "starved"):
        assert causes.hits(w.sim(war(how)), DAY) == []


def test_a_siege_breaks_one_building_a_step_every_ten_days() -> None:
    doc = _politics(w.document(), sieges={"siege:x": {"by": "force:x", "place": w.TOWN, "since": 1}},
                    forces={"force:x": {"polity": "p"}})
    days = [day for day in range(2, 40) if causes.hits(w.sim(doc), day)]
    assert days == [12, 22, 32]
    [hit] = causes.hits(w.sim(doc), 12)
    assert (hit.by, hit.steps_k) == ("p", (1000,))
    [change] = causes.damage(w.sim(doc), 12)
    assert change.condition == "damaged" and change.cause == WAR


def test_steps_come_in_the_shares_the_plan_gives() -> None:
    from random import Random

    rng = Random(3)
    drawn = [causes._steps(rng, causes.FIRE_STEPS_K) for _ in range(5000)]
    assert [round(drawn.count(steps) / 500) for steps in (1, 2, 3)] == [6, 3, 1]


# -- what is spared (section 5) ---------------------------------------------------------------------------------------
def test_the_last_inn_the_authors_own_and_the_heros_house_are_held_to_damaged() -> None:
    doc = w.document()
    assert spared(w.sim(doc), w.INN, DAY) == LAST and spared(w.sim(doc), w.BARN, DAY) == ""
    kept = deepcopy(doc)
    w.sim(kept)["world_model"].setdefault("place_works", {}).setdefault("places", {})[w.BARN] = {"keeps": True}
    assert spared(w.sim(kept), w.BARN, DAY) == KEPT
    home = w.made(doc, c.HoldingChanged(holding_id="holding:1", record={
        "kind": "house", "settlement": w.TOWN, "state": "held", "place_id": w.BARN, "tenure": "own"}))
    assert spared(w.sim(home), w.BARN, DAY) == HERO


def test_a_place_a_quest_names_is_spared_while_the_quest_is_open() -> None:
    doc = deepcopy(w.document())
    quests = w.sim(doc).setdefault("quest_state", {}).setdefault("quests", [])
    quests.append({"quest_id": "q", "status": "active", "steps": [{"location_id": w.BARN}]})
    assert spared(w.sim(doc), w.BARN, DAY) == QUEST
    quests[-1]["status"] = "completed"
    assert spared(w.sim(doc), w.BARN, DAY) == ""


def test_a_spared_place_can_be_hit_and_goes_no_further_than_damaged() -> None:
    doc = w.document()
    change = causes.harmed(w.sim(doc), w.INN, 3, cause=FIRE, day=DAY)
    assert change.condition == B.DAMAGED
    after = w.sim(w.made(doc, change))
    assert causes.harmed(after, w.INN, 3, cause=FIRE, day=DAY + 1) is None
    assert w.INN not in causes.candidates(after, w.TOWN, DAY + 1) and w.INN in causes.candidates(w.sim(doc), w.TOWN, DAY)
    assert causes.harmed(w.sim(doc), w.BARN, 3, cause=FIRE, day=DAY).condition == B.RUINED


def test_the_settlements_own_ground_is_never_picked_and_a_room_goes_with_its_house() -> None:
    picked = causes.candidates(w.sim(w.document()), w.TOWN, DAY)
    assert w.TOWN not in picked and w.LOFT not in picked and {w.SMITHY, w.INN, w.HALL, w.BARN} <= set(picked)


def test_the_game_masters_fire_starts_only_in_a_building_the_hero_knows() -> None:
    doc = w.at_minute(w.document(), 5 * w.DAY)
    payload = {"kind": "fire", "place": w.TOWN, "building_id": w.SMITHY}
    assert "building" not in events.fold_event(doc, payload).changes[0].event  # never seen nor heard of
    seen = w.made(doc, c.EntryMet(entry_id=w.SMITHY, kind="visited"))
    assert events.fold_event(seen, payload).changes[0].event["building"] == w.SMITHY


# -- the places' day and its word -------------------------------------------------------------------------------------
def test_a_fire_is_told_in_its_town_and_not_to_a_hero_far_off() -> None:
    doc = _fire(w.document(), building=w.BARN)
    changes, lines = places_day(w.sim(doc), DAY)
    [burnt] = [change for change in changes if isinstance(change, c.PlaceConditionChanged)]
    [word] = [change.word for change in changes if isinstance(change, c.WordMade)]
    assert (burnt.place_id, word["id"]) == (w.BARN, f"place:{burnt.condition}:{w.BARN}:{DAY}")
    assert word["place_told"] == {"place_id": w.BARN, "condition": burnt.condition}
    assert lines == []  # the hero is in the grove
    _, near = places_day(w.sim(doc), DAY, hero_at=w.INN)
    assert near and "Old Barn" in near[0]


def test_the_heros_part_is_told_from_a_tenth_and_not_of_their_own_house() -> None:
    doc = w.document()
    row = {"kind": "repair", "place_id": w.BARN, "state": "done", "payer": f"households:{w.TOWN}", "for": "", "cost": 100,
           "settlement": w.TOWN}

    def deeds(**more: object) -> list[str]:
        made, _ = places_word(w.sim(doc), [], {"work:x:1": {**row, **more}}, day=DAY)
        return [change.word["id"] for change in made if isinstance(change, c.WordMade)]

    assert deeds(given={"hero": 10}) == ["repaired:work:x:1"]
    assert deeds(given={"hero": 9}) == [] == deeds(given={"hero": 50}, **{"for": "hero"})
    assert deeds(given={"hero": 50}, state="abandoned") == []


# -- how a work is spoken of and shown --------------------------------------------------------------------------------
def test_a_work_is_told_by_how_far_it_is_and_what_it_waits_for() -> None:
    row = {"needs": {"hands": 100, "goods": {}}, "done": 0, "brought": {}}
    far = [works_told.how_far({**row, "done": done}) for done in (0, 10, 30, 50, 80, 90)]
    assert far == ["not begun", "barely begun", "under way", "half done", "well along", "nearly done"]
    assert works_told.waits({"late_since": 3, "late_for": "siege"}) == "stopped by the siege"
    assert works_told.waits({"late_for": "siege"}) == ""


def test_the_report_tells_of_works_where_the_hero_is_and_of_their_own() -> None:
    from app.apps.rpg.rules.economy import works as W

    doc = w.hurt(w.document(), w.BARN, "damaged")
    row = W.new_row(market_trade.model_of(w.sim(doc)), kind="repair", settlement=w.TOWN, payer=f"households:{w.TOWN}",
                    needs=W.HOUSE, day=3, place_id=w.BARN, scale_k=200)
    opened = c.BuildingOpened(work_id=f"work:{w.TOWN}:1", row=row)
    assert reported([opened], before=doc, after=w.made(doc, opened)) == []  # from the grove
    there = w.made(doc, c.LocationChanged(location_id=w.TOWN, location_name="Starfall Village"))
    assert reported([opened], before=there, after=w.made(there, opened)) == [opened]
    gave = c.BuildingGiven(work_id=opened.work_id, by="hero", hours=2, worth=5)
    assert reported([gave], before=w.made(doc, opened), after=w.made(doc, opened, gave)) == [gave]


