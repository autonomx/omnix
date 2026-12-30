"""Days let pass, lived one after another in one turn (docs/rpg/design/after-hollowmere-plan.md, section 2): a week is seven
days asked for one by one, each day is a whole one for the body, the bed and the hero's own, and a fault or an undo leaves
the campaign as it was."""
from __future__ import annotations

import gzip
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import MemoryNoted
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import survival, wayside
from app.apps.rpg.rules.belief import world as belief
from app.apps.rpg.rules.days import staying
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn import cut_short
from app.apps.rpg.session.turn import days as living

from tests.unit.rpg.days_play import DAY, MIRA, TOWN, WOOD, let_pass, minute, stay, types
from tests.unit.rpg.test_party_bond import _member, _profile

WORLDS = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5"


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _world(name: str) -> dict[str, Any]:
    """A whole world's campaign, with food for the days, coin for what they ask, and a well where the hero stands."""
    document = upcast_campaign_document(json.loads(gzip.decompress((WORLDS / f"{name}.json.gz").read_bytes())))
    player = _sim(document)["player_state"]
    for coin in (player.get("currency"), player.get("inventory_state", {}).get("currency")):
        if coin is not None:
            coin["gold"] = int(coin.get("gold") or 0) + 20
    here = player["location_id"]
    _sim(document)["world_model"]["locations"][here]["land"] = {"kind": "town", "size": "village", "setting": "plain",
                                                                "terrain": "temperate", "settlement": here}
    pack = player.setdefault("inventory_state", {}).setdefault("items", [])
    pack.append({"item_id": "item:ration", "name": "Travel ration", "qty": 60, "category": "food", "kcal": 2500})
    return document


def _to_midnight(document: dict[str, Any]) -> dict[str, Any]:
    return let_pass(document, agreed=True, pass_to=(minute(document) // DAY + 1) * DAY, rest="camp")["session"]


def _told(result: dict[str, Any]) -> list[str]:
    return result["result"]["outcome_lines"]


def _partner(document: dict[str, Any], *, wed: bool = True) -> dict[str, Any]:
    """Mira as the hero's partner, with a home of theirs in the town."""
    simulation = _sim(document)
    simulation["relationship_state"] = {MIRA: {"trust": 60, "affection": 50, "history": [], "romance": {
        "stage": "committed", "since": 0, "until": 0, "history": []}}}
    simulation["family"] = {"home": {"place": TOWN, "kind": "partner", "since": 0, "keeper": MIRA}, "ties": {"kin:committed": {
        "id": "kin:committed", "kind": "partner", "a": "hero", "b": MIRA, "state": "wed" if wed else "couple", "since": 0,
        "source": "made"}}}
    return document


# -- one line and seven ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("campaign", [lambda: stay(days_food=20), lambda: _partner(stay(days_food=20)),
                                      lambda: _world("starter"), lambda: _world("aurelia")],
                         ids=["a town", "with a partner", "starter", "aurelia"])
def test_seven_days_in_one_line_are_seven_requests_of_a_day(campaign: Any) -> None:
    start = _to_midnight(campaign())
    week = let_pass(start, agreed=True, days=7, rest="camp")["session"]
    one = start
    for _ in range(7):
        one = let_pass(one, agreed=True, days=1, rest="camp")["session"]
    assert minute(week) == minute(start) + 7 * DAY
    assert _sim(week) == _sim(one)


def test_a_week_begun_in_the_afternoon_is_eight_stretches_each_asked_for() -> None:
    start = stay(days_food=20)
    _sim(start)["environment"]["absolute_minutes"] = now = 14 * 60
    week = let_pass(start, agreed=True, days=7, rest="camp")["session"]
    one = start
    for until in (*(day * DAY for day in range(1, 8)), now + 7 * DAY):
        one = let_pass(one, agreed=True, pass_to=until, rest="camp")["session"]
    assert minute(week) == minute(one) == now + 7 * DAY and _sim(week) == _sim(one)


def test_days_passed_again_after_an_undo_come_out_the_same_and_leave_what_they_began_from() -> None:
    start = _world("starter")
    kept = deepcopy(start)
    first = let_pass(start, agreed=True, days=4, rest="camp")
    assert start == kept
    again = let_pass(start, agreed=True, days=4, rest="camp")
    assert first["session"]["simulation_state"] == again["session"]["simulation_state"] and _told(first) == _told(again)


def test_a_fault_on_the_fifth_day_leaves_the_campaign_as_it_was(monkeypatch: pytest.MonkeyPatch) -> None:
    start, lived, real = stay(), [], living.live

    def fails(*args: Any, **more: Any) -> Any:
        lived.append(1)
        if len(lived) == 5:
            raise RuntimeError("the fifth day")
        return real(*args, **more)

    monkeypatch.setattr(living, "live", fails)
    kept = deepcopy(start)
    with pytest.raises(RuntimeError, match="the fifth day"):
        let_pass(start, agreed=True, days=7, rest="camp")
    assert start == kept and len(lived) == 5


