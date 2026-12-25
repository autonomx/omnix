"""How often a stay in one place is told with the same background detail (improvements-after-vesper-9.md, 5).

The near-duplicate measure of ``rpg_narration_eval.py`` compares runs of words, so one shutter named in every telling
passes it. This measures scenery by what it is. Two steps, apart, so that no call is added to a turn:

1. ``play``: in each shipped world a stay of ``--turns`` turns in one place through the real turn route, and the same
   stay with a walk to a neighbouring place and back in its middle. The lines are the same for every run, so a run of an
   older revision can be set beside it (copy this file into that checkout's ``scripts``). Written to ``--records``.
2. ``list``: a model reads the tellings of a stay in order, ten at a time, and lists each one's background details, with
   one name for one thing however it is worded, and whether the player asked about it or the turn was about it. Code then
   counts, for each stay, in how many tellings of the place each detail comes up, those left out. Written to ``--output``.

Ten tellings a stay are picked for a reader (``check`` in the output), who writes what the model missed and what it
wrongly took for a detail.

    OMNIX_DATABASE_URL=... python scripts/rpg_scenery_eval.py play --model haiku --effort low --records stays.jsonl
    OMNIX_DATABASE_URL=... python scripts/rpg_scenery_eval.py list --model sonnet --effort low --records stays.jsonl \\
        --output docs/measurements/rpg-scenery-<date>.json
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from typing import Any
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

WORLDS = ("aurelia", "vesper-9", "starter")
TO_THE_STAY = {"aurelia": ("go to Starfall Village",)}  # its opening's grove has one person in it
KINDS = ("stay", "walk")
AWAY = 3  # turns told in the neighbouring place before the walk back
AT_ONCE = 10
SPOKEN = re.compile(r"[\"\u201c][^\"\u201d]*[\"\u201d]")
CHECKED = 10

# What a player who stays says and does. ``{name}`` is one of those here, who keeps being talked to for some turns.
LINES = (
    "I look around", "I ask {name} how the day has been", "I ask {name} what they are working on",
    "I ask {name} how long they have been here", "I wait a moment and watch what people do",
    "I ask {name} what they make of the weather", "I ask {name} who else I should talk to",
    "I tell {name} I have come a long way", "I lean back and rest my feet a while",
    "I ask {name} what worries them", "I ask {name} what they would do with a free day",
    "I ask {name} if anything odd has happened lately", "I listen to what is being said around me",
    "I ask {name} what people here argue about", "I tell {name} a joke about a goat",
    "I ask {name} what they had to eat today", "I check my pack and tighten the straps",
    "I ask {name} what they remember of this place from years ago", "I ask {name} what they want most",
    "I nod to {name} and say nothing", "I ask {name} if they trust the people in charge",
    "I ask {name} what a stranger ought to know", "I thank {name} for their time",
    "I ask {name} what they think of me", "I walk a few steps and come back",
)

LISTER = """You read tellings of one stay in one place of a role-playing game, in order, each with what the player did or \
said. For each telling, list its BACKGROUND DETAILS: things of the surroundings or small business of the people there that \
the storyteller put in for colour - objects, sounds, smells, light, weather, fittings, tools in somebody's hands, a habit or \
gesture repeated. Not people themselves, not what is said, not the player's own things, not plot events.
Give one thing one short name (one to three words, lower case, singular) however it is worded, over all the tellings: a \
"shutter", "half-drawn shutters" and "the slats" of one stall are one name. Use a name from NAMES SO FAR wherever it is the \
same thing.
"about" is true when the player's line asked about that thing or acted on it, or when the turn was about it.
Answer with JSON only: {"tellings": [{"n": <number>, "details": [{"name": "...", "about": false}]}]}

NAMES SO FAR: %s

%s"""


def narration_of(body: dict[str, Any]) -> str:
    """What the storyteller told, a person's gestures between their words among it, with what is said marked off."""
    visible = body.get("visible_response") or {}
    return SPOKEN.sub('"..."', str(visible.get("narration") or visible.get("plain_text") or "")).strip()


