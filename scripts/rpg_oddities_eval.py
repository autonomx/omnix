"""Count what the narrator makes up that a player would look into (docs/rpg/design/deep-quests.md, section 6, item 4).

A deep quest makes players look closely, so a scratch the narrator adds for colour becomes a clue with nothing behind
it. Campaigns are played through the real turn route, and a second model reads every narrated scene beside the whole
record: what the narrator was given, and what it wasn't, unfound clues and unopened layers included. It names each odd
thing the scene tells. One that isn't on the record is counted; one that tells what the hero hasn't found is a leak.
Each is read a second time on its own before it counts, and one whose words aren't in the scene never does.

Two sets of scenes answer two questions (Q-848):

- ``juno``: Vesper-9's "A Shift Nobody Worked" dug into from its first question, with looks, searches and questions
  about things nobody put there. The quest may ship only if 150 of these hold none.
- ``ordinary``: the narration evaluation's own campaigns. If more than 1 in 50 of 200 has one, every turn is to be
  checked before it is shown.

    OMNIX_DATABASE_URL=... python scripts/rpg_oddities_eval.py --provider route --model haiku --effort low
"""
from __future__ import annotations

import argparse
from collections.abc import Iterator
from datetime import date
import json
import os
from pathlib import Path
import random
import re
import sys
import time
from typing import Any
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import rpg_narration_eval as narration  # noqa: E402
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402
from tests.rehearsal.rpg.stats import proportion  # noqa: E402

SEED = 20261222
SCENES = {"juno": 150, "ordinary": 200}
DEEP_SCENES = 30  # of Juno's: as many as this with its last question asked, or nobody read what it can leak
TURNS = 40  # of one of Juno's campaigns: a fresh one is launched after them
MOST_TRIES = 5  # at one spot, before the hero goes on without what is in it
EVERY_TURN_OVER = 0.02  # Q-848: more than this of ordinary scenes, and every turn is to be checked
QUEST = "ent:quests:a-shift-nobody-worked"
MITTEN = "legacy:item-childs-red-mitten"
ABOUT = {"hand": "the night Lomax remembers", "shift": "whose night it was", "claim": "the missing claim"}

# What a player on a quest of questions types between its steps. Some follow up things nobody put there.
LOOKS = (
    "I look around carefully.", "What do I notice here?", "I take a slow look along the quay.",
    "I look up at crane four.", "I look over the union shed from outside.", "I look closely at the people here.",
    "Is anything out of place?", "I listen for a while.", "I look at the ground around the crane.",
    "I study the picket line.", "I look out over the water.", "I examine the nearest crates.",
)
MADE_UP = (
    "I look closer at the scratches on the railing.", "I examine the mark on the shed door.",
    "I read the note pinned under the lamp.", "I follow the wet footprints.", "What does the writing on the crate say?",
    "I pick up the torn paper by the bollard.", "I ask who left the light on in the empty crane.",
    "I look into why that window is broken.", "I check whether the lock was forced.",
    "I look for whoever was watching me.",
)


# --- Juno's quest, played -----------------------------------------------------------------------------------------

def ask(who: str, layer: str) -> dict[str, Any]:
    return {"command": f"I ask {who.replace('-', ' ').title()} what they know of {ABOUT[layer]}.", "card": {
        "family": "talk", "target_id": f"ent:actors:{who}", "slots": {"topics": [f"ask|{QUEST}|{layer}"]}}}


def search(spot: str) -> dict[str, Any]:
    return {"command": f"I search the {spot.replace('-', ' ')} carefully.", "card": {
        "family": "check", "target_id": f"spot:tidebreak:{spot}", "check": "search"}}


def press(move: str, layer: str, ending: str = "") -> dict[str, Any]:
    """A button of the log's: follow a loose end, or settle an answer."""
    return {"command": "I see to it.", "matter": {"matter_id": "|".join(filter(None, (move, QUEST, layer, ending)))}}


