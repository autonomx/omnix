"""Captives (docs/rpg/design/stealth-and-intrigue.md, section 15; build step 6): who takes a companion left behind,
where they are and who may know it, what the days do, and how somebody held goes free."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.crime import law as L, others
from app.apps.rpg.rules.family.lives import after_deaths
from app.apps.rpg.rules.intrigue import captives, captives_day, captives_taken, freeing
from app.apps.rpg.rules.party import members
from app.apps.rpg.session.turn.world_tick import world_tick

from tests.unit.rpg.test_crime_reach import ALDRIC, FLAGON, SQUARE, TOMAS, TOWN, _at, _sim
from app.apps.rpg.foundation.state.party_book import active_members, all_members, held_members, waiting_members

MIRA, KAEL, ELARA, BRAN = "npc:mira", "npc:kael", "npc:elara", "npc:bran"
CAVE = "location:market-road:the-glimmerdeep"
FROST = "location:market-road:frost-haven"
MILL = "location:market-road:old-mill"
PASS = "location:market-road:glimmerdeep-pass"
WAYS = ("way:1", "way:2", "way:3")
DAY = 24 * 60


def _with_mira(place: str = FROST, minute: int = 15 * 60, trust: int = 60) -> dict:
    doc = _at(place, minute)
    doc, _ = reduce(doc, [c.CompanionJoined(npc_id=MIRA, name="Mira"),
                          c.RegardChanged(npc_id=MIRA, name="Mira", delta=trust)])
    _sim(doc)["world_model"]["npcs"].update({way: {"name": f"Robber {way[-1]}", "stranger": True, "roams": True}
                                             for way in WAYS})
    return doc


def _fled(foes: tuple[str, ...], **more: object) -> dict:
    return {"participants": {npc: {"npc_id": npc, "kind": "person", "side": "enemy", "hp": 9, "status": "active"}
                             for npc in foes}, **more}


def _caught(foes: tuple[str, ...] = WAYS, place: str = FROST, *, doc: dict | None = None, **more: object) -> dict:
    doc = doc or _with_mira(place)
    made, _ = captives_taken.taken(_sim(doc), _fled(foes, **more), {"npc_id": MIRA, "name": "Mira", "level": 1})
    assert len(made) == 1
    return reduce(doc, made)[0]


def _turned(doc: dict, day: int, **more: object) -> tuple[dict, list, list[str]]:
    made, lines = captives_day.captives_day(_sim(doc), day, **more)  # type: ignore[arg-type]
    return reduce(doc, made)[0] if made else doc, made, lines


def _row(doc: dict) -> dict:
    return next(row for row in all_members(_sim(doc)) if row["npc_id"] == MIRA)


# -- who takes them ------------------------------------------------------------------------------------------------

def test_the_road_s_captors_carry_a_companion_off_to_the_nearest_site() -> None:
    doc = _caught(place=PASS) if captives_taken.lair(_sim(_at(PASS)), PASS) != PASS else _caught()
    sim = _sim(doc)
    row = captives.row_of(sim, MIRA)
    assert row["place_id"] == captives_taken.lair(_sim(_at(FROST)), FROST) == CAVE and row["by"] == "way:1"
    assert row["others"] == ["way:2", "way:3"] and not row.get("known")
    assert row["ransom"] == 40 * L.meal(sim)  # twenty meals, for each level and one
    assert MIRA not in [one["npc_id"] for one in (*active_members(sim), *waiting_members(sim))]
    assert MIRA in held_members(sim)
    where = routines.whereabouts(sim, L.now(sim))
    assert {where[npc].location_id for npc in (MIRA, *WAYS)} == {CAVE}
    assert captives.unknown_place(sim) == {MIRA, *WAYS}


def test_the_watch_holds_them_until_the_morning_and_beasts_take_nobody() -> None:
    doc = _with_mira(SQUARE)
    held = _caught((ALDRIC,), doc=doc, law=TOWN)
    row = captives.row_of(_sim(held), MIRA)
    assert (row["why"], row["by"], row["until"], row["place_id"]) == ("accomplice", TOWN, DAY + 8 * 60, SQUARE)
    beasts = {"participants": {"wolf": {"kind": "creature", "side": "enemy", "hp": 9, "status": "active"}}}
    assert captives_taken.taken(_sim(doc), beasts, {"npc_id": MIRA}) == ([], "")
    made, lines = captives_day.let_go(_sim(held), after=DAY + 8 * 60 - 1)
    assert not made
    made, lines = captives_day.let_go(_sim(held), after=DAY + 8 * 60)
    assert lines == ["Mira is let go, and is with you again."]
    free = _sim(reduce(held, made)[0])
    assert not captives.rows(free) and [row["npc_id"] for row in active_members(free)] == [MIRA]


def test_the_clock_lets_a_helper_out_at_eight_and_the_world_s_people_hold_theirs_in_place() -> None:
    held = _caught((ALDRIC,), doc=_with_mira(SQUARE), law=TOWN)
    changes, _, _ = world_tick(held, minutes=20 * 60, turn_key="t")
    assert any(isinstance(change, c.CaptiveFreed) and change.how == "served" for change in changes)
    own = _sim(_caught((TOMAS, ELARA), doc=_with_mira(SQUARE)))
    row = captives.row_of(own, MIRA)
    assert (row["by"], row["place_id"], row["known"]) == (ELARA, SQUARE, True) and "others" not in row


# -- what the days do ----------------------------------------------------------------------------------------------

def test_the_next_morning_tells_where_they_are_while_the_hero_is_in_the_region() -> None:
    doc = _caught()
    far = reduce(doc, [c.LocationChanged(location_id=FLAGON, location_name="Flagon")])[0]
    assert _turned(far, 1)[1:] == ([], [])
    told, made, lines = _turned(doc, 1)
    assert [type(change) for change in made] == [c.CaptiveTold] and "is held at" in lines[0] and "They want" in lines[0]
    assert captives.unknown_place(_sim(told)) == frozenset()
    assert _turned(told, 2)[1:] == ([], [])


def test_a_companion_nothing_was_done_for_gets_away_after_fourteen_days() -> None:
    doc = _caught()
    assert not any(isinstance(change, c.CaptiveFreed) for change in _turned(doc, 13)[1])
    back, made, lines = _turned(doc, 14)
    assert _row(back)["hp"] == 1 and members.bond(_sim(back), MIRA) == 40 and "you never came" in lines[0]
    assert [row["npc_id"] for row in active_members(_sim(back))] == [MIRA]
    cold = _caught(doc=_with_mira(trust=0))
    left, made, lines = _turned(cold, 14)
    assert all_members(_sim(left)) == [] and "went home" in lines[0]
    # and the captors are gone the day after, as the hero isn't where they were
    gone, made, _ = _turned(back, 15)
    assert [change.gone for change in made if isinstance(change, c.CaptorsGone)] == [list(WAYS)]
    assert not set(WAYS) & set(_sim(gone)["world_model"]["npcs"])


def test_captors_stay_while_the_hero_is_there_and_a_captive_of_none_living_gets_away() -> None:
    doc = _caught()
    here = reduce(doc, [c.LocationChanged(location_id=CAVE, location_name="Cave")])[0]
    freed = reduce(here, freeing.freed(_sim(here), MIRA, "paid")[0])[0]
    assert _turned(freed, 1)[1] == []
    assert [change.gone for change in _turned(freed, 1, hero_at="")[1]] == [list(WAYS)]
    dead = reduce(doc, [c.PersonFinished(npc_id=way, name=way) for way in WAYS])[0]
    back, made, lines = _turned(dead, 1)
    assert not any(isinstance(change, c.RegardChanged) for change in made) and "found you" in lines[0]


def _authored(then: object, by: str = "way:1") -> dict:
    doc = _with_mira(FLAGON)
    _sim(doc)["world_model"]["npcs"][KAEL]["captive"] = {"by": by, "at": MILL, "until_day": 5, "then": then}
    return reduce(doc, [c.CaptiveTaken(npc_id=KAEL, place_id=MILL, by=TOMAS, since=0, why="authored")])[0]


def test_an_author_s_last_day_moves_somebody_held_or_kills_them() -> None:
    doc = _authored({"moved": CAVE})
    assert _turned(doc, 3)[1] == []  # the campaign's fifth day is the fourth from its first
    moved, made, lines = _turned(doc, 4)
    assert captives.row_of(_sim(moved), KAEL)["place_id"] == CAVE and lines == []
    assert _turned(moved, 5)[1] == []
    dead, made, _ = _turned(_authored("dead"), 4)
    assert _sim(dead)["world_model"]["npcs"][KAEL]["dead"] is True and not captives.rows(_sim(dead))
    assert _turned(_authored(None), 30)[1] == []  # no clock of the engine's kills a captive


def test_the_day_a_captive_dies_ends_their_ties_and_tells_their_family() -> None:
    wed = {"id": "kin:wed", "a": TOMAS, "b": KAEL, "kind": "partner", "state": "wed", "since": 0}
    doc = reduce(_authored("dead"), [c.KinTied(tie=wed)])[0]
    made, _, _ = world_tick(doc, minutes=5 * DAY, turn_key="t")
    at = next(index for index, change in enumerate(made) if isinstance(change, c.PersonDied))
    brought = after_deaths(_sim(reduce(doc, made[:at + 2])[0]), [made[at]])
    assert brought and made[at + 2:at + 2 + len(brought)] == brought


def test_no_author_s_day_takes_a_child(monkeypatch) -> None:
    from app.apps.rpg.foundation.state import kinship

    monkeypatch.setattr(kinship, "minors", lambda simulation: frozenset({KAEL}))
    assert _turned(_authored("dead"), 4)[1] == []


# -- the turn ------------------------------------------------------------------------------------------------------

def _won(foes: tuple[str, ...]) -> list:
    return [c.CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated",
                                           "participants": _fled(foes)["participants"]})]


def _there(doc: dict, place: str = CAVE) -> dict:
    return reduce(doc, [c.LocationChanged(location_id=place, location_name="There")])[0]


def test_the_hero_finds_them_where_they_are_held() -> None:
    doc = _there(_caught())
    made, lines = captives_day.captives_turn(_sim(doc), [])
    assert [type(change) for change in made] == [c.CaptiveTold] and lines == ["Mira is here, held by Robber 1."]
    told = reduce(doc, made)[0]
    assert captives_day.captives_turn(_sim(told), []) == ([], [])


def test_a_fight_won_over_all_who_watch_them_frees_a_companion() -> None:
    doc = _there(_caught())
    made, lines = captives_day.captives_turn(_sim(doc), _won(WAYS[:2]))
    assert not any(isinstance(change, c.CaptiveFreed) for change in made)  # one of them still stands there
    made, lines = captives_day.captives_turn(_sim(doc), _won(WAYS))
    freed = reduce(doc, made)[0]
    assert lines == ["Mira is free."] and [row["npc_id"] for row in active_members(_sim(freed))] == [MIRA]
    assert members.bond(_sim(freed), MIRA) == 80


def test_somebody_else_freed_walks_with_the_hero_until_they_are_safe() -> None:
    doc = _there(_authored(None), MILL)
    made, lines = freeing.freed(_sim(doc), KAEL, "secret")
    assert lines == ["Kael is free, and comes with you until they are safe."]
    out = reduce(doc, made)[0]
    assert captives.led(_sim(out)) == KAEL
    for place, over in ((MILL, False), (CAVE, False), (FROST, True)):
        there = _there(out, place)
        assert routines.whereabouts(_sim(there), L.now(_sim(there)))[KAEL].location_id == place
        made, lines = captives_day.captives_turn(_sim(there), [])
        assert bool(made) is over and (lines == ["Kael is safe here, and takes their leave of you."]) is over


# -- one reading of who is held ------------------------------------------------------------------------------------

def test_a_law_s_prisoner_is_among_those_held(monkeypatch) -> None:
    doc = _at(SQUARE)
    act = {"id": "act:x", "law_id": TOWN, "state": "known", "doers": {TOMAS: {"state": "held"}}}
    monkeypatch.setattr(others, "held_now", lambda simulation, day: {TOMAS: SQUARE})
    monkeypatch.setattr(others, "acts", lambda simulation: {"act:x": act})
    assert captives.held(_sim(doc))[TOMAS] == captives.Held(TOMAS, SQUARE, TOWN, True, "act", known=True)


def test_nobody_asleep_keeps_watch(monkeypatch) -> None:
    from app.apps.rpg.rules.crime import notice

    sim = _sim(_there(_caught()))
    assert captives.watching(sim, MIRA) == list(WAYS)
    monkeypatch.setattr(notice, "asleep", lambda world, npc_id, minute: npc_id == "way:1")
    assert captives.watching(sim, MIRA) == list(WAYS[1:])
