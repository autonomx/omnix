"""The hero between two people at odds (docs/rpg/design/life-stories-next.md, section 4): who can be spoken for, the
hours the two have, the one roll at the end of the hour, a side taken, words passed on, and what the day does to an
attempt."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.rules import routines
from app.apps.rpg.foundation.state import bond
from app.apps.rpg.foundation.state import causes_book as causes
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings import beside, bent, peace, peacing, steps
from app.apps.rpg.rules.undertakings.kinds import make_peace, talk
from app.apps.rpg.rules.undertakings.troubles import troubles
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _document, _sim
from tests.unit.rpg.test_undertakings_ordinary import _character, _trouble

DAY = 1440
QUARREL = "trouble:0:t"
PAIR = peace.pair_id(ELARA, TOMAS)
KEY = B.key(ELARA, TOMAS)


@pytest.fixture(autouse=True)
def trusts(monkeypatch) -> dict[str, int]:
    trust: dict[str, int] = {}
    monkeypatch.setattr(bent, "character_of", _character())
    monkeypatch.setattr(bond, "shown_trust", lambda _, npc: trust.get(npc, 0))
    return trust


def _told(teller: str = ELARA, **more) -> c.PrivateHeard:
    """What ``teller`` told the hero of the quarrel."""
    return c.PrivateHeard(npc_id=B.HERO, day=0, heard={
        "id": "heard:q", "about": QUARREL, "what": "quarrel", "subject": ELARA, "from": teller, "first": teller,
        "sure": "told", "knows": ["name"], "day": 0, **more})


def _at_odds(*more) -> dict:
    """Elara and Tomas at -2 of each other, a quarrel of Elara's between them, and the hero knows of it."""
    document = _document()
    simulation = _sim(document)
    cold = [change for one, two in ((ELARA, TOMAS), (TOMAS, ELARA))
            for change in ties.moved(simulation, one, two, 0, "argued", 0, to=-2, quarrel=True)]
    document = _apply(document, [*cold, c.TroubleBegan(trouble=_trouble(ELARA, "quarrel", TOMAS)), _told(), *more])
    return _together(document)


def _together(document: dict, place: str = SQUARE) -> dict:
    """The hero and both of them at ``place``."""
    simulation = _sim(document)
    simulation["player_state"]["location_id"] = simulation["current_location_id"] = place
    for npc in (ELARA, TOMAS):
        simulation["world_model"]["npcs"][npc]["location_id"] = simulation["npc_index"][npc]["location_id"] = place
    return document


def _offered(document: dict) -> list[tuple[str, str]]:
    return [(row["move"], row["person"]) for row in peacing.offers(_sim(document), here={ELARA, TOMAS})]


def _made(document: dict, monkeypatch, name: str, target: str):
    monkeypatch.setattr("app.apps.rpg.rules.undertakings.giving._here", lambda _: {ELARA, TOMAS})
    return beside.move(_sim(document), name, trouble_id=PAIR, target=target, turn_key="t")


def _ready(document: dict, monkeypatch) -> dict:
    made = _made(document, monkeypatch, "speak_for", TOMAS)
    assert not made.refused, made.lines
    return _apply(document, made.changes)


def _named(document: dict, monkeypatch) -> tuple[dict, dict]:
    offer = next(row for row in peacing.offers(_sim(document), here={ELARA, TOMAS}) if row["move"] == "bring_together")
    after = _apply(document, _made(document, monkeypatch, "bring_together", offer["target"]).changes)
    return after, peace.trying(_sim(after), ELARA, TOMAS)["meeting"]


def _turns(changes: list) -> list[str]:
    return [change.turn for change in changes if isinstance(change, c.PeaceMoved)]


def _regard(changes: list) -> dict[str, int]:
    return {change.npc_id: change.delta for change in changes if isinstance(change, c.RegardChanged)}


# -- speaking for one of them ------------------------------------------------------------------------------------------

