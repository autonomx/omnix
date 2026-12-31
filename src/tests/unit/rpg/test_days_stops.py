"""What stops the days that pass (docs/rpg/design/after-hollowmere-plan.md, section 2, "When it stops"): one test for each
row of the table, how several at once are told, and that the same thing doesn't stop them twice."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import (
    AskMade, AuthorityChanged, CampaignEnded, CaptiveTaken, ChallengeResolved, ChildBorn, CompanionDied, CompanionFlagged,
    CompanionLeft, DefeatRecorded, HushAsked, MarriageAsked, OtherDoerMoved, PersonDied, PlaceConditionChanged, QuestOffered,
    UltimatumOpened, WarMoved,
)
from app.apps.rpg.rules.days import stops as S
from app.apps.rpg.rules.days.look import Stay, Stretched, look
from app.apps.rpg.session.turn import cut_short, days as days_turn
from tests.unit.rpg.days_play import DAY, MIRA, TOWN, WOOD, let_pass, minute, stay
from tests.unit.rpg.test_party_bond import _member

IVO, CHILD, STRANGER = "npc:ivo", "npc:child", "npc:stranger"
NOW = 5 * DAY


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _tie(child: str) -> dict[str, Any]:
    return {"id": f"kin:{child}", "kind": "parent", "a": "hero", "b": child, "state": "born", "since": 0, "source": "played"}


def _family() -> dict[str, Any]:
    """The hero in Ashford, with a grown child Ivo, a companion Mira and a home in the town."""
    document = stay()
    simulation = _sim(document)
    simulation["world_model"]["npcs"].update({
        IVO: {"npc_id": IVO, "name": "Ivo", "home_location_id": TOWN},
        STRANGER: {"npc_id": STRANGER, "name": "Orla", "home_location_id": TOWN}})
    simulation["family"] = {"home": {"place": TOWN, "kind": "own", "since": 0}, "ties": {f"kin:{IVO}": _tie(IVO)}}
    simulation["player_state"].setdefault("party_state", {})["companions"] = [_member(MIRA)]
    return document


def _lines(*changes: Any, after: dict[str, Any] | None = None, before: dict[str, Any] | None = None) -> list[str]:
    before = before or _sim(_family())
    return S.reasons(S.happened(before, after or before, changes, NOW))


# -- one for each row of the table ------------------------------------------------------------------------------------

@pytest.mark.parametrize(("kind", "says"), [("hearing", "your hearing"), ("contest", "the contest"),
                                            ("undertaking", "what you mean to be at"), ("meeting", "the meeting you set")])
def test_what_the_hero_means_to_be_at_stops_the_days_at_its_minute(kind: str, says: str, monkeypatch: pytest.MonkeyPatch) -> None:
    at = 2 * DAY + 10 * 60 + 35  # the clock counts in tens: they are there five minutes before
    monkeypatch.setattr(cut_short, "awaited", lambda _simulation, now: [(kind, at)] if now < at else [])
    result = let_pass(stay(), agreed=True, days=5, rest="camp")
    assert minute(result["session"]) == at - 5 and says in " ".join(result["result"]["outcome_lines"])
    again = let_pass(result["session"], agreed=True, pass_to=5 * DAY, rest="camp")
    assert minute(again["session"]) == 5 * DAY  # let go, it doesn't stop them again


def test_a_flood_stops_them_when_it_comes(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.session.turn.nature_stop import Cut

    comes = 2 * DAY + 15 * 60

    def cut(session: dict[str, Any], minutes: int) -> Cut | None:
        now = int(session["simulation_state"]["environment"]["absolute_minutes"])
        return Cut(comes - now, "the river is over its banks.") if now < comes < now + minutes else None

    monkeypatch.setattr(days_turn, "cut_to", cut)
    result = let_pass(stay(), agreed=True, days=5, rest="camp")
    assert minute(result["session"]) == comes and "The river is over its banks." in " ".join(result["result"]["outcome_lines"])


def test_a_fall_and_the_campaigns_end_stop_them() -> None:
    assert S.fell([DefeatRecorded(defeats=1)]) and S.fell([CampaignEnded(reason="defeated")]) and not S.fell([])


def _ill(document: dict[str, Any], who: str, *, grave: int, ends: int = 40 * DAY) -> dict[str, Any]:
    row = {"kind": "illness", "illness": "fever", "caught": 0, "shows": 0, "grave": grave, "recovers": ends, "ends": ends}
    simulation = _sim(document)
    if who == "hero":
        simulation["player_state"]["conditions"] = [row]
    elif who == MIRA:
        simulation["player_state"]["party_state"]["companions"][0]["conditions"] = [row]
    else:
        simulation.setdefault("health", {}).setdefault("people", {})[who] = [row]
    return document


@pytest.mark.parametrize(("who", "says"), [("hero", "You are gravely ill"), (MIRA, "Mira is gravely ill")])
def test_a_grave_illness_stops_them_once_it_is_grave(who: str, says: str) -> None:
    simulation = _sim(_ill(_family(), who, grave=3 * DAY))
    assert not S.ill(simulation, 2 * DAY)
    [found] = S.ill(simulation, 3 * DAY + 5)
    assert found.line.startswith(says) and found.standing and found.began == 3 * DAY


def test_time_running_short_stops_them_the_day_before() -> None:
    simulation = _sim(stay())
    simulation["quest_state"]["quests"].append({"quest_id": "quest:well", "title": "The Dry Well", "status": "active",
                                                "accepted_at_minute": 0, "deadline_hours": 72})
    assert not S.deadlines(simulation, 2 * DAY - 10) and "The Dry Well" in S.deadlines(simulation, 2 * DAY)[0].line
    simulation["quest_state"]["quests"][-1]["status"] = "completed"
    assert not S.deadlines(simulation, 2 * DAY)


def test_births_deaths_and_captures_of_ones_own_stop_them_and_a_strangers_dont() -> None:
    mine = ChildBorn(expecting_id="exp:1", person={"npc_id": CHILD, "name": "Wren"}, ties=[_tie(CHILD)])
    ivos = ChildBorn(expecting_id="exp:2", person={"npc_id": CHILD, "name": "Wren"}, ties=[{**_tie(CHILD), "a": IVO}])
    theirs = ChildBorn(expecting_id="exp:3", person={"npc_id": CHILD, "name": "Wren"}, ties=[{**_tie(CHILD), "a": STRANGER}])
    assert _lines(mine) == ["Your child is born."] and _lines(ivos) == ["Ivo has a child."] and not _lines(theirs)
    assert _lines(PersonDied(npc_id=IVO, day=5)) == ["Ivo is dead."] and not _lines(PersonDied(npc_id=STRANGER, day=5))
    assert _lines(CompanionDied(npc_id=MIRA)) == ["Mira is dead."]
    assert _lines(CaptiveTaken(npc_id=MIRA)) == ["Mira is held captive."] and not _lines(CaptiveTaken(npc_id=STRANGER))
    held = OtherDoerMoved(act_id="act:1", npc_id=IVO, state="held")
    assert _lines(held) == ["Ivo has been arrested."] and not _lines(held.model_copy(update={"state": "free"}))
    # One who is no longer among theirs at the day's end was as it began.
    gone = _sim(_family())
    gone["player_state"]["party_state"]["companions"], gone["family"]["ties"] = [], {}
    assert _lines(CompanionDied(npc_id=MIRA), after=gone) == ["Mira is dead."]


def test_a_companion_who_warns_leaves_or_asks_for_a_choice_stops_them() -> None:
    assert _lines(CompanionFlagged(npc_id=MIRA, warned_at=NOW)) == ["Mira warns that they may leave you."]
    assert not _lines(CompanionFlagged(npc_id=MIRA, offer_made=True))
    assert _lines(CompanionLeft(npc_id=MIRA)) == ["Mira leaves you."]
    assert _lines(UltimatumOpened(npc_id=MIRA, rival_id=IVO)) == ["Mira asks you to choose between them and Ivo."]


def test_those_who_come_to_the_hero_stop_them_and_a_notice_of_the_worlds_doesnt() -> None:
    assert _lines(QuestOffered(quest_id="quest:q", npc_id=STRANGER)) == ["Orla has something to ask of you."]
    assert not _lines(QuestOffered(quest_id="quest:q", npc_id="world"))
    assert _lines(AskMade(ask_id="ask:1", npc_id=STRANGER, subject="the well", kind="fact")) == ["Orla has something to ask of you."]
    assert _lines(HushAsked(act_id="act:1", npc_id=STRANGER, coins=5)) == ["Orla has a price for keeping quiet."]
    assert _lines(MarriageAsked(npc_id=MIRA, day=5)) == ["Mira asks to end your marriage."]
    assert not _lines(MarriageAsked(npc_id=MIRA, day=5, withdrawn=True))


def test_harm_to_the_home_and_an_attack_on_its_town_stop_them() -> None:
    burnt = PlaceConditionChanged(place_id=TOWN, condition="ruined", cause="fire", day=5)
    assert _lines(burnt) == ["Your home is ruined."] and not _lines(burnt.model_copy(update={"condition": "sound"}))
    family = _sim(_family())
    locations = family["world_model"]["locations"]
    locations["loc:mill"] = {"name": "the mill", "land": {**locations[TOWN]["land"], "settlement": TOWN}}
    struck = PlaceConditionChanged(place_id="loc:mill", condition="damaged", cause="war", day=5)
    assert _lines(struck, before=family) == ["The mill is struck in the war."]
    assert _lines(struck.model_copy(update={"cause": "arson"}), before=family) == ["The mill is set alight."]
    assert not _lines(struck.model_copy(update={"cause": "fire"}), before=family)  # an accident elsewhere in town
    assert not _lines(struck.model_copy(update={"place_id": WOOD}), before=family)


def test_the_war_and_other_masters_where_the_hero_is_stop_them() -> None:
    siege = WarMoved(polity_id="polity:a", day=5, sieges={"siege:1": {"place": TOWN}})
    assert _lines(siege) == ["The war has come to Ashford: it is under siege."]
    assert not _lines(siege.model_copy(update={"sieges": {"siege:1": {"place": "loc:far"}}}))
    ruled = AuthorityChanged(scope=TOWN, authority={"sovereign": "polity:b"})
    assert _lines(ruled) == ["Ashford has other masters now."]
    assert not _lines(ruled.model_copy(update={"scope": "loc:far"}))


def test_an_office_won_lost_or_challenged_stops_them() -> None:
    def seated(holder: str) -> dict[str, Any]:
        simulation = _sim(_family())
        simulation["politics"] = {"polities": {"polity:a": {"name": "Aldmoor", "offices": {
            "office:reeve": {"title": "reeve", "holder": holder}}}}}
        return simulation

    assert _lines(before=seated(""), after=seated("hero")) == ["You now hold the office of reeve in Aldmoor."]
    assert _lines(before=seated("hero"), after=seated(STRANGER)) == ["You no longer hold the office of reeve in Aldmoor."]
    coup = ChallengeResolved(polity_id="polity:a", challenge="coup", success=False, day=5, legitimacy=40)
    assert _lines(coup, before=seated("hero")) == ["The government of Aldmoor that you sit in was challenged."]
    assert not _lines(coup, before=seated(STRANGER))


# -- several at once, and the same twice --------------------------------------------------------------------------------

def test_all_that_happened_on_one_day_is_told_in_the_tables_order_and_each_once() -> None:
    family = _sim(_family())
    changes = [
        WarMoved(polity_id="polity:a", day=5, sieges={"siege:1": {"place": TOWN}}),
        QuestOffered(quest_id="quest:q", npc_id=STRANGER), QuestOffered(quest_id="quest:r", npc_id=STRANGER),
        HushAsked(act_id="act:1", npc_id=IVO, coins=5), MarriageAsked(npc_id=MIRA, day=5),
        PlaceConditionChanged(place_id=TOWN, condition="damaged", cause="fire", day=5),
        CompanionFlagged(npc_id=MIRA, warned_at=NOW), PersonDied(npc_id=IVO, day=5), CaptiveTaken(npc_id=MIRA),
        ChildBorn(expecting_id="exp:1", person={"npc_id": CHILD}, ties=[_tie(CHILD)]),
        AuthorityChanged(scope=TOWN, authority={"occupier": "polity:b"}),
    ]
    _ill({"simulation_state": family}, "hero", grave=NOW)
    found = look(family, Stay(NOW + 5 * DAY, camp=True), NOW + DAY, [], Stretched(family, changes, NOW)).stops
    lines = S.reasons(found)
    assert len(lines) == 11 and [stop.rank for stop in found] == sorted(stop.rank for stop in found)
    assert lines[0].startswith("You are gravely ill") and "Your child is born." in lines
    assert sum("Orla" in line for line in lines) == 1  # one caller, whatever they came for


def test_a_payment_that_asks_for_nothing_is_never_one_the_purse_wont_meet(monkeypatch: pytest.MonkeyPatch) -> None:
    """A wage the purse couldn't meet had every other payment told as unmet too: "nothing, and you have 8 copper"."""
    monkeypatch.setattr(S.dues, "DUES", (("the wages", lambda *_a, **_k: 200), ("the household", lambda *_a, **_k: 0),
                                         ("the keep", lambda *_a, **_k: 30)))
    monkeypatch.setattr(S, "purse", lambda _simulation: 8)
    assert [stop.id for stop in S.unmet(_sim(_family()), [])] == ["the wages", "the keep"]


