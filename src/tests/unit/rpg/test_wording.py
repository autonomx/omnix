"""How the rules' lines read to the player (``rules/wording.py``)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.wording import first_sentences, one_article, seen_doing, sentence, the, to_the_player, whole_sentences


@pytest.mark.parametrize(("written", "read"), [
    ("Abel asks whether the hero is sure, and then asks for the truth again.",
     "Abel asks whether you are sure, and then asks for the truth again."),
    ("The hero must choose between the crate and the truth.", "You must choose between the crate and the truth."),
    ("By the time the hero reaches the platform the cage is locked.", "By the time you reach the platform the cage is locked."),
    ("Dex asks the hero to find the crate.", "Dex asks you to find the crate."),
    ("Greta takes the hero's hand. The hero's purse is lighter.", "Greta takes your hand. Your purse is lighter."),
    ("When the hero carries it home, the hero goes quiet.", "When you carry it home, you go quiet."),
    ("She tells the hero keys are kept below.", "She tells you keys are kept below."),
    ("The heroine sings.", "The heroine sings."),
])
def test_a_storys_line_of_the_hero_is_read_as_you(written: str, read: str) -> None:
    assert to_the_player(written) == read


@pytest.mark.parametrize("activity, read", [
    ("Oren Pike is waiting at the crane shed, asking for the hero by name.", "waiting at the crane shed, asking for you by name"),
    ("Oren Pike waits by the gate", "waits by the gate"),
    ("Oren Pike's stall, mending it", "Oren Pike's stall, mending it"),
    ("feeding the pigeons", "feeding the pigeons"),
    ("is held at the cage with the book under his arm", "held at the cage with the book under his arm"),
    ("", ""),
])
def test_what_someone_is_doing_follows_their_name(activity: str, read: str) -> None:
    assert seen_doing("Oren Pike", activity) == read


def test_a_line_opens_with_a_capital() -> None:
    assert sentence("the Civic Continuity Authority sits.") == "The Civic Continuity Authority sits."
    assert sentence("") == ""


def test_a_text_too_long_ends_with_a_whole_sentence() -> None:
    """The Vesper-9 playthrough: "one of the collectors is already reading a name aloud from", and no more."""
    told = "Two ferry hands stand waist-deep in the shallows. Three collectors have cornered them, reading a name aloud from a slate."
    assert first_sentences(told, 200) == told
    assert first_sentences(told, 100) == whole_sentences(told[:100]) == "Two ferry hands stand waist-deep in the shallows."
    assert whole_sentences(told) == told and whole_sentences("A bridge is out") == "A bridge is out"
    assert whole_sentences(f'{told} "Yours?"') == f'{told} "Yours?"'


def test_a_name_that_brings_its_own_article_is_not_given_a_second_one() -> None:
    assert the("Echo Wolf") == "the Echo Wolf"
    assert the("the Resin Queen") == "the Resin Queen"
    assert the("The Resin Queen") == "The Resin Queen"


def test_none_of_a_kind_is_told_of_one() -> None:
    from app.apps.rpg.rules.wording import none_of

    assert none_of("Resonance-Bound Skeletons", "here") == "No Resonance-Bound Skeleton is here"
    assert none_of("The Pulse-Sleeper", "here") == "The Pulse-Sleeper is not here"


def test_many_do_and_one_does() -> None:
    """The Hollowmere playtest: "The Heartbeat Wardens rejects every answer to the beasts." """
    from app.apps.rpg.rules.wording import does

    assert does("The Heartbeat Wardens", "settles on no answer to its treasury") == "settle on no answer to their treasury"
    assert [does("The Silent Mourners", word) for word in ("has", "is seized in a coup", "rises", "declares war", "loses")] \
        == ["have", "are seized in a coup", "rise", "declare war", "lose"]
    assert does("The Heartbeat Wardens", "takes Ashford; its law holds it now", its=False) == "take Ashford; its law holds it now"
    for one in ("The Marrow Guild", "The Hall of Keepers", "Dallis", "The Congress", "Three Rivers"):
        assert does(one, "decides on an embargo") == "decides on an embargo", one


def test_a_council_and_a_war_are_told_with_as_many_as_they_are() -> None:
    from app.apps.rpg.rules.politics.day import war_line
    from app.apps.rpg.rules.word.world import sitting_line

    simulation = {"politics": {"polities": {"p:w": {"name": "The Heartbeat Wardens"}, "p:g": {"name": "the Marrow Guild"}}}}
    decision = {"issue": "beasts", "outcome": "rejected"}
    assert sitting_line(simulation, "p:w", decision) == "The Heartbeat Wardens settle on no answer to the beasts."
    assert sitting_line(simulation, "p:g", decision) == "The Marrow Guild settles on no answer to the beasts."
    assert war_line("lifted", {"by": "The Heartbeat Wardens", "place": "Ashford"}) == "The Heartbeat Wardens give up the siege of Ashford."
    assert war_line("liberated", {"place": "Ashford"}) == "Ashford rises and throws out its occupiers."


def test_a_name_with_its_own_article_is_told_with_one() -> None:
    from app.apps.rpg.session.turn.resolved import Resolution

    told = ["You pick up the The Sounding Sheet.", "You look over your The Sounding Sheet.", "You sell a A Clerk's Seal."]
    assert Resolution([], told).lines == [
        "You pick up the Sounding Sheet.", "You look over your Sounding Sheet.", "You sell a Clerk's Seal."]
    for line in ("You give her The Sounding Sheet.", "You ask her. The Guild is shut.", "Your A-frame stands.", "You go to the thebes road."):
        assert one_article(line) == line
