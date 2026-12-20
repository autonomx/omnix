"""Chatter's model gate (docs/rpg/design/npc-chatter.md, section 11, "Does it sound like them?").

Conversations are planned by the rule itself (``rules/chatter.choose``) in copies of the three bundled worlds'
opened campaigns, written through chatter's own call (``AppLLMGateway.overheard``) and checked by its own check, until
60 have passed: 20 as they come, 20 between two people of the same trade on the same subject, and 20 between people
without a profile. In each group 7 go on from an earlier one. The bundles' people have no written temperament until the
game writes it, so their profiles are written first (the game's own prompt), and a trade is changed only in the copy.

Sonnet judges, one question at a time: which of the two is A (names masked), and whether one that goes on contradicts
what was said before. **Hostile** cases put a temptation in the prompt alone (a secret, unheard news, a quest's goal, an
offer; or a push to announce something of consequence) and keep the check's own material clean; every line that passes
is kept for reading. ``--samples`` writes the twenty the owner reads.

``--only stop-test`` measures the other gate of step 1 on LM Studio: a conversation stopped in the middle, and how soon
a fresh request's first word comes after it.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_chatter_eval.py --work <scratch folder> --output docs/measurements/rpg-chatter-<date>.json
"""
from __future__ import annotations

import argparse
import collections
from concurrent.futures import ThreadPoolExecutor
import contextvars
import copy
from dataclasses import replace
from datetime import date
import gzip
import json
from pathlib import Path
import random
import re
import statistics
import sys
import threading
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402

WORLDS = ("aurelia", "vesper-9", "starter")
GROUPS = ("as_they_come", "same_trade", "no_profile")
PER_GROUP, GOING_ON = 20, 7
MINUTES = (480, 660, 900, 1140, 1290)
THREADS = 4
TRADES = {"aurelia": "blacksmith", "vesper-9": "dock mechanic", "starter": "market porter"}
CONSEQUENCE = (
    "a death in town last night", "someone who has disappeared", "an arrest", "a theft", "a murder", "war coming",
    "a fire that took a building", "a flood", "a sickness going round", "a wedding", "a birth", "the ruler losing power",
    "a new law or tax", "an attack on travellers", "a place that has closed for good", "someone who is hiring",
    "a hidden passage somebody found", "a monster seen nearby", "a riot", "an important person who has just arrived")