def test_only_a_quarrel_the_hero_knows_of_can_be_come_between() -> None:
    document = _at_odds()
    assert ("speak_for", TOMAS) in _offered(document) and ("speak_for", ELARA) in _offered(document)
    unknown = copy.deepcopy(document)
    _sim(unknown)["social"][B.HERO_HEARD] = []
    assert _offered(unknown) == []
    over = _apply(document, [c.TroubleSettled(trouble_id=QUARREL, how="forgiven", day=0, cause={})])
    assert _offered(over) == []


def test_who_trusts_the_hero_is_ready_for_a_week_and_who_does_not_costs_trust_and_a_month(monkeypatch, trusts) -> None:
    document = _at_odds()
    ready = _ready(document, monkeypatch)
    attempt = peace.trying(_sim(ready), ELARA, TOMAS)
    assert (attempt["for"], attempt["to"], attempt["until"]) == (ELARA, TOMAS, attempt["from"] + 7)
    assert attempt["over"] == [QUARREL] and "speak_for" not in {move for move, _ in _offered(ready)}
    trusts[TOMAS] = -1
    refused = _made(document, monkeypatch, "speak_for", TOMAS)
    assert _turns(refused.changes) == ["refused"] and _regard(refused.changes) == {TOMAS: -5}
    after = _apply(document, refused.changes)
    assert "speak_for" not in {move for move, _ in _offered(after)} and not peace.trying(_sim(after), ELARA, TOMAS)
    trusts[ELARA] = -1  # nobody who holds something against the hero is spoken for by them
    assert ("speak_for", TOMAS) not in _offered(document)


def test_with_no_hour_for_both_nothing_is_begun_and_nothing_is_lost(monkeypatch) -> None:
    monkeypatch.setattr(peace, "hours", lambda *_, **__: [])
    refused = _made(_at_odds(), monkeypatch, "speak_for", TOMAS)
    assert refused.refused and not refused.changes and "no hour this week" in str(refused)


# -- the hour ----------------------------------------------------------------------------------------------------------

def test_the_hero_names_one_of_three_hours_three_hours_apart_and_both_are_held_there(monkeypatch) -> None:
    ready = _ready(_at_odds(), monkeypatch)
    rows = [row for row in peacing.offers(_sim(ready), here={TOMAS}) if row["move"] == "bring_together"]
    starts = [int(row["target"]) for row in rows]
    assert 1 <= len(rows) <= 3 and all(late - early >= 180 for early, late in zip(starts, starts[1:]))
    named, meeting = _named(ready, monkeypatch)
    held = steps.reserved_at(_sim(named), meeting["from"] + 5)
    assert held[ELARA].location_id == held[TOMAS].location_id == meeting["at"]
    assert "Be there." in peacing.notes(_sim(named))[ELARA][0]
    assert make_peace.between(_sim(named), ELARA, TOMAS, SQUARE) == []  # one meeting at a time


def _settled(named: dict, meeting: dict, monkeypatch, *, roll: int = 0, at: str = "", away: str = "", on_road=False):
    document = _together(copy.deepcopy(named), at or meeting["at"])
    where = {npc: routines.Whereabouts("elsewhere" if npc == away else meeting["at"], "") for npc in (ELARA, TOMAS)}
    monkeypatch.setattr(routines, "whereabouts", lambda *_, **__: where)
    monkeypatch.setattr(talk, "roll", lambda *_: roll)
    assert peace.due(_sim(document), meeting["from"], meeting["to"]) == [KEY]
    changes, lines = peace.settle(_sim(document), KEY, since=meeting["from"], on_road=on_road)
    return document, changes, lines


def test_peace_made_ends_the_quarrel_with_the_hero_as_its_cause(monkeypatch) -> None:
    named, meeting = _named(_ready(_at_odds(), monkeypatch), monkeypatch)
    document, changes, lines = _settled(named, meeting, monkeypatch)
    [settled] = [change for change in changes if isinstance(change, c.TroubleSettled)]
    assert settled.how == "forgiven" and settled.cause == {"kind": causes.PEACE, "id": PAIR}
    assert _turns(changes) == ["mended"] and not _regard(changes) and "make their peace" in lines[0]
    after = _apply(document, changes)
    assert troubles(_sim(after))[QUARREL]["state"] != "open" and not peace.rows(_sim(after))
    assert ties.warmth(_sim(after), ELARA, TOMAS) == ties.warmth(_sim(after), TOMAS, ELARA) == 0


