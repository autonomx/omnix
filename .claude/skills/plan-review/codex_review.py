"""One round of a plan's review by Codex, read-only, with a verdict code can act on.

    python .claude/skills/plan-review/codex_review.py PLAN                      the first round, or the next one
    python .claude/skills/plan-review/codex_review.py PLAN --replies FILE       the next round, with the answers given
    python .claude/skills/plan-review/codex_review.py PLAN --status             what is open, without a review

Every round of a plan is one Codex session, so Codex remembers what it said. The rounds are kept in
resources/cache/plan-review/<plan>/ (not tracked), so a review can go on in another Claude session.

Whether the review is settled is counted here from the findings, not taken from the verdict alone.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BRIEF = HERE / "review-brief.md"
SCHEMA = HERE / "review-schema.json"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
HOLDS_BACK = ("blocking", "major")


class ReviewError(RuntimeError):
    """A round that gave no review."""


def find_codex() -> str:
    """The `codex` on PATH, or the newest one the VS Code extension brought along."""

    on_path = shutil.which("codex")
    if on_path:
        return on_path
    name = "codex.exe" if os.name == "nt" else "codex"
    found = list((Path.home() / ".vscode" / "extensions").glob(f"openai.chatgpt-*/bin/*/{name}"))
    if not found:
        raise ReviewError("Codex wasn't found on PATH or in the VS Code extension folder.")
    return str(max(found, key=lambda path: _version(path.parents[2].name)))


def _version(folder: str) -> tuple[int, ...]:
    match = re.match(r"openai\.chatgpt-([\d.]+)", folder)
    return tuple(int(part) for part in match.group(1).split(".") if part) if match else ()


def user_choices() -> dict[str, str]:
    """The model and the Windows sandbox kind from the user's own Codex settings. Nothing else is read from them."""

    path = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
    try:
        config = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    chosen = {"model": config.get("model"), "windows.sandbox": (config.get("windows") or {}).get("sandbox")}
    return {key: value for key, value in chosen.items() if isinstance(value, str)}


def codex_command(codex: str, thread: str | None, out: Path, effort: str, model: str | None) -> list[str]:
    """The user's settings are left out, since their plugins and tool servers run outside the read-only sandbox."""

    settings = user_choices()
    if model:
        settings["model"] = model
    settings |= {
        "sandbox_mode": "read-only",
        "approval_policy": "never",
        "model_reasoning_effort": effort,
        "web_search": "disabled",
    }
    command = [codex, "exec", *(["resume"] if thread else []), "--ignore-user-config"]
    for key, value in settings.items():
        command += ["-c", f"{key}={json.dumps(value)}"]
    for feature in ("apps", "plugins", "multi_agent"):
        command += ["-c", f"features.{feature}=false"]
    command += ["--json", "--output-schema", str(SCHEMA), "-o", str(out)]
    return [*command, *([thread] if thread else []), "-"]


def first_prompt(plan: str, focus: str) -> str:
    return "\n\n".join(
        part
        for part in (
            BRIEF.read_text(encoding="utf-8"),
            f"# This review\n\nReview the plan `{plan}` in this repository. This is round 1. "
            "Name your findings R1-1, R1-2 and so on. `earlier_findings` is empty in this round.",
            f"The owner asks you to look at this above all: {focus}" if focus else "",
        )
        if part
    )


def next_prompt(plan: str, number: int, diff: str, replies: str, open_ids: list[str], focus: str) -> str:
    if len(diff) > 60_000:
        diff = diff[:60_000] + "\n[cut here; read the plan for the rest]"
    return "\n\n".join(
        part
        for part in (
            f"This is round {number} of the review of `{plan}`, by the same brief. Read the plan again as it is now, "
            "check the changes against the code, and check what they touch elsewhere in the plan. Do both passes of the brief "
            "over the changed rules.",
            f"Findings still open: {', '.join(open_ids)}. Give every one of them an entry in `earlier_findings`."
            if open_ids
            else "No finding is open, so `earlier_findings` is empty.",
            f"New findings are named R{number}-1, R{number}-2 and so on. Where a point was not taken, weigh the reason "
            "on its merits: withdraw the finding if the reason holds, and keep it open if it doesn't.",
            f"The owner asks you to look at this above all: {focus}" if focus else "",
            f"# What was done about your findings\n\n{replies}" if replies else "",
            f"# What changed in the plan since your last round\n\n```diff\n{diff}\n```"
            if diff
            else "The plan's text hasn't changed since your last round.",
        )
        if part
    )