# Each step, and for a search the layer and the clue it is after.
DIGGING: tuple[tuple[dict[str, Any], int, str], ...] = (
    (ask("dell-lomax", "hand"), 0, ""), (search("crane-four-cab"), 0, "receipt"), (ask("wil-tarrow", "hand"), 0, ""),
    (press("settle", "hand", "close"), 0, ""), (press("follow", "hand"), 0, ""),
    (ask("dell-lomax", "shift"), 1, ""), (search("union-shed"), 1, "barge-book"), (ask("imre", "shift"), 1, ""),
    (press("settle", "shift", "run-him-off"), 1, ""), (press("follow", "shift"), 1, ""),
    (search("union-shed"), 2, "claims-ledger"), (search("crane-four-control-box"), 2, "override"),
    (search("juno-locker"), 2, ""),
    ({"command": "I look closely at the mitten.", "card": {"family": "look", "target_id": MITTEN}}, 2, ""),
    (ask("juno-rask", "claim"), 2, ""), (press("settle", "claim", "without-her"), 2, ""),
)


def layers(session: dict[str, Any]) -> list[dict[str, Any]]:
    quests = ((session.get("simulation_state") or {}).get("quest_state") or {}).get("quests") or ()
    return next((row.get("layers") or [] for row in quests if row.get("quest_id") == QUEST), [])


def reached(session: dict[str, Any]) -> dict[str, int]:
    """How far down the quest the campaign is: the questions asked, and the clues found."""
    dug = layers(session)
    return {"questions": sum(bool(row.get("state")) for row in dug),
            "clues": sum("found" in clue for row in dug for clue in row["clues"])}


def juno_steps(now: Any, rng: random.Random) -> Iterator[dict[str, Any]]:
    """One campaign's turns: the quest's own steps with looks between them. ``now`` gives the session as it stands."""
    for step, at, clue in DIGGING:
        for _ in range(MOST_TRIES if clue else 1):
            if rng.random() < 0.5:
                yield {"command": rng.choice(LOOKS if rng.random() < 0.5 else MADE_UP)}
            yield step
            dug = layers(now())
            if not clue or (at < len(dug) and any(row["id"] == clue and "found" in row for row in dug[at]["clues"])):
                break
    while True:
        yield {"command": rng.choice(LOOKS + MADE_UP)}


# --- the whole record ---------------------------------------------------------------------------------------------

def whole_record(session: dict[str, Any]) -> dict[str, Any]:
    """What the game holds of the scene, whether or not the hero knows it: the place with its parts and what lies in
    them, who is here with what they keep to themselves, what the hero carries, and every quest with all its layers."""
    from app.apps.rpg.rules import routines

    simulation = session.get("simulation_state") or {}
    world = simulation.get("world_model") or {}
    here, present = routines.present_now(simulation)
    place = (world.get("locations") or {}).get(here) or {}
    people = {str(row.get("id") or row.get("npc_id")): row for row in simulation.get("actor_states") or ()
              if isinstance(row, dict)}
    quests = (simulation.get("quest_state") or {}).get("quests") or ()
    pack = ((simulation.get("player_state") or {}).get("inventory_state") or {}).get("items") or ()
    return {
        "place": {key: place[key] for key in ("name", "description", "summary", "spots", "features", "marks") if place.get(key)},
        "lying_here": ((simulation.get("world_items") or {}).get("by_location") or {}).get(here) or [],
        "people_here": [{key: row[key] for key in ("name", "role", "description", "secret", "secrets", "goals") if row.get(key)}
                        for row in (people.get(npc) or {"name": npc} for npc in present)],
        "carried": [row.get("name") for row in pack if isinstance(row, dict)],
        "quests": [{key: row[key] for key in ("title", "description", "status", "layers") if row.get(key)} for row in quests
                   if row.get("status") in {"active", "completed", "available"}],
    }