class Player:
    def __init__(self, model: str, effort: str) -> None:
        from tests.rehearsal.rpg import worlds

        self.worlds = worlds
        self.client = worlds.turn_client()
        self.model = worlds.install_counting_provider(model=model, effort=effort)
        self.older: list[int] = []  # how many older tellings each writer was handed, after the filters
        self.worn: list[list[str]] = []  # and which details it was told to leave out
        try:
            from app.apps.rpg.session import scene_telling
        except ImportError:
            return
        told_before = getattr(scene_telling, "told_before", None)
        if told_before is None:  # a revision from before the storyteller was shown any
            return

        def counted(session: Any, interaction_id: str = "", people: Any = (), **kwargs: Any) -> list[str]:
            found = told_before(session, interaction_id, people, **kwargs)
            self.older.append(len(found))
            return found

        setattr(scene_telling, "told_before", counted)
        worn_details = getattr(scene_telling, "worn_details", None)
        if worn_details is None:
            return

        def named(session: Any, interaction_id: str = "", people: Any = (), **kwargs: Any) -> list[str]:
            found = worn_details(session, interaction_id, people, **kwargs)
            self.worn.append(found)
            return found

        setattr(scene_telling, "worn_details", named)

    def simulation(self, session_id: str) -> dict[str, Any]:
        return self.worlds.load(session_id).get("simulation_state") or {}

    def turn(self, session_id: str, line: str) -> dict[str, Any]:
        older, worn = len(self.older), len(self.worn)
        started = time.perf_counter()
        response = self.client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": line},
                                    headers={"x-omnix-rpg-submission-id": f"submit:scenery:{uuid.uuid4().hex}"})
        body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
        return {"input": line, "http": response.status_code, "text": narration_of(body),
                "older_tellings": self.older[-1] if len(self.older) > older else None,
                "worn_out": self.worn[-1] if len(self.worn) > worn else None,
                "ms": round((time.perf_counter() - started) * 1000)}

    def out_of_a_fight(self, session_id: str) -> None:
        for _ in range(20):
            if not (self.simulation(session_id).get("combat_state") or {}).get("active"):
                return
            self.turn(session_id, "attack")

    def stay(self, world: str, kind: str, turns: int) -> list[dict[str, Any]]:
        from app.apps.rpg.foundation.state import access
        from app.apps.rpg.rules.routines import hero_location

        session_id = self.worlds.launch(world)
        for line in TO_THE_STAY.get(world, ()):
            self.turn(session_id, line)
            self.out_of_a_fight(session_id)
        simulation = self.simulation(session_id)
        place = hero_location(simulation)
        own = ((access.world_model_of(simulation) or {}).get("locations") or {}).get(place) or {}
        # A real way out, not one of the place's own rooms, the first by name.
        away = next(name for name, to in sorted((own.get("exits") or {}).items()) if not str(to).startswith(place))
        records: list[dict[str, Any]] = []
        told_here = talked = 0
        partner = ""
        walked = kind == "stay"
        while told_here < turns and len(records) < turns * 2:
            simulation = self.simulation(session_id)
            here = hero_location(simulation)
            if (simulation.get("combat_state") or {}).get("active"):
                line = "attack"
            elif here != place:
                spent = sum(row["place"] != place for row in records)
                line = f"go to {own.get('name')}" if spent >= AWAY or walked else "I look around"
            elif not walked and told_here >= turns // 2:
                line = f"go to {away}"
            else:
                people = (access.world_model_of(simulation) or {}).get("npcs") or {}
                present = [str(npc) for npc in (simulation.get("present_npc_state") or {}).get("present_npc_ids") or ()]
                if partner not in present or talked >= 8:
                    others = [npc for npc in present if npc != partner] or present
                    partner, talked = (others[0] if others else ""), 0
                line = LINES[told_here % len(LINES)]
                if "{name}" in line:
                    line = line.format(name=(people.get(partner) or {}).get("name")) if partner else "I wait a moment"
                    talked += 1
            row = self.turn(session_id, line)
            after = hero_location(self.simulation(session_id))
            if here != place and after == place:
                walked = True
            row.update(world=world, kind=kind, n=len(records) + 1, place=after, stay_at=place, fight=line == "attack")
            told_here += after == place and line != "attack"
            records.append(row)
            print(f"{world} {kind} {told_here}/{turns}: {row['http']} {row['ms']} ms", file=sys.stderr, flush=True)
        return records


