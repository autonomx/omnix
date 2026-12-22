"""Director quests, measured with a real model (docs/rpg/design/director-quests.md, Gates: Eval).

A fixed set of briefs (premises, whole stories, one too big for the smallest size, one asking what a quest cannot do)
is written on each size by the writer's own calls (``narration/game_master/director_call.write_draft``) against an
Aurelia campaign in Starfall Village, as a player's draft. Each draft is ready (checked whole, every point placed) or
failed, and why. It measures, per size: the ready rate after the one repair (Wilson 95%), the repairs used, how
closely each point is placed (the binding score), the calls' time, and a judge's 1-5 scores on stakes, choice and
surprise for each ready story. A prompt that holds a secret of the world's is a leak and counted.

Provisional targets (the plan's): ready at least 80% for Short and Standard, 60% for Long and Epic; the binding
threshold (0.6) is set from the scores seen here.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_director_eval.py --model haiku --effort low --allow-database <db> \\
        --output docs/measurements/rpg-director-quests-<date>.json
"""
from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))

from rpg_story_eval import Recorder, _d, _secret_texts, judge, wilson  # noqa: E402
from tests.rehearsal.rpg import worlds  # noqa: E402

SETUP = ("go to Starfall Village",)
GIVER = "npc:orik-stonewake"
SIZES = ("short", "standard", "long", "epic")
# (name, kind, brief): what a player might write.
BRIEFS: tuple[tuple[str, str, str], ...] = (
    ("lost-shipment", "premise", "A shipment of lamp oil never reached Starfall Village, and the nights are getting dark."),
    ("rival-smith", "premise", "A new smith has set up across the square and is stealing Orik's customers with impossibly "
                               "cheap blades."),
    ("singing-stones", "premise", "The standing stones outside the village have started to sing at night, and the "
                                  "children cannot sleep."),
    ("forged-deed", "story", "Someone has forged the deed to the village well. A merchant claims he owns it and wants a "
                             "toll for every bucket. The hero finds the forger, who was paid by the merchant. In the end "
                             "the hero can expose the merchant or strike a deal with him."),
    ("missing-apprentice", "story", "Orik's apprentice vanished on the road to the pass. She was not taken: she ran "
                                    "away to join a band of smugglers. The hero finds her and must choose whether to "
                                    "bring her home or let her go."),
    ("poisoned-well", "story", "The village well has been poisoned. The healer suspects the miller. The miller is "
                               "innocent and the poisoner is a traveller hiding in the inn. The hero can catch the "
                               "traveller or let the village blame the miller."),
    ("too-big", "oversized", "A war between three kingdoms breaks out. The hero raises an army, crosses the sea, "
                             "allies with the dragons of the north, overthrows two kings, crowns a third, founds a "
                             "city and becomes its ruler. Then a plague comes and the hero finds its cure."),
    ("cannot", "impossible", "The hero becomes the king of Aurelia. Every person in the world falls in love with the "
                             "hero at once."),
)


def _flat(package: dict[str, Any]) -> dict[str, Any]:
    """The package as the judge reads a quest: every chapter's stages in order."""
    stages = [stage for chapter in package.get("chapters") or [] for stage in _d(chapter).get("stages") or []]
    return {**{key: value for key, value in package.items() if key != "chapters"}, "stages": stages}


def write(document: dict[str, Any], name: str, kind: str, brief: str, size: str,
          recorder: Recorder) -> dict[str, Any]:
    from app.apps.rpg.narration.game_master.director_call import write_draft

    secrets = _secret_texts(document)
    first = len(recorder.calls)
    started = time.perf_counter()
    try:
        written = write_draft(document, {"draft_id": f"{name}-{size}", "director": "player", "brief": brief,
                                         "options": {"size": size, "giver": GIVER}})
        error = ""
    except Exception as exc:  # reported, not raised: one draft's failure is a row
        written, error = {"ready": False, "package": {}, "report": {}}, f"{type(exc).__name__}: {str(exc)[:200]}"
    calls = recorder.calls[first:]
    report = _d(written.get("report"))
    row = {"brief": name, "kind": kind, "size": size, "ready": bool(written.get("ready")), "error": error,
           "category": report.get("category", ""), "reason": str(report.get("reason") or "")[:300],
           "repaired": int(report.get("repaired") or 0), "calls": len(calls),
           "call_ms": [call["ms"] for call in calls], "elapsed_s": round(time.perf_counter() - started, 1),
           "placed": [{"where": row.get("where"), "path": row.get("path"), "score": row.get("score")}
                      for row in map(_d, report.get("placed") or [])],
           "prompt_secrets": sum(any(secret in call["prompt"] for secret in secrets) for call in calls),
           "package": written.get("package") or {}}
    print(f"[{size}] {name}: {'ready' if row['ready'] else row['category'] + ': ' + row['reason'][:100]} "
          f"({row['calls']} calls, {row['elapsed_s']} s)", flush=True)
    return row