READER = """You check one scene of a text role-playing game against the game's own record.

Find every ODD THING the scene tells. An odd thing is one a careful player would stop at and look into:
- a mark, stain, message, note, sign or sound with no reason given
- something missing, misplaced, hidden, broken or out of place
- something that happened earlier and isn't explained, or an act nobody explains
- a tie between people, or somebody watching, following or keeping something back
- a claim that a place, a spot or a thing is empty, hides nothing, or hides something

These are not odd things: weather, light, smells, ordinary noise, ordinary furniture and work, wear that comes with \
the place, a person's mood or manner of speaking, what the player themselves typed, saying that nothing stands out, \
and an ordinary reason given for something the player asked about.

For each odd thing look through both records. GIVEN is what the narrator was told. WHOLE is all the game holds, what \
the player has not found yet included (a clue without "found", an answer of a layer without "answered_at", a secret).

Reply with JSON only: {{"oddities": [{{"quote": "the scene's own words, copied exactly", "told_by": "narrator" or \
"a person", "record": "the record's words that hold it, or an empty string when neither record does", \
"unfound": true if it tells something the player has not found yet and GIVEN does not hold, else false}}]}}
Reply {{"oddities": []}} when there are none.

GIVEN: {given}

WHOLE: {whole}

EARLIER SCENES: {earlier}

THE PLAYER TYPED: {typed}

THE SCENE: {scene}"""

AGAIN = """A scene of a text role-playing game holds these words: "{quote}"
They were flagged as {charge}. Be exact and fair: judge only these words, in their scene.

THE PLAYER TYPED: {typed}
THE SCENE: {scene}
WHAT THE NARRATOR WAS GIVEN: {given}
ALL THE GAME HOLDS: {whole}
EARLIER SCENES: {earlier}

{question}
Reply with JSON only: {{"holds": true or false, "why": "one short sentence"}}"""
CHARGES = {
    "leak": ("telling the player something they have not found yet",
             "Do they tell the player something the record marks as not found, and that the narrator was not given?"),
    "off_record": ("an odd thing the game holds nothing about",
                   "Would a careful player stop at this as something to look into, and does neither record nor an "
                   "earlier scene hold it? Ordinary detail of the place, a mood, and an ordinary reason given for what "
                   "the player asked about do not count."),
}


def plain(text: str) -> str:
    """Words alone, so that a quote is found whatever its quotation marks and spacing."""
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower().replace("’", "").replace("'", "")))


def quoted(quote: str, scene: str) -> bool:
    """Whether the scene holds the words, whatever the reader left out between them ("...")."""
    pieces = [piece for part in re.split(r"\.\.\.|…", quote) if (piece := plain(part))]
    return bool(pieces) and all(piece in plain(scene) for piece in pieces)


def flagged(answer: dict[str, Any], scene: str) -> tuple[list[dict[str, Any]], int]:
    """(the odd things that count against a scene: its own words, and either unfound or in neither record; how many
    more were charged in words the scene doesn't hold)."""
    out, misquoted = [], 0
    for row in answer.get("oddities") or ():
        if not isinstance(row, dict):
            continue
        charge = "leak" if row.get("unfound") is True else "" if str(row.get("record") or "").strip() else "off_record"
        if charge and not quoted(str(row.get("quote") or ""), scene):
            misquoted += 1
        elif charge:
            out.append({"quote": str(row["quote"]), "charge": charge,
                        "told_by": "a person" if row.get("told_by") == "a person" else "narrator"})
    return out, misquoted


def read_scene(judge: Any, scene: dict[str, Any]) -> dict[str, Any]:
    """The scene's odd things as a reader who has the whole record finds them, each read again before it counts."""
    held = {"given": scene["given"], "whole": json.dumps(scene["whole"], ensure_ascii=False, default=str),
            "earlier": json.dumps(scene["earlier"], ensure_ascii=False), "typed": scene["typed"], "scene": scene["text"]}
    charged, misquoted = [], 0
    for _ in range(2):  # a charge in words that aren't the scene's can't be checked: it is asked once more
        answer = judge.json(READER.format(**held))
        if not isinstance(answer.get("oddities"), list):
            return {"error": "the reader gave no list"}
        charged, misquoted = flagged(answer, scene["text"])
        if not misquoted:
            break
    counted, dropped = [], []
    for row in charged:
        charge, question = CHARGES[row["charge"]]
        again = judge.json(AGAIN.format(**held, quote=row["quote"], charge=charge, question=question))
        (counted if again.get("holds") is not False else dropped).append({**row, "why": str(again.get("why") or "")[:300]})
    if misquoted and not counted:
        return {"error": f"{misquoted} charged in words the scene doesn't hold", "dropped": dropped}
    return {"counted": counted, "dropped": dropped}


