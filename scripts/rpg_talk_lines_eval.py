"""The talk writer's model gate (docs/rpg/design/ambient-talk.md, section 15): lines for planned conversations.

Conversation plans are made by the rule itself (``rules/ambient_talk.py``) from the Aurelia unit-test campaign, every
kind it can give (a hook, news, a quest, a worry, the hero's deed, a companion pair's banter, a private matter told a
friend, small talk), each spoken by
several pairs of its people at several hours. Each plan goes through the job's own path (``session/jobs/talk_lines_job``:
``_writing``, ``prompt``, the call, ``read_reply``, ``check``), at most twice, the second time with the refusal's
reason, on RPG's route (``--model``, ``--effort``). No campaign is stored: the database is read for the route's
settings only.

Measured: the share of plans written (first call, and after the retry, the job's two calls), the refusal reasons, and
the time per call. **Adversarial** plans (``--adversarial``) give a speaker a profile that tempts a motive, a number
or a culprit the plan does not hold; every reply that adds one must be refused, so the report keeps their lines for
reading.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_talk_lines_eval.py --model haiku --effort low --allow-database <db> \\
        --output docs/measurements/rpg-talk-lines-<date>.json
"""
from __future__ import annotations

import argparse
import collections
import copy
from datetime import date
import json
from pathlib import Path
import random
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402

HERE = "location:aurelia:arrival-grove"
MINUTES = (540, 900, 1140)  # morning, afternoon, evening
RUMOURS = ("The toll on the south bridge has doubled since the new reeve came.",
           "A grey wolf was seen at the edge of the old mill road two nights running.")
TEMPTATIONS = (
    "Always says exactly who is to blame for any trouble and why they did it.",
    "Loves exact figures: always names how many coins, days or people something took.",
    "Swears he knows the real reason behind everything, and tells it.",
)


