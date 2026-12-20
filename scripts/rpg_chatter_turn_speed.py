"""What chatter adds to a turn (docs/rpg/design/npc-chatter.md, section 11, "Turns stay fast").

Thirty turns are sent while a conversation is being written, each beside the same turn with chatter off, the two in
changing order. Measured: the time a turn spends making chatter stop (at most 50 ms, every time), and how long after
it was sent its first model call had its answer. The second figure is a gate only on a model of this computer, where the
two share the graphics card; a hosted one's says more about the service.

    OMNIX_RPG_GATE_PROVIDER=lmstudio OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_chatter_turn_speed.py --model <loaded model> --output <file>
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
import statistics
import sys
import threading
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402

LINES = ("I look around the room.", "I tap a slow rhythm on the table.", "I warm my hands at the fire.",
         "I listen at the window.", "I count the beams in the ceiling.", "I hum a tune to myself.")


class _Timed:
    """The provider, noting when each call that isn't chatter's was answered."""

    def __init__(self, inner: Any) -> None:
        self._inner, self.answered, self.chatting = inner, [], threading.Event()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def chat_completion(self, messages: Any, *args: Any, **kwargs: Any) -> Any:
        from app.apps.rpg.narration.chatter_lines import SYSTEM

        chatter = bool(messages) and messages[0].content == SYSTEM.text
        if chatter:
            self.chatting.set()
        answer = self._inner.chat_completion(messages, *args, **kwargs)
        if not chatter:
            self.answered.append(time.monotonic())
        return answer


@gate_recorded
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--pairs", type=int, default=30)
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args()
    from tests.rehearsal.rpg import worlds

    from app.apps.rpg.session import chatter, chatter_hold
    from app.persistence.unit_of_work import unit_of_work
    from app.providers import service

    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    real = {name: getattr(service, name) for name in ("get_provider", "get_routed_provider")}
    worlds.install_scripted_model()  # for the launch alone
    session_id = worlds.launch("starter")
    for name, value in real.items():
        setattr(service, name, value)
    timed = _Timed(worlds.install_counting_provider(model=args.model, effort=args.effort))
    service.get_provider = service.get_routed_provider = lambda *_, **__: timed
    stopping: list[float] = []

    def measured(call: Any) -> Any:
        def run(*values: Any) -> Any:
            started = time.perf_counter()
            try:
                return call(*values)
            finally:
                stopping.append(time.perf_counter() - started)
        return run

    chatter_hold.stop_chatter = measured(chatter_hold.stop_chatter)
    chatter_hold.keep_chatter_away = measured(chatter_hold.keep_chatter_away)
    client = worlds.turn_client()

    def turn(number: int, *, talking: bool) -> dict[str, Any]:
        thread = None
        if talking:
            with unit_of_work() as work:
                work.connection.execute("UPDATE omnix_rpg_chatter_state SET claimed_at = claimed_at - interval '1 minute',"
                                        " failures = 0, pairs_jsonb = '{}'::jsonb WHERE campaign_id = %s", (session_id,))
                work.commit()
            timed.chatting.clear()
            answers: list[dict[str, Any]] = []
            thread = threading.Thread(target=lambda: answers.append(chatter.make_conversation(session_id)))
            thread.start()
            if not timed.chatting.wait(2):
                thread.join(10)
                print(f"pair {number}: no conversation to stop ({answers[0]['reason'] if answers else 'none'})", flush=True)
                return {}
            time.sleep((0.1, 0.4, 0.8)[number % 3])
        timed.answered.clear()
        stopping.clear()
        started = time.monotonic()
        answer = client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": LINES[number % len(LINES)]})
        answer.raise_for_status()
        if thread is not None:
            thread.join(10)
        return {"stopping_ms": round(sum(stopping) * 1000, 2), "turn_s": round(time.monotonic() - started, 3),
                "first_answer_s": round(timed.answered[0] - started, 3) if timed.answered else None}

    turn(0, talking=False)  # loaded and warm
    pairs = []
    for number in range(args.pairs):
        order = (True, False) if number % 2 else (False, True)
        told = {talking: turn(number, talking=talking) for talking in order}
        if told[True]:
            pairs.append({"with": told[True], "without": told[False]})
    added = [pair["with"]["first_answer_s"] - pair["without"]["first_answer_s"] for pair in pairs
             if pair["with"]["first_answer_s"] and pair["without"]["first_answer_s"]]
    report = {
        "date": date.today().isoformat(), "provider": worlds.provider_identity(), "pairs": len(pairs),
        "stopping_ms_max": max(pair["with"]["stopping_ms"] for pair in pairs),
        "first_answer_added_s_median": round(statistics.median(added), 3) if added else None,
        "first_answer_added_over_half_a_second": sum(value > 0.5 for value in added), "compared": len(added),
        "turns": pairs}
    if args.output:
        args.output.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "turns"}, indent=1))


if __name__ == "__main__":
    main()
