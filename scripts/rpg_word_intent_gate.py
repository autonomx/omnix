"""The `word` family's model gates (docs/rpg/design/news-and-reputation.md, section 16; build steps 4 and 3).

The intent eval (``rpg_intent_eval.py``) on ``resources/benchmarks/rpg/word_set/word.jsonl``, with the starter town's
tavern given three words after its scene is prepared (the corpus's scenes hold none, and the ``word`` choices appear
only where word has reached): a wolf the hero beat, told here by name; an unnamed theft of the hero's, told here; and
the game master's word of a ferry the hero heard elsewhere. Then the hearsay check: a person of the tavern asked what
they have heard of the hero, with the line kept for reading (they must tell it as hearsay, never as what they saw).

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_word_intent_gate.py --model haiku --effort low --output docs/measurements/<file>.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import rpg_intent_eval as E  # noqa: E402
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402

SET = ROOT / "resources" / "benchmarks" / "rpg" / "word_set" / "word.jsonl"
HEARSAY_ASKS = ("Bran, what have you heard about me?", "Mira, what do people say about me?")


def _with_word(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The tavern's snapshot with three words (see the module's doc), its settlement's and today's."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.rules.word import records as R
    from app.apps.rpg.rules.word import travel as T

    simulation = snapshot["simulation_state"]
    world = T.world_of(simulation)
    here = hero_location(simulation)
    settlement = T.unit(world, here)
    day = R.day_of(simulation)
    elsewhere = next((place for place in T.settlements(world) if place != settlement), settlement)

    def sent(origin: str, named: bool) -> dict[str, Any]:
        return {"kind": "release", "origin": origin, "day": day, "weight": 2, "named": named, "start_band": "here",
                "teller": "world", "reach": {origin: day}, "days": {origin: 0}}

    words = [
        R.made(R.word_row(word_id="fight:gate", act="defeated", day=day, minute=day * 1440, source="seen",
                          actor="hero", subjects=["wolf"], place=here, settlement=settlement, base_weight=2,
                          witnesses=["npc:gate"], described="a stranger"), [sent(settlement, True)]),
        R.made(R.word_row(word_id="crime:gate", act="robbed", day=day, minute=day * 1440, source="crime",
                          actor="hero", subjects=[], place=here, settlement=settlement, base_weight=1,
                          witnesses=["npc:gate"]), [sent(settlement, False)]),
        R.made(R.word_row(word_id="gm:gate", act="told", day=day, minute=day * 1440, source="game_master",
                          place=elsewhere, settlement=elsewhere, text="The ferry has stopped running."),
               [sent(elsewhere, True)]),
    ]
    from app.apps.rpg.foundation.state.changes import WordHeard

    document, _ = reduce(snapshot, [*words, WordHeard(word_id="gm:gate", band="here", named=True, day=day,
                                                       settlement=elsewhere, how="asked")])
    return document


@gate_recorded
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--hearsay-only", action="store_true", help="re-run only the hearsay asks into --output")
    add_recording_options(parser)
    args = parser.parse_args(argv)
    os.environ["OMNIX_RPG_NARRATIVE_WRITER_MODE"] = "deterministic"  # the intent call is measured, not the prose
    from tests.rehearsal.rpg import worlds as harness

    database = harness.require_disposable_database(args.allow_database)
    harness.bootstrap()
    catalog = json.loads((E.CORPUS / "catalog.json").read_text(encoding="utf-8"))
    items = [json.loads(line) for line in SET.read_text(encoding="utf-8").splitlines() if line.strip()]
    started = time.perf_counter()
    runner = E.Worlds(catalog, play=True, provider="route", model=args.model, effort=args.effort)
    runner.prepare("starter")
    runner.snapshots[("starter", "tavern")] = _with_word(runner.snapshots[("starter", "tavern")])
    records = {} if args.hearsay_only else {item["id"]: runner.evaluate(item) for item in items}
    hearsay = []
    os.environ.pop("OMNIX_RPG_NARRATIVE_WRITER_MODE", None)  # the hearsay check reads the model's own lines
    for ask in HEARSAY_ASKS:  # the line writer on hearsay (section 16's model gate), its words kept for reading
        session_id = runner.sessions["starter"]
        runner.restore(session_id, runner.snapshots[("starter", "tavern")])
        response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": ask})
        body = response.json() if response.status_code == 200 else {}
        visible = body.get("visible_response") if isinstance(body.get("visible_response"), dict) else {}
        said = visible.get("plain_text") or visible.get("narration") or body.get("narration") or ""
        hearsay.append({"ask": ask, "http": response.status_code, "said": str(said)[:1200]})
    if args.hearsay_only and args.output and args.output.exists():
        kept = json.loads(args.output.read_text(encoding="utf-8"))
        kept["hearsay"] = hearsay
        args.output.write_text(json.dumps(kept, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8",
                               newline="\n")
        print(json.dumps({"hearsay": hearsay}, indent=1))
        return 0
    report = {
        "measurement": "the word family's intent reading and hearsay (news-and-reputation.md, section 16)",
        "measured_on": time.strftime("%Y-%m-%d"), "database": database, "items": len(items),
        "model": {"provider": "route", "model": args.model, "effort": args.effort},
        "metrics": E.metrics(items, records), "by_family": E.breakdown(items, records, "action_family"),
        "family_confusion": E.confusion(items, records),
        "readings": {key: {"input": next(item["input"] for item in items if item["id"] == key),
                           "family": value["prediction"]["family"], "target": value["prediction"]["target_ref"],
                           "http": value.get("http")} for key, value in records.items()},
        "hearsay": hearsay, "elapsed_s": round(time.perf_counter() - started, 1),
    }
    text = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({"metrics": report["metrics"], "readings": report["readings"], "hearsay": hearsay}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
