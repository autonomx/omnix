"""The ways out of the cells, and the evidence chest from outside (docs/rpg/design/stealth-and-intrigue.md, section 14):
the turnkey's price and ear, a companion's help, one try a day whatever the way."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.crime import bribe, cells, cells_ways as W, dealings, law as L
from app.apps.rpg.rules.crime.court_card import hearing_card
from app.apps.rpg.rules.crime.tick import law_tick
from app.apps.rpg.rules.intrigue import captives

from tests.unit.rpg.test_crime_reach import ALDRIC, FLAGON, SQUARE, TOWN, _at, _purse, _sim
from tests.unit.rpg.test_intrigue_captives import MIRA
from tests.unit.rpg.test_intrigue_court import ELARA, _band, _bench, _did, _does, _jailed, _of, _trust
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.rules.dialogue import reach
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
from app.apps.rpg.rules.player import requests
from app.apps.rpg.session.turn.corrections import people
from app.apps.rpg.session.turn.intent_line import Line

OUT = {"law:pick_lock", "law:slip_out", "law:pay_turnkey", "law:persuade_turnkey", "law:deceive_turnkey"}


def _corrupt(doc: dict) -> dict:
    for watch in _sim(doc)["world_model"]["watch"]:
        watch["corrupt"] = True
    return doc


def _held(*, mira: int | None = None, coins: int = 20_000, corrupt: bool = True) -> dict:
    """In the town's cells for a theft at noon; ``mira`` waits in the square with that much trust."""
    doc = _did(_at(SQUARE, 15 * 60), (ELARA, "report_later"))
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=coins, reason="found")])
    if mira is not None:
        doc, _ = reduce(doc, [c.CompanionJoined(npc_id=MIRA, name="Mira"),
                              c.RegardChanged(npc_id=MIRA, name="Mira", delta=mira)])
    return _jailed(_corrupt(doc) if corrupt else doc)


def _offered(doc: dict) -> set[str]:
    return {key for key, _ in dealings.choices(_sim(doc))}


def test_a_hero_in_the_cells_is_told_how_they_stand_when_they_ask() -> None:
    """The Hollowmere playtest: "Can I post bail?" and "When is my hearing?" got a shrug from the captain, and "What are
    my choices now?" the hero's quests."""
    doc = _held()
    told = requests.status(_sim(doc), ("stay",)).lines
    assert told[0].startswith("You are held in the cells at ") and told[0].endswith(" still to serve.")
    assert told[-1] == "You can wait out the day, serve the rest, or try to get out."
    assert told[0] in requests.status(_sim(doc), ("standing",)).lines
    world = {**_sim(doc)["world_model"], "groups": {L.group_of(TOWN): {"name": "The Wardens"}}}
    assert " by The Wardens," in requests.status({**_sim(doc), "world_model": world}, ("stay",)).lines[0]
    assert reach.standing_in(_sim(doc))["place"].startswith("the cells at ")
    asked = _jailed(_bench(_did(_at(SQUARE, 15 * 60), (ELARA, "report_later"))), asked=True)
    named = {**_sim(asked), "world_model": {**_sim(asked)["world_model"], "groups": {L.group_of(TOWN): {"name": "The Wardens"}}}}
    assert hearing_card(named)["law"] == "The Wardens"  # the screen's card had no name for it
    told = requests.status(_sim(asked), ("stay",)).lines
    assert "until your hearing" in told[0] and told[1].startswith("Your hearing at ") and told[2].startswith("Bail is ")
    free = _at(SQUARE, 15 * 60)
    assert requests.status(_sim(free), ("stay",)).lines == ["Nobody holds you, and no hearing is set for you."]
    scene = SceneView((SceneEntity(ELARA, "person", ("Elara",), here=True),))
    talk = [IntentCandidate(family="talk", target_id=ELARA, target_kind="person", confidence=0.9)]

    def topics(sim: dict, text: str) -> tuple[str, ...]:
        read = people.their_own_case.apply(Line({}, sim, scene, text, [], [], [{}], readings=talk))
        return read.reading.slots.status if read is not None else ()

    for text in ("Can I post bail?", "When is my hearing?", "What are my choices now?", "How long must I stay in here?",
                 "How do I get out of here?"):
        assert topics(_sim(doc), text) == ("stay",), text
        assert topics(_sim(free), text) == (), text
    assert topics(_sim(doc), "Elara, when is my hearing?") == () == topics(_sim(doc), "How far is the mill?")


