"""What people say of sickness among themselves (disease-and-medicine.md, 9 and 14 step 4; Q-745, Q-750)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.foundation.state.changes import HealthNoted
from app.apps.rpg.narration.chatter_lines import _PROMPT, PROMPT_MOST, SYSTEM, check, read_reply, told_of
from app.apps.rpg.rules import ambient_talk, chatter
from app.apps.rpg.rules.dialogue.disposition import mood, state_of_mind
from app.apps.rpg.rules.illness_kits import DAY
from app.apps.rpg.rules.health.talk import HEALER_NOTES, Sickness, healer_note, shows, sickness_for

from .health_worlds import DACE, INFIRMARY, MIRA, OSK, SQUARE, WEN, after, campaign, ill, outbreak
from .test_chatter_lines import A, B, PLAN, WORLD

NOW = 10 * DAY + 600
HERS = Sickness(said="Mara Holt is feverish and weak", whose="npc:mara", name="Mara Holt",
                called={A: frozenset({"sibling", "baker"}), B: frozenset({"baker"})})
OWN = Sickness(said="Ana Reed is coughing and short of breath", whose=A, name="Ana Reed", called={B: frozenset({"smith"})})
TOWN = Sickness(said="there is a fever in Brack")


def _said(text: str, sickness: Sickness | None, *, by: str = A, **changed) -> str:
    plan = replace(PLAN, sickness=sickness, **changed)
    one, two = ("A", "B") if by == A else ("B", "A")
    return check(plan, read_reply(f"{one}: {text}\n{two}: Mm.", plan), world=WORLD)


@pytest.mark.parametrize("text", [
    "I'm sick of your humming.", "Sick and tired of it, me.", "I was worried sick about that pot.", "You make me sick.",
    "That was a sick joke.", "He looks ill at ease in that coat.", "Ill luck, that's all.", "Cough up, it's your round.",
    "I'll never get over that hat.", "She cured the ham herself.", "That's better.", "The soup's better than yesterday's.",
    "He's over there by the door.", "I got over the wall, didn't I.",
])
def test_idioms_pass_whatever_was_given(text: str) -> None:
    assert _said(text, None) == "" and _said(text, HERS) == ""


@pytest.mark.parametrize("text", [
    "The smith's ill.", "She's sick again.", "He's poorly today.", "She's in bed with something.", "I feel feverish.",
    "My uncle can't keep his food down.", "Still coughing, are you?", "He took to his bed on Tuesday.", "The cooper's laid up.",
])
def test_with_no_sickness_given_nobody_is_ill(text: str) -> None:
    assert _said(text, None).startswith("event")


@pytest.mark.parametrize("text", [
    "She's cured.", "Mara's over it now.", "She's on the mend.", "The fever broke at dawn.", "Mara's better now.",
    "I'm feeling much better.", "She's recovered, thank the stars.", "He shook it off in a day.", "She's back on her feet.",
])
@pytest.mark.parametrize("given", [None, HERS, OWN, TOWN])
def test_a_cure_is_never_told(text: str, given: Sickness | None) -> None:
    assert "a cure" in _said(text, given)


@pytest.mark.parametrize("text", [
    "Mara's ill, then.", "She's feverish, poor thing.", "My sister's sick and I'm peeling onions.", "The baker's ill, Bel.",
    "Sick as a dog, I should think.", "Bel, she's sick. Properly sick.", "I think she's ill, you know.", "Still ill, is she?",
])
def test_the_sickness_given_may_be_said(text: str) -> None:
    assert _said(text, HERS) == ""


@pytest.mark.parametrize("text", [
    "Bel's ill.", "I'm ill.", "You look ill.", "The cooper's ill.", "My neighbour's sick.", "Mara's ill, and Bel's ill too.",
    "Everyone's ill.", "There's sick people everywhere.", "They're falling ill all over town.", "Your sister's ill.",
    "She has the pox.", "Ill, are you?", "We're all sick.",
])
def test_nobody_elses_sickness_is_told(text: str) -> None:
    assert _said(text, HERS).startswith(("event", "family"))


def test_i_and_you_only_of_the_one_who_is_ill() -> None:
    assert _said("I'm coughing again.", OWN) == ""
    assert _said("You're coughing again.", OWN, by=B) == ""
    assert _said("You're coughing again.", OWN).startswith("event")
    assert _said("I'm coughing again.", OWN, by=B).startswith("event")
    assert _said("He's coughing again.", OWN).startswith("event")  # neither of the two is "he" to the other


@pytest.mark.parametrize(("text", "passes"), [
    ("There's sick people everywhere.", True), ("Fever. In this town.", True), ("They're falling ill all over town.", True),
    ("There's a fever in town, they said at the well.", True),
    ("Everyone's coughing.", False), ("Half the town is sick.", False), ("More every day with that fever.", False),
    ("The fever's spreading.", False), ("The fever's easing.", False), ("Mara's got the fever.", False),
    ("I've a fever.", False), ("It's the plague.", False), ("My sister has the fever.", False),
])
def test_an_outbreak_is_only_in_the_town(text: str, passes: bool) -> None:
    assert (_said(text, TOWN) == "") is passes


def test_a_healers_note_makes_nobody_ill() -> None:
    note = HEALER_NOTES["busy"]
    assert _said("The healer sent the stranger away today.", None, today=note) == ""
    assert _said("The healer's ill.", None, today=note).startswith("event")


def test_the_writer_is_told_it_apart_and_it_is_never_cut() -> None:
    long = replace(PLAN, sickness=HERS, today=HEALER_NOTES["out"], old_news=("news " * 400,), place_is="place " * 300)
    told = told_of(long)
    assert told["SICKNESS"] == HERS.said and told["TODAY"] == HEALER_NOTES["out"] and "OLD_NEWS" not in told
    assert "SICKNESS" not in told_of(PLAN) and "TODAY" not in told_of(PLAN)
    assert PROMPT_MOST - len(_PROMPT.text) - len(SYSTEM.text) > 1000


# -- what a talk is given ------------------------------------------------------------------------------------------------

def _sim(document):
    return document["simulation_state"]


def test_a_talk_is_given_what_shows_and_whose() -> None:
    simulation = _sim(campaign())
    assert sickness_for(simulation, (OSK, WEN), SQUARE) is None and shows(simulation, OSK) == ""
    from .health_worlds import health

    document = campaign()
    health(document).setdefault("people", {})[OSK] = [ill("fever", now=NOW)]
    simulation = _sim(document)
    given = sickness_for(simulation, (OSK, WEN), SQUARE)
    assert given is not None and given.whose == OSK and "fever" in given.said and WEN in given.called
    assert state_of_mind(simulation, OSK).startswith("ill: ") and not mood(simulation, OSK).startswith("ill")
    known = campaign()
    health(known).setdefault("people", {})[OSK] = [{**ill("fever", now=NOW), "known": True}]
    assert state_of_mind(_sim(known), OSK) == "ill with a fever"  # its name once, and "ill" once
    health(document)["people"][OSK] = [{**ill("fever", now=NOW), "shows": NOW + 600}]  # waiting: nobody can tell
    assert sickness_for(_sim(document), (OSK, WEN), SQUARE) is None


def test_one_who_is_hurt_is_told_how_and_a_companion_what_they_have_left() -> None:
    from app.apps.rpg.foundation.state.access import player_state_of
    from app.apps.rpg.rules.health.injuries import CRACKED_RIBS, taken, wound
    from app.apps.rpg.rules.player.requests import status

    simulation = _sim(campaign())
    hurt = [{**wound(OSK, source="heavy_blow", fight="f", at=NOW), "kind": "wounded"},
            taken(CRACKED_RIBS, at=NOW, source="beaten")]
    player_state_of(simulation)["party_state"] = {"max_size": 3, "companions": [
        {"npc_id": OSK, "name": "Osk", "status": "active", "hp": 1, "max_hp": 12, "conditions": hurt}]}
    assert state_of_mind(simulation, OSK) == (
        "hurt: a deep wound nobody has dressed yet, cracked ribs, barely on their feet")
    told = str(status(simulation, topics=("health",)))
    assert "wounded" in told and "hurt with cracked ribs" in told and "cracked_ribs" not in told


def test_the_healer_laid_up_is_talked_of_and_an_outbreak_only_once_heard() -> None:
    from .health_worlds import health, opened

    document = campaign()
    health(document).setdefault("people", {})[WEN] = [ill("fever", now=NOW)]
    pair = (OSK, MIRA)
    given = sickness_for(_sim(document), pair, SQUARE)
    assert given is not None and given.whose == WEN
    row = outbreak()
    document = opened(campaign(), row)
    assert sickness_for(_sim(document), pair, SQUARE) is None
    from app.apps.rpg.rules.word.world import outbreak_word

    changes, _heard = outbreak_word(_sim(document), row, day=10)
    document = after(document, changes)
    given = sickness_for(_sim(document), pair, SQUARE)
    assert given is not None and given.whose == "" and "Brack" in given.said


def test_a_healers_day_is_told_to_who_was_there_that_day() -> None:
    document = after(campaign(at=INFIRMARY), [HealthNoted(healer_id=WEN, day=10, note="out", minute=NOW, present=[OSK])])
    simulation = _sim(document)
    assert healer_note(simulation, (WEN, DACE)) == healer_note(simulation, (OSK, DACE)) == HEALER_NOTES["out"]
    assert healer_note(simulation, (DACE, MIRA)) == ""
    assert healer_note(_sim(after(campaign(now=NOW + DAY), [HealthNoted(healer_id=WEN, day=10, note="busy", minute=NOW,
                                                                        present=[])])), (WEN, DACE)) == ""


def test_the_ill_worry_is_theirs_and_chatter_keeps_it_apart() -> None:
    from .health_worlds import health

    document = campaign()
    health(document).setdefault("people", {})[OSK] = [ill("fever", now=NOW)]
    simulation = _sim(document)
    here = ambient_talk.PeopleHere(place=SQUARE, minute=NOW, pool=[OSK], present={OSK}, locals=[OSK], companions=[])
    worry = [topic for topic in ambient_talk.worries(simulation, here) if topic.about == f"ill:{OSK}"]
    assert len(worry) == 1 and "they are" in worry[0].must_say
    told = chatter._own_life(simulation, here, OSK, "Osk", {}, lambda text: text)
    assert not [row for row in told if "ill:" in row[0]]


def test_a_wound_left_open_is_told_as_not_dressed() -> None:
    """The Vesper-9 playtest: a look at a companion's cut said "wounded", and nothing of what was to be done about it."""
    from app.apps.rpg.rules.health.words import told

    wound = {"kind": "wounded", "rests_left": 2, "until": "healed"}
    assert told({}, [{**wound, "dressed": False}], 0) == ["wounded, the wound not dressed"]
    assert told({}, [{**wound, "dressed": True}], 0) == ["wounded, the wound dressed"]
    assert told({}, [wound], 0) == ["wounded"]  # taken before wounds could fester