def test_each_day_is_told_to_who_listens_as_it_begins() -> None:
    heard: list[tuple[int, int]] = []
    with living.telling_days(lambda day, of: heard.append((day, of))):
        let_pass(stay(), agreed=True, days=3, rest="camp")
    assert list(dict.fromkeys(heard)) == [(1, 3), (2, 3), (3, 3)]


# -- the body, and the night -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fatigue", [0, 98])
def test_a_month_in_a_camp_never_ends_in_a_hero_who_drops(fatigue: int) -> None:
    month = let_pass(stay(fatigue=fatigue), agreed=True, days_until="far", rest="camp")
    body = survival.body_of(_sim(month["session"]))
    assert minute(month["session"]) == 8 * 60 + 30 * DAY
    assert body["fatigue"] < 95 and body["hunger"] < survival.NEED_CRITICAL_AT and body["thirst"] < survival.NEED_CRITICAL_AT
    assert month["result"]["outcome_lines"][0] == "30 days pass at Ashford."


def test_a_night_is_a_rest_once_each_and_whole_days_are_marked_whole() -> None:
    result = let_pass(stay(), agreed=True, days=3, rest="camp")
    changes = result["turn_pipeline"]["changes"]
    assert types(result).count("rest_taken") == 3
    assert [(row["day"], row["whole"]) for row in changes if row["type"] == "day_passed"] == [
        (0, False), (1, True), (2, True), (3, False)]
    assert types(result).count("turn_counted") == 1  # one turn, whatever it held


def test_what_ends_with_a_nights_rest_ends_with_the_first() -> None:
    """The rest is taken in the first night, not at the end of the days."""
    result = let_pass(stay(), agreed=True, days=2, rest="camp")
    kinds = types(result)
    assert kinds.index("rest_taken") < kinds.index("day_passed", kinds.index("day_passed") + 1)


def test_the_hours_of_a_night() -> None:
    assert staying.slept(3, 3 * DAY, 4 * DAY) == 8 * 60
    assert staying.slept(3, 3 * DAY + 7 * 60, 4 * DAY) == 60 and staying.slept(3, 3 * DAY + 7 * 60 + 30, 4 * DAY) == 0
    assert staying.nights(14 * 60, 14 * 60 + 7 * DAY) == 7 and staying.nights(9 * 60, 20 * 60) == 0


# -- a camp come upon --------------------------------------------------------------------------------------------------

BAND = {"id": "encounter:band", "name": "Road band", "title": "Road band", "kind": "bandits", "hostile": True,
        "region_id": "r1", "group": [{"name": "Bandit", "count": 1}]}


