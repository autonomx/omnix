"""The model gate of a line's second act, and of attempts (docs/rpg/improvements-after-vesper-9.md, section 1).

The lines of ``resources/benchmarks/rpg/second_act_set`` are read by the turn's own intent call over the corpus's
scenes, with a fight and a party put in place first. A line is read, not played: what is measured is what
``plan_player_text`` decided, with the second act code took from the model's mark. Six frozen sets, each with its
goal's bound (95% Wilson), and by kind of line:

- ``two_acts``: found when the second act is marked in the line's own words (or the one left of the two is);
- ``look_alikes``: one act, however many verbs; wrong when a second act is marked;
- ``attempts``: harmless things no rule covers; right when read as an attempt, which takes ten minutes;
- ``unclear``: unclear lines and questions nobody here can answer; wrong when read as an attempt;
- ``three_acts``: counted in acts (after-hollowmere-plan.md, 1b): the first read, and the two after it left to do in the
  line's order;
- ``answers``: lines after a question the game asked, one turn before or up to four: right when the choice it answers is
  the one played, and when a line that only looks like an answer is none.

``--set tuning`` reads the lines kept for tuning the prompt, which are in none of the six. ``--probe`` prepares the
scenes and says what stands in each, with no model call.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_second_act_gate.py --model haiku --effort low --allow-database <db> \\
        --output docs/measurements/<file>.json
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
from pathlib import Path
import sys
import threading
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import rpg_intent_eval as E  # noqa: E402
import rpg_owed_intent_gates as G  # noqa: E402
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402
from tests.rehearsal.rpg.stats import proportion  # noqa: E402
from app.apps.rpg.foundation.state.party_book import active_members

SETS = ROOT / "resources" / "benchmarks" / "rpg" / "second_act_set"
FROZEN = {  # over LF line endings; a changed set is refused
    "two_acts": "0d27c390ebb70796c28a3a4fc6a5449295bd3ec50cd6433b6f7c6b5199a54013",
    "look_alikes": "a67aa7ceae99417015d81750e446ca58b4a287ce2006e1a5805455844cbf12c0",
    "attempts": "9bc0e6fb1afa2873102104b23f9730870f8b2ced865ba30094b95d2697ba48d2",
    "unclear": "84467e26b944fdbd44122118bca280be4152fa4229ceb9423c51ee9bbc067e99",
    "three_acts": "cc9465ebf7c983a0c8991453639726429c02c5d95a5425d6af870f9c5d1515dc",
    "answers": "45f545476a362545b8df34658f9a33cfc8c8769ec3b6c068a367d476e7db164c",
}
GOALS = {"two_acts": ("lower", 0.80), "look_alikes": ("upper", 0.05)}
COMPANIONS = ("npc:liora-fen", "npc:captain-rhea-sunward")


def lines_of(name: str) -> list[dict[str, Any]]:
    data = (SETS / f"{name}.jsonl").read_bytes().replace(b"\r\n", b"\n")
    if name in FROZEN and hashlib.sha256(data).hexdigest() != FROZEN[name]:
        raise SystemExit(f"the frozen set {name} changed")
    return [{"set": name, **json.loads(line)} for line in data.decode("utf-8").splitlines() if line.strip()]


def _with_party(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The scene with the two companions the lines give orders to."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.party.join import joined

    snapshot = copy.deepcopy(snapshot)
    document, _ = reduce(snapshot, [joined(snapshot["simulation_state"], npc_id) for npc_id in COMPANIONS])
    return document


def _scenes(runner: Any) -> dict[tuple[str, str], dict[str, Any]]:
    for world in ("starter", "aurelia", "vesper-9"):
        runner.prepare(world)
    scenes = dict(runner.snapshots)
    grove = runner.snapshots[("aurelia", "grove")]
    scenes[("aurelia", "fight")] = G._combat_scenes(grove)["fight"]
    scenes[("aurelia", "party")] = _with_party(runner.snapshots[("aurelia", "village")])
    scenes[("aurelia", "party_fight")] = G._combat_scenes(_with_party(grove))["fight"]
    return scenes


def _stands(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.session.turn.scene import scene_of

    fight = document["simulation_state"].get("combat_state") or {}
    return {"here": [f"{entity.kind}: {entity.names[0]}" for entity in scene_of(document).entities if entity.names][:40],
            "party": [row.get("name") for row in active_members(document["simulation_state"])],
            "fighting": sorted(fight.get("participants") or {}) if fight.get("active") else []}


def asked_before(document: dict[str, Any], asked: dict[str, Any]) -> dict[str, Any]:
    """The scene with a question open that the game asked ``turns_ago`` turns before the line."""
    from app.apps.rpg.foundation.state.access import turn_count_of
    from app.apps.rpg.foundation.state.changes_unfinished import QuestionAsked, QuestionChoice
    from app.apps.rpg.foundation.state.reducer import reduce

    document, turn = copy.deepcopy(document), turn_count_of(document)
    document, _ = reduce(document, [QuestionAsked(question=asked["question"], line=asked["line"], turn=turn, choices=tuple(
        QuestionChoice(**choice) for choice in asked["choices"]))])
    document.setdefault("state", {})["turn_count"] = turn + asked["turns_ago"] - 1
    return document


def answered(document: dict[str, Any], item: dict[str, Any]) -> int | None:
    """Which of the question's choices the line is played as; None for none. By code first, as the turn does."""
    from app.apps.rpg.session.turn import answering
    from app.apps.rpg.session.turn.asked import Asked, Offered
    from app.apps.rpg.session.turn.player_text import card_action, plan_player_text
    from app.apps.rpg.session.turn.waiting import same_act

    played: list[dict[str, Any]] = []

    def play(asked: Any) -> Any:
        played.append(dict(asked.action["card"]))
        return Offered({})

    asked = Asked(document, {}, item["input"])
    if answering.in_words(asked, play) is None:
        planned, reading = plan_player_text(document, item["input"])
        answering.as_the_model_read(asked, planned, card_action(reading), play)
    return next((index for index, choice in enumerate(item["asked"]["choices"])
                 if played and same_act(choice["action"], played[0])), None)


