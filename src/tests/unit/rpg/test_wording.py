"""How the rules' lines read to the player (``rules/wording.py``)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.wording import first_sentences, seen_doing, sentence, the, to_the_player, whole_sentences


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