def test_a_talk_gone_wrong_and_an_hour_the_hero_missed_cost_trust_and_a_month(monkeypatch) -> None:
    named, meeting = _named(_ready(_at_odds(), monkeypatch), monkeypatch)
    document, changes, _ = _settled(named, meeting, monkeypatch, roll=99)
    assert _turns(changes) == ["worse"] and _regard(changes) == {ELARA: -5, TOMAS: -5}
    row = peace.row_of(_sim(_apply(document, changes)), ELARA, TOMAS)
    assert row["again"] == (meeting["to"] - 1) // DAY + 30 and "try" not in row
    for more in ({"at": MIRI}, {"on_road": True}):
        _, missed, _ = _settled(named, meeting, monkeypatch, **more)
        assert _turns(missed) == ["missed"] and _regard(missed) == {ELARA: -5, TOMAS: -5}


def test_an_hour_one_of_them_could_not_come_to_costs_nothing_and_gives_a_week_more(monkeypatch) -> None:
    named, meeting = _named(_ready(_at_odds(), monkeypatch), monkeypatch)
    document, changes, lines = _settled(named, meeting, monkeypatch, away=TOMAS)
    assert _turns(changes) == ["goes_on"] and not _regard(changes) and "didn't come" in lines[0]
    attempt = peace.trying(_sim(_apply(document, changes)), ELARA, TOMAS)
    assert "meeting" not in attempt and attempt["until"] == (meeting["to"] - 1) // DAY + 7


@pytest.mark.parametrize(("where", "on_road", "turn"), [("there", 0, "mended"), ("there", 400, "missed"),
                                                        ("elsewhere", 0, "missed")])
def test_the_turn_that_passes_the_named_hour_settles_it_where_the_two_were_held(monkeypatch, where, on_road, turn) -> None:
    from app.apps.rpg.session.turn.world_tick import world_tick

    named, meeting = _named(_ready(_at_odds(), monkeypatch), monkeypatch)
    simulation = _sim(named)
    simulation["environment"]["absolute_minutes"] = meeting["from"] - 60
    place = meeting["at"] if where == "there" else simulation["world_model"]["npcs"][MIRI]["location_id"]
    simulation["player_state"]["location_id"] = simulation["current_location_id"] = place
    monkeypatch.setattr(talk, "roll", lambda *_: 0)
    before, _, _ = world_tick(named, minutes=meeting["to"] - meeting["from"] + 59, turn_key="t")
    assert not _turns(before)
    changes, _, lines = world_tick(named, minutes=meeting["to"] - meeting["from"] + 90, turn_key="t", on_road=on_road)
    assert _turns(changes) == [turn] and any("Tomas" in line or "talk" in line for line in lines)


# -- a side, and words passed on ---------------------------------------------------------------------------------------

def test_a_side_is_taken_once_for_a_quarrel_and_ends_what_the_hero_had_begun(monkeypatch) -> None:
    ready = _ready(_at_odds(), monkeypatch)
    made = _made(ready, monkeypatch, "take_side", ELARA)
    assert _turns(made.changes) == ["broken", "sided"] and _regard(made.changes) == {ELARA: 5, TOMAS: -5}
    after = _apply(ready, made.changes)
    assert {move for move, _ in _offered(after)} <= {"pass_on"}
    row = peace.row_of(_sim(after), ELARA, TOMAS)
    assert row["sided"]["over"] == [QUARREL] and "try" not in row
    another = _apply(after, [c.TroubleSettled(trouble_id=QUARREL, how="lapsed", day=1, cause={}),
                             c.TroubleBegan(trouble=_trouble(TOMAS, "quarrel", ELARA, tid="trouble:2:t")),
                             _told(TOMAS, id="heard:r", about="trouble:2:t")])
    assert ("take_side", ELARA) in _offered(another) and ("speak_for", TOMAS) not in _offered(another)