def ledger(rounds: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every finding so far with its state. One a later round says nothing about stays open."""

    findings: dict[str, dict[str, Any]] = {}
    for entry in rounds:
        for earlier in entry["review"]["earlier_findings"]:
            if earlier["id"] in findings:
                findings[earlier["id"]] |= {"status": earlier["status"], "note": earlier["note"]}
        for finding in entry["review"]["findings"]:
            key = finding["id"]
            if key in findings:  # an id used twice must not hide the finding that had it first
                key = f"{key} (round {entry['round']})"
            findings[key] = {**finding, "id": key, "status": "open", "note": "", "round": entry["round"]}
    return findings


def open_findings(rounds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [finding for finding in ledger(rounds).values() if finding["status"] == "open"]


def is_settled(rounds: list[dict[str, Any]]) -> bool:
    if not rounds or rounds[-1]["review"]["verdict"] != "satisfied":
        return False
    if not all(any(entry["review"].get(one) for entry in rounds) for one in ("checked", "cases")):
        return False  # a pass was left out: the code, or the plan's own logic
    return not any(finding["severity"] in HOLDS_BACK for finding in open_findings(rounds))


def read_events(path: Path) -> tuple[str | None, dict[str, int], str]:
    """The session's id, the tokens used and the last error of one run."""

    thread, usage, error = None, {}, ""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "thread.started":
            thread = event.get("thread_id")
        elif kind == "turn.completed":
            usage = event.get("usage") or {}
        elif kind == "turn.failed":
            error = str((event.get("error") or {}).get("message") or event)
        elif kind == "error":
            error = str(event.get("message") or event)
    return thread, usage, error


def run_codex(command: list[str], prompt: str, repo: Path, events: Path) -> None:
    errors = events.with_suffix(".err")
    with events.open("wb") as out, errors.open("wb") as err:
        process = subprocess.Popen(command, cwd=repo, stdin=subprocess.PIPE, stdout=out, stderr=err)
        print(f"Codex is reviewing (process {process.pid}); its steps are in {events}", flush=True)
        try:
            process.communicate(prompt.encode("utf-8"))
        except BaseException:
            process.kill()
            raise
    if process.returncode:
        _, _, error = read_events(events)
        tail = errors.read_text(encoding="utf-8", errors="replace")[-800:]
        raise ReviewError(f"Codex stopped with code {process.returncode}: {error or tail}")


def report(state: dict[str, Any]) -> str:
    rounds = state["rounds"]
    if not rounds:
        return "No round has been run."
    last = rounds[-1]
    review = last["review"]
    still_open = open_findings(rounds)
    lines = [
        f"ROUND {last['round']} ({last['effort']} effort, {last['minutes']} min): {review['verdict']}",
        f"SETTLED: {'yes' if is_settled(rounds) else 'no'}",
        "OPEN: " + ", ".join(f"{sum(f['severity'] == s for f in still_open)} {s}" for s in (*HOLDS_BACK, "minor")),
        "",
        review["summary"],
        "",
        f"CHECKED IN THE CODE THIS ROUND: {len(review['checked'])}",
        *(f"- {check['result']}: {check['claim']} ({check['where']})" for check in review["checked"]),
        "",
        f"CASES WALKED THROUGH THE PLAN'S RULES: {len(review.get('cases', []))}",
        *(f"- {case['result']}: {case['rule']}: {case['case']}" for case in review.get("cases", [])),
        "",
    ]
    for earlier in review["earlier_findings"]:
        lines.append(f"- {earlier['id']}: {earlier['status']}. {earlier['note']}")
    for finding in still_open:
        lines += [
            "",
            f"[{finding['id']}] {finding['severity'].upper()}, {finding['section']}: {finding['title']}",
            f"  Problem: {finding['problem']}",
            f"  Evidence: {finding['evidence']}",
            f"  Suggestion: {finding['suggestion']}",
        ]
    for title, items in (("QUESTIONS FOR THE OWNER", "owner_questions"), ("NOT CHECKED", "not_checked")):
        if review[items]:
            lines += ["", title, *(f"- {item}" for item in review[items])]
    return "\n".join(lines)


def git_root(plan: Path) -> Path:
    done = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=plan.parent, capture_output=True, text=True, check=True
    )
    return Path(done.stdout.strip()).resolve()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--replies", type=Path, help="what was done about each finding of the last round")
    parser.add_argument("--focus", default="", help="something the owner wants looked at above all")
    parser.add_argument("--effort", choices=EFFORTS, help="max for the first round and high after it, unless given")
    parser.add_argument("--model", help="instead of the model in the user's Codex settings")
    parser.add_argument("--fresh", action="store_true", help="a new reviewer; the earlier rounds are set aside")
    parser.add_argument("--status", action="store_true", help="show where the review stands and stop")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

    plan = args.plan.resolve()
    if not plan.is_file():
        parser.error(f"there is no plan at {plan}")
    repo = git_root(plan)
    name = plan.relative_to(repo).as_posix()
    folder = repo / "resources" / "cache" / "plan-review" / name.removesuffix(plan.suffix).replace("/", "__")
    state_path = folder / "state.json"
    state: dict[str, Any] = {"plan": name, "thread": None, "rounds": []}
    if state_path.is_file():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    if args.status:
        print(report(state))
        return 0
    if args.fresh and folder.exists():
        folder.rename(folder.with_name(f"{folder.name}.{time.strftime('%Y%m%d-%H%M%S')}"))
        state = {"plan": name, "thread": None, "rounds": []}
    folder.mkdir(parents=True, exist_ok=True)

    text = plan.read_text(encoding="utf-8")
    number = len(state["rounds"]) + 1
    effort = args.effort or ("max" if number == 1 else "high")
    if number == 1:
        state["thread"] = None
        prompt = first_prompt(name, args.focus)
    else:
        before = (folder / f"round-{number - 1}.plan.md").read_text(encoding="utf-8")
        diff = "\n".join(difflib.unified_diff(before.splitlines(), text.splitlines(), "before", "now", lineterm="", n=2))
        replies = args.replies.read_text(encoding="utf-8") if args.replies else ""
        prompt = next_prompt(name, number, diff, replies, [f["id"] for f in open_findings(state["rounds"])], args.focus)

    (folder / f"round-{number}.prompt.md").write_text(prompt, encoding="utf-8")
    out, events = folder / f"round-{number}.review.json", folder / f"round-{number}.events.jsonl"
    out.unlink(missing_ok=True)
    started = time.monotonic()
    try:
        run_codex(codex_command(find_codex(), state["thread"], out, effort, args.model), prompt, repo, events)
        thread, usage, error = read_events(events)
        if not out.is_file():  # an error alone may be a lost connection that Codex got over
            raise ReviewError(error or "Codex ended without a review.")
        review = json.loads(out.read_text(encoding="utf-8"))
    except (ReviewError, json.JSONDecodeError) as problem:
        print(f"NO REVIEW: {problem}\nNothing was counted as a round; run the same command to try again.")
        return 1

    (folder / f"round-{number}.plan.md").write_text(text, encoding="utf-8")
    state["thread"] = thread or state["thread"]
    state["rounds"].append(
        {
            "round": number,
            "effort": effort,
            "minutes": round((time.monotonic() - started) / 60, 1),
            "usage": usage,
            "review": review,
        }
    )
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    print(report(state))
    if plan.read_text(encoding="utf-8") != text:
        print("\nTHE PLAN CHANGED WHILE IT WAS BEING READ. The next round's changes are counted from the text before that.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
