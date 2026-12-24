"""The model gate of life stories (docs/rpg/design/life-stories.md, section 8): chapters written by a real model.

Two steps, so that the same chapters can be asked for again after a prompt changes:

    python scripts/rpg_life_stories_gate.py play market.json vesper.json --stories stories.txt --kept DIR
    python scripts/rpg_life_stories_gate.py ask --kept DIR --allow-database omnix_scratch --output gate.json --page page.md

``play`` uses no model. It plays the stories by the rules' own runs (``rpg_life_stories_runs``, and Bran's five ways from
``rpg_life_stories_bran``) and keeps the campaign as it stood when each chapter came. A line of ``--stories`` is
``world person hero seed`` or ``world bran WAY seed``, and may end with the days to play (100). ``person~other`` begins
with those two fallen out: quarrels are rare, so one is set and the rest is the rules'. ``ask`` has each chapter
written by the game's own call, in order, folds it into the campaign as a turn would, and reports what the rules and the
second call refused, with every chapter beside its brief: whether one tells more than its brief is for a reader to say.
"""
from __future__ import annotations

import argparse
import contextvars
import copy
import gzip
import json
import statistics
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from rpg_life_stories_bran import SAYS, WAYS, Bran  # noqa: E402
from rpg_life_stories_runs import Run  # noqa: E402
from tests.rehearsal.rpg import worlds  # noqa: E402
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402

DAYS = 100
KEPT_KEYS = ("simulation_state", "runtime_state", "setup_payload", "session_id", "manifest")


class _Kept:
    """A run that keeps the campaign as it stood when each chapter came, and stops with its first story."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.kept: list[dict[str, Any]] = []
        self.story = ""
        self.over = False
        super().__init__(*args, **kwargs)

    def _noted(self, was: dict[str, Any]) -> None:
        super()._noted(was)  # type: ignore[misc]
        if self.over:  # the next story of theirs is another
            return
        run: Any = self
        rows = [run.book["open"], *run.book["aside"], *run.book["over"]]
        story = next((row for row in rows if row and row["npc_id"] == run.person and self.story in ("", row["id"])), {})
        self.story = story.get("id", "")
        for row in story.get("chapters") or ([story["last"]] if story.get("last") else []):
            if row["n"] > (self.kept[-1]["n"] if self.kept else 0):
                document = {key: run.document[key] for key in KEPT_KEYS if key in run.document}
                self.kept.append({"n": row["n"], "day": row["day"] - run.first_day, "document": copy.deepcopy(document)})
        self.over = bool(story.get("end"))


class KeptRun(_Kept, Run):
    pass


class KeptBran(_Kept, Bran):
    pass


def play(path: str, person: str, hero: str, seed: int, out: str, days: int = DAYS) -> str:
    session = json.loads(Path(path).read_text(encoding="utf-8"))
    run: Any
    if person == "bran" and hero in WAYS:
        run = KeptBran(session, way=hero, seed=seed).lived(days)
    else:
        known = sorted(session["simulation_state"]["world_model"]["npcs"])
        named = [next(one for one in known if one.endswith(name)) for name in person.split("~")]
        run = KeptRun(session, person=named[0], hero=hero, seed=seed)
        for other in named[1:]:
            run.falls_out(other)
        while run.day - run.first_day < days and not (run.story and run.over):
            run.a_day()
    row = {"world": Path(path).stem, "person": run.person, "hero": hero, "seed": seed, "story": run.story,
           "did": getattr(run, "notes", None) or dict(run.done), "chapters": run.kept}
    name = f"{row['world']}-{run.person.rsplit(':', 1)[-1]}-{hero}-{seed}"
    with gzip.open(Path(out) / f"{name}.json.gz", "wt", encoding="utf-8") as file:
        json.dump(row, file)
    return f"{name}: {len(run.kept)} chapters"


HEARD = threading.local()  # what the call stored, and why its tries were refused: one story is one thread's


def _listen() -> None:
    """The game's own call, with its proposal kept here in place of the database."""
    from app.apps.rpg.narration.game_master import life_story_call as call

    written = call.written

    def heard(*args: Any) -> Any:
        answer = written(*args)
        HEARD.refusals = answer[1]
        return answer

    def record(_session: str, _document: Any, _key: str, _kind: str, payload: dict[str, Any], _reason: str) -> int:
        HEARD.payload = payload
        return 1

    setattr(call, "written", heard)
    setattr(call, "_record", record)
    setattr(call, "_asked_already", lambda *_: False)


