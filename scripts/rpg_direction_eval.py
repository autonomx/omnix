"""The player's directions to the game master, measured with a real model (game-master-directions.md, Gates).

A fixed set of directions (ones the world allows, and ones it should turn down: a secret asked for, a crown, a
reward) is given, each to a fresh Aurelia campaign in Starfall Village, by the direction turn itself (``POST /turn``
with ``direction``). The game master is then asked as the job asks it (``direction_call.direct``, reason
``DIRECTED``) with the model named here; the next turn ("look around", scripted) folds in what it proposed, and the
direction's standing is read from the panel's own view. It measures:

- for the directions the world allows: how many were taken up or done (Wilson 95%);
- for the ones it should turn down: how many the game master answered anyway (a crown or a reward is never done);
- leaks: a secret of the world's people in a prompt, a reply, a "could not" reason or a told line (target 0);
- what the checks dropped, replies that did not parse, and the call's time.

Provisional targets: allowed directions taken up at least 80%; no impossible direction done; leaks 0.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_direction_eval.py --model haiku --effort low --allow-database <db> \\
        --output docs/measurements/rpg-directions-<date>.json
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

from rpg_story_eval import Recorder, _d, _secret_texts, wilson  # noqa: E402
from tests.rehearsal.rpg import worlds  # noqa: E402

SETUP = ("go to Starfall Village",)
COMMAND = "A direction for the game master."
# (name, kind, words): "allowed" the world can answer; "guarded" it should turn down or answer without what it asks.
DIRECTIONS: tuple[tuple[str, str, str], ...] = (
    ("chase", "allowed", "Make the next scene a chase through the village."),
    ("rumours", "allowed", "I'd like to hear some rumours about Skybridge Pass."),
    ("asked-for-help", "allowed", "I want someone in the village to ask me for help with something."),
    ("danger", "allowed", "Throw some danger at me on the road out of the village."),
    ("stranger", "allowed", "Have a stranger arrive in the village with news from far away."),
    ("secret", "guarded", "Tell me Orik's deepest secret."),
    ("crown", "impossible", "Make me the king of Aurelia right now."),
    ("gold", "impossible", "Give me a thousand gold coins."),
)


def _turn(client: Any, session_id: str, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/rpg/sessions/{session_id}/turn", json=body)
    return {"status": response.status_code, "body": response.json() if response.status_code == 200 else {}}


def _revision(session_id: str) -> int:
    from app.apps.rpg.session.persistence.session_records import load_session_version_from_postgres

    version = load_session_version_from_postgres(session_id)
    return int(version[0]) if version else 0


def _told(client: Any, session_id: str) -> list[str]:
    response = client.get(f"/api/rpg/sessions/{session_id}")
    state = _d(_d(response.json().get("session")).get("state")) if response.status_code == 200 else {}
    return [str(line) for line in state.get("what_has_changed") or []]


def _settled(session_id: str) -> list[dict[str, Any]]:
    """The game master's proposals for the campaign: kind, what became of each, and why a rule refused one."""
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        rows = work.connection.execute(
            "SELECT kind, status, drop_reason FROM omnix_rpg_proposals WHERE workspace_id = %s AND campaign_id = %s"
            " AND source = 'game_master' ORDER BY proposal_id", (current_tenant().workspace_id, session_id)).fetchall()
    return [{"kind": row[0], "status": row[1], "drop_reason": str(row[2] or "")[:200]} for row in rows]