# -- the turnkey ----------------------------------------------------------------------------------------------------

def test_a_corrupt_turnkey_takes_twice_the_fine_and_tells_of_it_in_the_morning(monkeypatch) -> None:
    doc = _held()
    due, purse = L.fine_due(L.open_offences(_sim(doc), TOWN)), _purse(doc)
    assert OUT <= _offered(doc) and "law:pay_turnkey" not in _offered(_held(corrupt=False))
    monkeypatch.setattr(bribe, "would_take", lambda *args, **more: True)
    doc, done = _does(doc, "pay_turnkey")
    assert _purse(doc) == purse - 2 * due and not cells.held(_sim(doc))
    assert [row["kind"] for row in L.open_offences(_sim(doc), TOWN)] == ["theft"]  # nobody knows yet
    [act] = _of(done.changes, c.ActCommitted)
    assert act.kind == "escape" and act.decisions[0]["due"] == L.MINUTES_PER_DAY + 8 * 60
    changes, _ = law_tick(_sim(doc), before=L.now(_sim(doc)), after=L.MINUTES_PER_DAY + 9 * 60)
    doc, _ = reduce(doc, changes)
    assert {row["kind"] for row in L.open_offences(_sim(doc), TOWN)} == {"theft", "escape"}


def test_a_turnkey_who_refuses_the_coin_adds_a_day_and_the_bribe(monkeypatch) -> None:
    doc = _held()
    purse, until = _purse(doc), int(cells.held(_sim(doc))["until"])
    monkeypatch.setattr(bribe, "would_take", lambda *args, **more: False)
    doc, _ = _does(doc, "pay_turnkey")
    assert _purse(doc) == purse and int(cells.held(_sim(doc))["until"]) == until + L.MINUTES_PER_DAY
    assert "bribery" in [row["kind"] for row in L.open_offences(_sim(doc), TOWN)]
    assert not OUT & _offered(doc)  # one try a day, whatever the way


def test_a_turnkey_who_trusts_the_hero_is_talked_round_more_easily(monkeypatch) -> None:
    asked: list[int] = []

    def check(*args, difficulty=None, **more):
        asked.append(difficulty)
        return checks.CheckOutcome(changes=[], lines=[], minutes=0, band="failure", record={}, rolls=())

    monkeypatch.setattr(checks, "check", check)
    doc = _held()
    caught, _ = _does(doc, "persuade_turnkey")
    assert cells.held(_sim(caught)) and not OUT & _offered(caught)
    _does(_trust(doc, ALDRIC, 40), "deceive_turnkey")
    assert asked == [19, 16]


def test_talked_round_the_hero_is_out_and_wanted_for_it(monkeypatch) -> None:
    _band(monkeypatch, "success")
    doc, _ = _does(_held(), "persuade_turnkey")
    assert not cells.held(_sim(doc))
    assert "escape" in [row["kind"] for row in L.open_offences(_sim(doc), TOWN)]


def test_a_try_before_a_hearing_counts_there(monkeypatch) -> None:
    _band(monkeypatch, "failure")
    doc = _jailed(_bench(_did(_at(SQUARE, 15 * 60), (ELARA, "report_later"))), asked=True)
    until = cells.held(_sim(doc))["until"]
    doc, done = _does(doc, "persuade_turnkey")
    assert [move.move for move in _of(done.changes, c.HearingMoved)] == ["tried"]
    assert cells.held(_sim(doc))["until"] == until


# -- help from outside ----------------------------------------------------------------------------------------------

