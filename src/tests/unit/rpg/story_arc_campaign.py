"""A campaign with a main story, its acts and side threads, for the story arc's tests."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.arc import acts
from app.apps.rpg.foundation.state import arc_book as threads
from app.apps.rpg.rules.arc.clock import arc_day
from app.apps.rpg.rules.arc.setup import MAIN_THREAD, begin_main_story
from app.apps.rpg.rules.arc.turn import arc_turn
from app.apps.rpg.rules.consequences import world_facts
from app.apps.rpg.rules.later import FactPass
from app.apps.rpg.rules.quest import story
from app.apps.rpg.rules.quest import story_package as _package
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.turn_world import facts_lead_on

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"

VILLAGE, GROVE = "location:aurelia:starfall-village", "location:aurelia:arrival-grove"

LIORA, ORIK, MALREC = "npc:liora-fen", "npc:orik-stonewake", "npc:archon-malrec"

MIRI, RHEA, BRINDLE = "npc:miri-kestrel", "npc:captain-rhea-sunward", "npc:brindle-gearwing"

DAY = 24 * 60

TRUTHS = ("Orik paid the carter to drive the cart south and keep quiet",
          "The mill's ledgers were burned by the miller's own nephew",
          "A river guild buys stolen grain through the abbey's cellar",
          "The governor's seal was copied by a forger in the capital",
          "An old oath binds the founders' heirs to feed the deep gate",
          "Sealing the gate for good starves the valley of its warm springs")

MAIN_STORY = {"title": "The Long Tithe", "premise": "Carts vanish on the north road.", "question": "Who takes them?",
              "force": {"id": MALREC, "kind": "person", "aims": "Bleed the villages dry", "hidden": True},
              "opening": [], "epic_facts": ["gate_fate"]}


def _document(**rules) -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    world = document["simulation_state"]["world_model"]
    world["fact_effects"] = [{"when": {"gate_fate": "sealed"},
                              "place": {"location": VILLAGE, "line": "The gate stands sealed above the village."}}]
    if rules:
        document["simulation_state"]["campaign_rules"] = {"settings": dict(rules)}
    return document


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _apply(document: dict, changes: list) -> dict:
    return reduce(document, list(changes))[0]


def _led(document: dict, applied: list) -> tuple[list, list[str]]:
    """What the facts ``applied`` wrote lead to, once (``rules/later.py``)."""
    return facts_lead_on(FactPass.after(_sim(document), applied), _sim(document))


def _main(document: dict) -> dict:
    return threads.thread(_sim(document), MAIN_THREAD)


def _begun(**rules) -> dict:
    document = _document(**rules)
    return _apply(document, begin_main_story(_sim(document), main_story=MAIN_STORY, premise="", revision=0))


def _clock(document: dict, minute: int) -> dict:
    _sim(document)["environment"]["absolute_minutes"] = minute
    return document


def _act(number: int, scope: str, *, finale: bool = False, **changed) -> dict:
    """One act of the scripted main thread: Orik returns in each with a new goal against the hero, and each act's way
    sets a thread fact the next one may read."""
    truth = TRUTHS[number - 1]
    package = {
        "title": f"The Tithe, Part {number}", "scope": scope, "giver": LIORA,
        "premise": f"Liora asks after the carts again ({number}).", "stakes": "The village's winter stores.",
        "truth": truth, "keeper": ORIK,
        "stages": [
            {"summary": "Ask Orik", "ways": [{"label": "Ask Orik", "conditions": [{"kind": "talk", "subject": ORIK}],
                                              "told": truth, "sets": [{"fact": f"thread:asked-{number}", "value": True}]}]},
            {"summary": "Find the tracks", "ways": [{"label": "Search the grove", "conditions": [
                {"kind": "reach", "subject": GROVE}], "sets": [{"fact": "tracks", "value": True}]}]},
            {"summary": "Tell Liora", "ways": [{"label": "Tell Liora", "conditions": [
                {"kind": "talk", "subject": LIORA}], "sets": [{"fact": "told", "value": True}]}]}],
        "reveal_stage": 0,
        "opposition": [{"npc": ORIK, "summary": f"Keep the mill's secret, try {number}",
                        "beats": [{"chance": 0.5, "rumour": "Orik counts coins late."}]}],
        "knowledge": [{"npc": LIORA, "text": f"The carts left at dawn ({number}).", "shares": "freely"}],
        "endings": [{"title": "Found out", "when": {"told": True}, "told": "Liora knows where the carts went."},
                    {"title": "Unknown", "told": "The carts stay a mystery."}],
        "reward": {"xp": 40, "copper": 60}}
    if finale:
        package["finale"] = True
        package["stages"][2]["ways"][0]["sets"] = [{"fact": "told", "value": True}, {"fact": "gate_fate", "value": "sealed"}]
    package.update(changed)
    return package


def _fold(document: dict, number: int, package: dict, *, revision: int | None = None,
          thread_id: str = MAIN_THREAD) -> tuple[dict, list]:
    wanted = threads.thread(_sim(document), thread_id)["wanted"]["act"]
    folded = acts.fold_act(document, {"thread_id": thread_id, "act": number,
                                      "revision": wanted["revision"] if revision is None else revision,
                                      "package": package})
    assert not folded.refused, folded.refused
    assert any(isinstance(change, c.ArcActLinked) for change in folded.changes), \
        f"the act was refused: {folded.changes}"
    return _apply(document, folded.changes), folded.changes


def _refused(document: dict, number: int, package: dict, *, thread_id: str = MAIN_THREAD) -> str:
    """An act this timeline waits for, refused: the fold stalls the thread (Q-115); the reason is the check's."""
    row = threads.thread(_sim(document), thread_id)
    wanted = row["wanted"]["act"]
    folded = acts.fold_act(document, {"thread_id": thread_id, "act": number, "revision": wanted["revision"],
                                      "package": package})
    assert not folded.refused and [type(change) for change in folded.changes] == [c.ArcStalled], "the act folded"
    try:
        acts.check_act(document, row, package, act=number, revision=wanted["revision"],
                       replaces=number <= threads.act_number(row))
    except _package.Refused as exc:
        return str(exc)
    raise AssertionError("the act folded")