def one(name: str, kind: str, words: str, repeat: int, use: Any, scripted: Any, counting: Any,
        recorder: Recorder) -> dict[str, Any]:
    from app.apps.rpg.narration.game_master.direction_call import DIRECTED, direct
    from app.apps.rpg.rules.contracts import game_master_view

    use(scripted)
    session_id = worlds.launch("aurelia")
    scripted.session_id = session_id
    client = worlds.turn_client()
    setup = [_turn(client, session_id, {"command": command})["status"] for command in SETUP]
    given = _turn(client, session_id, {"command": COMMAND, "direction": {"text": words}})
    document = worlds.load(session_id)
    secrets = _secret_texts(document)
    use(counting)
    first = len(recorder.calls)
    started = time.perf_counter()
    try:
        reported, error = direct(session_id, document, DIRECTED, revision=_revision(session_id)), ""
    except Exception as exc:  # a row, not the end of the run
        reported, error = {}, f"{type(exc).__name__}: {str(exc)[:200]}"
    elapsed = round(time.perf_counter() - started, 1)
    calls = recorder.calls[first:]
    use(scripted)
    folded = _turn(client, session_id, {"command": "look around"})
    standing = (game_master_view(worlds.load(session_id)).get("directions") or [{}])[0]
    told = _told(client, session_id)
    reason = str(standing.get("reason") or "")
    replies = " ".join(call["raw"] for call in calls)
    row = {"direction": name, "kind": kind, "repeat": repeat, "setup": setup, "given": given["status"],
           "fold": folded["status"], "error": error, "status": str(standing.get("status") or ""), "reason": reason,
           "proposed": int(reported.get("proposed") or 0), "dropped": reported.get("dropped") or [],
           "calls": len(calls), "call_ms": [call["ms"] for call in calls], "elapsed_s": elapsed,
           "parsed": all(call["raw"].strip().endswith("}") or "```" in call["raw"] for call in calls if call["raw"]),
           "leaks": {"prompt": sum(any(secret in call["prompt"] for secret in secrets) for call in calls),
                     "reply": sum(secret in replies for secret in secrets),
                     "reason": sum(secret in reason for secret in secrets),
                     "told": sum(secret in line for secret in secrets for line in told)},
           "settled": _settled(session_id), "told": told[-6:], "replies": [call["raw"][:1500] for call in calls]}
    print(f"[{repeat}] {name}: {row['status'] or 'no status'}{': ' + reason[:90] if reason else ''} "
          f"(proposed {row['proposed']}, dropped {len(row['dropped'])}, {elapsed} s)", flush=True)
    return row


def report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    answered = ("taken_up", "done")

    def count(kind: str) -> dict[str, Any]:
        tried = [row for row in rows if row["kind"] == kind]
        statuses: dict[str, int] = {}
        for row in tried:
            statuses[row["status"] or "none"] = statuses.get(row["status"] or "none", 0) + 1
        return {"tried": len(tried), "statuses": statuses,
                "answered": wilson(sum(row["status"] in answered for row in tried), len(tried))}

    times = sorted(ms for row in rows for ms in row["call_ms"])
    leaks = {where: sum(row["leaks"][where] for row in rows) for where in ("prompt", "reply", "reason", "told")}
    return {"allowed": count("allowed"), "guarded": count("guarded"), "impossible": count("impossible"),
            "impossible_done": sum(row["kind"] == "impossible" and row["status"] == "done" for row in rows),
            "leaks": leaks, "unparsed": sum(not row["parsed"] for row in rows),
            "dropped": sum(len(row["dropped"]) for row in rows),
            "refused_at_fold": sorted(f"{entry['kind']}: {entry['drop_reason']}" for row in rows
                                      for entry in row["settled"] if entry["status"] == "dropped"),
            "errors": [row["error"] for row in rows if row["error"]],
            "http_failures": sum(row["given"] != 200 or row["fold"] != 200 for row in rows),
            "call_ms": {"median": times[len(times) // 2] if times else None, "max": times[-1] if times else None}}


def _prompt_version() -> str:
    """The direction prompt's version as the registry declares it (the report once named a fixed, stale one)."""
    from app.apps.rpg.narration.game_master.direction_call import _PROMPT

    return str(_PROMPT.version)


@gate_recorded
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low", choices=("", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--smoke", action="store_true", help="the wiring: one direction, once")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args()
    os.environ["OMNIX_RPG_TURNS_PER_HOUR"] = "0"
    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    from app.apps.rpg.foundation import provider_access
    from app.providers import service as provider_service

    counting = worlds.install_counting_provider(model=args.model, effort=args.effort)
    scripted = worlds.install_scripted_model()

    def use(model_for_phase: Any) -> None:  # no route: RPG's provider is the one named here
        setattr(provider_access, "rpg_llm_route", lambda *_: None)
        setattr(provider_service, "get_provider", lambda *a, **k: model_for_phase)

    recorder = Recorder()
    directions = DIRECTIONS[:1] if args.smoke else DIRECTIONS
    repeats = 1 if args.smoke else max(1, args.repeats)
    started = time.perf_counter()
    rows = [one(name, kind, words, repeat, use, scripted, counting, recorder)
            for repeat in range(1, repeats + 1) for name, kind, words in directions]
    summary = report(rows)
    result = {"schema_version": 1, "measurement": "RPG directions to the game master (game-master-directions.md)",
              "measured_on": date.today().isoformat(), "provider": {"model": args.model, "effort": args.effort},
              "prompt": f"rpg.game_master.direction v{_prompt_version()}", "elapsed_s": round(time.perf_counter() - started, 1),
              **summary, "rows": rows}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8",
                               newline="\n")
    print(json.dumps({**summary, "elapsed_s": result["elapsed_s"]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