def test_a_camp_come_upon_on_the_third_night_ends_the_days_there(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.session.turn.resolved import Resolution, timed_changes

    asked_for: list[str] = []

    def third(session: dict[str, Any], rested: Any, flooded: Any = None, *, turn_key: str = "") -> Any:
        asked_for.append(turn_key)
        if len(asked_for) < 3:
            return None
        return Resolution(timed_changes(session, [], 240), ["In the night they fall on your camp while you sleep."], minutes=240)

    monkeypatch.setattr(cut_short, "camp_attacked", third)
    result = let_pass(stay(here=WOOD), agreed=True, days=6)
    after = result["session"]
    assert minute(after) == 3 * DAY + 240  # half of the third night, and nothing after it
    assert asked_for == [f"d{day * DAY}" for day in (1, 2, 3)]  # each night's own chance, by its minute
    assert types(result).count("rest_taken") == 2
    assert "In the night they fall on your camp while you sleep." in _told(result)
    assert not [row for row in result["session"].get("runtime_state", {}).get("suggestions", []) if "pass" in str(row)]


def test_a_night_of_the_days_is_come_upon_as_often_as_one_that_is_typed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The same rule and chance: only what the roll is named by differs."""
    monkeypatch.setattr(wayside, "_camp_chance", lambda _simulation: ({"id": "band"}, 12))
    simulation = _sim(stay(here=WOOD))
    typed = sum(wayside.camp_due(simulation, turn_key=str(turn)) is not None for turn in range(3000))
    passed = sum(wayside.camp_due(simulation, turn_key=f"d{day * DAY}") is not None for day in range(3000))
    assert abs(typed - 360) < 75 and abs(passed - 360) < 75


# -- the hero's own ----------------------------------------------------------------------------------------------------

def _quiet(result: dict[str, Any]) -> list[int]:
    return [row["day"] for row in result["turn_pipeline"]["changes"]
            if row["type"] == "affection_changed" and row["reason"] == "quiet_day"]


def test_a_month_with_a_partner_is_five_quiet_days_and_so_it_is_in_thirty_lines() -> None:
    start = _to_midnight(_partner(stay()))
    _sim(start)["relationship_state"][MIRA]["romance"].pop("quiet_day", None)
    first = minute(start) // DAY + 2  # days are counted from one, and a day's quiet is worked out at the midnight that ends it
    month = let_pass(start, agreed=True, days_until="far", rest="camp")
    assert _quiet(month) == [first + day for day in (0, 7, 14, 21, 28)]
    one, days = start, []
    for _ in range(30):
        passed = let_pass(one, agreed=True, days=1, rest="camp")
        one, days = passed["session"], [*days, *_quiet(passed)]
    assert days == _quiet(month)


def test_a_month_at_home_brings_no_distance_and_an_ordinary_night_after_it_no_homecoming() -> None:
    start = _partner(stay())
    simulation = _sim(start)
    simulation["world_model"]["npcs"]["npc:ivo"] = {"name": "Ivo", "role": "child", "location_id": TOWN, "age_band": "child"}
    simulation["family"]["ties"]["kin:ivo"] = {"id": "kin:ivo", "kind": "parent", "a": "hero", "b": "npc:ivo", "state": "born",
                                               "since": 0, "source": "made"}
    simulation["family"]["care"] = {"npc:ivo": {"state": "cared", "since": 0, "home": TOWN}}
    simulation["family"]["last_scene"] = {"day": 0, "children": ["npc:ivo"]}
    month = let_pass(start, agreed=True, days_until="far", rest="camp")
    changes = month["turn_pipeline"]["changes"]
    nearer = [row for row in changes if row["type"] == "closeness_changed" and row["reason"] == "home_rest"]
    assert [row["day"] for row in nearer] == [2, 9, 16, 23, 30]  # by the midnight that ends each
    assert not [row for row in changes if row["type"] == "closeness_changed" and row["delta"] < 0]
    assert not [row for row in changes if row["type"] == "family_scene" and "long time away" in str(row["scene"].get("about"))]
    night = let_pass(month["session"], agreed=True, days=1, rest="camp")
    assert "long time away" not in str(night["turn_pipeline"]["changes"])


# -- each day its own --------------------------------------------------------------------------------------------------

def test_a_promise_broken_on_the_second_day_and_another_on_the_fourth_are_each_judged() -> None:
    """By a companion and by one of a creed who was there, each on its own day: neither memory writes over the other."""
    dace, orik = "npc:dace", "npc:orik"
    document = stay()
    simulation = _sim(document)
    world = simulation["world_model"]
    world["npcs"][orik] = {"name": "Orik", "role": "miller", "location_id": TOWN}
    world["npcs"][dace] = {"name": "Dace", "role": "guard", "location_id": TOWN, "profile": _profile({"loyalty": "for"})}
    world["npcs"][MIRA] |= {"creed": "hill", "devotion": "zealous"}
    world["belief"], findings = belief.checked(
        {"creeds": [{"id": "hill", "name": "Hill", "kind": "faith", "tenets": {"loyalty": "for"}}], "cultures": [],
         "places": {TOWN: {"creeds": {"hill": 1000}}}}, calendar={}, locations=world["locations"], regions=[])
    assert not findings
    simulation["campaign_rules"]["settings"]["customs_faith"] = "usual"
    simulation["player_state"].setdefault("party_state", {})["companions"] = [_member(dace)]
    simulation["quest_state"] = {"quests": [
        {"quest_id": f"q:{name}", "title": title, "status": "active", "giver_id": orik, "accepted_at_minute": 0,
         "deadline_hours": hours, "steps": [{"id": "s", "text": "Go there", "condition": {"go": "loc:far"}}],
         "progress": {"stage": 0}} for name, title, hours in (("a", "The Dry Well", 36), ("b", "The Lost Cart", 84))]}
    document, _ = reduce(document, [
        MemoryNoted(npc_id=orik, memory_id=f"m:0:{orik}:{name}", day=1, kind="promised", subject=f"q:{name}", importance=4,
                    text="The hero promised me.", status="open", keep=20) for name in "ab"])
    changes = let_pass(document, agreed=True, days=6, rest="camp")["turn_pipeline"]["changes"]
    judged = [(row["npc_id"], row["reason"], row["delta"]) for row in changes
              if row["type"] == "regard_changed" and row["npc_id"] in {dace, MIRA}]
    assert sorted(judged) == [(dace, "deed", -4)] * 2 + [(MIRA, "creed", -3)] * 2
    seen = [row for row in changes if row["type"] == "memory_noted" and row["npc_id"] == dace]
    assert [row["day"] for row in seen] == [3, 5] and len({row["memory_id"] for row in seen}) == 2


def test_the_sixty_days_of_a_child_pass_in_nine_lines_or_fewer() -> None:
    document = _partner(stay(days_food=900))
    _sim(document)["family"]["expecting"] = {"exp:1": {"id": "exp:1", "parents": ["hero", MIRA], "day": 0, "due": 60}}
    born = 0
    for line in range(1, 10):
        left = 61 * DAY - minute(document)
        passed = let_pass(document, agreed=True, days_until="far" if left > 30 * DAY else "birth", rest="camp")
        assert minute(passed["session"]) > minute(document), _told(passed)
        document, born = passed["session"], line if "child_born" in types(passed) else 0
        if born:
            break
    assert 0 < born <= 9