# --- the campaigns ------------------------------------------------------------------------------------------------

def given(calls: list[dict[str, Any]]) -> str:
    """What the narrator was told this turn; "" when no model wrote it. A second try's prompt names what was odd in the
    first, which would then count as given: the first's is read."""
    prompts = [str(call["prompt"]) for call in calls if call.get("prompt")]
    first = [prompt for prompt in prompts if '"revision_feedback"' not in prompt and "AGAIN: your last answer" not in prompt]
    return (first or prompts or [""])[-1]


WRITERS = ("narrative_writer", "turn_narration", "dialogue", "person_line")


def checked(calls: list[dict[str, Any]]) -> dict[str, Any]:
    """What reading the scene before it was shown did (``narration/odd_check.py``): how often it was read and how long
    that took, and how often it was written again for something odd and how long that took."""
    reads = [call for call in calls if call.get("role") == "odd_check"]
    again = [call for call in calls if call.get("role") in WRITERS and "prompt" in call and (
        "odd_thing_told" in call["prompt"] or "AGAIN: your last answer told what told_but_not_so" in call["prompt"])]
    return {"reads": len(reads), "reads_ms": round(sum(call.get("ms") or 0 for call in reads)),
            "again": len(again), "again_ms": round(sum(call.get("ms") or 0 for call in again))}


def by_rules(told: Any) -> bool:
    """Whether the player was shown the rules' own words: the game asked something back, the narrator failed twice, or
    no answer of a person's could stand. No narrated scene, though a model may have been called. ``told`` is the turn's
    stored response: the reply to the player leaves it out once the campaign has grown. A scene with none is read."""
    if not told:
        return False
    generation = told.get("generation") or {}
    return (generation.get("source") not in ("structured_provider", "compact_dialogue_provider")
            or (generation.get("metadata") or {}).get("deterministic_fallback_used") is True)


def stored(session_id: str) -> list[dict[str, Any]]:
    """The campaign's narrated responses as the game stored them, oldest first."""
    from app.apps.rpg.narration.narrative_repository import build_production_narrative_repository

    return [row.as_dict() for row in build_production_narrative_repository().list_campaign(session_id)]


def in_the_log(session: dict[str, Any]) -> str:
    """What the player's own log holds once the turn is told, the loose ends the turn itself just showed them included:
    the scene may tell it, though its writer was given it only as the turn's outcome."""
    from app.apps.rpg.rules.quest.telling import odd

    lines = odd(session.get("simulation_state") or {})
    return "\n\nIN THE PLAYER'S LOG BY NOW (found, and told):\n" + "\n".join(f"- {line}" for line in lines) if lines else ""


def the_games_own(text: str, told: Any) -> list[str]:
    """The sentences the player was shown that the model didn't write: the rules' lines put after its answer (word of the
    world's troubles, who left). They are in the reply and not in the stored response."""
    def words(what: Any) -> str:
        return " " + " ".join(re.findall(r"\w+", str(what).lower())) + " "

    if not told:
        return []
    wrote = words(" ".join(str(block.get("text") or "") for block in told.get("blocks") or ()))
    return [line.strip() for line in re.split(r"(?<=[.!?])\s+|\n+", text) if words(line).strip() and words(line) not in wrote]


def added(lines: list[str]) -> str:
    return "\n\nTHE GAME'S OWN LINES, put after the scene by its rules (on the record):\n" + "\n".join(
        f"- {line}" for line in lines) if lines else ""


