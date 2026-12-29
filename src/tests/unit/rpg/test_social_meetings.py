"""Meetings and what comes of them (docs/rpg/design/social-life.md, sections 4 and 5, build step 2)."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.social import meetings as M
from app.apps.rpg.rules.social import together as T
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings.bent import Bent
from app.apps.rpg.session.turn.world_tick import world_tick
from tests.unit.rpg.test_undertakings_law import ELARA, ORIK, TOMAS, _apply, _document, _sim

DAY = 1440


def _days(document: dict, count: int) -> tuple[dict, list]:
    every = []
    for index in range(count):
        changes, _, _ = world_tick(document, minutes=DAY, turn_key=f"t{index}")
        document = _apply(document, changes)
        every += changes
    return document, every


def _character(**traits: int):
    return lambda *_: Bent({"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3, **traits})


def _meeting(document: dict, *who: str, day: int = 5, hour: int = 19, at: str = "") -> dict:
    place = at or routines.hero_location(_sim(document))
    row = {"id": f"meet:{day}:x:0", "reason": "drink", "who": sorted(who), "at": place, "from": day * DAY + hour * 60,
           "to": day * DAY + hour * 60 + 90, "seen": "having a drink", "visited": ""}
    return _apply(document, [c.MeetingsPlanned(day=day, meetings=[row])])


def test_each_day_a_town_gets_its_meetings_in_free_hours_and_nobody_meets_two_days_running() -> None:
    document, changes = _days(_document(), 6)
    planned = [change for change in changes if isinstance(change, c.MeetingsPlanned)]
    assert len(planned) == 6
    for before, after in zip(planned, planned[1:]):
        assert not ({npc for row in before.meetings for npc in row["who"] if npc != row["visited"]}
                    & {npc for row in after.meetings for npc in row["who"] if npc != row["visited"]})
    for change in planned:
        for row in change.meetings:
            assert row["from"] // DAY == change.day and row["to"] > row["from"]


def test_a_meeting_holds_its_people_for_its_hours_below_a_step_and_then_lets_them_go() -> None:
    document = _meeting(_document(), ELARA, TOMAS)
    during = routines.whereabouts(_sim(document), 5 * DAY + 19 * 60 + 30, since=5 * DAY + 18 * 60 + 50)
    assert during[ELARA].activity == "having a drink" == during[TOMAS].activity  # its start turns even a scene's
    after = routines.whereabouts(_sim(document), 5 * DAY + 22 * 60, since=5 * DAY + 22 * 60)
    assert after[ELARA].activity != "having a drink"


def test_somebody_with_no_day_of_their_own_is_done_with_a_drink_once_it_is_over() -> None:
    document = _document()
    sim = _sim(document)
    sim["world_model"]["npcs"][ELARA].pop("schedule", None)
    kept = sim["npc_index"].setdefault(ELARA, {})
    kept["activity"] = "having a drink"  # as an evening's meeting left it
    noon = 6 * DAY + 12 * 60
    assert routines.whereabouts(sim, noon, since=noon - 10)[ELARA].activity == ""
    where = kept["location_id"] = kept.get("location_id") or sim["world_model"]["npcs"][ELARA]["location_id"]
    here = routines.whereabouts(sim, noon, since=noon - 10, hero_at=where)[ELARA]
    assert (here.location_id, here.activity) == (where, "")


def test_social_life_off_makes_no_meetings_and_days_are_as_they_were() -> None:
    document = _document()
    document["simulation_state"].setdefault("campaign_rules", {}).setdefault("settings", {})["social"] = "off"
    _, changes = _days(document, 3)
    assert not [change for change in changes if isinstance(change, (c.MeetingsPlanned, c.TieMoved))]


def test_people_at_odds_never_choose_each_other() -> None:
    document = _document()
    cold = _apply(document, ties.moved(_sim(document), ELARA, TOMAS, 0, "argued", 1, to=-2, quarrel=True))
    for reason in M.REASONS:
        assert TOMAS not in M._whom(_sim(cold), reason, ELARA, [TOMAS, ORIK])


def test_in_the_open_only_those_who_came_to_meet_are_together_and_in_the_room_anyone_is(monkeypatch) -> None:
    document = _meeting(_document(), ELARA, TOMAS)
    place = routines.hero_location(_sim(document))
    minute = 5 * DAY + 19 * 60
    monkeypatch.setattr(T, "close_place", lambda *_: False)
    assert T.together(_sim(document), ELARA, TOMAS, minute, met=True) == place
    monkeypatch.setattr(T, "_open_ok", lambda *_: False)
    assert T.together(_sim(document), ELARA, TOMAS, minute) == ""  # scenario 16: merely seen about
    monkeypatch.setattr(T, "close_place", lambda *_: True)
    assert T.together(_sim(document), ELARA, TOMAS, minute) == place


def test_getting_on_warms_each_side_by_itself_and_stops_at_friend(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    monkeypatch.setattr(T, "_pick", lambda *_: "got_on")
    document = _document()
    picked, changes = T.outcome(_sim(document), ELARA, TOMAS, 5, "k")
    assert picked == "got_on" and {(change.npc_id, change.why) for change in changes} == {
        (ELARA, "got_on"), (TOMAS, "got_on")}
    friends = _apply(document, [*ties.moved(_sim(document), ELARA, TOMAS, 0, "x", 1, to=2),
                                *ties.moved(_sim(document), TOMAS, ELARA, 0, "x", 1, to=2)])
    assert T.outcome(_sim(friends), ELARA, TOMAS, 20, "k")[1] == []  # getting on makes no close friend


def test_two_arguments_put_them_at_odds_with_a_quarrel_and_making_up_settles_it(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character(temper=5, warmth=1))
    monkeypatch.setattr(T, "_reason", lambda *_: "trade")
    monkeypatch.setattr(T, "_pick", lambda *_: "argued")
    document = _apply(_document(), [*ties.moved(_sim(_document()), ELARA, TOMAS, 0, "x", 0, to=-1),
                                    *ties.moved(_sim(_document()), TOMAS, ELARA, 0, "x", 0, to=-1)])
    _, changes = T.outcome(_sim(document), ELARA, TOMAS, 8, "k")  # scenario 3
    quarrels = [change.trouble for change in changes if isinstance(change, c.TroubleBegan)]
    assert quarrels and all(row["kind"] == "quarrel" and row["cause"]["why"] == "trade" for row in quarrels)
    document = _apply(document, changes)
    assert ties.manner(_sim(document), ELARA, TOMAS) == "stiff with each other"
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    monkeypatch.setattr(T, "_pick", lambda *_: "made_up")
    _, mended = T.outcome(_sim(document), ELARA, TOMAS, 40, "k")  # scenario 4
    assert {change.how for change in mended if isinstance(change, c.TroubleSettled)} == {"forgiven"}
    mended_doc = _apply(document, mended)
    assert ties.warmth(_sim(mended_doc), ELARA, TOMAS) == 0 == ties.warmth(_sim(mended_doc), TOMAS, ELARA)


def test_a_listening_ear_warms_the_one_helped_and_pays_no_debt(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent
    from tests.unit.rpg.test_undertakings_finding import DEBT

    monkeypatch.setattr(bent, "character_of", _character(warmth=5))
    monkeypatch.setattr(T, "_pick", lambda *_: "helped")
    document = _apply(_document(), [c.TroubleBegan(trouble=DEBT)])
    _, changes = T.outcome(_sim(document), DEBT["who"], ELARA if DEBT["who"] != ELARA else ORIK, 5, "k")
    assert [change.why for change in changes if isinstance(change, c.TieMoved)] == ["helped"]
    assert not [change for change in changes if isinstance(change, (c.TroubleSettled, c.PurseChanged))]  # 20


def test_meetings_are_never_reported() -> None:
    from app.apps.rpg.rules.undertakings import view

    document, _ = _days(_document(), 1)  # the hero's settlement wakes on the first turn
    planned = M.plan(_sim(document), 2)
    assert planned and view.reported(planned, before=document, after=_apply(document, planned)) == []


def test_the_same_days_twice_give_the_same_town() -> None:
    first, _ = _days(copy.deepcopy(_document()), 4)
    second, _ = _days(copy.deepcopy(_document()), 4)
    assert first["simulation_state"]["social"] == second["simulation_state"]["social"]
