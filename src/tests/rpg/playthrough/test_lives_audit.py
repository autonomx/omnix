"""The audit of docs/rpg/design/life-stories.md, step 1: for every written person of the three worlds, what each part of
the game that decides who may be touched says of them, in six states. No two parts disagree about the
same person, and nobody has other than what the note gives them."""
from __future__ import annotations

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.support import rpg_lives_audit as audit

pytestmark = POSTGRES

# Whom the settled life lets in at launch: they sit on their town's council. Bran sits on one too, but the Market Road's first
# quest needs him, so he is let in once it is over.
LET_IN = {
    "starter": {"npc:elara"},
    "aurelia": {"npc:brindle-gearwing", "npc:hollis-brask", "npc:orik-stonewake"},
    "vesper": {"ent:actors:selene-kade"},
}


@pytest.mark.parametrize("world", sorted(LET_IN))
def test_no_two_parts_disagree_about_anybody(launch, world):
    document = launch(world).stored()
    table = {state: audit.full(document, state) for state in audit.STATES}
    found = []
    for state in audit.STATES:
        for npc in audit.written(document):
            row = table[state][npc]
            found += [(state, npc, said) for said in (*audit.disagreements(row, followed=state == "followed"),
                                                      *audit.strays(row, table["at launch"][npc], state))]
    assert not found
    assert {npc for npc, row in table["at launch"].items() if row.says.story and row.settled} == LET_IN[world]


def test_bran_is_let_in_once_the_first_quest_is_over(launch):
    document = launch("starter").stored()
    for quest in document["simulation_state"]["quest_state"]["quests"]:
        quest["status"] = "completed"
    assert audit.table(document, ["npc:bran"])["npc:bran"].says.story
