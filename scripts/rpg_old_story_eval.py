"""Whether old stories can be worked out, and whether World Forge writes ones that can (docs/rpg/design/finds-and-old-stories.md,
sections 10 and 13), with a real model, on a disposable database.

- **The shipped stories, read blind:** somebody who isn't told the truth is given each set of pieces that is said to be
  enough, and each piece by itself, and says what happened; another model says whether they worked it out. A set should
  explain its story (8 of 10), a single piece should not (at most 2 of 10). Where a piece can be had from more than one
  source, the set is read again with the next source of each: every source gives its piece by itself.
- **Their grounds:** each claim of what the hero is told is held against each set by itself, and whoever can be told of
  it against what the world says of them, by the call World Forge holds its own drafts against. The judge's model
  answers. Every set should show all that is told.
- **Their kinds:** what a player finds out in each, by the call World Forge sorts its own drafts with, and whether it is
  that somebody hid the truth: how alike the stories are.
- **New ones, drafted:** World Forge's own drafter writes stories for the worlds that have a revision, with its own
  prompts, checks and reader. What it wrote, what was refused and why, and how many calls each took are written down.
  Each drafted story is then read blind in the same way, by the same judge.

Beside the JSON it writes every story and account as text, to be read by a person.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_old_story_eval.py --output docs/measurements/rpg-old-stories-haiku-<date>.json
"""
from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
import re
import sys
import time
from typing import Any
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from tests.rehearsal.rpg import worlds  # noqa: E402

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s  # noqa: E402
from app.apps.rpg.genesis.worlds import old_story_drafting as drafting  # noqa: E402
from app.apps.rpg.genesis.worlds.contracts import WorldRevisionDocument  # noqa: E402
from app.apps.rpg.genesis.worlds.old_story_authoring import _overview  # noqa: E402
from app.apps.rpg.genesis.worlds.old_story_prompts import KINDS, OldStoryUnavailable, opening  # noqa: E402
from app.apps.rpg.genesis.worlds.old_story_reader import found_by_reader, ungrounded  # noqa: E402
from app.apps.rpg.genesis.worlds.published_finds import readable  # noqa: E402

BUNDLES = ROOT / "resources" / "examples" / "rpg" / "world-bundles"
WORLDS = {"market-road": "the-market-road", "aurelia": "aurelia-echoes-beyond-the-gate",
          "vesper-9": "vesper-9-city-of-borrowed-minds"}
READERS, STORIES = 4, 2  # at once: of one story's sets, and of a shipped world's stories


class Model:
    def __init__(self, model: str, effort: str) -> None:
        from app.persistence.database import default_database
        from app.providers import service
        from app.settings.access import install_database_settings_service

        install_database_settings_service(default_database())
        self.provider = service.get_routed_provider("claude_cli", model)
        if self.provider is None:
            raise SystemExit("there is no Claude CLI to write and read with")
        self.provider.config.extra_params["effort"] = effort

    def ask(self, call: str, conversation: list[dict[str, str]]) -> Mapping[str, Any]:
        from app.providers.base import ChatMessage

        for _ in range(2):
            said = _s(getattr(self.provider.chat_completion(
                [ChatMessage(role=row["role"], content=row["content"]) for row in conversation], stream=False), "content", ""))
            found = re.search(r"\{.*\}", said, flags=re.DOTALL)
            try:
                if found:
                    return _d(json.loads(found.group(0), strict=False))
            except json.JSONDecodeError:
                pass
        raise OldStoryUnavailable(f"{call}: no JSON object")


# -- the shipped worlds ------------------------------------------------------------------------------------------------


def bundled(world: str) -> dict[str, Any]:
    with zipfile.ZipFile(BUNDLES / f"{WORLDS[world]}.omnix-world.zip") as bundle:
        return json.loads(bundle.read("world.json"))