def test_a_companion_brings_help_and_a_failed_try_takes_them_too(monkeypatch) -> None:
    doc = _held(mira=60)
    assert f"law:ask_help:{MIRA}" in _offered(doc)
    doc, asked = _does(doc, f"ask_help:{MIRA}")
    assert _of(asked.changes, c.HelpBrought) and W.brought(_sim(doc))["npc_id"] == MIRA
    assert f"law:ask_help:{MIRA}" not in _offered(doc)
    seen: list[int] = []

    def check(*args, difficulty=None, **more):
        seen.append(difficulty)
        return checks.CheckOutcome(changes=[], lines=[], minutes=0, band="failure", record={}, rolls=())

    monkeypatch.setattr(checks, "check", check)
    doc, _ = _does(doc, "slip_out")
    assert seen == [W.HELPED] and cells.held(_sim(doc)) and not W.brought(_sim(doc))
    row = captives.row_of(_sim(doc), MIRA)
    assert (row["why"], row["until"]) == ("accomplice", L.MINUTES_PER_DAY + 8 * 60)
    assert not any(key.startswith("law:ask_help") for key in _offered(doc))


def test_help_that_works_walks_out_with_the_hero(monkeypatch) -> None:
    doc, _ = _does(_held(mira=60), f"ask_help:{MIRA}")
    _band(monkeypatch, "success")
    doc, done = _does(doc, "pick_lock")
    assert not cells.held(_sim(doc)) and _of(done.changes, c.HelpSpent)
    assert [row["npc_id"] for row in active_members(_sim(doc))] == [MIRA]


def test_one_who_would_not_costs_the_day_s_asking() -> None:
    doc, done = _does(_held(mira=0), f"ask_help:{MIRA}")
    assert [change.answer for change in _of(done.changes, c.HelpAsked)] == [False] and not W.brought(_sim(doc))
    assert not any(key.startswith("law:ask_help") for key in _offered(doc))


# -- the evidence chest ---------------------------------------------------------------------------------------------

def _chest(monkeypatch, band: str, *, hour: int) -> tuple[dict, dealings.Dealt]:
    doc = _held()
    _sim(doc)["law"]["held"] = [{"item_id": "item:lamp", "name": "Lamp", "quantity": 1, "held_by": TOWN}]
    _band(monkeypatch, "success")
    doc, _ = _does(doc, "pick_lock")
    _sim(doc)["environment"]["absolute_minutes"] = hour * 60
    assert f"law:evidence:{TOWN}" in _offered(doc)
    _band(monkeypatch, band)
    return _does(doc, f"evidence:{TOWN}", key="t-chest")


@pytest.mark.parametrize("band,back", [("success", True), ("failure", False)])
def test_the_evidence_chest_is_a_lock_and_a_break_in(monkeypatch, band: str, back: bool) -> None:
    doc, done = _chest(monkeypatch, band, hour=26)
    [act] = _of(done.changes, c.ActCommitted)
    assert act.kind == "break_in" and bool(_of(done.changes, c.HeldReturned)) is back
    assert bool(_sim(doc)["law"].get("held")) is not back


def test_no_chest_is_offered_where_nothing_is_held() -> None:
    assert not any(key.startswith("law:evidence") for key in _offered(_at(SQUARE, 15 * 60)))
    assert FLAGON not in L.jails(L.world_of(_sim(_at())), TOWN)