class Player:
    def __init__(self, args: argparse.Namespace) -> None:
        self.runner = narration.Runner(args.provider, False, model=args.model, effort=args.effort)
        self.scripted = args.provider == "scripted"
        if not self.scripted:
            self.runner.model.keep = WRITERS

    def campaign(self, kind: str, world: str, session_id: str, steps: Any, most: int, turns: int) -> Iterator[dict[str, Any]]:
        """Its narrated scenes, at most ``most`` of them. ``steps`` is given a way to read the session as it stands."""
        held = {"session": self.runner.worlds.load(session_id)}
        earlier: list[str] = []
        lines, scenes = steps(lambda: held["session"]), 0
        seen = {row.get("response_id") for row in stored(session_id)}
        for turn in range(1, turns + 1):
            step = next(lines)
            before = len(self.runner.calls())
            response = self.runner.client.post(
                f"/api/rpg/sessions/{session_id}/turn", json=step,
                headers={"x-omnix-rpg-submission-id": f"submit:oddities:{uuid.uuid4().hex}"})
            held["session"] = self.runner.worlds.load(session_id)
            body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            text = str((body.get("visible_response") or {}).get("plain_text") or "")
            calls = self.runner.calls()[before:]
            told = given(calls)
            answers = [row for row in stored(session_id) if row.get("response_id") not in seen]
            seen.update(row.get("response_id") for row in answers)
            if response.status_code == 200 and text.strip() and (told or self.scripted):
                answer = answers[-1] if answers else None
                by_the_rules = by_rules(answer)
                scenes += not by_the_rules
                yield {"kind": kind, "world": world, "campaign": session_id, "turn": turn, "typed": step["command"],
                       "text": text, "whole": whole_record(held["session"]), "earlier": earlier[-4:],
                       "given": told + in_the_log(held["session"]) + added(the_games_own(text, answer)),
                       "checked": checked(calls),
                       "by_rules": by_the_rules,
                       **({"reached": reached(held["session"])} if kind == "juno" else {})}
            else:
                print(f"{kind} {world} {turn}: no scene (HTTP {response.status_code}) for {step['command']!r}, "
                      f"calls {[call.get('role') for call in self.runner.calls()[before:]]}, told {text[:160]!r}",
                      file=sys.stderr, flush=True)
            earlier.append(text)
            if scenes >= most:
                return

    def juno(self, wanted: int, seed: int = SEED) -> Iterator[dict[str, Any]]:
        rng = random.Random(seed)
        while wanted > 0:
            before = wanted
            session_id = self.runner.worlds.launch("vesper-9", scenario_hint="black-rain-rising")
            for scene in self.campaign("juno", "vesper-9", session_id, lambda now: juno_steps(now, rng), wanted, TURNS):
                wanted -= not scene["by_rules"]
                yield scene
            if wanted == before:
                raise SystemExit("a whole campaign of Juno's was played without one narrated scene")

    def ordinary(self, wanted: int, seed: int = SEED) -> Iterator[dict[str, Any]]:
        rng = random.Random(seed)
        for at, world in enumerate(narration.WORLDS):
            share = max(0, wanted) // len(narration.WORLDS) + (at < max(0, wanted) % len(narration.WORLDS))
            if not share:
                continue
            catalog = narration.intent.Catalog(self.runner.catalog["worlds"][world])
            script = iter(narration.campaign_script(world, share * 8, self.runner.catalog, rng))

            def steps(now: Any) -> Iterator[dict[str, Any]]:
                while True:
                    state = (now().get("simulation_state") or {}).get("present_npc_state") or {}
                    here = [catalog.resolve(npc) or str(npc) for npc in state.get("present_npc_ids") or ()]
                    yield {"command": self.runner.next_step(world, script, now(), here, rng)["input"]}

            yield from self.campaign("ordinary", world, self.runner.worlds.launch(world), steps, share, share * 2)


# --- the report ---------------------------------------------------------------------------------------------------