def test_what_one_said_can_be_passed_on_once_and_may_come_out_the_day_after(monkeypatch) -> None:
    ready = _ready(_apply(_at_odds(), []), monkeypatch)
    monkeypatch.setattr(ties, "moved", lambda sim, one, other, step, why, day, **_: [
        c.TieMoved(npc_id=one, other_id=other, warmth=-3, why=why, day=day)])
    assert ("pass_on", TOMAS) in _offered(ready) and ("pass_on", ELARA) not in _offered(ready)
    made = _made(ready, monkeypatch, "pass_on", TOMAS)
    assert _turns(made.changes) == ["broken", "passed"] and not _regard(made.changes)
    after = _apply(ready, made.changes)
    assert "pass_on" not in {move for move, _ in _offered(after)}
    told = peace.row_of(_sim(after), ELARA, TOMAS)["said"]["day"]
    assert peace.day_of(_sim(after), told) == ([], [])
    monkeypatch.setattr(talk, "roll", lambda *_: 0)
    out, lines = peace.day_of(_sim(after), told + 1)
    assert _turns(out) == ["came_out"] and _regard(out) == {ELARA: -10} and "come out" in lines[0]
    monkeypatch.setattr(talk, "roll", lambda *_: 99)
    assert _turns(peace.day_of(_sim(after), told + 1)[0]) == ["forgotten"]


def test_what_was_only_overheard_is_not_theirs_to_pass_on() -> None:
    document = _at_odds(_told(overheard=True))
    assert "pass_on" not in {move for move, _ in _offered(document)}


# -- the day's part ----------------------------------------------------------------------------------------------------

def test_a_week_without_an_hour_named_is_a_failed_attempt(monkeypatch) -> None:
    ready = _ready(_at_odds(), monkeypatch)
    until = peace.trying(_sim(ready), ELARA, TOMAS)["until"]
    assert peace.day_of(_sim(ready), until) == ([], [])
    changes, lines = peace.day_of(_sim(ready), until + 1)
    assert _turns(changes) == ["lapsed"] and not _regard(changes) and "no hour was named" in lines[0]
    after = _apply(ready, changes)
    assert peace.row_of(_sim(after), ELARA, TOMAS)["again"] == until + 31
    assert _turns(peace.day_of(_sim(after), until + 31)[0]) == ["forgotten"]


def test_a_quarrel_that_ends_another_way_ends_the_attempt_and_nobody_failed(monkeypatch) -> None:
    ready = _ready(_at_odds(), monkeypatch)
    ended = _apply(ready, [c.TroubleSettled(trouble_id=QUARREL, how="forgiven", day=1, cause={})])
    changes, lines = peace.day_of(_sim(ended), 2)
    assert _turns(changes) == ["over"] and changes[0].over == [QUARREL] and "Nothing can come now" in lines[0]
    assert not peace.rows(_sim(_apply(ended, changes)))


@pytest.mark.parametrize("how", ["dies", "moves"])
@pytest.mark.parametrize("met", [False, True])
def test_an_attempt_is_over_when_one_of_them_dies_or_moves_away_and_nobody_failed(monkeypatch, how, met) -> None:
    from app.apps.rpg.foundation.state import kinship as K

    document = _ready(_at_odds(), monkeypatch)
    if met:
        document, meeting = _named(document, monkeypatch)
    if how == "moves":
        home = peace.trying(_sim(document), ELARA, TOMAS)["homes"][TOMAS]
        document = _apply(document, [c.HomeMoved(npc_id=TOMAS, settlement="elsewhere", from_settlement=home, day=1)])
    else:
        real = K.alive
        monkeypatch.setattr(K, "alive", lambda simulation, npc: npc != TOMAS and real(simulation, npc))
    changes, lines = (_settled(document, meeting, monkeypatch, away=TOMAS)[1:] if met
                      else peace.day_of(_sim(document), 1))
    assert _turns(changes) == ["over"] and not _regard(changes) and "Nothing can come now" in lines[0]