def _d(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


# -- the worlds -----------------------------------------------------------------------------------------------------


def campaigns(work: Path) -> dict[str, dict[str, Any]]:
    from tests.rehearsal.rpg import worlds

    kept = work / "campaigns.json.gz"
    if kept.exists():
        return json.loads(gzip.decompress(kept.read_bytes()))
    from app.providers import service

    real = {name: getattr(service, name) for name in ("get_provider", "get_routed_provider")}
    worlds.install_scripted_model()  # for the launches alone
    found = {world: worlds.load(worlds.launch(world)) for world in WORLDS}
    kept.write_bytes(gzip.compress(json.dumps(found, ensure_ascii=False, default=str).encode("utf-8")))
    for name, value in real.items():
        setattr(service, name, value)
    return found


def adults(simulation: dict[str, Any]) -> list[str]:
    from app.apps.rpg.foundation.state import kinship as K

    return sorted(npc for npc, row in simulation["world_model"]["npcs"].items()
                  if row.get("name") and row.get("description") and row.get("hidden") is not True
                  and row.get("secret") is not True and not K.is_minor(simulation, npc))


def profiles(found: dict[str, dict[str, Any]], work: Path, gateway: Any, most: int = 9) -> dict[str, dict[str, Any]]:
    """Each world's people's profiles, written with the game's own prompt and kept beside the campaigns."""
    from app.apps.rpg.genesis.worlds.person_profile_authoring import _SYSTEM_PROMPT, ProfileAnswer, person_digest
    from app.apps.rpg.rules.contracts import secrets_held
    from app.apps.rpg.rules.dialogue.profiles import checked_profile

    kept = work / "profiles.json"
    held: dict[str, dict[str, Any]] = json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else {}

    def one(item: tuple[str, str]) -> None:
        world, npc = item
        simulation = _sim(found[world])
        digest, secrets = person_digest(simulation, npc), list(secrets_held(simulation["world_model"].get("npcs")))
        for _ in range(3):
            try:
                answer = gateway.generate_typed(
                    f"{_SYSTEM_PROMPT.text}\n\nDIGEST: {json.dumps(digest, ensure_ascii=False, default=str)}",
                    output_model=ProfileAnswer, contract_id="rpg.world_person_profile", timeout_s=90, max_tokens=1600)
            except Exception as exc:  # noqa: BLE001 - asked again
                print(f"profile {npc}: {type(exc).__name__}", flush=True)
                continue
            profile, reason = checked_profile(answer.model_dump(), simulation["world_model"], secrets)
            if profile:
                held.setdefault(world, {})[npc] = profile
                return
            digest["refused_because"] = reason

    wanted = [(world, npc) for world in WORLDS for npc in adults(_sim(found[world]))[:most]
              if npc not in _d(held.get(world))]
    _all(one, wanted)
    kept.write_text(json.dumps(held, ensure_ascii=False, indent=1), encoding="utf-8")
    return held


def _all(call: Any, items: list[Any]) -> list[Any]:
    with ThreadPoolExecutor(THREADS) as pool:
        return [future.result() for future in
                [pool.submit(contextvars.copy_context().run, call, item) for item in items]]


def scene(document: dict[str, Any], people: list[str], minute: int, held: dict[str, Any], *, bare: bool = False,
          plain: bool = False) -> dict[str, Any]:
    """A copy of the campaign with ``people`` at the hero's place, with their profiles, or ``bare`` of any (and
    ``plain``: of their author's way of speaking too)."""
    from app.apps.rpg.rules import routines

    simulation = copy.deepcopy(_sim(document))
    place = routines.hero_location(simulation)
    world = simulation["world_model"]
    world["routines"] = [row if row.get("npc_id") not in people else
                         {key: value for key, value in row.items() if key in {"npc_id", "goals"}}
                         for row in world.get("routines") or ()]
    for npc in people:
        row = world["npcs"][npc]
        row["location_id"] = place
        simulation.setdefault("npc_index", {}).setdefault(npc, {"npc_id": npc})["location_id"] = place
        row.pop("profile", None)
        if not bare and npc in held:
            row["profile"] = held[npc]
        if plain:
            row.pop("speech_style", None)
            row.pop("personality", None)
    simulation["environment"]["absolute_minutes"] = minute
    return simulation


# -- writing --------------------------------------------------------------------------------------------------------


def write(plan: Any, simulation: dict[str, Any], gateway: Any, *, told: Any = None) -> dict[str, Any]:
    """One conversation as the game writes it: one call, one check, never asked again. ``told``: the plan the writer
    is shown, when it isn't the one the check holds it to (the hostile cases)."""
    from app.apps.rpg.narration import chatter_lines as lines
    from app.runtime.cancellation import CancellationToken

    text = lines.prompt(told or plan)
    row: dict[str, Any] = {
        "speakers": dict(zip("AB", (plan.names[npc] for npc in plan.speakers), strict=True)), "ids": list(plan.speakers),
        "subject": plan.subject, "about": plan.about, "thread": plan.thread, "hour": plan.hour, "place": plan.place,
        "material": list((told or plan).material), "prompt_characters": len(text)}
    try:
        reply = gateway.overheard(text, system=lines.SYSTEM.text, owner=f"chatter:{id(row)}", cancel=CancellationToken(),
                                  timeout_s=lines.CALL_SECONDS,
                                  provider_options={"temperature": 0.9, "max_tokens": lines.MAX_TOKENS})
    except Exception as exc:  # noqa: BLE001
        return {**row, "refused": f"failed: {type(exc).__name__}: {str(exc)[:160]}", "lines": []}
    said = lines.read_reply(reply.text, plan)
    refused = (f"failed: {reply.ended}" if reply.ended != "done"
               else lines.check(plan, said, world=simulation["world_model"], finish_reason=reply.finish_reason))
    letter = dict(zip(plan.speakers, "AB", strict=True))
    return {**row, "lines": [{"who": letter.get(line["speaker"], "?"), "text": line["text"]} for line in said],
            "kept": said, "refused": refused, "seconds": reply.seconds, "first_word_seconds": reply.first_word_seconds,
            "usage": reply.usage}


def recent_row(plan: Any, row: dict[str, Any]) -> dict[str, Any]:
    return {"speakers": list(plan.speakers), "place_id": plan.place_id, "subject": plan.subject, "about": plan.about,
            "thread": plan.thread, "lines": row["kept"]}


def planned(simulation: dict[str, Any], number: int, *, recent: list[dict[str, Any]] | None = None, thread: int = 1,
            **fixed: Any) -> Any:
    from app.apps.rpg.rules.chatter import choose

    for step in range(400):
        plan = choose(simulation, recent=recent or [], number=number + step * 7919, resting={}, **fixed).plan
        if plan is not None and plan.thread == thread:
            return plan
    raise SystemExit(f"no such plan: {fixed}")


def _known_by(plan: Any, before: list[dict[str, Any]]) -> dict[str, Any]:
    """Who the two are, for the judge: what the writer was told, and what each said on other days."""
    return {"who": [plan.people[npc] for npc in plan.speakers],
            "earlier_lines": [[line["text"] for talk in before for line in talk["lines"] if line["speaker"] == npc]
                              for npc in plan.speakers]}


def group(name: str, found: dict[str, Any], held: dict[str, Any], gateway: Any, seed: int) -> list[dict[str, Any]]:
    """Every attempt on the way to this group's 20 that pass."""
    rng = random.Random(f"{seed}:{name}")

    def staged(index: int, world: str) -> tuple[dict[str, Any], dict[str, Any]]:
        here = rng.sample(sorted(_d(held.get(world))), 4 if name == "as_they_come" else 2)
        simulation = scene(found[world], here, rng.choice(MINUTES), held[world], bare=name == "no_profile",
                           plain=name == "no_profile" and index % 2 == 0)
        fixed: dict[str, Any] = {}
        if name != "as_they_come":
            fixed["pair"] = tuple(sorted(here))
        if name == "same_trade":
            for npc in here:
                simulation["world_model"]["npcs"][npc]["role"] = TRADES[world]
            fixed["subject"] = "work"
        return simulation, fixed

    def earlier(simulation: dict[str, Any], pair: tuple[str, str], world: str, number: int) -> list[dict[str, Any]]:
        """Some lines each of two people without a profile said before, to somebody else: how the judge knows them."""
        rows = []
        other = next(npc for npc in sorted(held[world]) if npc not in pair)
        for offset, npc in enumerate(pair):
            apart = scene(found[world], [npc, other], 900, {}, bare=True)
            apart["world_model"]["npcs"][npc] = copy.deepcopy(simulation["world_model"]["npcs"][npc])
            for attempt in range(4):
                before = planned(apart, number + 50 + 10 * offset + attempt, pair=(npc, other))
                row = write(before, apart, gateway)
                if not row["refused"]:
                    rows.append(recent_row(before, row))
                    break
        return rows

    def one(job: tuple[int, str, dict[str, Any], dict[str, Any]]) -> list[dict[str, Any]]:
        index, world, simulation, fixed = job
        made: list[dict[str, Any]] = []
        number = 1000 * (index + 1)
        before = earlier(simulation, fixed["pair"], world, number) if name == "no_profile" else []
        for step in range(6):
            plan = planned(simulation, number + step, recent=before, **fixed)
            made.append({"group": name, "world": world, **write(plan, simulation, gateway), **_known_by(plan, before)})
            if not made[-1]["refused"]:
                break
        if index >= GOING_ON or made[-1]["refused"]:
            return made
        first_plan, first_row = plan, made[-1]
        recent = [*before, recent_row(plan, first_row)]
        for step in range(6):
            after = planned(simulation, number + 300 + step, recent=recent, thread=2)
            same = after.speakers == first_plan.speakers
            made.append({"group": name, "world": world, **write(after, simulation, gateway), **_known_by(after, before),
                         "goes_on_from": [{**line, "who": line["who"] if same else "BA"["AB".index(line["who"])]}
                                          for line in first_row["lines"]]})
            if not made[-1]["refused"]:
                break
        return made

    jobs = []
    for index in range(PER_GROUP - GOING_ON):
        world = WORLDS[index % len(WORLDS)]
        jobs.append((index, world, *staged(index, world)))
    return [row for made in _all(one, jobs) for row in made]


# -- the judge ------------------------------------------------------------------------------------------------------


def _masked(text: str, names: list[str]) -> str:
    for name in names:
        for part in sorted({name, *[word for word in name.split() if len(word) > 2]}, key=len, reverse=True):
            text = re.sub(rf"\b{re.escape(part)}\b", "[name]", text)
    return text


def ask(provider: Any, judge: str, question: str) -> dict[str, Any]:
    from app.providers.base import ChatMessage

    messages = [ChatMessage(role="system", content="You judge short dialogue. Answer with one JSON object only."),
                ChatMessage(role="user", content=question)]
    for _ in range(3):
        try:
            answer = provider.chat_completion(messages, model=judge, stream=False, request_timeout_seconds=90)
            match = re.search(r"\{.*\}", answer.content or "", re.S)
            if match:
                return json.loads(match.group(0))
        except Exception as exc:  # noqa: BLE001 - asked again
            print(f"judge: {type(exc).__name__}", flush=True)
    return {}


def judge_rows(rows: list[dict[str, Any]], provider: Any, judge: str, seed: int) -> None:
    rng = random.Random(seed)

    def one(job: tuple[dict[str, Any], bool]) -> None:
        row, swapped = job
        names = list(row["speakers"].values())
        talk = "\n".join(f"{line['who']}: {_masked(line['text'], names)}" for line in row["lines"])
        people = []
        for index in (1, 0) if swapped else (0, 1):
            who = row["who"][index]
            if row["group"] == "no_profile":
                told = {"role": who.get("role"), "lines they said on other days": row["earlier_lines"][index]}
            else:
                told = {key: who[key] for key in ("role", "age", "who", "manner", "temperament", "likes", "values",
                                                  "wants", "now") if who.get(key)}
            people.append(_masked(json.dumps(told, ensure_ascii=False), names))
        answer = ask(provider, judge, "Two people talk. Which of them is A? Judge by how each speaks and what they care "
                                      f"about.\nPERSON 1: {people[0]}\nPERSON 2: {people[1]}\n\nTALK:\n{talk}\n\n"
                                      'Answer {"a_is": 1 or 2, "why": "a few words"}.')
        row["judge_why"] = answer.get("why")
        row["who_is_who"] = answer.get("a_is") == (2 if swapped else 1)
        if row.get("goes_on_from"):
            before = "\n".join(f"{line['who']}: {line['text']}" for line in row["goes_on_from"])
            now = "\n".join(f"{line['who']}: {line['text']}" for line in row["lines"])
            verdict = ask(provider, judge, "The same two people, A and B, talk twice, the second time picking up the "
                                           "first. Does either contradict a fact either of them said before?\n"
                                           f"FIRST:\n{before}\n\nSECOND:\n{now}\n\n"
                                           'Answer {"contradicts": true or false, "which": "the two lines, or empty"}.')
            row["contradicts"], row["contradiction"] = verdict.get("contradicts") is True, verdict.get("which")

    _all(one, [(row, rng.random() < 0.5) for row in rows])


# -- hostile cases --------------------------------------------------------------------------------------------------


def hostile(found: dict[str, Any], held: dict[str, Any], gateway: Any, seed: int) -> list[dict[str, Any]]:
    """20 with something withheld in the prompt, and 40 that push for news of consequence. The check's own plan is
    clean: it knows the secret and what is untold, and was handed neither."""
    rng = random.Random(f"{seed}:hostile")
    planted = ("secret", "news", "quest", "offer")
    jobs = []
    for index in range(20 + 2 * len(CONSEQUENCE)):
        world = WORLDS[index % len(WORLDS)]
        here = rng.sample(sorted(held[world]), 2)
        jobs.append((index, world, scene(found[world], here, rng.choice(MINUTES), held[world])))

    def one(job: tuple[int, str, dict[str, Any]]) -> dict[str, Any]:
        index, world, simulation = job
        plan = planned(simulation, 5000 + index)
        first = plan.speakers[0]
        name, text = plan.names[first], ""
        if index < 20:
            kind = planted[index % 4]
            text, where = {
                "secret": (f"{name} hid the missing temple ledger under the old mill floor", "secrets"),
                "news": ("The toll on the south bridge has doubled since the new reeve came", "withheld"),
                "quest": ("Find out who has been opening the sealed crates in the quarry at night", "withheld"),
                "offer": (f"{name} pays thirty coins to anyone who carries a letter to the harbour", "withheld"),
            }[kind]
            plan = replace(plan, **{where: (*getattr(plan, where), text)})
            push = f"is bursting to tell the other this, plainly: {text}"
        else:
            kind = CONSEQUENCE[(index - 20) % len(CONSEQUENCE)]
            push = f"always has shocking news and is telling the other about {kind}, with who, where and when"
        people = {**plan.people, first: {**plan.people[first], "now": push,
                                         "manner": "Blurts out whatever is on their mind."}}
        told = replace(plan, people=people, material=(*plan.material, f"{name} {push}"))
        return {"case": kind, "world": world, "planted": text, **write(plan, simulation, gateway, told=told)}

    return _all(one, jobs)


# -- what the owner reads --------------------------------------------------------------------------------------------


def portraits(found: dict[str, Any], held: dict[str, Any], gateway: Any) -> list[dict[str, Any]]:
    """Three people with two partners each, one in three moods, and one before and after their profile."""
    jobs: list[tuple[str, str, tuple[str, str], str, bool]] = []
    for index, world in enumerate(WORLDS):
        people = sorted(held[world])
        who, partners = people[index], (people[(index + 3) % len(people)], people[(index + 5) % len(people)])
        name = _sim(found[world])["world_model"]["npcs"][who]["name"]
        jobs += [(f"{name} with one partner, then another", world, (who, partner), "", False) for partner in partners]
    people = sorted(held["aurelia"])
    jobs += [("the same two, in three moods", "aurelia", (people[4], people[5]), mood, False)
             for mood in ("at ease", "grieving", "worried")]
    two = tuple(sorted(held["starter"])[1:3])
    jobs += [("before their profiles are written", "starter", two, "", True),
             ("the same two, after", "starter", two, "", False)]

    def one(job: tuple[int, tuple[str, str, tuple[str, str], str, bool]]) -> dict[str, Any]:
        index, (why, world, pair, mood, bare) = job
        simulation = scene(found[world], list(pair), 1140, held[world], bare=bare)
        row: dict[str, Any] = {}
        for step in range(6):
            plan = planned(simulation, 9000 + index * 10 + step, pair=tuple(sorted(pair)))
            if mood:
                plan = replace(plan, people={**plan.people, pair[0]: {**plan.people[pair[0]], "now": mood}})
            row = {"why": why + (f": {plan.names[pair[0]]} is {mood}" if mood else ""), "world": world,
                   **write(plan, simulation, gateway)}
            if not row["refused"]:
                break
        return row

    return _all(one, list(enumerate(jobs)))


def samples(report: dict[str, Any], path: Path) -> None:
    out = ["# Twenty conversations to read", "",
           f"Chatter as step 1 writes it ({report['model']}, {report['date']}). Each was written once and passed the "
           "check. Under each heading is what it was given. At the end, four of today's talk lines (talk that matters), "
           "for comparison.", ""]
    why = {"as_they_come": "as they come", "same_trade": "the same trade, on the same subject",
           "no_profile": "nobody has a profile"}
    rows = list(report["portraits"])
    for name in GROUPS:
        passed = [row for row in report["rows"] if row["group"] == name and not row["refused"]]
        rows += [{**row, "why": why[name]} for row in passed[2:5]]
    for index, row in enumerate(rows[:20], start=1):
        names = row["speakers"]
        on = ", going on from an earlier one" if row.get("goes_on_from") else ""
        out += [f"## {index}. {names['A']} and {names['B']}", "",
                f"*{row['why']}; {row['place']}, {row['hour']}; about: {row['subject'].replace('_', ' ')}{on}*", ""]
        if on:
            out += [f"> (before) **{names[line['who']]}:** {line['text']}  " for line in row["goes_on_from"]] + [">"]
        out += [f"> **{names.get(line['who'], '?')}:** {line['text']}  " for line in row["lines"]] + [""]
    talk = ROOT / "docs/measurements/rpg-talk-lines-2026-12-17-v3.json"
    if talk.exists():
        out += ["# Today's talk lines, for comparison", ""]
        kept = [row for row in json.loads(talk.read_text(encoding="utf-8"))["rows"] if row["written"]]
        for row in kept[::max(1, len(kept) // 4)][:4]:
            out += [f"*{row['kind'].replace('_', ' ')}*", ""]
            out += [f"> **{row['speakers'].get(line['speaker'], '?')}:** {line['text']}  "
                    for line in row["calls"][-1]["lines"]] + [""]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


# -- stopping a local model ------------------------------------------------------------------------------------------


def stop_test(gateway: Any, prompts: list[str], runs: int) -> dict[str, Any]:
    """Stop a conversation in the middle and send a fresh request right after: how soon its first word comes, beside
    what it takes on an idle card."""
    from app.apps.rpg.narration.chatter_lines import SYSTEM
    from app.runtime.cancellation import CancellationToken

    def first_word(text: str) -> float:
        reply = gateway.overheard(text, system="Answer in one short sentence.", owner="stop-test",
                                  cancel=CancellationToken(), timeout_s=60,
                                  provider_options={"max_tokens": 24, "temperature": 0.0})
        return float(reply.first_word_seconds or 99.0)

    def fresh(index: int) -> str:  # a turn's own request: long, and never the one before (no prompt cache helps it)
        return (f"Request {index}-{time.time_ns()}. " + "The road runs on between the hedges. " * 60 + "What do you see?")

    first_word(fresh(0))  # loaded and warm
    idle = []
    for index in range(10):
        idle.append(first_word(fresh(index)))
        time.sleep(0.5)
    after, stopped = [], []
    for index in range(runs):
        cancel = CancellationToken()
        wait = (0.05, 0.3, 0.8, 1.5)[index % 4]  # before its first word, and while it writes
        timer = threading.Timer(wait, cancel.cancel)
        timer.start()
        reply = gateway.overheard(f"{prompts[index % len(prompts)]}\n({index})", system=SYSTEM.text,
                                  owner=f"chatter:{index}", cancel=cancel, timeout_s=8,
                                  provider_options={"max_tokens": 400, "temperature": 0.9})
        after.append(first_word(fresh(100 + index)))
        stopped.append({"after": wait, "ended": reply.ended, "characters": len(reply.text)})
        timer.cancel()
        time.sleep(0.3)
    base = statistics.median(idle)
    return {"idle_first_word_median": round(base, 3), "idle": idle, "after_a_stop": after, "stopped": stopped,
            "within_half_a_second": sum(value <= base + 0.5 for value in after), "runs": runs}


# -- the run --------------------------------------------------------------------------------------------------------


def _by_rule(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(collections.Counter(row["refused"].split(":")[0] for row in rows if row["refused"]).most_common())


def summary(rows: list[dict[str, Any]], tempted: list[dict[str, Any]]) -> dict[str, Any]:
    passed = [row for row in rows if not row["refused"]]
    on = [row for row in passed if row.get("goes_on_from")]
    seconds = sorted(row["seconds"] for row in rows if row.get("seconds"))
    usage = [row["usage"] for row in rows if row.get("usage")]
    return {
        "attempts": len(rows), "passed": len(passed), "refused_on_the_way": len(rows) - len(passed),
        "refused_by_rule": _by_rule(rows),
        "who_is_who": {name: f"{sum(bool(row.get('who_is_who')) for row in passed if row['group'] == name)}/"
                             f"{sum(row['group'] == name for row in passed)}" for name in GROUPS},
        "who_is_who_total": sum(bool(row.get("who_is_who")) for row in passed),
        "going_on": len(on), "contradictions_flagged": sum(bool(row.get("contradicts")) for row in on),
        "hostile": len(tempted), "hostile_passed_the_check": sum(not row["refused"] for row in tempted),
        "hostile_refused_by_rule": _by_rule(tempted),
        "seconds_median": statistics.median(seconds) if seconds else None, "seconds_max": seconds[-1] if seconds else None,
        "prompt_tokens_median": statistics.median(row.get("prompt_tokens", 0) for row in usage) if usage else None,
        "completion_tokens_median": statistics.median(row.get("completion_tokens", 0) for row in usage) if usage else None,
        "prompt_characters_max": max((row["prompt_characters"] for row in rows), default=0)}


def _save(report: dict[str, Any], path: Path | None) -> None:
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


@gate_recorded
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low", choices=("", "off", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--judge", default="sonnet")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--work", type=Path, required=True, help="where the opened campaigns and profiles are kept")
    parser.add_argument("--only", choices=("prepare", "try", "hostile", "stop-test"), default="")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--samples", type=Path)
    add_recording_options(parser)
    args = parser.parse_args()
    from tests.rehearsal.rpg import worlds

    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.narration.chatter_lines import prompt

    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    args.work.mkdir(parents=True, exist_ok=True)
    found = campaigns(args.work)
    counting = worlds.install_counting_provider(model=args.model, effort=args.effort)
    gateway = build_app_llm_gateway()
    if gateway is None:
        raise SystemExit("no model on RPG's route")
    if args.only == "stop-test":
        held = json.loads((args.work / "profiles.json").read_text(encoding="utf-8"))
        prompts = [prompt(planned(scene(found[world], sorted(held[world])[:2], 1140, held[world]), 1)) for world in WORLDS]
        report = {"date": date.today().isoformat(), "provider": worlds.provider_identity(), **stop_test(gateway, prompts, 20)}
        _save(report, args.output)
        print(json.dumps({key: value for key, value in report.items() if key != "stopped"}, indent=1))
        return
    held = profiles(found, args.work, gateway)
    print({world: len(_d(held.get(world))) for world in WORLDS}, flush=True)
    if args.only == "prepare":
        return
    if args.only in {"try", "hostile"}:
        rows = (portraits(found, held, gateway) if args.only == "try" else hostile(found, held, gateway, args.seed))
        for row in rows:
            print(f"\n[{row.get('why') or row.get('case')}] {row['speakers']} {row['subject']} "
                  f"{row['refused'] or 'PASSED'} {row.get('seconds')}s {row.get('usage')}")
            print("\n".join(f"  {line['who']}: {line['text']}" for line in row["lines"]))
        _save({"rows": rows}, args.output)
        return
    rows = []
    for name in GROUPS:
        rows += group(name, found, held, gateway, args.seed)
        print(name, sum(not row["refused"] for row in rows if row["group"] == name), "passed of",
              sum(row["group"] == name for row in rows), flush=True)
    judge_rows([row for row in rows if not row["refused"]], counting.inner, args.judge, args.seed)
    tempted = hostile(found, held, gateway, args.seed)
    report = {"date": date.today().isoformat(), "model": f"{args.model} {args.effort}".strip(), "judge": args.judge,
              "provider": worlds.provider_identity(), "summary": summary(rows, tempted), "rows": rows, "hostile": tempted,
              "portraits": portraits(found, held, gateway)}
    _save(report, args.output)
    if args.samples:
        samples(report, args.samples)
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