def test_what_is_typed_before_a_sitting_court_is_said_to_it(monkeypatch) -> None:
    """The Hollowmere playthrough: a witness questioned and a plea to the judge were small talk, "How does it stand
    against me?" told the hero's name in the town, and a hero who asked was told they could wait out the day."""
    from app.apps.rpg.session.turn.corrections import in_court

    from .test_intrigue_court import BRAN, ELARA, MIRA, _does, _opened

    doc = _bench(_did(_at(SQUARE, 15 * 60), (MIRA, "report_later")))
    doc, _ = _opened(_jailed(doc, asked=True))
    sim = _sim(doc)
    told = requests.status(sim, ("stay",)).lines
    assert told[0].endswith(" is going on.") and told[1].startswith("On the charge of theft") and "Mira saw you do it." in told[1]
    assert told[-1].endswith("left before the finding.") and not any("wait out the day" in line for line in told)
    scene = SceneView(tuple(SceneEntity(npc, "person", (name,), here=True) for npc, name in (
        (MIRA, "Mira"), (ELARA, "Elara"), (BRAN, "Bran"))))

    def read(text: str, target: str | None = BRAN, family: str = "talk", reason: str = "", on: dict | None = None) -> str:
        line = Line({}, on or sim, scene, text, [], [], [{}], readings=[
            IntentCandidate(family=family, target_id=target, target_kind="person" if target else None, confidence=0.9, reason=reason)])
        for one in (in_court.how_it_stands, in_court.witness_questioned, in_court.said_to_the_court):
            if one.families and family not in one.families:
                continue
            done = one.apply(line)
            if done is not None:
                return done.reading.target_id or ",".join(done.reading.slots.status)
        return ""

    assert read("How does it stand against me?", None) == read("How is my trial going, Bran?") == "stay"
    assert read("I question Mira: how could you see through that snow?", MIRA) == f"law:question:notice:{MIRA}"
    assert read("I lean on Mira about what they saw", MIRA) == f"law:question:intimidate:{MIRA}"
    assert read("I question Elara about it", ELARA) == ""  # saw nothing, so has nothing to be questioned on
    assert read("I tell Bran that I was cold and hungry, and I am sorry") == "law:speak:persuade"
    assert read("I tell the court it wasn't me", None) == read("I say I never took it", None) == "law:speak:deceive"
    assert read("I tell the judge I am not guilty", None) == "law:speak:deceive"
    assert read("I remind the court that the charter lets the hungry take bread", BRAN, "check", "check:recall_lore") == "law:speak:recall_lore"
    for text in ("I tell the judge I am guilty", "I plead guilty, your honour", "I tell the court I did it because I was hungry",
                 "I tell the court I took it, and I am sorry", "I confess to the theft, your honour", "I tell the court: I confess",
                 "Guilty, your honour", "I admit it, your honour", "I tell the court it was me", "Bran, I am sorry, I did it",
                 "I plead guilty but I did not hurt anyone", "Your honour, I\u2019m guilty as charged. Have mercy",
                 "I tell the judge that I admit that I am guilty", "I confess to the court that I did it",
                 "I plead guilty to all charges", "I plead guilty and ask for mercy", "I tell the court I stole the bread",
                 "I tell the court I took it. My little brother was starving"):
        assert read(text, None) == "law:plead", text
    # A plea is said of oneself, outright: each of these was one, and brought the sentence down the same turn.
    for text in ("I tell the court I am guilty of nothing", "I tell the court I was never guilty",
                 "I tell the judge I am not at all guilty", "I tell the court: I deny I took it"):
        assert read(text, None) == "law:speak:deceive", text
    for text in ("I beg the court not to find me guilty", "I tell the court the guilty one is Kerrow, not I",
                 "I tell the court my brother is guilty", "I tell the court that Mira says I did it",
                 "I tell the judge I can't say I did it", "I tell the court I confess I am afraid",
                 "I tell the court it is a lie that I took it", "I ask the court to prove I did it",
                 "I tell the court Mira lied when she told you I did it", "I tell the court I am hardly guilty",
                 "I tell the court I took it for my own", "I tell the court I took it back to its owner",
                 "I tell the court I am guilty of being poor", "I tell the court Mira swears blind I did it",
                 "I tell the court the town has decided I am guilty", "I tell the court I did it, if you believe Mira",
                 "I tell the court I took it because it was mine", "I confess, I am afraid, your honour",
                 "I tell the court I took it, but I paid for it", "I tell the court I took it because I had bought it",
                 "I tell the court I took it because my brother gave it to me", "I tell the court I took it, and I gave it back",
                 "I tell the court I took it, but I found it in the street", "Your honour, I took it, but I was poor and Mira let me",
                 "I confess to the court that I took it, but I paid for it"):
        assert read(text, None) == "law:speak:persuade", text
    for text, who in (("Elara, I am cold", ELARA), ("Bran, what is your name?", BRAN), ("What a cold hall", None),
                      ("I tell Elara that I am afraid", ELARA)):
        assert read(text, who) == "", text
    assert read("I take my bread", None, "take") == ""
    free = _sim(_at(SQUARE, 15 * 60))
    assert read("I tell Bran that I was cold and hungry", on=free) == read("How does it stand against me?", None, on=free) == ""
    doc, _ = _does(doc, "speak:persuade")  # said once: what is said to the judge after it is talk
    assert read("I tell Bran that I was cold and hungry", on=_sim(doc)) == ""
