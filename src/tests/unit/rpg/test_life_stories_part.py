"""What a chapter may say of the hero's part (docs/rpg/design/life-stories.md, section 4, *The hero's part*; Q-1004)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.life_stories import part


def _event(how: str, *sides: str, kind: str = "plan", caused: str = "", **end) -> dict:
    return {"kind": kind, "how": how, "end": end, "hero": {"sides": list(sides), **({"caused": caused} if caused else {})}}


@pytest.mark.parametrize("how, sides, said", [
    ("worked", ("for",), ["with_help"]), ("partly", ("for",), ["with_help"]),
    ("worked", ("against",), ["in_spite"]), ("partly", ("against",), ["in_spite"]),
    ("failed", ("for",), ["not_enough"]), ("dropped", ("for",), ["not_enough"]), ("stopped", ("for",), ["not_enough"]),
    ("failed", ("against",), ["against"]), ("dropped", ("against",), ["against"]),
    ("worked", (), []), ("failed", (), []),
    ("worked", ("for", "against"), ["with_help", "in_spite"]), ("failed", ("against", "for"), ["against", "not_enough"]),
])
def test_the_table_of_sides_and_ends(how, sides, said) -> None:
    assert part.says(_event(how, *sides)) == said


@pytest.mark.parametrize("sides, caused, said", [
    (("against",), "turned", ["because"]), ((), "there", ["because"]), (("for",), "answered", ["because"]),
    (("for", "against"), "spoiled", ["not_enough", "because"]),
])
def test_because_only_where_the_record_names_the_hero(sides, caused, said) -> None:
    assert part.says(_event("failed", *sides, caused=caused)) == said


def test_a_need_that_ended_by_itself_is_nobody_s_doing() -> None:
    assert part.says(_event("stopped", "for", no_longer_needed=True)) == ["not_needed"]
    assert part.says(_event("stopped", "against", no_longer_needed=True)) == []


def test_their_coin_that_settled_a_trouble_is_because_of_them_and_any_other_end_says_nothing() -> None:
    assert part.says(_event("answered", "for", kind="trouble_over", caused="answered")) == ["because"]
    assert part.says(_event("paid", kind="trouble_over")) == []


@pytest.mark.parametrize("cause, did, spoiled, by", [
    ({"turned": "x"}, [], (), "turned"), ({"need_answered": True}, [], (), "answered"),
    ({"stopped": "hero"}, [], (), "stopped"), ({"stopped": "npc:guard"}, [], (), ""),
    ({"doubt": "x"}, [], (), "doubt"), ({"hero_absent": True}, [], (), "absent"),
    ({"missed": "hero"}, [], (), "there"), ({"missed": "npc:a"}, [], (), ""),
    ({"spoiled": ["s1"]}, [], ("s1",), "spoiled"), ({"spoiled": ["s1"]}, [], ("s2",), ""),
    ({"warned": True}, [{"move": "warn", "believed": True}], (), "warned"), ({"warned": True}, [{"move": "warn"}], (), ""),
    ({"watch": True}, [{"move": "inform"}], (), "watch"), ({"watch": True}, [], (), ""),
    ({"out_of_time": True}, [{"move": "turn"}], (), ""), ({"lapsed": True}, [{"move": "spoil"}], (), ""),
])
def test_the_closed_table_of_what_the_hero_brought_about(cause, did, spoiled, by) -> None:
    assert part.caused({"hero": {"did": did}}, cause, spoiled=spoiled) == by