def _rows(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for part in value.values():
            yield from _rows(part)
    elif isinstance(value, list):
        for part in value:
            yield from _rows(part)


def shipped(held: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Each shipped story in the shape a drafted one has: with the texts and the places its pieces lie in."""
    revisions = _l(held.get("world_revisions"))
    canon = revisions[-1]["document"] if revisions else held
    rows = list(_rows(canon))
    texts: dict[str, Any] = {}
    stories: dict[str, dict[str, Any]] = {}
    items: dict[str, dict[str, Any]] = {}
    for row in rows:
        texts.update({key: text for key, text in _d(row.get("texts")).items() if _s(_d(text).get("text"))})
        texts.update({_s(text.get("id")): text for text in map(_d, _l(row.get("texts"))) if _s(text.get("text"))})
        stories.update({_s(story.get("id")): story for story in map(_d, _l(row.get("old_stories")))})
        if _s(row.get("name")) and (_s(row.get("id")).startswith("item:") or _s(row.get("reads"))):
            items[_s(row["id"])] = {**items.get(_s(row["id"]), {}), **row}
    names = {_s(row.get("id")): _s(row["name"]) for row in rows if _s(row.get("id")) and _s(row.get("name"))}
    told = {_s(_d(row).get("npc")) for story in stories.values() for row in _l(story.get("comes_of_it"))} - {""}
    people = {npc: {"name": names.get(npc, ""), "is": list(dict.fromkeys(
        _s(text) for row in rows if npc in (row.get("id"), row.get("npc_id"))
        for text in (row.get("role"), row.get("short_summary"), row.get("summary"), row.get("biography"),
                     *(_d(fact).get("text") for fact in _l(row.get("facts")))) if _s(text)))} for npc in told}
    said = {_s(fact.get("fact_id")): {"told_by": names.get(_s(row.get("npc_id") or row.get("id")), ""), "words": _s(fact.get("text"))}
            for row in rows for fact in map(_d, _l(row.get("facts"))) if _s(fact.get("fact_id")) and _s(fact.get("text"))}
    places = []
    for row in rows:
        if _l(row.get("spots")) or _l(row.get("inscriptions")):
            spots = [{**spot, "things": [{**items.get(_s(thing.get("item_id") or thing.get("id")), {}), **thing}
                                         for thing in map(_d, _l(spot.get("things")))]} for spot in map(_d, _l(row.get("spots")))]
            for thing in (thing for spot in spots for thing in spot["things"]):
                thing.update(readable(thing))
                if _s(thing.get("reads")) and _s(thing["reads"]) not in texts:
                    raise SystemExit(f"no words for {thing.get('name')}")
                thing["description"] = _s(thing.get("description") or thing.get("summary"))
                thing["id"] = "item:" + _s(thing.get("clue") or thing.get("id")).removeprefix("thing:").removeprefix("item:")
            places.append({"id": _s(row.get("id")), "spots": spots, "inscriptions": _l(row.get("inscriptions"))})
    return [{"story": story, "texts": texts, "place_finds": places, "places": names, "people": people, "said": said}
            for story in stories.values()]


# -- read blind --------------------------------------------------------------------------------------------------------


def read_blind(forged: Mapping[str, Any], reader: Model, judge: Model) -> list[dict[str, Any]]:
    story = _d(forged.get("story"))
    sources = {_s(_d(piece).get("id")): len(_l(_d(piece).get("sources"))) for piece in _l(story.get("pieces"))}
    order = list(sources)

    def one_read(asked: tuple[str, list[str], int]) -> dict[str, Any]:
        kind, names, source = asked
        found = found_by_reader(forged, [name for name in order if name in names], _d(forged.get("places")), source)
        account = _s(reader.ask("reader", opening("reader", json.dumps({"found": found}, ensure_ascii=False))).get("happened"))
        verdict = judge.ask("judge", opening("judge", json.dumps({"truth": _s(story.get("truth")), "account": account},
                                                                 ensure_ascii=False)))
        row = {"kind": kind, "pieces": list(names), "source": source + 1, "found": found, "account": account,
               "explained": verdict.get("explained") is True, "missed": _s(verdict.get("missed"))}
        if kind == "enough":
            row["unshown"] = ungrounded({**forged, "story": {**story, "enough": [names]}}, _d(forged.get("places")),
                                        _d(forged.get("people")), judge.ask, source)
        print(f"  {_s(story.get('name'))}: {kind} {'+'.join(map(str, names))}{f' (source {source + 1})' if source else ''}: "
              f"{'worked out' if row['explained'] else 'missed: ' + row['missed']}"
              f"{'; ' + row['unshown'] if row.get('unshown') else ''}", flush=True)
        return row

    with ThreadPoolExecutor(READERS) as pool:
        return list(pool.map(one_read, [
            *(("enough", _l(one), at) for one in _l(story.get("enough")) for at in range(max(sources.get(name, 1) for name in _l(one)))),
            *(("one", [name], 0) for name in order)]))


def kind_of(story: Mapping[str, Any], judge: Model) -> dict[str, Any]:
    """What a player finds out in it, and whether that is something somebody hid."""
    said = judge.ask("kind", opening("kind", json.dumps(
        {"kinds": dict(KINDS), "story": {key: _s(story.get(key)) for key in ("name", "truth", "told")}}, ensure_ascii=False)))
    return {"kinds": [kind for kind in map(_s, _l(said.get("kinds"))) if kind in KINDS], "hidden": said.get("hidden") is True}


def kinds_of(rows: list[dict[str, Any]]) -> dict[str, Any]:
    read = [_d(row["is"]) for row in rows if row.get("is")]
    first = [_s(next(iter(row["kinds"]), "none")) for row in read]
    return {"stories": len(read), "different": len(set(first)), "each": {kind: first.count(kind) for kind in dict.fromkeys(first)},
            "somebody_hid_it": sum(row["hidden"] for row in read)}


def grounded(rows: list[dict[str, Any]]) -> dict[str, int]:
    """How many sets show by themselves all that the hero is told."""
    reads = [read for row in rows for read in row.get("reads", ()) if read["kind"] == "enough"]
    return {"sound": sum(not read["unshown"] for read in reads), "of": len(reads)}


def share(rows: list[dict[str, Any]], kind: str) -> dict[str, Any]:
    reads = [read for row in rows for read in row.get("reads", ()) if read["kind"] == kind]
    return {"worked_out": sum(read["explained"] for read in reads), "of": len(reads)}


# -- drafted -----------------------------------------------------------------------------------------------------------


def drafted(name: str, held: Mapping[str, Any], count: int, writer: Model, judge: Model, read: Callable[..., Any]) -> list[dict[str, Any]]:
    world, document = _d(held.get("world")), _d(_l(held["world_revisions"])[-1]["document"])
    revision = WorldRevisionDocument.model_validate(document)
    out = []
    kinds: list[str] = []
    for number in range(count):
        calls: list[dict[str, Any]] = []

        def ask(call: str, conversation: list[dict[str, str]]) -> Mapping[str, Any]:
            told = conversation[-1]["content"] if len(conversation) > 2 else ""
            answer = writer.ask(call, conversation)
            calls.append({"call": call, **({"told": told} if told else {}), "answer": dict(answer)})
            print(f"  {call}{' again: ' + told[:300] if told else ''}", flush=True)
            return answer

        started = time.perf_counter()
        made = drafting.draft_old_stories(revision, world, count=1, overview=_overview(world, document), ask=ask, kinds=kinds)
        kinds = made["kinds"]
        forged = next(iter(made["stories"]), None)
        row = {"world": name, "number": number + 1, "kind": kinds[-1], "written": forged is not None, "refused": made["refused"],
               "seconds": round(time.perf_counter() - started, 1), "calls": calls, "forged": forged}
        print(f"{name} {number + 1}: {'written' if forged else made['refused']}", flush=True)
        if forged:
            names = {place["id"]: _s(_d(place).get("name")) for place in drafting.places_of(revision)}
            held_now = drafting.world_of(revision, world)
            people = {person["id"]: person for person in drafting.story_digest(revision, world, held_now, "")["people"]}
            row["is"] = kind_of(_d(forged.get("story")), judge)
            row["reads"] = read({**forged, "places": names, "people": people})
            revision = revision.model_copy(update={"canon": drafting.with_forged(revision.canon, forged)})
        out.append(row)
    return out


def as_text(rows: list[dict[str, Any]], title: str) -> str:
    lines = [f"## {title}", ""]
    for row in rows:
        forged = _d(row.get("forged"))
        story = _d(forged.get("story"))
        lines += [f"### {row['world']}: {_s(story.get('name')) or 'none written'}{' (asked for: ' + row['kind'] + ')' if row.get('kind') else ''}", ""]
        for refusal in row.get("refused", ()):
            lines += [f"Refused by the {refusal['by']}: {refusal['why']}", ""]
        if story:
            what = _d(row.get("is"))
            lines += [f"Read as: {', '.join(what.get('kinds', ())) or 'no kind'}{'; somebody hid it' if what.get('hidden') else ''}", ""]
            lines += [f"**Truth.** {story.get('truth')}", "", f"**Told.** {story.get('told')}", ""]
        for read in row.get("reads", ()):
            if read["kind"] == "one":
                for found in read["found"]:
                    lines += [f"- *{found.get('place')}, {found.get('where')}*"
                              f"{' (' + found['thing'] + ')' if found.get('thing') else ''}: "
                              f"{found.get('words') or found.get('seen') or ''} — journal: {found['note']}"]
        lines.append("")
        for read in row.get("reads", ()):
            lines += [f"- {'+'.join(map(str, read['pieces']))} ({read['kind']}{', source ' + str(read['source']) if read['source'] > 1 else ''}), "
                      f"{'worked out' if read['explained'] else 'not worked out'}: {read['account']}"
                      f"{' Missed: ' + read['missed'] if read['missed'] else ''}"
                      f"{' Grounds: ' + read['unshown'] if read.get('unshown') else ''}"]
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--model", default="haiku", help="the model that writes, and reads for the writer")
    parser.add_argument("--effort", default="low", choices=("", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--reader", default="", help="the model that reads blind for the measurement (default: the writer's)")
    parser.add_argument("--judge", default="sonnet")
    parser.add_argument("--judge-effort", default="low", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--drafts", type=int, default=2, help="stories drafted for each world that has a revision")
    parser.add_argument("--skip-shipped", action="store_true")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path, help="the JSON; the text goes beside it, as .md")
    args = parser.parse_args()
    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    writer, judge = Model(args.model, args.effort), Model(args.judge, args.judge_effort)
    reader = Model(args.reader, args.effort) if args.reader else writer
    ours, new = [], []
    for name in WORLDS:
        held = bundled(name)
        stories = [] if args.skip_shipped else shipped(held)
        with ThreadPoolExecutor(STORIES) as pool:
            ours += [{"world": name, "forged": {"story": forged["story"]}, "is": kind_of(forged["story"], judge), "reads": reads}
                     for forged, reads in zip(stories, pool.map(lambda forged: read_blind(forged, reader, judge), stories), strict=True)]
        if held.get("world_revisions"):
            new += drafted(name, held, args.drafts, writer, judge, lambda forged: read_blind(forged, reader, judge))
    summary = {
        "shipped": {"stories": len(ours), "enough": share(ours, "enough"), "grounds": grounded(ours), "one_piece": share(ours, "one"),
                    "kinds": kinds_of(ours)},
        "drafted": {"tried": len(new), "written": sum(row["written"] for row in new), "enough": share(new, "enough"), "grounds": grounded(new),
                    "one_piece": share(new, "one"), "kinds": kinds_of(new), "calls": [len(row["calls"]) for row in new],
                    "seconds": [row["seconds"] for row in new]}}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        result = {"schema_version": 1, "measurement": "RPG old stories: read blind, and drafted by World Forge",
                  "measured_on": date.today().isoformat(), "writer": {"model": args.model, "effort": args.effort},
                  "reader": {"model": args.reader or args.model, "effort": args.effort},
                  "judge": {"model": args.judge, "effort": args.judge_effort}, **summary, "shipped_rows": ours, "drafted_rows": new}
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")
        args.output.with_suffix(".md").write_text(
            "# Old stories, read blind and drafted\n\n" + "\n".join(
                as_text(rows, title) for rows, title in ((ours, "Shipped"), (new, "Drafted")) if rows) + "\n",
            encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
