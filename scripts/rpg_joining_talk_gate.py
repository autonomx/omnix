"""The joining dialogue's model gate (docs/rpg/design/ambient-talk.md, sections 6 and 15): *Join in* answered by a real model.

Conversations are made by the game itself: each corpus scene of the starter town and Aurelia (``rpg_intent_eval``'s
scenes) is restored with Talk around you at More, and the hero waits an hour at a time (at most ``--waits`` turns)
until a conversation is open at their place that both speakers may be joined in. Each conversation found is then
joined twice from the same snapshot, once addressing its lead and once the other speaker, through ``POST /turn`` with
``addressee`` and ``joining`` (the strip's own request), on RPG's route (``--model``, ``--effort``).

Measured, per join: the HTTP status; whether the model's answer was shown or the plan's own line stood in for it
(``shown``); the answer's words; the other speaker's ``ALSO:`` line as written and whether it passed its check (the
turn's ``ConversationJoined.also_by``) or was dropped; and, for reading, the conversation's kind, its gist and what the
lead had to say. Whether an answer **continues the topic** (rather than restarting the talk) and whether the other
speaker answers **only with hearsay** are read by hand from the records, as the hearsay check of the word gate is; a
word overlap between the answer and the conversation's own words is reported beside them as a rough guide only.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_joining_talk_gate.py --model haiku --effort low --allow-database <db> \\
        --output docs/measurements/rpg-joining-talk-<date>.json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import rpg_intent_eval as E  # noqa: E402
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402

JOIN_LINES = ("Sorry to cut in. What's that you were saying?", "I couldn't help overhearing. Tell me more.",
              "Is that so? Go on.")
_STOP = frozenset("the a an and or of to in on at is was it that this for with as be by are were from they you your "
                  "i we he she his her their them me my what's what about not no but so if there here have has had "
                  "do does did just than then into out up down over all any some more most very can could would "
                  "should will one two".split())


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z']{4,}", text.casefold()) if word not in _STOP}


def _thread_view(row: dict[str, Any]) -> dict[str, Any]:
    """What a reader needs to judge a join: the kind, speakers, gist and the lead's own words."""
    keep = ("kind", "about", "lead_speaker", "speakers", "gist", "must_say", "topic_key", "place", "minute")
    return {key: copy.deepcopy(row[key]) for key in keep if key in row}


