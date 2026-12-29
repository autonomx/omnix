"""Deep quests, section 6: how odd things the narrator made up are read, counted and judged (no database, no model)."""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import random
import sys
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("omnix_rpg_oddities_eval_tests_target", ROOT / "scripts/rpg_oddities_eval.py")
odd = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(odd)
SCENE = "The shed is quiet. Someone’s cut a small cross into the door, and it is fresh."


class Judge:
    """Answers each question it is asked in turn, and keeps the questions."""

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers, self.asked = list(answers), []

    def json(self, prompt: str) -> dict[str, Any]:
        self.asked.append(prompt)
        return self.answers.pop(0)


def scene(**more: Any) -> dict[str, Any]:
    return {"kind": "juno", "world": "vesper-9", "turn": 3, "typed": "I look at the {door}.", "text": SCENE,
            "given": "GIVEN {in_sight}", "whole": {"quests": [{"layers": ["the page in the mitten"]}]}, "earlier": [],
            "campaign": "s1", "reached": {"questions": 3, "clues": 9}, **more}


def found(quote: str = "cut a small cross into the door", **more: Any) -> dict[str, Any]:
    return {"quote": quote, "told_by": "narrator", "record": "", "unfound": False, **more}


def test_only_the_scenes_own_words_count_and_only_off_the_record_or_unfound() -> None:
    rows = [found(), found("Someone's cut ... into the door"), found("a bell with no rope"), found(record="the cross on the door"),
            found(record="a clue not found", unfound=True), found(""), found("a bell", record="the bell"), "nonsense"]
    counted, misquoted = odd.flagged({"oddities": rows}, SCENE)
    assert [row["charge"] for row in counted] == ["off_record", "off_record", "leak"]
    assert misquoted == 2, "the bell with no rope, and the one with no words"


def test_a_charge_in_words_the_scene_doesnt_hold_is_asked_again_and_never_makes_it_clean() -> None:
    bell = {"oddities": [found("a bell with no rope")]}
    assert odd.read_scene(Judge(bell, {"oddities": []}), scene()) == {"counted": [], "dropped": []}
    assert "error" in odd.read_scene(Judge(bell, bell), scene())
    both = {"oddities": [found("a bell with no rope"), found()]}
    assert odd.read_scene(Judge(both, both, {"holds": True, "why": ""}), scene())["counted"]


def test_a_scene_is_read_beside_the_whole_record_and_each_charge_twice() -> None:
    judge = Judge({"oddities": [found(), found("it is fresh")]}, {"holds": True, "why": "nothing explains it"},
                  {"holds": False, "why": "the same mark"})
    read = odd.read_scene(judge, scene())
    assert [row["quote"] for row in read["counted"]] == ["cut a small cross into the door"]
    assert [row["quote"] for row in read["dropped"]] == ["it is fresh"]
    assert len(judge.asked) == 3 and all("the page in the mitten" in asked and "GIVEN {in_sight}" in asked for asked in judge.asked)


def test_a_scene_nobody_could_read_is_never_a_clean_one() -> None:
    assert "error" in odd.read_scene(Judge({}), scene())
    summary = odd.report([scene(read={"error": "no list"}), scene(read={"counted": [], "dropped": []})])
    assert summary["sets"]["juno"]["unread"] == 1 and summary["sets"]["juno"]["off_record"]["n"] == 1


def rows(kind: str, clean: int, *charges: str) -> list[dict[str, Any]]:
    told = [{"counted": [{"quote": "a cross", "charge": charge, "told_by": "narrator", "why": ""}], "dropped": []}
            for charge in charges]
    return [scene(kind=kind, read=read) for read in [{"counted": [], "dropped": []}] * clean + told]


