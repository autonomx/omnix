"""A person spoken with tells the hero their own trouble, and later that it is over (docs/rpg/design/life-stories.md,
section 4, *How the hero learns*)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import bond
from app.apps.rpg.rules.intrigue.reading import read
from app.apps.rpg.rules.life_stories import events, learning
from app.apps.rpg.rules.social import telling, view
from app.apps.rpg.rules.undertakings import bent, confiding, need
from tests.unit.rpg.test_intrigue_law import _hooded
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, TOMAS, _apply, _document, _sim
from app.apps.rpg.foundation.state.social_book import heard_by

SAID = c.DialogueExchanged(npc_id=TOMAS, player_line="How are things with you?")
OWES = "tells you how things stand: they owe money."


@pytest.fixture
def they(monkeypatch) -> dict:
    """How candid they are and how far they trust the hero, as the test sets them."""
    said = {"candour": 3, "trust": 0}
    monkeypatch.setattr(bent, "character_of", lambda simulation, npc: SimpleNamespace(trait=lambda name: said.get(name, 3)))
    monkeypatch.setattr(bond, "shown_trust", lambda simulation, npc: said["trust"])
    return said


def _owing(**row) -> dict:
    return _apply(_document(), [c.TroubleBegan(trouble={**DEBT, **row})])


def _talk(document: dict, *said) -> tuple[dict, list[str]]:
    changes, lines = confiding.confided(_sim(document), said or (SAID,))
    return _apply(document, changes) if changes else document, lines


@pytest.mark.parametrize(("candour", "trust", "tells"), [(3, 0, False), (3, 19, False), (3, 20, True), (4, 0, True),
                                                         (5, -1, False)])
def test_they_tell_a_hero_they_trust_and_the_candid_tell_anyone_they_hold_nothing_against(they, candour, trust, tells):
    they.update(candour=candour, trust=trust)
    document, lines = _talk(_owing())
    assert bool(lines) is tells and (DEBT["id"] in need.known(_sim(document))) is tells
    assert not tells or lines[0].endswith(OWES)


@pytest.mark.parametrize(("shares", "tells"), [("freely", True), ("when_trusted", False), ("for_price", False),
                                               ("never", False)])
def test_an_author_says_who_hears_it(they, shares, tells):
    they["candour"] = 5
    assert bool(_talk(_owing(cause={**DEBT["cause"], "shares": shares}))[1]) is tells


def test_once_each_and_only_whom_the_hero_spoke_with(they):
    they["candour"] = 5
    document = _owing()
    assert _talk(document, c.DialogueExchanged(npc_id=ELARA))[1] == []
    document, lines = _talk(document)
    assert len(lines) == 1 and _talk(document)[1] == []


def test_not_one_about_the_hero_and_never_a_child(they, monkeypatch):
    they["candour"] = 5
    assert _talk(_owing(about="hero"))[1] == []
    monkeypatch.setattr(K, "minors", lambda simulation: {TOMAS})
    assert _talk(_owing())[1] == []


def _settled(document: dict, how: str = "paid") -> dict:
    return _apply(document, [c.TroubleSettled(trouble_id=DEBT["id"], how=how, day=2)])


@pytest.mark.parametrize(("how", "said"), [("paid", "what they owed is paid"), ("lapsed", "nobody asks for the money now"),
                                           ("forgiven", "what they owed has been forgiven")])
def test_of_a_trouble_the_hero_knew_of_they_say_it_is_over(they, how, said):
    they["candour"] = 5
    document = _settled(_talk(_owing())[0], how)
    they.update(candour=1, trust=-5)  # it needs no trust
    event = {"kind": "trouble_over", "of": DEBT["id"], "how": how, "day": 2, "cause": {}}
    assert learning.learned(event, _sim(document)) == ""
    document, lines = _talk(document)
    assert lines[0].endswith(f"{said}.") and learning.learned(event, _sim(document)) == learning.TOLD
    assert view.heard_of(_sim(document), TOMAS) == [] and _talk(document)[1] == []


@pytest.mark.parametrize("cause", [{"from": "after", "trouble": DEBT["id"]}, {"from": "after", "undertaking": "u:1"}])
def test_what_it_left_them_with_is_told_in_the_same_breath_and_nothing_else_of_theirs_is(they, cause, monkeypatch):
    they["candour"] = 5
    monkeypatch.setattr(events, "undertaking_of", lambda simulation, uid: {"why": {"trouble": DEBT["id"]}} if uid else {})
    short = {**DEBT, "id": "trouble:2:left", "kind": "short", "about": "", "since": 2, "cause": cause}
    other = {**DEBT, "id": "trouble:2:other", "kind": "wants_out", "about": "", "since": 2, "cause": {"from": "ordinary"}}
    document = _apply(_settled(_talk(_owing())[0], "paid"), [c.TroubleBegan(trouble=other), c.TroubleBegan(trouble=short)])
    document, [line] = _talk(document)
    assert line.endswith("what they owed is paid, but they are short of coin now.")
    assert {"trouble:2:left"} == {row["about"] for row in heard_by(_sim(document), B.HERO) if row["what"] != "over"}
    they["candour"] = 1  # one who wouldn't tell of it says only that the first is over
    document = _apply(_settled(_apply(_document(), confided_of(DEBT)), "paid"), [c.TroubleBegan(trouble=short)])
    assert _talk(document)[1][0].endswith("what they owed is paid.")


def confided_of(trouble: dict) -> list:
    """The trouble, and the hero told of it."""
    return [c.TroubleBegan(trouble=trouble), c.PrivateHeard(npc_id="hero", day=1, heard={
        "id": f"private:{trouble['id']}", "about": trouble["id"], "what": trouble["kind"], "subject": TOMAS, "from": TOMAS,
        "first": TOMAS, "sure": "told", "day": 1, "knows": ["name"]})]


def test_the_road_behind_it_is_said_with_it_and_with_its_end(they):
    they["candour"] = 5
    row = {**DEBT, "kind": "short", "cause": {"from": "road", "place": "place:square"}}
    began = {"kind": "trouble_new", "of": DEBT["id"], "cause": {"kind": "road", "id": "place:square"}}
    ended = {**began, "kind": "trouble_over"}
    document = _apply(_document(), [c.TroubleBegan(trouble=row)])
    assert not learning.cause_known(began, _sim(document))
    document, lines = _talk(document)
    assert lines[0].endswith("they are short of coin, now that the roads choke trade.")
    assert learning.cause_known(began, _sim(document)) and not learning.cause_known(ended, _sim(document))
    document = _apply(document, [c.TroubleSettled(trouble_id=DEBT["id"], how="answered", day=2,
                                                  cause={"kind": "road", "id": "place:square"})])
    document, lines = _talk(document)
    assert lines[0].endswith(f"{confiding.ROAD_OPEN}.") and learning.cause_known(ended, _sim(document))


def test_one_known_only_by_the_plan_for_it_is_still_told_when_the_road_is_behind_it(they, monkeypatch):
    they["candour"] = 5
    monkeypatch.setattr(need, "known", lambda simulation: {DEBT["id"]})
    assert _talk(_owing())[1] == []
    road = _apply(_document(), [c.TroubleBegan(trouble={**DEBT, "kind": "short", "cause": {"from": "road", "place": "p"}})])
    document, lines = _talk(road)
    assert len(lines) == 1 and _talk(document)[1] == []


def test_one_the_hero_never_heard_of_ends_without_a_word(they):
    they["candour"] = 5
    assert _talk(_settled(_owing()))[1] == []


def test_the_hero_keeps_a_settled_trouble_for_thirty_days_and_what_was_said_of_its_end_for_one(they):
    they["candour"] = 5
    document = _settled(_talk(_owing())[0])
    assert telling.forgotten(_sim(document), 31) == []
    assert [change.npc_id for change in telling.forgotten(_sim(document), 32)] == ["hero"]
    told = _talk(document)[0]
    assert [change.dropped for change in telling.forgotten(_sim(told), 3)] == [[f"heard:{DEBT['id']}:over"]]


def test_nobody_opens_up_to_whoever_they_take_the_hero_for_and_it_waits(they):
    they.update(candour=5, trust=80)
    masked = _hooded(_owing(), who=(TOMAS,))
    assert _talk(masked)[1] == []
    assert confiding.confided(_sim(masked), (SAID,), read(_sim(masked))) == ([], [])
    knowing = _hooded(_owing(), who=(TOMAS,), seen=B.KNOWS)
    changes, lines = confiding.confided(_sim(knowing), (SAID,), read(_sim(knowing)))
    assert lines[0].endswith(OWES)
    kinds = [change.type for change in changes]  # that they know is shown first
    assert kinds.index("guise_looked") < kinds.index("private_heard")


# -- a quarrel, which is between two -----------------------------------------------------------------------------------

FELL_OUT = "trouble:0:q"


def _fallen_out(*more, about: str = FELL_OUT, what: str = "quarrel") -> dict:
    """Elara has a quarrel with Tomas on record, and the hero has heard from Elara that they have fallen out."""
    heard = c.PrivateHeard(npc_id=B.HERO, day=0, heard={
        "id": "heard:q", "about": about, "what": what, "subject": ELARA, "from": ELARA, "first": ELARA, "sure": "told",
        "knows": ["name"], "day": 0})
    quarrel = c.TroubleBegan(trouble={"id": FELL_OUT, "who": ELARA, "kind": "quarrel", "about": TOMAS, "since": 0,
                                      "cause": {"from": "ordinary"}})
    return _apply(_document(), [quarrel, heard, *more])


def _ends(cause: dict, how: str = "forgiven") -> c.TroubleSettled:
    return c.TroubleSettled(trouble_id=FELL_OUT, how=how, day=2, cause=cause)


def test_that_two_have_fallen_out_is_enough_to_know_of_the_quarrel_of_either():
    pair = "|".join(sorted((ELARA, TOMAS)))
    assert FELL_OUT in need.known(_sim(_fallen_out()))
    assert FELL_OUT in need.known(_sim(_fallen_out(about=pair, what="fallen_out")))
    other = c.TroubleBegan(trouble={"id": "trouble:1:q", "who": TOMAS, "kind": "quarrel", "about": ELARA, "since": 1,
                                    "cause": {"from": "ordinary"}})
    assert "trouble:1:q" in need.known(_sim(_fallen_out(other)))  # his side of it, told by her


@pytest.mark.parametrize("teller", [ELARA, TOMAS])
@pytest.mark.parametrize(("cause", "how", "said"), [
    ({"kind": "meeting", "id": "m"}, "forgiven", "have made it up between themselves"),
    ({"kind": "plan", "id": "gone"}, "forgiven", "have made it up"), ({}, "lapsed", "nothing more is said of the quarrel")])
def test_either_of_the_two_says_that_a_quarrel_is_over_and_only_one_of_them(they, teller, cause, how, said):
    they.update(candour=1, trust=-5)
    document, lines = _talk(_fallen_out(_ends(cause, how)), c.DialogueExchanged(npc_id=teller))
    assert len(lines) == 1 and said in lines[0]
    event = {"kind": "trouble_over", "what": "quarrel", "of": FELL_OUT, "who": [ELARA, TOMAS], "about": TOMAS, "how": how,
             "day": 2, "cause": cause}
    assert learning.learned(event, _sim(document)) == learning.TOLD
    other = TOMAS if teller == ELARA else ELARA
    assert _talk(document, c.DialogueExchanged(npc_id=other))[1] == []


def test_nobody_tells_the_hero_of_the_peace_the_hero_made(they):
    assert _talk(_fallen_out(_ends({"kind": "peace", "id": "pair"})), c.DialogueExchanged(npc_id=ELARA))[1] == []


def test_a_quarrel_is_not_said_to_be_over_while_the_other_side_of_it_is_open(they):
    they.update(candour=1, trust=-5)
    other = c.TroubleBegan(trouble={"id": "trouble:1:q", "who": TOMAS, "kind": "quarrel", "about": ELARA, "since": 1,
                                    "cause": {"from": "ordinary"}})
    document = _fallen_out(other, _ends({"kind": "meeting", "id": "m"}))
    assert _talk(document, c.DialogueExchanged(npc_id=ELARA))[1] == []