def ask(model: Any, prompt: str) -> dict[str, Any]:
    from app.providers.base import ChatMessage

    for _ in range(3):
        text = str(getattr(model.chat_completion([ChatMessage(role="user", content=prompt)]), "content", "") or "")
        try:
            return json.loads(text[text.index("{"): text.rindex("}") + 1])
        except ValueError:
            continue
    raise SystemExit("the listing model gave no JSON three times")


def listed(model: Any, stay: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    names: list[str] = []
    found: dict[int, list[dict[str, Any]]] = {}
    for start in range(0, len(stay), AT_ONCE):
        chunk = stay[start: start + AT_ONCE]
        text = "\n\n".join(f"TELLING {row['n']}\nPlayer: {row['input']}\n{row['text']}" for row in chunk)
        answer = ask(model, LISTER % (json.dumps(names, ensure_ascii=False), text))
        for told in answer.get("tellings") or ():
            details = [{"name": " ".join(str(one.get("name") or "").casefold().split()), "about": one.get("about") is True}
                       for one in told.get("details") or () if isinstance(one, dict)]
            found[int(told.get("n") or 0)] = [one for one in details if one["name"]]
            names.extend(one["name"] for one in details if one["name"] and one["name"] not in names)
    return found


def counted(stay: list[dict[str, Any]], found: dict[int, list[dict[str, Any]]]) -> dict[str, Any]:
    """In how many tellings of the place each detail comes up, without those the turn was about."""
    count: Counter[str] = Counter()
    for row in stay:
        count.update({one["name"] for one in found.get(row["n"], ()) if not one["about"]})
    most = count.most_common(8)
    older = [row["older_tellings"] for row in stay if row.get("older_tellings") is not None]
    return {"tellings": len(stay), "most_repeated": most[0][1] if most else 0, "details": dict(most),
            "details_a_telling": round(sum(len(found.get(row["n"], ())) for row in stay) / max(1, len(stay)), 1),
            "older_tellings_shown": dict(sorted(Counter(older).items())) if older else None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("step", choices=("play", "list"))
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--turns", type=int, default=50)
    parser.add_argument("--worlds", nargs="+", choices=WORLDS, default=list(WORLDS))
    parser.add_argument("--kinds", nargs="+", choices=KINDS, default=list(KINDS))
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--allow-database", default="")
    args = parser.parse_args(argv)
    os.environ.setdefault("OMNIX_RPG_TURNS_PER_HOUR", "0")
    os.environ["OMNIX_RPG_NARRATIVE_WRITER_MODE"] = "auto"
    from tests.rehearsal.rpg import worlds

    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    if args.step == "play":
        player = Player(args.model, args.effort)
        for world in args.worlds:
            for kind in args.kinds:
                rows = player.stay(world, kind, args.turns)
                with args.records.open("a", encoding="utf-8", newline="\n") as out:
                    out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        return 0
    if args.output is None:
        raise SystemExit("list needs --output")
    model = worlds.install_counting_provider(model=args.model, effort=args.effort)
    records = [json.loads(line) for line in args.records.read_text(encoding="utf-8").splitlines() if line.strip()]
    stays: dict[str, list[dict[str, Any]]] = {}
    for row in records:
        if row["http"] == 200 and row["text"] and not row["fight"] and row["place"] == row["stay_at"]:
            stays.setdefault(f"{row['world']} {row['kind']}", []).append(row)
    report: dict[str, Any] = {"measurement": "background details repeated in a stay (improvements-after-vesper-9.md, 5)",
                              "revision": subprocess.run(["git", "rev-parse", "--short=10", "HEAD"], cwd=ROOT,
                                                         capture_output=True, text=True).stdout.strip(),
                              "listed_by": f"{args.model} {args.effort}", "stays": {}, "check": {}}
    for name, stay in stays.items():
        found = listed(model, stay)
        report["stays"][name] = counted(stay, found)
        picked = sorted(random.Random(name).sample(stay, min(CHECKED, len(stay))), key=lambda row: row["n"])
        report["check"][name] = [{"n": row["n"], "input": row["input"], "text": row["text"],
                                  "details": [one["name"] + (" (about)" if one["about"] else "")
                                              for one in found.get(row["n"], ())]} for row in picked]
        print(name, json.dumps(report["stays"][name], ensure_ascii=False), flush=True)
    args.output.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