def _as_told(document: dict[str, Any], story_id: str, told: list[Any]) -> dict[str, Any]:
    """The campaign with the chapters before this one as the model told them: the run was played without words."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.life_stories import telling

    for change in told:
        if telling.waiting(document["simulation_state"], change.story_id, change.n)[1]:
            document, _ = reduce(document, [change])
    for row in document["simulation_state"]["life_stories"]["over"]:  # it keeps the last, and what that is written from
        if row["id"] == story_id:
            row["wording"] = [{"n": change.n, "text": change.wording} for change in told if change.wording][-1:]
            row["goal"] = next((change.goal for change in told if change.goal), "")
            for one in row.get("earlier") or []:
                one |= next(({"title": change.title, "text": change.text} for change in told if change.n == one["n"]), {})
    return document


def ask(story: dict[str, Any], most: int) -> list[dict[str, Any]]:
    """Each chapter of a story by the game's own call, the ones before it as the model told them."""
    from app.apps.rpg.narration.game_master import life_story_call
    from app.apps.rpg.rules.life_stories import telling
    from app.apps.rpg.rules.life_stories.brief import brief_of, ways_of

    told: list[Any] = []
    rows = []
    for kept in story["chapters"][:most]:
        document = _as_told(kept["document"], story["story"], told)
        simulation = document["simulation_state"]
        found, row = telling.waiting(simulation, story["story"], kept["n"])
        if not row:
            continue
        brief, plainly = brief_of(simulation, found, row, ways_of(simulation, found, row)), telling.plainly(simulation, found, row)
        HEARD.refusals, started = [], time.perf_counter()
        life_story_call.write_life_chapter("gate", document, story["story"], kept["n"])
        took = round((time.perf_counter() - started) * 1000)
        folded = telling.fold_chapter(document, HEARD.payload)
        words = next((change for change in folded.changes if change.text and HEARD.payload.get("chapter")), None)
        rows.append({**{key: story[key] for key in ("world", "person", "hero", "seed")}, "n": kept["n"],
                     "day": kept["day"], "ms": took, "refusals": HEARD.refusals, "fold": folded.refused,
                     "failed": HEARD.payload.get("failed", ""),
                     "chapter": {"title": words.title, "text": words.text, "concern": words.wording, "goal": words.goal,
                                 "lead": words.lead} if words else {},
                     "plain": {"title": plainly.title, "text": plainly.text}, "brief": brief.data,
                     "sides": brief.sides, "caused": brief.caused})
        told.append(words or plainly)
        print(f"{story['world']} {story['person']} {story['hero']} {kept['n']}: {'told' if words else 'NOT TOLD'}, "
              f"{len(HEARD.refusals)} refused", flush=True)
    return rows


def report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ms = sorted(row["ms"] for row in rows)
    return {"chapters": len(rows), "told": sum(bool(row["chapter"]) for row in rows),
            "at_first_try": sum(bool(row["chapter"]) and not row["refusals"] for row in rows),
            "refused_at_the_fold": [row["fold"] for row in rows if row["fold"]],
            "failed": dict(Counter(row["failed"] for row in rows if row["failed"])),
            "tries_refused": dict(Counter(len(row["refusals"]) for row in rows)),
            "call_ms": {"median": statistics.median(ms), "max": ms[-1]} if ms else {}}


def page(rows: list[dict[str, Any]], stories: list[dict[str, Any]]) -> str:
    lines = ["# Life stories, as a model tells them", ""]
    for story in stories:
        mine = [row for row in rows if all(row[key] == story[key] for key in ("world", "person", "hero", "seed"))]
        name = mine[0]["brief"]["PERSON"]["name"] if mine else story["person"]
        lines += [f"## {name}: {SAYS.get(story['hero'], story['hero'])}", "",
                  f"*{story['world']}, seed {story['seed']}.*", ""]
        for row in mine:
            words = row["chapter"] or row["plain"]
            lines += [f"**{row['n']}. {words['title']}** (day {row['day']})", "", words["text"], ""]
            if words.get("concern"):
                lines += [f"*What it is about: {words['concern']}*", ""]
            if not row["chapter"]:
                lines += ["*(In code's words: the model's were refused.)*", ""]
        if isinstance(story["did"], list):
            lines += ["What the hero did:", "", *(f"- {note}" for note in story["did"]), ""]
    return "\n".join(lines)


def _ask_all(args: argparse.Namespace) -> None:
    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    worlds.install_counting_provider(model=args.model, effort=args.effort)
    _listen()
    stories = []
    for path in sorted(path for path in args.kept.glob("*.json.gz") if args.only in path.name):
        with gzip.open(path, "rt", encoding="utf-8") as file:
            stories.append(json.load(file))
    began = time.perf_counter()
    with ThreadPoolExecutor(args.jobs) as pool:
        waits = [pool.submit(contextvars.copy_context().run, ask, story, args.most) for story in stories]
        rows = [row for one in waits for row in one.result()]
    result = {"schema_version": 1, "measurement": "RPG life stories: chapters written from their briefs",
              "measured_on": date.today().isoformat(), "provider": {"model": args.model, "effort": args.effort},
              "elapsed_s": round(time.perf_counter() - began, 1), **report(rows), "rows": rows}
    if args.output:
        args.output.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    if args.page:
        args.page.write_text(page(rows, stories) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, indent=1))


def _play_all(args: argparse.Namespace) -> None:
    args.kept.mkdir(parents=True, exist_ok=True)
    paths = {Path(path).stem: path for path in args.campaigns}
    todo = [line.split() for line in args.stories.read_text(encoding="utf-8").splitlines() if line.strip()]
    with ProcessPoolExecutor(args.jobs) as pool:
        for one in as_completed([pool.submit(play, paths[world], person, hero, int(seed), str(args.kept),
                                             *map(int, days)) for world, person, hero, seed, *days in todo]):
            print(one.result(), flush=True)


@gate_recorded
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("play", "ask"))
    parser.add_argument("campaigns", nargs="*", help="play: whole launched session documents")
    parser.add_argument("--stories", type=Path, help="play: the stories, one in a line")
    parser.add_argument("--kept", type=Path, required=True, help="where the played stories are kept")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--only", default="", help="ask: part of the names of the stories to ask for")
    parser.add_argument("--most", type=int, default=99, help="ask: this many chapters of each story")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low", choices=("", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--page", type=Path)
    add_recording_options(parser)
    args = parser.parse_args()
    (_play_all if args.step == "play" else _ask_all)(args)


if __name__ == "__main__":
    main()
