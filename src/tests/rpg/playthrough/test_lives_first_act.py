"""Bran through the first act of the Market Road's design sample and out the other side (docs/rpg/design/life-stories.md,
section 10: the design sample's run). A way of the act names him, so it holds him while it needs him, and the thread
holds him against being sent away until it is over; between the acts he has the settled life of somebody on a council."""
from __future__ import annotations

import copy
from dataclasses import replace

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.support import rpg_lives_audit as audit
from tests.support.rpg_market_road_act import BRAN, ELARA, MIRA, a_wage_in_stone
from tests.unit.rpg.story_arc_campaign import _apply, _complete, _fold, _quest, _side, _sim

pytestmark = POSTGRES


def _says(document: dict, npc: str = BRAN) -> audit.Row:
    with audit.rules(True):
        return audit.table(document, [npc])[npc]


@pytest.fixture
def before(launch) -> dict:
    """The Market Road with its first quest done, waiting for act 1."""
    from app.apps.rpg.rules.arc import threads

    document, _ = _complete(launch("starter").stored(), "quest:market-road:cellar-rats", revision=1)
    assert threads.main_thread(_sim(document))["wanted"]["act"]["act"] == 1
    return document


@pytest.fixture
def acted(before) -> tuple[dict, str]:
    """The act written into the campaign, and its quest."""
    from app.apps.rpg.rules.arc import threads

    document, _ = _fold(before, 1, a_wage_in_stone())
    return document, threads.main_thread(_sim(document))["acts"][-1]["quest_id"]


@pytest.fixture
def between(acted) -> dict:
    """Played to its end, with the next act not yet written."""
    document, quest = acted
    done, _ = _complete(document, quest, revision=2)
    assert _quest(done, quest)["status"] == "completed"
    return done


def test_the_act_keeps_him_while_it_needs_him_and_he_lives_between_the_acts(before, acted, between) -> None:
    from app.apps.rpg.foundation.state import changes as c

    settled = _says(before)
    assert settled.settled and settled.says.falls == {"owes", "short", "owed"} and not settled.threads
    document, quest = acted
    needed = _apply(document, [c.QuestStatusChanged(quest_id=quest, status="available"),
                               c.QuestStatusChanged(quest_id=quest, status="active")])
    during = _says(needed)
    assert not during.says.falls and not during.says.plans and not during.says.story

    after = _says(between)
    assert after.says == replace(settled.says, moved_by=after.says.moved_by)
    assert after.threads == {"main-1"} and not audit.disagreements(after, on=True)
    with audit.rules(False):  # as it was before: named once, and out of ordinary life for good
        assert not audit.table(between, [BRAN])[BRAN].says.story


def test_he_never_does_anything_off_the_list_between_the_acts(between) -> None:
    from app.apps.rpg.rules.undertakings.settled_life import MAY

    says = _says(between).says
    assert says.plans == set(MAY) and not says.asked_lawful and not says.asked_lawless
    assert not (says.wish or says.plan_for_wish or says.plan_courting or says.paired)


def test_only_his_own_thread_or_a_crossing_moves_him(between) -> None:
    from app.apps.rpg.rules.life_stories import moves

    with audit.rules(True):
        simulation = _sim(_side(between))
        for by in ("game_master", "force", "act", "written"):
            assert moves.refused(simulation, BRAN, by, threads=["side-1"]), by
            assert not moves.refused(simulation, BRAN, by, threads=["main-1"]), by
        assert not moves.refused(simulation, BRAN, "act", threads=["side-1"], needed=[BRAN])
        assert {BRAN, ELARA, MIRA} <= moves.kept(simulation, "game_master")


def test_a_later_act_keeps_him_again_and_a_thread_that_is_over_only_leaves_his_seat(before, between) -> None:
    from app.apps.rpg.foundation.state import changes as c

    again = copy.deepcopy(between)
    _sim(again)["quest_state"]["quests"].append({
        "id": "quest:later", "quest_id": "quest:later", "title": "A later act", "status": "active",
        "steps": [{"id": "s1", "conditions": [{"talk": BRAN}]}]})
    assert not _says(again).says.story
    over = _apply(between, [c.ArcFaded(thread_id="main-1", reason="let_go")])
    assert _says(over).says == _says(before).says and not _says(over).threads
