"""What the narration measurements count by code (improvements-after-vesper-9.md, 5)."""
from __future__ import annotations

import pytest

from tests.rehearsal.rpg.telling import people_named, wrong_pronouns

PEOPLE = [{"npc_id": "npc:mira", "name": "Mira Kestrel", "pronouns": "she/her"},
          {"npc_id": "npc:joss", "name": "Old Joss", "pronouns": "he/him"},
          {"npc_id": "npc:ash", "name": "Captain Ash", "pronouns": "they/them"},
          {"npc_id": "npc:rhea", "name": "Rhea Vance", "pronouns": "not stated"}]


@pytest.mark.parametrize(("line", "wrong"), [
    ("Mira wipes her hands.", False),
    ("Mira wipes his hands.", True),
    ("Mira's scarf hides his face.", True),
    ("Mira hands him the cup and wipes her hands.", False),  # hers is there: his is somebody else's
    ("Mira watches Joss drop his cup.", False),  # two people: whose it is can't be told
    ("Ash folds her arms.", True),
    ("Ash folds their arms.", False),
    ("Rhea folds her arms.", True),
    ("Rhea folds both arms.", False),
    ("Mira says, \u201cHe left his coat.\u201d", False),
    ("The captain folds her arms.", False),  # nobody is named
])
def test_a_sentence_that_names_one_person_is_held_to_theirs(line: str, wrong: bool) -> None:
    assert bool(wrong_pronouns(line, PEOPLE)) is wrong


def test_the_people_a_telling_names_are_counted_once_each_by_a_name_that_is_theirs_alone() -> None:
    assert people_named("Mira's cup is empty. \u201cAsk Kestrel,\u201d says Ash.", PEOPLE) == ["npc:ash", "npc:mira"]
    assert people_named("The captain folds both arms.", PEOPLE) == []
    kin = [*PEOPLE, {"npc_id": "npc:tam", "name": "Tam Kestrel"}]
    assert people_named("A Kestrel waits by the door.", kin) == []  # which of the two can't be told