def acts_found(item: dict[str, Any], read: dict[str, Any]) -> int:
    """How many of a three-act line's acts were found: the first when something was read, then those left, in order."""
    left = [f"{act['said']} {json.dumps(act.get('action') or {})}".casefold() for act in read["left"]]
    after = 0
    for word, said in zip(item["acts"][1:], left):
        if word not in said:
            break
        after += 1
    return (read["mechanic"] not in {"clarify", ""}) + after


def _right(item: dict[str, Any], read: dict[str, Any]) -> bool:
    if item["set"] == "answers":
        return read["answered"] == item["answers"]
    if item["set"] == "three_acts":
        return acts_found(item, read) == len(item["acts"])
    if item["set"] == "two_acts":
        said = read["then_said"].casefold()
        # The line's own words must hold the act that is left. A command in the game's words stands for the first act.
        return bool(said) and (any(word in said for word in item["acts"]) or said not in item["input"].casefold())
    if item["set"] == "look_alikes":
        return not read["then_said"]
    return (read["mechanic"] == "act") == (item["set"] == "attempts")


def _read(document: dict[str, Any], item: dict[str, Any], raws: threading.local) -> dict[str, Any]:
    from app.apps.rpg.session.turn.player_text import plan_player_text

    raws.raw = ""
    started = time.perf_counter()
    if item["set"] == "answers":
        found = answered(asked_before(document, item["asked"]), item)
        return {"mechanic": "", "reason": "", "family": "", "then_said": "", "question": "", "answered": found,
                "raw": raws.raw[:900], "ms": round((time.perf_counter() - started) * 1000)}
    planned, reading = plan_player_text(document, item["input"])
    return {"mechanic": planned.mechanic, "reason": planned.reason, "family": reading.family,
            "target": reading.target_id, "ticks": planned.ticks, "then_said": planned.left[0].said if planned.left else "",
            "left": [act.model_dump(mode="json") for act in planned.left], "question": planned.question, "raw": raws.raw[:900],
            "ms": round((time.perf_counter() - started) * 1000)}


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """How many of a set were right, with its bounds, by kind; for look-alikes, how many were wrongly marked."""
    name = rows[0]["set"]
    wrong = name in {"look_alikes", "unclear"}  # counted by their faults: marked, or read as an attempt
    counted = sum(row["right"] != wrong for row in rows)
    kinds = Counter(row["kind"] for row in rows)
    found = Counter(row["kind"] for row in rows if row["right"] != wrong)
    result = {"counts": "wrong" if wrong else "right", "lines": len(rows), **proportion(counted, len(rows)),
              "by_kind": {kind: f"{found[kind]}/{kinds[kind]}" for kind in kinds},
              "no_model": sum(row["reason"] == "storyteller_unavailable" for row in rows)}
    if name == "three_acts":
        result["acts"] = proportion(sum(acts_found(row, row) for row in rows), sum(len(row["acts"]) for row in rows))
    if name in GOALS:
        result["goal"] = {GOALS[name][0]: GOALS[name][1]}
    return result


