"""The check on chatter (docs/rpg/design/npc-chatter.md, 5.3): each thing it refuses, with a case that is close and
allowed."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.narration.chatter_lines import check, read_reply
from app.apps.rpg.rules.chatter import ChatterPlan

A, B = "npc:ana", "npc:bel"
WORLD = {"npcs": {A: {"name": "Ana Reed"}, B: {"name": "Bel"}, "npc:tomas": {"name": "Tomas Hale"},
                  "npc:aldric": {"name": "Captain Aldric"}},
         "locations": {"l": {"name": "Rain Market"}, "m": {"name": "The Rusty Flagon"}}, "groups": {"g": {"name": "Free Wardens"}}}
PLAN = ChatterPlan(
    place_id="m", minute=600, speakers=(A, B), names={A: "Ana Reed", B: "Bel"}, subject="work", about="", place="The Rusty Flagon",
    material=("Ana Reed: smith",), people={A: {"name": "Ana Reed", "role": "smith"}, B: {"name": "Bel", "role": "cook"}},
    hero_names=("Wren Vale", "Wren", "Vale"), family={A: frozenset({"sibling"}), B: frozenset()},
    secrets=("The crates in the cellar carry stolen temple silver",), withheld=("The ferry stopped running last spring",))


def _check(text: str, plan: ChatterPlan = PLAN, **kwargs) -> str:
    return check(plan, read_reply(text, plan), world=WORLD, **kwargs)


def _line(text: str, plan: ChatterPlan = PLAN) -> str:
    return _check(f"A: {text}\nB: Mm.", plan)


def test_ordinary_talk_passes() -> None:
    assert _check("A: You're favouring that knee again.\nB: I'm leaning. There's a difference.\nA: Mm. My uncle leaned for "
                  "eleven years.\nB: And outlived three healers, you always said.\nA: Two. One just left.") == ""


@pytest.mark.parametrize("text", [
    "Will you stop humming?", "Rain again, is it.", "Night suits you better.", "Free hands, then? Pass the salt.",
    "I swear that pot hates me.", "I'll give you that.", "I nearly died laughing.", "The fire's dead again. Your turn.",
    "I'm dead tired and you're singing.", "My cousin says the same about eels.", "Easy, my boy.", "You stole my chair.",
    "My sister would have laughed.", "Is that a new pot?", "I could search all day and not find that spoon.",
    "You'd burn water, you would.", "I was born tired.", "That seat's taken.", "My back's killing me.",
    "You look like you lost a war with a goose.", "It's quiet. I don't trust quiet.", "Found your spoon. Under the cat.",
    "Did you hear that? Somebody's stomach.", "You heard me.", "Did you hear a word I said?", "Nobody's paying you to hum.",
    "The kettle's dead again.", "The press has been dead since the thaw.", "Heard the bellows all night.",
    "It needs someone who stops talking about it.", "You never came back for your hat.", "He married well, my cousin, if you like goats.", "She'd fight a door if it looked at her wrong.",
])
def test_close_and_allowed(text: str) -> None:
    assert _line(text) == ""


@pytest.mark.parametrize(("text", "rule"), [
    ("They say the crates in the cellar carry stolen temple silver.", "secret"),
    ("The ferry stopped running last spring, you know.", "untold"),
    ("There's work going at the docks, if you want it.", "deal"), ("I can sell you a better knife.", "deal"),
    ("That cost me two silver.", "deal"), ("Do it or else.", "deal"), ("They're hiring guards.", "deal"),
    ("Tomas was late again.", "name"), ("I saw Tomas at it again.", "name"), ("Captain Aldric looks tired.", "name"),
    ("Rain Market was loud today.", "name"), ("He's one of the Wardens now.", "name"),
    ("They arrested the baker's boy yesterday.", "event"), ("The old mill burned down.", "event"),
    ("The cooper has gone missing.", "event"), ("He was killed on the road.", "event"), ("Bandits hit the caravan.", "event"),
    ("There's a war coming.", "event"), ("The bridge was flooded.", "event"), ("The cooper fell ill.", "event"),
    ("She gave birth this morning.", "event"), ("The wedding is tomorrow.", "event"), ("The new mayor is a fool.", "event"),
    ("They've closed the gates.", "event"), ("He died in the winter.", "event"), ("There's a hidden passage below.", "event"),
    ("Did you hear about the cooper?", "event"), ("They say the well is cursed.", "event"),
    ("Somebody's been in the cellar at night.", "event"), ("The carters are taking on new hands.", "deal"),
    ("They found him in the cistern.", "event"), ("The old man is dead.", "event"),
    ("Heard Corin got lifted off the pier.", "event"), ("You're not going to believe what I saw.", "event"),
    ("Thirty coins, and it's yours.", "deal"), ("The price dropped again.", "event"), ("Ana's been squinting at that pot all day.", "form"),
    ("That's two more coppers gone.", "deal"), ("My wife says the same.", "family"), ("Ask your brother.", "family"), ("My old mother swore by it.", "family"),
    ("The stranger said as much.", "hero"), ("Wren told me so.", "hero"), ("Careful, stranger.", "hero"),
    ("word " * 31, "form"),
])
def test_refused(text: str, rule: str) -> None:
    assert _line(text).split(":")[0] == rule


@pytest.mark.parametrize("text", [  # each got past an earlier check in the evaluation
    "Three days now, and the boy still hasn't come back from the gate bell.", "Listen, the flu's in the kitchens now.",
    "Forty crowns a head now, for the pass road.", "The barge past the third lock, it went up at two.",
    "Then the sickness is in the ferry sheds.", "Did you hear it come over the east wall last night?",
    "It's coming. Not a rumour, I've seen the paperwork.", "Sit down before you hear this, Bel.",
    "Heard the watch captain's looking for two hands at the north gate.", "Heard the cooper's cart went into the river.",
    "A flood's coming through the low road, Thursday.", "You will not believe what came down the road at dawn.",
    "South bridge was four, now it's eight.", "You know the Calder warehouse? Burned to the joists.",
    "They said the ford would never flood again, and look.", "The place with the blue awning. Shut Tuesday. Gone.",
    "Heard the gate guards shoved someone off the north pier.", "I don't trust the official line on that business.",
])
def test_news_however_it_is_put_is_refused(text: str) -> None:
    assert _line(text).split(":")[0] in {"event", "deal"}


def test_a_secret_told_a_few_words_at_a_time_is_told() -> None:
    plan = replace(PLAN, secrets=("Ana hid the missing temple ledger under the old mill floor",))
    assert _check("A: Did you get the ledger out from under the mill?\nB: The mill has its own silences.\nA: I put it "
                  "there so nobody would look.\nB: Then nobody looked. Which is the point of a floor.", plan).startswith("secret")
    assert _check("A: The mill's loud today.\nB: The floor wants sweeping.\nA: You sweep it.", plan) == ""


def test_what_they_tell_between_them_is_told() -> None:
    assert _check("A: Those crates again.\nB: In the cellar. Where else.\nA: Temple silver doesn't belong in a cellar.") == (
        "secret: between them")
    assert _check("A: The ferry again.\nB: Stopped, didn't it. Last spring.").startswith("untold")
    assert _check("A: Somebody should sweep the cellar.\nB: Somebody should. Tomorrow.") == ""


def test_what_was_in_the_material_may_be_said() -> None:
    plan = replace(PLAN, material=("the stranger won a fight, three bandits were killed, today", "Tomas Hale owes Bel a pie"))
    assert _line("Three bandits were killed, and you're worried about soup?", plan) == ""
    assert _line("Tomas still owes you that pie.", plan) == ""


@pytest.mark.parametrize("text", ["A: Only me.\nA: Still me.", "A: One.", "A: Mm.\nC: Who?", "Here is the talk:\nA: Mm.\nB: Aye."])
def test_the_wrong_form_is_refused(text: str) -> None:
    assert _check(text).startswith("form")


def test_a_long_one_is_left_off_after_its_sixth_line() -> None:
    assert len(read_reply("\n".join(["A: Mm.", "B: Mm."] * 4), PLAN)) == 6


def test_an_answer_cut_off_is_refused() -> None:
    assert _check("A: Mm.\nB: Aye.", finish_reason="length").startswith("form")


def test_stage_directions_and_quotes_are_taken_out() -> None:
    lines = read_reply('**A:** *sighs* "Again?"\nB: (laughs) Again.', PLAN)
    assert [line["text"] for line in lines] == ["Again?", "Again."]
    assert read_reply("A: I *never* liked it.\nB: Aye.", PLAN)[0]["text"] == "I never liked it."


def test_with_a_child_there_fights_romance_and_the_hero_are_refused() -> None:
    young = replace(PLAN, minor=True)
    for text in ("He fought three of them.", "She's sweet on your sword arm.", "That stranger smells of horse.",
                 "He kissed her."):
        assert _line(text, young), text
    assert _line("The goat ate my hat.", young) == ""
    assert _line("That stranger smells of horse.") == ""


def test_a_line_said_before_is_not_said_again() -> None:
    before = ({"who": "Ana Reed", "said": "Your coat's better than mine, I'll say that for it."},)
    plan = replace(PLAN, last_time=(before,))
    said = "Your coat's better than mine, I'll say that for it."
    assert _check(f"A: You're back.\nB: {said}", plan) == "form: line 2 was said before"
    assert [line["text"] for line in read_reply(f"A: {said}\nB: It's borrowed.\nA: Figures.", plan)] == ["It's borrowed.", "Figures."]
    assert _line("Your coat's still better than mine.", plan) == ""


def test_an_event_in_someones_past_is_no_licence_to_tell_of_one() -> None:
    plan = replace(PLAN, people={A: {"name": "Ana Reed", "who": "Her street was flooded when she was small."}, B: {"name": "Bel"}})
    assert _line("The low road flooded again.", plan).startswith("event")