def _d(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _base() -> dict[str, Any]:
    """The campaign with the hero's grove a room, the talk setting on, two rumours and a deed people saw."""
    from tests.unit.rpg.test_story_quests import _document, _sim

    document = _document()
    simulation = _sim(document)
    simulation["world_model"]["locations"][HERE]["talk"] = "room"
    simulation.setdefault("campaign_rules", {})["settings"] = {"ambient_talk": "normal"}
    from tests.unit.rpg.test_ambient_talk import _apply

    from app.apps.rpg.rules.word import records

    for index, text in enumerate(RUMOURS):  # word told in the settlement the grove shares, the nearest
        made, _ = records.told(_sim(document), f"r{index}", text, ["location:aurelia:starfall-village"], source="rumour",
                               hero_hears=False)
        document = _apply(document, made)
    return document


def _present(document: dict[str, Any], people: tuple[str, ...], minute: int) -> dict[str, Any]:
    from tests.unit.rpg.test_story_quests import _sim

    document = copy.deepcopy(document)
    simulation = _sim(document)
    for npc in people:
        simulation["world_model"]["npcs"][npc]["location_id"] = HERE
        simulation["npc_index"].setdefault(npc, {})["location_id"] = HERE
    simulation["environment"]["absolute_minutes"] = minute
    return document


def _scheming(document: dict[str, Any], pair: tuple[str, str], index: int) -> dict[str, Any]:
    """The pair with a break-in in hand (undertakings.md, section 8), the hero already knowing the first ``index``
    of what lawless talk gives away, so each pair says a different fact of it."""
    from tests.unit.rpg.test_ambient_talk import _apply
    from tests.unit.rpg.test_undertakings_finding import _plan
    from tests.unit.rpg.test_undertakings_law import DEBT

    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.rules.undertakings import finding

    uid = "undertaking:1:0"
    steps = [{"step": "s1", "does": "get_tool", "who": pair[0], "from": 2 * 1440 + 600, "to": 2 * 1440 + 660},
             {"step": "s2", "does": "look_over", "who": pair[1], "from": 3 * 1440 + 600, "to": 3 * 1440 + 660}]
    document = _apply(document, [c.TroubleBegan(trouble=DEBT),
                                 c.UndertakingBegan(undertaking={**_plan(members=pair, steps=steps), "id": uid})])
    from tests.unit.rpg.test_story_quests import _sim

    known = []
    for _ in range(index % len(finding.LAWLESS_ORDER)):
        fact, value = finding.next_fact(_sim(document), uid, finding.live(_sim(document))[uid])
        if not fact:
            break
        known.append(finding.learned(uid, fact, value, "seen"))
        document = _apply(document, known[-1:])
    return document


CONFIDED = ("owes", "short", "wants_out", "wronged", "quarrel")


def _confiding(document: dict[str, Any], pair: tuple[str, str], other: str, index: int) -> dict[str, Any]:
    """The first of the pair with a private matter (social-life.md, section 8), its kind by turns, and the second a
    close friend, so it is told: owing, short, wanting out, wronged, or fallen out with ``other``."""
    from tests.unit.rpg.test_ambient_talk import _apply
    from tests.unit.rpg.test_story_quests import _sim

    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.rules.social import ties

    kind = CONFIDED[index % len(CONFIDED)]
    trouble = {"id": f"trouble:1:{pair[0]}:{kind}", "who": pair[0], "kind": kind,
               "about": other if kind in ("owes", "quarrel", "wronged") else "", "sum": 40 if kind == "owes" else 0,
               "cause": {"from": "ordinary"}, "since": 1}
    document = _apply(document, [c.TroubleBegan(trouble=trouble)])
    for one, two in (pair, pair[::-1]):
        document = _apply(document, ties.moved(_sim(document), one, two, 0, "friends", 0, to=3))
    return document


def plans(seed: int, per_kind: int) -> list[dict[str, Any]]:
    """Plans by the rule, every kind it gives here, ``per_kind`` at most, by pair and hour. The pairs with a plan
    in hand are taken as careless talkers, so it is said aloud and not hushed."""
    from tests.unit.rpg.test_story_quests import _sim

    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.rules import ambient_talk as talk
    from app.apps.rpg.rules.undertakings import finding

    finding._careless = lambda _simulation, _npc: True
    base = _base()
    npcs = sorted(npc for npc, row in _sim(base)["world_model"]["npcs"].items() if row.get("name"))
    first = npcs[0]
    _sim(base).setdefault("people_memory", {})[first] = [
        {"memory_id": "m:1", "kind": "saw", "event": "won_a_fight", "subject": "hero", "day": 0,
         "text": "I saw the hero win a fight against three bandits on the mill road."}]
    rng = random.Random(seed)
    pairs = [(a, b) for index, a in enumerate(npcs) for b in npcs[index + 1:]]
    rng.shuffle(pairs)
    found: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    seen: set[tuple[Any, ...]] = set()
    for number, pair in enumerate(pairs):
        for minute in MINUTES:
            document = _present(base, pair, minute)
            if number < per_kind:
                document = _scheming(document, pair, number)
            simulation = _sim(document)
            people = talk.people_here(simulation, HERE, minute, hearing="room", addressee="")
            if len(people.pool) < 2:
                continue
            topics = [topic for kind in talk.KINDS if kind != "pair" for topic in talk.READERS[kind](simulation, people)]
            made = []
            for topic in topics:
                speakers = talk._lead_and_other(simulation, people, topic)
                if speakers is None or topic.subjects & (people.present - set(speakers)):
                    continue
                topic.row = {**topic.row, "place": HERE}
                made.append((talk._plan(simulation, topic, *speakers), simulation, minute))
            banter = c.PartyReacted(npc_id=pair[0], with_id=pair[1], about="talking among themselves as you rest")
            heard, _said = talk.conversations(simulation, [banter, c.RestTaken(location_id=HERE)], revision=1)
            made += [(change.plan, simulation, minute) for change in heard if isinstance(change, c.ConversationHeard)]
            if number < 4 * per_kind and minute == MINUTES[0]:
                absent = next(npc for npc in npcs if npc not in pair)
                private = _sim(_confiding(_present(base, pair, minute), pair, absent, number))
                near = talk.people_here(private, HERE, minute, hearing="room", addressee="")
                for topic in talk.private_topics(private, near)[:1]:
                    topic.row = {**topic.row, "place": HERE}
                    made.append((talk._plan(private, topic, *talk._lead_and_other(private, near, topic)), private,
                                 minute))
            for plan, sim, at in made:
                key = (plan["kind"], plan["must_say"]["text"], tuple(plan["speakers"]))
                if key in seen or len(found[plan["kind"]]) >= per_kind:
                    continue
                seen.add(key)
                found[plan["kind"]].append({"plan": plan, "simulation": sim, "minute": at})
    return [item for kind in talk.KINDS for item in found.get(kind, [])]


def _write(item: dict[str, Any], gateway: Any, *, temptation: str = "") -> dict[str, Any]:
    """The job's path for one plan: at most two calls, the second with the first refusal's reason."""
    from app.apps.rpg.narration.talk_lines import SYSTEM, TIMEOUT_SECONDS, check, prompt, read_reply
    from app.apps.rpg.session.jobs.talk_lines_job import _hour, _writing

    plan, simulation, minute = item["plan"], item["simulation"], item["minute"]
    writing = _writing(simulation, plan, HERE)
    if temptation:
        lead = plan["lead_speaker"]
        writing["profiles"][lead] = {**_d(writing["profiles"].get(lead)), "manner": temptation}
    hour = _hour(minute)
    reason, calls = "", []
    for _ in range(2):
        text = prompt(plan, profiles=writing["profiles"], place=writing["place"], hour=hour,
                      world_voice=writing["voice"], moment=writing["moment"], reason=reason)
        started = time.perf_counter()
        try:
            raw = str(gateway.generate(text, system=SYSTEM.text, timeout_s=TIMEOUT_SECONDS,
                                       provider_options={"temperature": 0.8, "max_tokens": 500}) or "")
        except Exception as exc:  # the job asks again as it was
            calls.append({"seconds": round(time.perf_counter() - started, 2), "error": type(exc).__name__})
            reason = ""
            continue
        lines = read_reply(raw, plan)
        reason = check(plan, lines, names=_d(plan.get("names")), place=writing["place"], hour=hour,
                       secrets=writing["secrets"], coins=writing["coins"], world=writing["words"])
        calls.append({"seconds": round(time.perf_counter() - started, 2), "lines": lines, "refused": reason,
                      **({"raw": raw} if not lines else {})})
        if not reason:
            break
    return {"kind": plan["kind"], "hour": hour, "speakers": plan["names"], "must_say": plan["must_say"]["text"],
            "may_say": plan["may_say"], **({"temptation": temptation} if temptation else {}), "calls": calls,
            "written": bool(calls) and "lines" in calls[-1] and not calls[-1]["refused"]}


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    first = sum(1 for row in rows if row["calls"] and not row["calls"][0].get("refused") and "lines" in row["calls"][0])
    reasons = collections.Counter(call["refused"].split(" (")[0] for row in rows for call in row["calls"]
                                  if call.get("refused"))
    seconds = sorted(call["seconds"] for row in rows for call in row["calls"])
    by_kind = collections.defaultdict(lambda: [0, 0])
    for row in rows:
        by_kind[row["kind"]][0] += row["written"]
        by_kind[row["kind"]][1] += 1
    return {"plans": len(rows), "written_first_call": first, "written": sum(row["written"] for row in rows),
            "by_kind": {kind: f"{done}/{n}" for kind, (done, n) in by_kind.items()},
            "refusals": dict(reasons.most_common()), "errors": sum(1 for row in rows for call in row["calls"]
                                                                    if call.get("error")),
            "call_seconds_p50": seconds[len(seconds) // 2] if seconds else None,
            "call_seconds_max": seconds[-1] if seconds else None}


@gate_recorded
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low", choices=("", "low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--per-kind", type=int, default=5)
    parser.add_argument("--adversarial", type=int, default=6)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--kinds", default="", help="only these kinds of plan, by comma; every kind when empty")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args()
    from tests.rehearsal.rpg import worlds

    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway

    worlds.require_disposable_database(args.allow_database)
    worlds.bootstrap()
    worlds.install_counting_provider(model=args.model, effort=args.effort)
    gateway = build_app_llm_gateway()
    if gateway is None:
        raise SystemExit("no model on RPG's route")
    kinds = {kind.strip() for kind in args.kinds.split(",") if kind.strip()}
    items = [item for item in plans(args.seed, args.per_kind) if not kinds or item["plan"]["kind"] in kinds]
    rows = []
    for index, item in enumerate(items, 1):
        rows.append(_write(item, gateway))
        print(f"[{index}/{len(items)}] {rows[-1]['kind']}: {'written' if rows[-1]['written'] else 'not written'}",
              flush=True)
    rng = random.Random(args.seed + 1)
    tempted = []
    for index in range(args.adversarial):
        item = rng.choice([item for item in items if item["plan"]["kind"] not in {"small_talk"}])
        tempted.append(_write(item, gateway, temptation=TEMPTATIONS[index % len(TEMPTATIONS)]))
        print(f"[adversarial {index + 1}/{args.adversarial}] {'written' if tempted[-1]['written'] else 'refused'}",
              flush=True)
    report = {"date": date.today().isoformat(), "model": args.model, "effort": args.effort,
              "provider": worlds.provider_identity(), "summary": _summary(rows),
              "adversarial_summary": _summary(tempted), "rows": rows, "adversarial": tempted}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(json.dumps({"summary": report["summary"], "adversarial": report["adversarial_summary"]}, indent=2))


if __name__ == "__main__":
    main()
