"""The audit of docs/rpg/design/life-stories.md, step 1: for every written person of the three worlds, what each part of
the game that decides who may be touched says of them, in six states, with the rules off and on. No two parts disagree
about the same person, and the rules change only what the note asks for."""
from __future__ import annotations

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.support import rpg_lives_audit as audit

pytestmark = POSTGRES

# Whom the rules let in at launch: they sit on their town's council. Bran sits on one too, but the Market Road's first
# quest needs him, so he is let in once it is over.
LET_IN = {
    "starter": {"npc:elara"},
    "aurelia": {"npc:brindle-gearwing", "npc:hollis-brask", "npc:orik-stonewake"},
    "vesper": {"ent:actors:selene-kade"},
}


@pytest.mark.parametrize("world", sorted(LET_IN))
def test_no_two_parts_disagree_about_anybody(launch, world):
    document = launch(world).stored()
    tables = {}
    for on in (False, True):
        with audit.rules(on):
            tables[on] = {state: audit.full(document, state) for state in audit.STATES}
    found = []
    for state in audit.STATES:
        for npc in audit.written(document):
            before, after = tables[False][state][npc], tables[True][state][npc]
            found += [(state, npc, "off", said) for said in audit.disagreements(before, on=False)]
            found += [(state, npc, "on", said) for said in audit.disagreements(after, on=True, followed=state == "followed")]
            found += [(state, npc, "between", said)
                      for said in audit.differences(before, after, tables[True]["at launch"][npc], state)]
    assert not found
    with_story = {on: {npc for npc, row in tables[on]["at launch"].items() if row.says.story} for on in tables}
    assert with_story[True] - with_story[False] == LET_IN[world] and with_story[False] <= with_story[True]


def test_bran_is_let_in_once_the_first_quest_is_over(launch):
    document = launch("starter").stored()
    for quest in document["simulation_state"]["quest_state"]["quests"]:
        quest["status"] = "completed"
    with audit.rules(True):
        assert audit.table(document, ["npc:bran"])["npc:bran"].says.story
    with audit.rules(False):
        assert not audit.table(document, ["npc:bran"])["npc:bran"].says.story
