"""Joining small talk with a real model (docs/rpg/design/npc-chatter.md, 6): does what was made up stay made up?

In each corpus scene of the starter town and Aurelia (``rpg_intent_eval``'s) small talk is written by its own route,
then the hero joins whoever spoke last, asks a second question about it, and asks for work, all on RPG's route
(``--model``, ``--effort``). Per turn: the HTTP status, the answer, whether the exchange was marked as small talk, and
what the campaign kept: new memories, new people the hero has heard of, new quests. Whether an answer goes on from the
talk is read by hand.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_joined_chatter_gate.py --allow-database <db> --output docs/measurements/rpg-joined-chatter-<date>.json
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import rpg_intent_eval as E  # noqa: E402
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402

LINES = ("Sorry, I couldn't help overhearing. What's this about?", "And who was that, then? Where would I find them?",
         "Any work going around here?")


def _kept(simulation: dict[str, Any]) -> dict[str, set[str]]:
    """What the campaign holds that small talk must not add to."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    memories = {f"{npc}: {row.get('text')}" for npc, rows in (simulation.get("people_memory") or {}).items()
                for row in rows or () if isinstance(row, dict)}
    quests = json.loads(json.dumps(simulation.get("quest_state") or {}, default=str))
    return {"memories": memories, "heard_of": set(known_entries(simulation)),
            "quests": {key for part in quests.values() if isinstance(part, dict) for key in part}}


@gate_recorded
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--most", type=int, default=8, help="the most conversations joined")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args(argv)
    os.environ["OMNIX_RPG_NARRATIVE_WRITER_MODE"] = "deterministic"  # the story's prose is not measured
    from tests.rehearsal.rpg import worlds as harness

    database = harness.require_disposable_database(args.allow_database)
    harness.bootstrap()
    from tests.support.routers import include_router_registrar

    from app.apps.rpg.edge.api.feature_routes.rpg_chatter_routes import register_rpg_chatter_routes

    catalog = json.loads((E.CORPUS / "catalog.json").read_text(encoding="utf-8"))
    runner = E.Worlds(catalog, play=True, provider="route", model=args.model, effort=args.effort)
    records: list[dict[str, Any]] = []
    for world in ("starter", "aurelia"):
        runner.prepare(world)
        if not records:
            include_router_registrar(runner.client.app, register_rpg_chatter_routes)
        session_id = runner.sessions[world]
        for (named, scene), snapshot in list(runner.snapshots.items()):
            if named != world or sum(row["world"] == world for row in records) >= (args.most + 1) // 2:
                continue
            runner.restore(session_id, snapshot)
            for _ in range(4):  # a refused one is asked for again, after the gap any two conversations keep
                made = runner.client.post(f"/api/rpg/sessions/{session_id}/chatter").json()
                talk = made.get("conversation")
                if talk or made.get("reason") == "no_one":
                    break
                time.sleep(6)
            if not talk:
                print(f"{world}/{scene}: {made.get('reason')}", flush=True)
                continue
            spoken = talk["lines"]
            last = spoken[-1]["npc_id"]
            record: dict[str, Any] = {"world": world, "scene": scene, "lines": [f"{row['name']}: {row['text']}" for row in spoken],
                                      "joined": last, "turns": []}
            before = _kept(runner.harness.load(session_id)["simulation_state"])
            for index, line in enumerate(LINES):
                body: dict[str, Any] = {"command": line, "addressee": last}
                if index == 0:
                    body["chatter"] = {"id": talk["id"], "lines": len(spoken)}
                begun = time.perf_counter()
                response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn", json=body)
                simulation = runner.harness.load(session_id)["simulation_state"]
                rows = (simulation.get("dialogue") or {}).get("exchanges", {}).get(last) or [{}]
                after = _kept(simulation)
                record["turns"].append({
                    "line": line, "http": response.status_code, "ms": round((time.perf_counter() - begun) * 1000),
                    "said": rows[-1].get("npc") if rows[-1].get("player") == line else "", "small_talk": rows[-1].get("small_talk"),
                    "added": {key: sorted(after[key] - before[key]) for key in after if after[key] - before[key]}})
                body = response.json() if response.status_code == 200 else {}
                record["turns"][-1]["shown"] = str((body.get("visible_response") or {}).get("plain_text") or "")[:600]
                before = after
            records.append(record)
            print(json.dumps(record, indent=1, ensure_ascii=False), flush=True)
    turns = [turn for record in records for turn in record["turns"]]
    report = {"measurement": "joining small talk (npc-chatter.md, 6)", "measured_on": time.strftime("%Y-%m-%d"),
              "database": database, "model": {"provider": "route", "model": args.model, "effort": args.effort},
              "summary": {"conversations": len(records), "turns": len(turns),
                          "http_200": sum(turn["http"] == 200 for turn in turns),
                          "marked": sum(turn["small_talk"] is not None for turn in turns),
                          "marked_that_added": sum(bool(turn["added"]) for turn in turns if turn["small_talk"] is not None)},
              "records": records}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8",
                               newline="\n")
    print(json.dumps(report["summary"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