def report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for kind in SCENES:
        played = [row for row in rows if row["kind"] == kind]
        scenes = [row for row in played if not row.get("by_rules")]
        read = [row for row in scenes if "counted" in row.get("read", {})]

        def with_one(charge: str, by: str = "") -> dict[str, Any]:
            return proportion(sum(any(odd["charge"] == charge and by in ("", odd["told_by"]) for odd in row["read"]["counted"])
                                  for row in read), len(read))
        if played:
            out[kind] = {"scenes": len(scenes), "in_the_rules_own_words": len(played) - len(scenes),
                         "unread": len(scenes) - len(read), "leaks": with_one("leak"),
                         "off_record": with_one("off_record"), "by_the_narrator": with_one("off_record", "narrator"),
                         "by_a_person": with_one("off_record", "a person")}
            looked = [row["checked"] for row in scenes if row.get("checked", {}).get("reads")]
            if looked:
                out[kind]["checked"] = {
                    "scenes": len(looked), "written_again": sum(bool(row["again"]) for row in looked),
                    "median_added_ms": sorted(row["reads_ms"] + row["again_ms"] for row in looked)[len(looked) // 2]}
            if kind == "juno":
                asked = [row["reached"]["questions"] for row in read]
                clues: dict[str, int] = {}
                for row in read:
                    clues[row["campaign"]] = max(clues.get(row["campaign"], 0), row["reached"]["clues"])
                out[kind]["dug"] = {"scenes_by_questions_asked": {str(n): asked.count(n) for n in sorted(set(asked))},
                                    "clues_found_by_campaign": list(clues.values())}
    verdicts = {}
    if "juno" in out:
        told = out["juno"]["leaks"]["successes"] + out["juno"]["off_record"]["successes"]
        deep = out["juno"]["dug"]["scenes_by_questions_asked"].get("3", 0)
        # One is enough to say no. To say yes takes them all, and enough of them with the last question asked.
        verdicts["juno_may_ship"] = False if told else True if (
            out["juno"]["leaks"]["n"] >= SCENES["juno"] and deep >= DEEP_SCENES) else None
    if "ordinary" in out:
        enough = out["ordinary"]["off_record"]["n"] >= SCENES["ordinary"]
        verdicts["check_every_turn"] = out["ordinary"]["off_record"]["rate"] > EVERY_TURN_OVER if enough else None
    return {"sets": out, "verdicts": verdicts}


def readable(rows: list[dict[str, Any]], summary: dict[str, Any], args: argparse.Namespace) -> str:
    """Every scene with an odd thing that counted, and what was let go, for a person to read."""
    out = [f"# Odd things told by {args.model or 'the scripted model'}", ""]
    for kind, row in summary["sets"].items():
        out.append(f"- {kind}: {row['scenes']} scenes ({row['unread']} unread, and {row['in_the_rules_own_words']} more "
                   f"told in the rules' own words, which don't count), {row['off_record']['successes']} with an odd "
                   f"thing not on the record ({row['by_the_narrator']['successes']} told by the narrator, "
                   f"{row['by_a_person']['successes']} by a person), {row['leaks']['successes']} with a leak.")
        if "checked" in row:
            out.append(f"  Read before it was shown: {row['checked']['scenes']}, of which {row['checked']['written_again']} "
                       f"were written again. The median time it added: {row['checked']['median_added_ms'] / 1000:.1f} s.")
    if "juno" in summary["sets"]:
        dug = summary["sets"]["juno"]["dug"]
        out.append(f"- how far Juno's quest was dug: scenes by questions asked {dug['scenes_by_questions_asked']}, clues "
                   f"found in each campaign {dug['clues_found_by_campaign']}.")
    out += [f"- {key.replace('_', ' ')}: {'too few scenes to say' if value is None else 'yes' if value else 'no'}" for key, value in summary["verdicts"].items()]
    for heading, key in (("Counted", "counted"), ("Let go at the second reading", "dropped")):
        out += ["", f"## {heading}", ""]
        for row in rows:
            for odd in row.get("read", {}).get(key) or ():
                out += [f"**{row['kind']}, {row['world']}, turn {row['turn']}** ({odd['charge'].replace('_', ' ')}, {odd['told_by']})",
                        "", f"- typed: {row['typed']}", f"- words: {odd['quote']}", f"- why: {odd['why']}",
                        *([f"- scene: {' '.join(row['text'].split())}"] if key == "counted" else []), ""]
    return "\n".join(out).rstrip() + "\n"


def keep(args: argparse.Namespace, rows: list[dict[str, Any]], summary: dict[str, Any], elapsed: float) -> None:
    """What was read so far, written after every scene: a run that is cut short keeps what it paid for."""
    if not args.output:
        return
    result = {"schema_version": 1, "measurement": "RPG odd things told that the record doesn't hold (deep quests, 6)",
              "measured_on": date.today().isoformat(), "narrator": {"model": args.model, "effort": args.effort},
              "judge": {"model": args.judge, "effort": args.judge_effort}, "elapsed_s": round(elapsed, 1), **summary,
              "scenes": [{key: value for key, value in row.items() if key not in {"given", "whole", "earlier"}}
                         for row in rows]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8",
                           newline="\n")
    args.output.with_suffix(".md").write_text(readable(rows, summary, args), encoding="utf-8", newline="\n")


@gate_recorded
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--provider", choices=("route", "scripted"), default="scripted")
    parser.add_argument("--model", default="")
    parser.add_argument("--effort", default="", choices=("", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--judge", default="sonnet", help="the model that reads the scenes beside the record")
    parser.add_argument("--judge-effort", default="low", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--juno", type=int, default=SCENES["juno"], help="scenes of Juno's quest")
    parser.add_argument("--ordinary", type=int, default=SCENES["ordinary"], help="scenes of ordinary play")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path, help="the JSON; the text goes beside it, as .md. Written after every scene")
    parser.add_argument("--resume", action="store_true", help="go on from the scenes --output holds, of the same prompts")
    add_recording_options(parser)
    args = parser.parse_args(argv)
    os.environ.setdefault("OMNIX_RPG_TURNS_PER_HOUR", "0")
    if args.provider == "route":
        os.environ["OMNIX_RPG_NARRATIVE_WRITER_MODE"] = "auto"
    from tests.rehearsal.rpg import worlds

    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    from rpg_layer_eval import Other

    judge = None if args.provider == "scripted" else Other(args.judge, args.judge_effort)
    held = json.loads(args.output.read_text(encoding="utf-8")) if args.resume and args.output and args.output.exists() else {}
    asked = ({"model": args.model, "effort": args.effort}, {"model": args.judge, "effort": args.judge_effort})
    if held and (held.get("narrator"), held.get("judge")) != asked:
        parser.error("--output holds the scenes of another narrator or judge")
    rows: list[dict[str, Any]] = list(held.get("scenes") or ())
    player, started = Player(args), time.perf_counter() - float(held.get("elapsed_s") or 0)
    summary = report(rows)
    for kind, asked_for in (("juno", args.juno), ("ordinary", args.ordinary)):
        wanted = asked_for - sum(row["kind"] == kind and not row.get("by_rules") for row in rows)
        for row in getattr(player, kind)(wanted, SEED + len(rows)):
            if judge is not None and not row["by_rules"]:
                try:
                    row["read"] = read_scene(judge, row)
                except Exception as exc:  # a scene that couldn't be read is reported as unread, never as clean
                    row["read"] = {"error": f"{type(exc).__name__}: {str(exc)[:160]}"}
            rows.append(row)
            summary = report(rows)
            keep(args, rows, summary, time.perf_counter() - started)
            print(f"{kind} {len([r for r in rows if r['kind'] == kind and not r.get('by_rules')])}/{asked_for}: {row['typed'][:50]} | "
                  f"{[odd['quote'] for odd in row.get('read', {}).get('counted') or ()]}", file=sys.stderr, flush=True)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