def test_a_standing_thing_stops_them_once_and_again_only_when_it_is_worse() -> None:
    ill = _ill(_family(), IVO, grave=DAY // 2)
    first = let_pass(ill, agreed=True, days=6, rest="camp")
    assert minute(first["session"]) == DAY and "Ivo is gravely ill" in " ".join(first["result"]["outcome_lines"])
    second = let_pass(first["session"], agreed=True, pass_to=6 * DAY, rest="camp")
    assert minute(second["session"]) >= 2 * DAY
    assert "Ivo is gravely ill" not in " ".join(second["result"]["outcome_lines"])


def test_marks_are_let_go_once_what_they_were_for_is_over() -> None:
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.days import marks

    document = _ill(_family(), "hero", grave=DAY)
    stretch = Stretched(_sim(document), [], DAY)
    first = look(_sim(document), Stay(9 * DAY, camp=True), 2 * DAY, [], stretch)
    document = reduce(document, first.marks)[0]
    assert [key[0] for key in marks.kept(_sim(document))] == ["illness"]
    assert not look(_sim(document), Stay(9 * DAY, camp=True), 3 * DAY, [], stretch).stops
    well = deepcopy(document)
    _sim(well)["player_state"]["conditions"] = []
    well = reduce(well, look(_sim(well), Stay(9 * DAY, camp=True), 3 * DAY, [], stretch).marks)[0]
    assert marks.kept(_sim(well)) == {}


def test_before_the_first_day_only_what_the_coming_day_needs_is_looked_for() -> None:
    document = _ill(_family(), "hero", grave=0)
    assert not look(_sim(document), Stay(3 * DAY, camp=True), minute(document), []).stops
    assert look(_sim(stay(days_food=0)), Stay(3 * DAY, camp=True), 8 * 60, []).stops