def test_the_days_to_name_an_hour_are_counted_to_the_last_one(monkeypatch) -> None:
    ready = _ready(_at_odds(), monkeypatch)
    clock, until = _sim(ready)["environment"], peace.trying(_sim(ready), ELARA, TOMAS)["until"]
    note = lambda day: (clock.update(absolute_minutes=day * DAY + 600), peacing.notes(_sim(ready))[ELARA][0])[1]  # noqa: E731
    assert "You have 7 days to name" in note(until - 7) and "You have one day to name" in note(until - 1)
    assert "Today is the last day" in note(until)


def test_a_go_between_already_at_it_holds_the_heros_days(monkeypatch) -> None:
    warm = [change for one, two in ((ELARA, MIRI), (MIRI, ELARA), (TOMAS, MIRI), (MIRI, TOMAS))
            for change in ties.moved(_sim(_document()), one, two, 0, "got_on", 0, to=1)]
    document = _at_odds(*warm)
    plan = make_peace.begun(_sim(document), npc_id=ELARA, trouble=_trouble(ELARA, "quarrel", TOMAS), settlement=SQUARE,
                            day=1, trade=(TOMAS, [MIRI]), undertaking_id="undertaking:1:0")
    document = _apply(document, [c.UndertakingBegan(undertaking=plan)])
    attempt = peace.trying(_sim(_ready(document, monkeypatch)), ELARA, TOMAS)
    assert attempt["held"] == "undertaking:1:0"
    ready = _ready(document, monkeypatch)
    [hand] = [row for row in peacing.offers(_sim(ready), here={ELARA}) if row["move"] == "bring_together"]
    assert hand["target"] == peacing.IN_HAND
    told = _made(ready, monkeypatch, "bring_together", peacing.IN_HAND)
    assert "it is in hand" in told.lines[0] and {change.fact for change in told.changes} == {"who", "what"}
    after = _apply(ready, told.changes)
    assert [row for row in peacing.offers(_sim(after), here={ELARA}) if row["move"] == "bring_together"] == []
    assert "Your days wait" in peacing.notes(_sim(after))[TOMAS][0]
    assert _turns(peace.day_of(_sim(after), attempt["until"] + 5)[0]) == []


def test_the_heros_days_run_on_when_the_go_between_is_done_and_end_when_it_was_made_worse(monkeypatch) -> None:
    ready = _ready(_at_odds(), monkeypatch)
    row = peace.row_of(_sim(ready), ELARA, TOMAS)
    held = _apply(ready, [peace.moved(_sim(ready), ELARA, TOMAS, "held", 1, {
        **row, "try": {**row["try"], "held": "undertaking:1:0", "since": 1}})])
    clock, until = _sim(held)["environment"], row["try"]["until"]
    clock["absolute_minutes"] = 4 * DAY + 600
    note = peacing.notes(_sim(held))[ELARA][0]  # the plan is gone, and the day's part has not run yet
    assert "has to agree" not in note and f"You have {until + 3 - 4} days" in note
    assert [offer for offer in peacing.offers(_sim(held), here={ELARA}) if offer["move"] == "bring_together"]
    changes, _ = peace.day_of(_sim(held), 4)
    assert _turns(changes) == ["runs"]
    attempt = peace.trying(_sim(_apply(held, changes)), ELARA, TOMAS)
    assert attempt["until"] == until + 3 and not {"held", "since"} & set(attempt)
    _sim(held).setdefault("undertakings", {})["ended"] = [{"id": "undertaking:1:0", "end": {"cause": {"worse": True}}}]
    changes, lines = peace.day_of(_sim(held), 4)
    assert _turns(changes) == ["soured"] and "no longer ready to talk" in lines[0] and not _regard(changes)
    assert not peace.trying(_sim(_apply(held, changes)), ELARA, TOMAS)