@gate_recorded
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--set", choices=(*FROZEN, "all", "tuning"), default="all")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--workers", type=int, default=3, help="lines read at once")
    parser.add_argument("--probe", action="store_true", help="prepare the scenes with the scripted model; no calls")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args(argv)
    from tests.rehearsal.rpg import worlds as harness

    items = [item for name in (FROZEN if args.set == "all" else [args.set]) for item in lines_of(name)]
    database = harness.require_disposable_database(args.allow_database)
    harness.bootstrap()
    catalog = json.loads((E.CORPUS / "catalog.json").read_text(encoding="utf-8"))
    started = time.perf_counter()
    counting = None if args.probe else harness.install_counting_provider(model=args.model, effort=args.effort)
    runner = E.Worlds(catalog, play=True, provider="scripted")  # the scenes are the same whoever reads the lines
    scenes = _scenes(runner)
    stands = {scene: _stands(scenes[(world, scene)]) for world, scene in sorted({(i["world"], i["scene"]) for i in items})}
    if args.probe:
        print(json.dumps({"scenes": runner.scene_report, "stands": stands}, indent=1, ensure_ascii=False))
        return 0
    from app.apps.rpg.session.turn import second_act
    from app.providers import service as provider_service

    setattr(provider_service, "get_provider", lambda *args, **kwargs: counting)  # the scripted model made the scenes
    raws, with_second = threading.local(), second_act.with_second

    def kept(decided: Any, raw: str, *line: Any) -> Any:
        raws.raw = raw
        return with_second(decided, raw, *line)

    setattr(second_act, "with_second", kept)
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        read = list(pool.map(lambda item: _read(scenes[(item["world"], item["scene"])], item, raws), items))
    rows = [{**item, **result, "right": _right(item, result)} for item, result in zip(items, read)]
    results = {name: _summary([row for row in rows if row["set"] == name]) for name in dict.fromkeys(r["set"] for r in rows)}
    report = {"measurement": "a line's second act, and attempts (improvements-after-vesper-9.md, section 1)",
              "measured_on": time.strftime("%Y-%m-%d"), "database": database, "tuning": args.set == "tuning",
              "model": {"provider": "route", "model": args.model, "effort": args.effort}, "sha256": FROZEN,
              "results": results, "lines": rows, "elapsed_s": round(time.perf_counter() - started, 1)}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=1, sort_keys=True, default=str, ensure_ascii=False) + "\n",
                               encoding="utf-8", newline="\n")
    print(json.dumps(results, indent=1))
    for row in rows:
        if not row["right"]:
            print(f"{row['id']} | {row['input']} | {row['mechanic']}/{row['reason']} {row['family']} | then: "
                  f"{row['then_said']!r} | {row['question']} | {row['raw']!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
