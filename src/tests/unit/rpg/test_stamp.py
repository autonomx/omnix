"""The stamp that tells one stretch of a turn from the next (after-hollowmere-plan.md, section 2)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.ambient_talk_topics import conversation_id
from app.apps.rpg.rules.dialogue.asks import ask_id_for
from app.apps.rpg.rules.party.deeds import deed_of, deed_subject
from app.apps.rpg.rules.people_memory import memory_id
from app.apps.rpg.rules.quest.leads import lead_id
from app.apps.rpg.rules.stamp import LONGEST, Stamp, minute_of, seed, stamped
from app.apps.rpg.session.turn.turn_world import TurnWorld

MAKERS = {
    "memory": lambda revision: memory_id(revision, "npc:ada", "gift"),
    "ask": lambda revision: ask_id_for(revision, "npc:ada", "coin"),
    "lead": lambda revision: lead_id(revision, "npc:ada"),
    "talk": lambda revision: conversation_id(revision, "place:inn"),
    "deed": lambda revision: deed_subject(revision, "mercy"),
}


@pytest.mark.parametrize("kind", MAKERS)
def test_an_ordinary_turns_ids_are_as_they_were_and_two_days_are_apart(kind):
    make = MAKERS[kind]
    assert make(7) == make(Stamp(7)) and "@" not in make(7)
    first, second = make(Stamp(7, 1440)), make(Stamp(7, 2880))
    assert first != second and "1440" in first and "2880" in second
    assert first.split(":")[1] == "7"  # the revision stays where whoever reads the id back looks for it
    assert first != make(Stamp(8, 1440))  # a week undone and lived again


def test_an_id_at_its_full_length_keeps_its_minute():
    long = memory_id(Stamp(7, 14_400), "npc:" + "a" * 250, "gift")
    assert len(long) == LONGEST and long.endswith("@14400")
    assert stamped("x" * 250, 7) == "x" * 250


def test_a_deeds_kind_is_still_read_from_a_stamped_subject():
    kind = next(kind for kind in ("mercy", "killing", "promise_broken", "robbery") if deed_of(deed_subject(7, kind)))
    assert deed_of(deed_subject(Stamp(7, 1440), kind)) == kind
    assert deed_of(f"deed:7:{kind}:1440:more") == ""


def test_the_number_itself_is_the_revision():
    stamp = Stamp(7, 1440)
    assert stamp == 7 and f"{stamp}" == "7" and minute_of(7) is None and minute_of(stamp) == 1440
    assert seed(1440) == "d1440"


def test_every_part_of_a_stretch_has_its_stamp():
    work = TurnWorld({"simulation_state": {}, "runtime_state": {"state_revision": 7}}, minute=1440)
    assert work.part().revision == 7 and minute_of(work.part().revision) == 1440