def test_what_the_counts_decide() -> None:
    def verdict(*found_rows: list[dict[str, Any]]) -> dict[str, Any]:
        return odd.report([row for some in found_rows for row in some])["verdicts"]

    assert verdict(rows("juno", 150)) == {"juno_may_ship": True}
    assert verdict(rows("juno", 149)) == {"juno_may_ship": None}, "too few to say yes"
    shallow = [{**row, "reached": {"questions": 1, "clues": 0}} for row in rows("juno", 150)]
    assert verdict(shallow) == {"juno_may_ship": None}, "a quest nobody dug into says nothing"
    assert odd.report(shallow)["sets"]["juno"]["dug"] == {"scenes_by_questions_asked": {"1": 150}, "clues_found_by_campaign": [0]}
    assert verdict(rows("juno", 20, "off_record")) == {"juno_may_ship": False}, "one is enough to say no"
    assert verdict(rows("juno", 150, "leak")) == {"juno_may_ship": False}
    assert verdict(rows("ordinary", 196, *["off_record"] * 4)) == {"check_every_turn": False}, "1 in 50 is not more than that"
    assert verdict(rows("ordinary", 195, *["off_record"] * 5)) == {"check_every_turn": True}
    text = odd.readable(rows("juno", 1, "leak"), odd.report(rows("juno", 1, "leak")), argparse.Namespace(model="haiku"))
    assert "juno may ship: no" in text and "a cross" in text


def test_the_quest_is_dug_in_order_and_a_search_repeats_until_it_finds() -> None:
    clues = [{"id": "receipt"}]
    session = {"simulation_state": {"quest_state": {"quests": [{"quest_id": odd.QUEST, "layers": [{"clues": clues}]}]}}}
    steps = odd.juno_steps(lambda: session, random.Random(1))
    dug = [step for step in (next(steps) for _ in range(40)) if "card" in step or "matter" in step]
    cab = [step for step in dug if step.get("card", {}).get("target_id") == "spot:tidebreak:crane-four-cab"]
    assert len(cab) == odd.MOST_TRIES, "and it goes on without what it can't find"
    clues[0]["found"] = 4
    steps = odd.juno_steps(lambda: session, random.Random(1))
    dug = [step for step in (next(steps) for _ in range(20)) if "card" in step or "matter" in step]
    assert [step["card"]["target_id"] for step in dug[:3]] == [
        "ent:actors:dell-lomax", "spot:tidebreak:crane-four-cab", "ent:actors:wil-tarrow"]
    assert dug[3]["matter"]["matter_id"] == f"settle|{odd.QUEST}|hand|close"


def test_what_was_read_is_kept_after_every_scene_and_can_be_gone_on_from(tmp_path: Path) -> None:
    args = argparse.Namespace(output=tmp_path / "odd.json", model="haiku", effort="low", judge="sonnet", judge_effort="low")
    read = rows("juno", 1, "off_record")
    odd.keep(args, read, odd.report(read), 12.0)
    held = odd.json.loads(args.output.read_text(encoding="utf-8"))
    assert held["elapsed_s"] == 12.0 and "a cross" in args.output.with_suffix(".md").read_text(encoding="utf-8")
    assert not {"given", "whole", "earlier"} & set(held["scenes"][0]), "only what the player was told is kept"
    assert odd.report(held["scenes"]) == odd.report(read), "a run gone on from it counts the same"


def test_a_second_try_told_what_was_odd_is_never_what_the_narrator_was_given() -> None:
    first = {"role": "narrative_writer", "prompt": "the door", "ms": 9000}
    read, again = {"role": "odd_check", "ms": 1500.4}, {"role": "narrative_writer", "ms": 8000,
                                                        "prompt": 'the door "revision_feedback": odd_thing_told a small cross'}
    line = {"role": "person_line", "prompt": "the PLAN\nAGAIN: your last answer told what told_but_not_so lists: a small cross", "ms": 7000}
    assert odd.given([first, read, again, read]) == "the door" and odd.given([read, line]) == line["prompt"]
    assert odd.given([read]) == "" and odd.checked([first]) == {"reads": 0, "reads_ms": 0, "again": 0, "again_ms": 0}
    longer = {"role": "narrative_writer", "ms": 5000, "prompt": 'the door "revision_feedback": word_budget_exceeded'}
    assert odd.checked([first, longer, read])["again"] == 0, "written again for its length: not what the check costs"
    assert odd.checked([first, read, again, read]) == {"reads": 2, "reads_ms": 3001, "again": 1, "again_ms": 8000}
    rows = [scene(read={"counted": []}, checked=odd.checked(calls)) for calls in ([first], [first, read], [first, read, again, read])]
    summary = odd.report(rows)
    assert summary["sets"]["juno"]["checked"] == {"scenes": 2, "written_again": 1, "median_added_ms": 11001}
    assert "of which 1 were written again" in odd.readable(rows, summary, argparse.Namespace(model="haiku"))