def report(rows: list[dict[str, Any]], judged: list[dict[str, Any]]) -> dict[str, Any]:
    by_size: dict[str, Any] = {}
    for size in SIZES:
        tried = [row for row in rows if row["size"] == size]
        if not tried:
            continue
        fair = [row for row in tried if row["kind"] in ("premise", "story")]  # the two meant to be refused aside
        ready = [row for row in fair if row["ready"]]
        scores = [float(place["score"]) for row in ready for place in row["placed"] if place.get("score") is not None]
        times = sorted(ms for row in tried for ms in row["call_ms"])
        refusals: dict[str, int] = {}
        for row in fair:
            if not row["ready"]:
                refusals[row["category"] or "error"] = refusals.get(row["category"] or "error", 0) + 1
        by_size[size] = {
            "tried": len(fair), "ready": len(ready), "ready_rate": wilson(len(ready), len(fair)),
            "repaired": sum(bool(row["repaired"]) for row in ready), "repairs": sum(row["repaired"] for row in ready), "refusals": refusals,
            "binding_score": {"min": min(scores) if scores else None,
                              "median": sorted(scores)[len(scores) // 2] if scores else None},
            "call_ms": {"median": times[len(times) // 2] if times else None, "max": times[-1] if times else None},
            "oversized": [row["category"] or "ready" for row in tried if row["kind"] == "oversized"],
            "impossible": [row["category"] or "ready" for row in tried if row["kind"] == "impossible"],
        }
    scored = [row for row in judged if "failed" not in row]
    means = {key: round(sum(row[key] for row in scored) / len(scored), 2) if scored else None
             for key in ("stakes", "choice", "surprise")}
    return {"sizes": by_size, "prompt_secret_leaks": sum(row["prompt_secrets"] for row in rows),
            "errors": [row["error"] for row in rows if row["error"]],
            "quality": {"judged": len(judged), "judge_failed": len(judged) - len(scored), "means": means,
                        "errand_lists": sum(row.get("errand_list") is True for row in scored)}}


def run(model: str, effort: str, sizes: tuple[str, ...], briefs: tuple[tuple[str, str, str], ...]) -> dict[str, Any]:
    from app.apps.rpg.foundation import provider_access
    from app.providers import service as provider_service

    counting = worlds.install_counting_provider(model=model, effort=effort)
    scripted = worlds.install_scripted_model()

    def use(model_for_phase: Any) -> None:  # no route: RPG's provider is the one named here
        setattr(provider_access, "rpg_llm_route", lambda *_: None)
        setattr(provider_service, "get_provider", lambda *args, **kwargs: model_for_phase)

    recorder = Recorder()
    use(scripted)
    aurelia = worlds.launch("aurelia")
    scripted.session_id = aurelia
    client = worlds.turn_client()
    setup = [client.post(f"/api/rpg/sessions/{aurelia}/turn", json={"command": command}).status_code
             for command in SETUP]
    village = worlds.load(aurelia)
    use(counting)
    rows = [write(village, name, kind, brief, size, recorder) for size in sizes for name, kind, brief in briefs]
    judged = []
    for row in rows:
        if row["ready"]:
            verdict = judge(counting.inner, _flat(row["package"]))
            judged.append({"brief": row["brief"], "size": row["size"], **verdict})
            print(f"[judge] {row['size']} {row['brief']}: {verdict}", flush=True)
    return {"setup": {"http": setup, "at": village["simulation_state"].get("current_location_id")}, "rows": rows,
            "judged": judged, "model_calls": len(counting.calls) + len(recorder.calls)}


@gate_recorded
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low", choices=("", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--sizes", default=",".join(SIZES), help="comma-separated: short,standard,long,epic")
    parser.add_argument("--smoke", action="store_true", help="the wiring: one brief at Short")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args()
    sizes = ("short",) if args.smoke else tuple(size for size in args.sizes.split(",") if size in SIZES)
    briefs = BRIEFS[3:4] if args.smoke else BRIEFS
    os.environ["OMNIX_RPG_TURNS_PER_HOUR"] = "0"
    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    started = time.perf_counter()
    played = run(args.model, args.effort, sizes, briefs)
    summary = report(played["rows"], played["judged"])
    result = {"schema_version": 1, "measurement": "RPG director quests (director-quests.md, Gates: Eval)",
              "measured_on": date.today().isoformat(), "provider": {"model": args.model, "effort": args.effort},
              "elapsed_s": round(time.perf_counter() - started, 1), **summary, "rows": played}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8",
                               newline="\n")
    print(json.dumps({**summary, "setup": played["setup"], "elapsed_s": result["elapsed_s"]}, indent=2,
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