@gate_recorded
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--waits", type=int, default=4, help="the most hour-long waits a scene is given")
    parser.add_argument("--most", type=int, default=8, help="the most conversations joined")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args(argv)
    os.environ["OMNIX_RPG_NARRATIVE_WRITER_MODE"] = "deterministic"  # the waits' prose is not measured
    from tests.rehearsal.rpg import worlds as harness

    database = harness.require_disposable_database(args.allow_database)
    harness.bootstrap()
    catalog = json.loads((E.CORPUS / "catalog.json").read_text(encoding="utf-8"))
    started = time.perf_counter()
    runner = E.Worlds(catalog, play=True, provider="route", model=args.model, effort=args.effort)
    from app.apps.rpg.rules import ambient_talk as talk
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.session.turn import dialogue

    answers: list[Any] = []
    checked: list[dict[str, str]] = []
    real_answer, real_also = dialogue._answer, dialogue._also

    def answer(*arguments: Any, **keywords: Any) -> Any:
        shown = real_answer(*arguments, **keywords)
        answers.append(shown)
        return shown

    def also(*arguments: Any, **keywords: Any) -> dict[str, str]:
        passed = real_also(*arguments, **keywords)
        checked.append(passed)
        return passed

    dialogue._answer, dialogue._also = answer, also
    found: list[tuple[str, str, dict[str, Any], str]] = []  # (world, scene, snapshot, conversation id)
    waited: dict[str, int] = {}
    for world in ("starter", "aurelia"):
        runner.prepare(world)
        session_id = runner.sessions[world]
        for (named, scene), snapshot in list(runner.snapshots.items()):
            if named != world or len(found) >= args.most:
                continue
            runner.restore(session_id, snapshot)
            runner.client.post(f"/api/rpg/sessions/{session_id}/turn",
                               json={"command": "settings", "settings": {"ambient_talk": "more"}})
            for wait in range(args.waits):
                runner.turn(session_id, "wait an hour")
                waited[f"{world}/{scene}"] = wait + 1
                document = runner.harness.load(session_id)
                simulation = document["simulation_state"]
                here = hero_location(simulation)
                taken = {conversation for *_, conversation in found}
                ready = [key for key, row in sorted(talk.open_threads(simulation).items())
                         if key not in taken and row.get("place") == here and all(
                             talk.joinable(simulation, key, speaker) == "" for speaker in row.get("speakers") or ())]
                if ready:  # joined from this snapshot; the scene waits on for another (an hour apart at a place)
                    found.append((world, scene, document, ready[0]))
                    if len(found) >= args.most:
                        break
    os.environ.pop("OMNIX_RPG_NARRATIVE_WRITER_MODE", None)  # the joins read the model's own lines
    joins: list[dict[str, Any]] = []
    for index, (world, scene, snapshot, thread_id) in enumerate(found):
        row = talk.open_threads(snapshot["simulation_state"])[thread_id]
        lead = str(row.get("lead_speaker") or "")
        others = [speaker for speaker in row.get("speakers") or () if speaker != lead]
        for addressee in [lead, *others[:1]]:
            session_id = runner.sessions[world]
            runner.restore(session_id, snapshot)
            answers.clear()
            checked.clear()
            line = JOIN_LINES[(index + len(joins)) % len(JOIN_LINES)]
            calls_before = len(runner.model.calls)
            begun = time.perf_counter()
            response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn",
                                          json={"command": line, "addressee": addressee, "joining": thread_id})
            body = response.json() if response.status_code == 200 else {}
            visible = body.get("visible_response") if isinstance(body.get("visible_response"), dict) else {}
            shown = answers[-1] if answers else None
            passed = checked[-1] if checked else {}
            thread = _thread_view(row)
            own_words = _words(json.dumps(thread.get("gist")) + " " + json.dumps(thread.get("must_say"))
                               + " " + json.dumps(thread.get("about")))
            said = str(getattr(shown, "words", "") or "")
            joins.append({
                "world": world, "scene": scene, "conversation": thread_id, "thread": thread,
                "addressee": addressee, "addressed": "lead" if addressee == lead else "other", "line": line,
                "http": response.status_code, "ms": round((time.perf_counter() - begun) * 1000),
                "model_calls": len(runner.model.calls) - calls_before,
                "shown": bool(getattr(shown, "shown", False)), "said": said,
                "also_written": str(getattr(shown, "also", "") or ""), "also_passed": passed.get("line", ""),
                "also_by": passed.get("speaker_id", ""),
                "overlap": sorted(own_words & _words(said))[:12],
                "plain_text": str(visible.get("plain_text") or "")[:1500],
            })
    answered = [join for join in joins if join["http"] == 200]
    written_also = [join for join in answered if join["also_written"]]
    report = {
        "measurement": "the joining dialogue (ambient-talk.md, sections 6 and 15)",
        "measured_on": time.strftime("%Y-%m-%d"), "database": database,
        "model": {"provider": "route", "model": args.model, "effort": args.effort},
        "conversations": len(found), "waited": waited, "joins": len(joins),
        "summary": {
            "http_200": len(answered),
            "shown": sum(join["shown"] for join in answered),
            "fallback": sum(not join["shown"] for join in answered),
            "also_written": len(written_also),
            "also_passed": sum(bool(join["also_passed"]) for join in written_also),
            "with_overlap": sum(bool(join["overlap"]) for join in answered),
            "p50_ms": sorted(join["ms"] for join in answered)[len(answered) // 2] if answered else None,
        },
        "records": joins, "elapsed_s": round(time.perf_counter() - started, 1),
    }
    text = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in ("conversations", "waited", "joins", "summary")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