def _quest(document: dict, quest_id: str) -> dict:
    return next(row for row in _sim(document)["quest_state"]["quests"] if row.get("quest_id") == quest_id)


def _complete(document: dict, quest_id: str, *, revision: int) -> tuple[dict, list]:
    """The act played through: offered, taken up, each stage's way taken (its facts set), its ending, then the arc's
    step of the turn."""
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available"),
                                 c.QuestStatusChanged(quest_id=quest_id, status="active")])
    quest = _quest(document, quest_id)
    sets = [c.FactSet(fact_id=fact["fact"], value=fact.get("value", True), source=quest_id)
            for step in quest["steps"] for way in (step.get("any_of") or [step]) for fact in way.get("sets") or ()]
    stepped = [c.QuestStepCompleted(quest_id=quest_id, stage=index + 1, step_id=step["id"])
               for index, step in enumerate(quest["steps"])]
    document = _apply(document, [*sets, *stepped])
    ended, _ = story.ending_changes(_sim(document), _quest(document, quest_id), world_facts(_sim(document)))
    applied = [*sets, *stepped, *ended, c.QuestStatusChanged(quest_id=quest_id, status="completed")]
    document = _apply(document, [*ended, c.QuestStatusChanged(quest_id=quest_id, status="completed")])
    more, _ = arc_turn(_sim(document), applied, revision=revision)
    return _apply(document, more), more


def _side(document: dict, thread_id: str = "side-1", *, scope: str = "regional", source: str = "grown") -> dict:
    return _apply(document, [
        c.ArcStarted(thread_id=thread_id, source=source, thread={
            "scope": scope, "throughline": {"title": "The Captain's Badge", "premise": "A badge is sold.",
                                            "question": "Who bought it?", "force": {"id": RHEA, "kind": "person"}}}),
        c.ArcJobWanted(thread_id=thread_id, job="act", act=1, revision=0, minute=0)])


def _days(document: dict, days: int, *, revision: int = 1) -> dict:
    start = _sim(document)["environment"]["absolute_minutes"]
    for day in range(1, days + 1):
        _clock(document, start + day * DAY)
        changes, _ = arc_day(_sim(document), before=start + (day - 1) * DAY, after=start + day * DAY, revision=revision)
        document = _apply(document, changes)
    return document


def _told_on_the_last_turn() -> dict:
    """Act 1 with its truth told at its last stage, and an ending that reads it."""
    package = _act(1, "personal", reveal_stage=2,
                   endings=[{"title": "Out in the open", "when": {"revealed": True}, "told": "Everyone knows."},
                            {"title": "Unknown", "told": "The carts stay a mystery."}])
    package["stages"][0]["ways"][0]["told"] = "Orik shrugs and pours."  # the truth is told at the last stage only
    package["stages"][2]["ways"][0]["told"] = TRUTHS[0]
    return package