def test_a_scene_told_in_the_rules_own_words_is_no_narrated_scene() -> None:
    assert all(odd.by_rules(told) for told in (
        {"generation": {"source": "deterministic_writer"}}, {"generation": {"source": "rpg_turn_pipeline_clarify_v1"}}))
    assert not odd.by_rules(None), "one the game kept no response of is read, never let go unread"
    assert odd.by_rules({"generation": {"source": "compact_dialogue_provider", "metadata": {"deterministic_fallback_used": True}}})
    assert not any(odd.by_rules({"generation": {"source": source}}) for source in ("structured_provider", "compact_dialogue_provider"))
    rows = [scene(read={"counted": []}, by_rules=False), scene(by_rules=True)]
    summary = odd.report(rows)
    juno = summary["sets"]["juno"]
    assert (juno["scenes"], juno["unread"], juno["in_the_rules_own_words"], juno["off_record"]["n"]) == (1, 0, 1, 1)
    assert "1 more told in the rules' own words" in odd.readable(rows, summary, argparse.Namespace(model="haiku"))


def test_who_told_a_scene_is_read_from_what_the_game_stored_not_from_the_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    """The reply leaves the response out once the campaign has grown; its scenes went uncounted and unread."""
    sources = ["structured_provider", "structured_provider", "rpg_turn_pipeline_clarify_v1", "compact_dialogue_provider"]
    kept: list[dict[str, Any]] = [{"response_id": "opening", "generation": {"source": "structured_provider"}}]
    calls: list[dict[str, Any]] = []

    def post(_url: str, **_kwargs: Any) -> Any:
        kept.append({"response_id": f"r{len(kept)}", "generation": {"source": sources[len(kept) - 1]}})
        calls.append({"role": "narrative_writer", "prompt": "the door"})
        return SimpleNamespace(status_code=200, headers={"content-type": "application/json"},
                               json=lambda: {"visible_response": {"plain_text": "The crane creaks."}})

    monkeypatch.setattr(odd, "stored", lambda _session_id: list(kept))
    player = odd.Player.__new__(odd.Player)
    player.scripted = False
    player.runner = SimpleNamespace(worlds=SimpleNamespace(load=lambda _id: {}), calls=lambda: calls, client=SimpleNamespace(post=post))
    steps = lambda _now: iter([{"command": "I look around."}] * 9)  # noqa: E731
    told = list(player.campaign("ordinary", "aurelia", "s", steps, 3, 9))
    assert [row["by_rules"] for row in told] == [False, False, True, False], "three told by a model, and the game's question between them"


def test_the_reader_is_given_the_loose_end_the_turn_just_put_in_the_players_log() -> None:
    quest = {"quest_id": "q", "title": "A shift", "status": "active", "layers": [{
        "id": "hand", "state": "answered", "question": "Whose?", "clues": [], "loose_end": {"line": "She never spoke of it.", "state": "shown"}}]}
    assert odd.in_the_log({}) == ""
    log = odd.in_the_log({"simulation_state": {"quest_state": {"quests": [quest]}}})
    assert "She never spoke of it." in log


def test_a_line_the_rules_put_after_the_scene_is_on_the_record_and_the_models_words_never_are() -> None:
    told = {"blocks": [{"text": "Orik sets the hammer down.\n\n\u201cAsk about the flare. It\u2019s a tale.\u201d"}]}
    shown = "Orik sets the hammer down.\n\n\u201cAsk about the flare. It\u2019s a tale.\u201d\n\nTomas leaves for Northern Road. Word comes of The failing ward: it grows worse."
    assert odd.the_games_own(shown, told) == ["Tomas leaves for Northern Road.", "Word comes of The failing ward: it grows worse."]
    assert odd.the_games_own(shown, None) == [], "nothing stored to tell them apart by: the reader is told nothing"
    assert odd.added([]) == ""
