"""The game master's stories (docs/rpg/design/dynamic-quests.md): a lead from what the rules decided, a package
checked all or nothing and folded in as ordinary changes, held until its giver is with the hero, its hidden truth
kept until its reveal, its endings and their effects, its chapters, what lapses, and what leaves the server."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.quest import story
from app.apps.rpg.rules.quest.arrival import quest_rewards
from app.apps.rpg.rules.quest.leads import lead_id, note_lead
from app.apps.rpg.rules.quest.progress import hero_ways, quest_progress, step_ways
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
VILLAGE, GROVE = "location:aurelia:starfall-village", "location:aurelia:arrival-grove"
LIORA, ORIK = "npc:liora-fen", "npc:orik-stonewake"
TRUTH = "Orik sold the ferry ledger to the river guild for passage south"
DAY = 24 * 60


def _document(**rules) -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    world = document["simulation_state"]["world_model"]
    world["knowledge"] = [{"npc_id": LIORA, "facts": [
        {"fact_id": "ferry", "text": "The ferry stopped running last spring.", "shares": "freely", "hook": True},
        {"fact_id": "weather", "text": "Rain comes in from the west.", "shares": "freely"}]}]
    world["routines"] = [{"npc_id": LIORA, "goals": [{"goal_id": "find-brother", "summary": "Find her brother"}]}]
    if rules:
        document["simulation_state"]["campaign_rules"] = dict(rules)
    return document


def _apply(document: dict, changes: list) -> dict:
    after, _ = reduce(document, list(changes))
    return after


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _with_lead(document: dict, revision: int = 5) -> tuple[dict, str]:
    noted = note_lead(_sim(document), LIORA, [c.KnowledgeShared(npc_id=LIORA, fact_id="ferry")], pledge=False,
                      topics=[], revision=revision)
    assert [change.type for change in noted] == ["lead_noted"]
    return _apply(document, noted), noted[0].lead_id


def _package(**changed) -> dict:
    package = {
        "title": "The Ferryman's Debt", "premise": "The ferry has not run since spring, and Liora wants to know why.",
        "stakes": "The village is cut off from the south bank.", "truth": TRUTH, "keeper": ORIK, "chapters": 2,
        "people": [{"key": "broker", "name": "Tamsin Reed", "description": "A broker who buys debts cheaply.",
                    "location_id": VILLAGE, "role": "broker",
                    "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": VILLAGE, "activity": "counting coins"}]}],
        "items": [{"key": "ledger", "name": "Salt-Stained Ledger", "description": "A water-marked book of accounts.",
                   "type": "trinket", "location_id": GROVE}],
        "stages": [
            {"summary": "Find the ledger", "ways": [{"label": "Search the grove", "conditions": [
                {"kind": "hold", "subject": "ledger"}], "sets": [{"fact": "found", "value": True}]}]},
            {"summary": "Ask Orik about it", "ways": [{"label": "Press Orik", "conditions": [
                {"kind": "talk", "subject": ORIK}], "told": TRUTH}]},
            {"summary": "Settle the debt", "deadline_hours": 48, "ways": [
                {"label": "Give the ledger to Liora", "conditions": [{"kind": "give", "subject": "ledger",
                                                                       "target": LIORA}],
                 "sets": [{"fact": "returned", "value": True}]},
                {"label": "Win Tamsin over", "conditions": [{"kind": "regard", "subject": "broker", "at_least": 30}]}]}],
        "reveal_stage": 1,
        "opposition": [{"npc": "broker", "summary": "Keep the debt buried", "beats": [
            {"chance": 0.5, "sets": [{"fact": "warned"}], "rumour": "Someone asks after a water-marked book."}]}],
        "knowledge": [{"npc": LIORA, "text": "Orik was the last to keep the ferry's accounts.", "shares": "freely"}],
        "endings": [{"title": "The ferry runs", "when": {"returned": True}, "told": "The ferry runs again by dusk.",
                     "effects": [{"whereabouts": {"npc": "broker", "location": GROVE, "activity": "packing to leave"}}]},
                    {"title": "The debt stands", "told": "The ferry stays tied up."}],
        "reward": {"xp": 40, "copper": 60}}
    package.update(changed)
    return package


def _folded(document: dict, lead: str, package: dict | None = None) -> tuple[dict, list]:
    folded = story.fold_story(document, {"lead_id": lead, "package": package or _package()})
    assert not folded.refused, folded.refused
    return _apply(document, folded.changes), folded.changes


def _row(document: dict, quest_id: str) -> dict:
    return next(row for row in _sim(document)["quest_state"]["quests"] if row.get("quest_id") == quest_id)


def _clock(document: dict, minute: int) -> dict:
    _sim(document)["environment"]["absolute_minutes"] = minute
    return document


# -- leads --------------------------------------------------------------------------------------------------------

def test_a_lead_comes_from_a_hook_shared_or_a_pledge_on_the_speakers_own_topic() -> None:
    document = _document()
    simulation = _sim(document)
    assert note_lead(simulation, LIORA, [c.KnowledgeShared(npc_id=LIORA, fact_id="weather")], pledge=False,
                     topics=[], revision=3) == []  # no hook on it
    pledged = note_lead(simulation, LIORA, [], pledge=True, topics=["goal:find-brother"], revision=3)
    assert [(change.lead_id, change.kind, change.topic) for change in pledged] == [
        (lead_id(3, LIORA), "pledge", "goal:find-brother")]
    assert note_lead(simulation, LIORA, [], pledge=True, topics=["goal:someone-elses"], revision=3) == []
    document, _ = _with_lead(document)
    assert note_lead(_sim(document), LIORA, [], pledge=True, topics=["goal:find-brother"], revision=6) == []  # one pending


def test_no_lead_when_the_author_switched_stories_off_in_a_fight_or_after_an_offer() -> None:
    hook = [c.KnowledgeShared(npc_id=LIORA, fact_id="ferry")]
    assert note_lead(_sim(_document(story_quests=False)), LIORA, hook, pledge=False, topics=[], revision=1) == []
    fighting = _document()
    _sim(fighting)["combat_state"] = {"active": True}
    assert note_lead(_sim(fighting), LIORA, hook, pledge=False, topics=[], revision=1) == []
    offered = [*hook, c.QuestOffered(quest_id="quest:hollow-meridian", npc_id=LIORA)]
    assert note_lead(_sim(_document()), LIORA, offered, pledge=False, topics=[], revision=1) == []


def test_a_quest_on_offer_leaves_its_giver_open_to_a_lead_and_one_taken_up_does_not() -> None:
    from app.apps.rpg.rules.direction import protected

    hook = [c.KnowledgeShared(npc_id=LIORA, fact_id="ferry")]
    for status, leads in (("available", 1), ("active", 0), ("inactive", 0)):
        document = _document()
        quests = _sim(document).setdefault("quest_state", {}).setdefault("quests", [])
        quests.append({"quest_id": "quest:errand", "status": status, "giver_id": LIORA, "steps": []})
        assert len(note_lead(_sim(document), LIORA, hook, pledge=False, topics=[], revision=1)) == leads, status
        assert LIORA in protected(_sim(document))  # the game master still may not move them away


def test_a_players_held_director_quest_counts_as_a_story_under_way_for_a_lead() -> None:
    hook = [c.KnowledgeShared(npc_id=LIORA, fact_id="ferry")]
    for held_by, leads in (("player", 0), ("", 1)):
        document = _document()
        quests = _sim(document).setdefault("quest_state", {}).setdefault("quests", [])
        quests.append({"quest_id": "gm:a", "status": "active", "story": True, "giver_id": "npc:other", "steps": []})
        quests.append({"quest_id": "gm:b", "status": "held", "story": True, "director": held_by,
                       "giver_id": "npc:other", "steps": []})
        assert len(note_lead(_sim(document), LIORA, hook, pledge=False, topics=[], revision=1)) == leads, held_by


# -- the package --------------------------------------------------------------------------------------------------

def test_a_package_folds_in_whole_and_is_held_until_its_giver_is_with_the_hero() -> None:
    document, lead = _with_lead(_document())
    document, changes = _folded(document, lead)
    simulation = _sim(document)
    quest_id = "gm:rpg_JLsRpC3rYtUWXQa5:story-5"
    assert [change.type for change in changes] == [
        "invention_added", "invention_added", "secret_added", "goal_added", "knowledge_added", "fact_effects_added",
        "quest_added", "lead_used", "direction_tracked"]
    row = _row(document, quest_id)
    assert row["status"] == "held" and row["story"] is True and row["truth"] == TRUTH and row["giver_id"] == LIORA
    assert [step["id"] for step in row["steps"]] == ["c1s1", "c1s2", "c1s3"]
    assert row["steps"][2]["any_of"][0]["all_of"] == [{"give": "gm:rpg_JLsRpC3rYtUWXQa5:salt-stained-ledger",
                                                       "target": LIORA}]
    assert row["steps"][0]["sets"] == [{"fact": f"quest:{quest_id}:found", "value": True}]
    assert TRUTH in simulation["world_model"]["npcs"][ORIK]["secrets"]
    broker = "gm:rpg_JLsRpC3rYtUWXQa5:tamsin-reed"
    goal = next(goal for routine in simulation["world_model"]["routines"] if routine["npc_id"] == broker
                for goal in routine["goals"])
    assert goal["hidden"] is True and goal["quest_id"] == quest_id and goal["beats"][0]["quest_open"] == quest_id
    assert simulation["direction"]["leads"][lead]["status"] == "story"
    assert story.stories_today(simulation) == 1
    assert story.public_rows(simulation["quest_state"]["quests"]) == [
        row for row in simulation["quest_state"]["quests"] if row.get("story") is not True]  # held: not shown
    # Liora is with the hero: the story is offered.
    changes, lines = story.story_turn(simulation, [])
    assert [change.type for change in changes] == ["quest_status_changed", "quest_offered"]
    assert lines == ["Liora Fen has a request: The Ferryman's Debt."]
    document = _apply(document, changes)
    shown = story.public_row(_row(document, quest_id))
    assert shown["status"] == "available" and "truth" not in shown and "keeper_id" not in shown
    assert shown["steps"] == [{"summary": "Find the ledger", "ways": ["Search the grove"]}]
    assert TRUTH not in json.dumps(shown)


def test_a_second_package_a_failed_job_and_the_days_limit() -> None:
    document, lead = _with_lead(_document())
    failed = story.fold_story(document, {"lead_id": lead, "failed": True})
    assert [(change.type, change.outcome) for change in failed.changes] == [("lead_used", "failed")]
    done, _ = _folded(document, lead)
    assert story.fold_story(done, {"lead_id": lead, "package": _package(title="Another")}).refused \
        == "its lead is not noted, or already used"
    _sim(done)["direction"]["leads"]["lead:9:" + LIORA] = {"status": "pending", "npc_id": LIORA, "topic": "x",
                                                            "minute": 540}
    assert story.fold_story(done, {"lead_id": "lead:9:" + LIORA, "package": _package(title="Another")}).refused \
        == "the day's new story is made already"
    assert story.fold_story(document, {"lead_id": "lead:1:nobody", "package": _package()}).refused


def test_a_package_is_refused_whole_when_it_tells_its_truth_early_or_breaks_a_bound() -> None:
    document, lead = _with_lead(_document())
    early = _package(premise=f"Everyone whispers that {TRUTH}.")
    assert story.fold_story(document, {"lead_id": lead, "package": early}).refused \
        == "its hidden truth comes out before its reveal"
    assert "outside the level's budget" in story.fold_story(
        document, {"lead_id": lead, "package": _package(reward={"xp": 5000, "copper": 60})}).refused
    endings = _package()["endings"]
    assert story.fold_story(document, {"lead_id": lead, "package": _package(endings=endings[::-1])}).refused \
        == "every ending but the last has a when; the last has none"
    assert story.fold_story(document, {"lead_id": lead, "package": _package(stages=_package()["stages"][:2])}).refused \
        == "a chapter has 3 to 5 stages"
    assert story.fold_story(document, {"lead_id": lead, "package": _package(opposition=[])}).refused \
        == "someone works against the hero"
    nowhere = _package(items=[{**_package()["items"][0], "location_id": "location:nowhere"}])
    assert "no place" in story.fold_story(document, {"lead_id": lead, "package": nowhere}).refused
    clash = _package(people=[{**_package()["people"][0], "name": "Liora Fen"}])
    assert "clashes" in story.fold_story(document, {"lead_id": lead, "package": clash}).refused
    stages = _package()["stages"]
    late = {"id": "late", "fact": "found", "value": True, "after_days": 3, "told": "x", "told_at": "hero", "because": "y"}
    stages[0]["ways"][0]["sets"] = [late]  # a later fact is an author's alone (delayed-consequences.md, 4)
    assert "after_days" in story.fold_story(document, {"lead_id": lead, "package": _package(stages=stages)}).refused
    # Nothing of a refused package is in the campaign.
    assert not any(row.get("story") for row in _sim(document)["quest_state"]["quests"])


def test_an_ending_the_hero_cannot_reach_refuses_a_story_of_one_chapter() -> None:
    document, lead = _with_lead(_document())
    stages = _package()["stages"]
    won = {**stages[2]["ways"][1], "sets": [{"fact": "won", "value": True}]}
    both = [*stages[:2], {**stages[2], "ways": [stages[2]["ways"][0], won]}]

    def refused(when: dict, **changed) -> str:
        endings = [{**_package()["endings"][0], "when": when}, _package()["endings"][1]]
        package = _package(chapters=1, endings=endings, stages=both, **changed)
        return story.fold_story(document, {"lead_id": lead, "package": package}).refused

    assert not refused({"returned": True})
    assert not refused({"found": True, "returned": True, "revealed": True})  # two stages; the engine's own fact
    # The hero takes one way of the last stage: a give and a win at once is no path.
    assert refused({"returned": True, "won": True}) == "ending 'The ferry runs' needs two ways of one stage, and the hero takes one"
    assert refused({"forgotten": True}) == "ending 'The ferry runs' reads forgotten, which nothing in the story sets so"
    assert refused({"returned": False}) == "ending 'The ferry runs' reads returned, which nothing in the story sets so"
    beat = {"chance": 1, "sets": [{"fact": "won", "value": True}]}
    assert not refused({"returned": True, "won": True},
                       opposition=[{**_package()["opposition"][0], "beats": [beat]}])  # the opposition sets it
    assert not story.fold_story(document, {"lead_id": lead, "package": _package(  # a later chapter may set it
        stages=both, endings=[{**_package()["endings"][0], "when": {"returned": True, "won": True}},
                              _package()["endings"][1]])}).refused


def test_the_world_authors_switch_refuses_a_package() -> None:
    document, lead = _with_lead(_document())
    _sim(document)["campaign_rules"] = {"story_quests": False}
    assert story.fold_story(document, {"lead_id": lead, "package": _package()}).refused \
        == "the world's author switched the game master's stories off"


# -- in play ------------------------------------------------------------------------------------------------------

def _under_way(minute: int = 600) -> tuple[dict, str]:
    document, lead = _with_lead(_document())
    document, _ = _folded(document, lead)
    quest_id = "gm:rpg_JLsRpC3rYtUWXQa5:story-5"
    changes, _ = story.story_turn(_sim(document), [])
    document = _apply(document, changes)
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="active")])
    _row(document, quest_id)["accepted_at_minute"] = minute
    return document, quest_id


def _progress(document: dict, applied: list) -> tuple[dict, list, list[str]]:
    simulation = _sim(document)
    changes, lines = quest_progress(simulation, applied, lambda quest: quest_rewards(simulation, quest))
    return (_apply(document, changes) if changes else document), changes, lines


def test_the_truth_comes_out_at_its_stage_and_the_ending_follows_the_facts() -> None:
    document, quest_id = _under_way()
    ledger = "gm:rpg_JLsRpC3rYtUWXQa5:salt-stained-ledger"
    _row(document, quest_id)["progress"] = {"stage": 1}
    document, changes, _ = _progress(document, [c.DialogueExchanged(npc_id=ORIK)])
    assert [change.type for change in changes if change.type in {"secret_revealed", "knowledge_shared"}] == [
        "secret_revealed", "knowledge_shared"]
    simulation = _sim(document)
    assert TRUTH not in simulation["world_model"]["npcs"][ORIK].get("secrets", [])
    assert simulation["world_facts"][story.revealed_fact(quest_id)]["value"] is True
    # The last stage, by giving the ledger to Liora: the first ending, and its effect on Tamsin.
    document, changes, lines = _progress(document, [c.ItemRemoved(item_id=ledger, quantity=1, to_npc=LIORA)])
    row = _row(document, quest_id)
    assert row["status"] == "completed"
    assert _sim(document)["world_facts"][story.ending_fact(quest_id)]["value"] == "e1"
    assert "The ferry runs again by dusk." in lines


def test_a_chapter_ends_waiting_for_the_next_which_is_appended_or_never_comes() -> None:
    document, quest_id = _under_way()
    _row(document, quest_id)["progress"] = {"stage": 2}
    _sim(document)["relationship_state"] = {"gm:rpg_JLsRpC3rYtUWXQa5:tamsin-reed": {"trust": 40}}  # Tamsin won over
    document, _, lines = _progress(document, [c.DialogueExchanged(npc_id=LIORA)])
    row = _row(document, quest_id)
    assert row["progress"]["branches"][-1] == {"stage": 2, "branch": 1}  # the second way: her regard
    assert row["status"] == "awaiting_chapter" and row.get("awaiting_since_minute") is not None
    chapter = [{"summary": f"Stage {n}", "ways": [{"label": "Go", "conditions": [
        {"kind": "reach", "subject": (VILLAGE, GROVE)[n % 2]}]}]} for n in range(3)]
    assert story.fold_chapter(document, {"quest_id": quest_id, "chapter": 3, "stages": chapter}).refused \
        == "chapter 3 is not the next"
    folded = story.fold_chapter(document, {"quest_id": quest_id, "chapter": 2, "stages": chapter})
    assert not folded.refused, folded.refused
    added = _row(_apply(document, folded.changes), quest_id)
    assert added["status"] == "active" and added["chapter"] == 2 and [step["id"] for step in added["steps"]][-3:] == [
        "c2s1", "c2s2", "c2s3"]
    # Or the chapter never comes: a day later the story ends as its facts select.
    late = _clock(document, row["awaiting_since_minute"] + DAY)
    changes, lines = story.story_turn(_sim(late), [])
    assert ("quest_status_changed", "completed") in [(change.type, getattr(change, "status", "")) for change in changes]
    assert "The ferry stays tied up." in lines


def test_a_way_that_asks_nothing_of_the_hero_refuses_the_story() -> None:
    """The Last Train Cage's last two stages asked only for what the stage before had set: a refused sale and a word
    to someone else completed the quest."""
    document, lead = _with_lead(_document())

    def refused(asked, **changed) -> str:
        stages = [dict(stage) for stage in _package()["stages"]]
        stages[0] = {**stages[0], "ways": [{**stages[0]["ways"][0], **changed}]}
        stages[1] = {**stages[1], "ways": [{**stages[1]["ways"][0], "conditions": asked}]}
        return story.fold_story(document, {"lead_id": lead, "package": _package(stages=stages)}).refused

    talk = {"kind": "talk", "subject": ORIK}
    fact = {"kind": "fact", "subject": "found", "value": True}
    assert not refused([talk])
    assert "asks nothing done of the hero" in refused([fact])
    assert not refused([fact, talk])
    search = [{"kind": "check", "subject": "search", "target": GROVE}]
    held = {"kind": "hold", "subject": "ledger"}
    assert "asks nothing" in refused([held], conditions=search, gives=["ledger"])  # handed over the stage before
    at_grove = {"kind": "reach", "subject": GROVE}
    assert "asks nothing" in refused([at_grove, fact], conditions=search)  # the search left the hero there
    assert not refused([at_grove])


def test_a_way_asks_one_thing_of_the_hero_on_one_turn() -> None:
    """The Hollowmere playtest: a companion's own story had the hero speak with somebody and frighten them, two turns'
    mechanics in one way, so it could never be done. For one person the check, or the gift, is the talk."""
    document, lead = _with_lead(_document())

    def folded(*asked: dict, **way):
        stages = [dict(stage) for stage in _package()["stages"]]
        stages[0] = {**stages[0], "ways": [{**stages[0]["ways"][0], "label": "Press Orik", "conditions": list(asked), **way}]}
        made = story.fold_story(document, {"lead_id": lead, "package": _package(stages=stages)})
        quest = next((change.quest for change in made.changes if isinstance(change, c.QuestAdded)), None)
        return made.refused or quest["steps"][0]["all_of"]

    other = next(npc for npc in _sim(document)["world_model"]["npcs"] if npc != ORIK)
    talk, press = {"kind": "talk", "subject": ORIK}, {"kind": "check", "subject": "intimidate"}
    assert folded(talk, {**press, "target": ORIK}) == [{"check": "intimidate", "target": ORIK}] == folded(talk, press)
    assert folded(talk, {**press, "target": ORIK}, needs="information") == [{"talk": ORIK}]  # what they ask decides
    assert "one mechanic" in folded(talk, {"kind": "talk", "subject": other})
    assert "one mechanic" in folded(talk, {**press, "target": other})
    # The Hollowmere month: "watch the stamp-tables until a buyer comes" was written as a persuading of their keeper.
    assert "done by looking" in folded({**press, "target": ORIK}, label="watch the tables until a buyer comes")
    # One stored before that was checked reads the same, and a thing given over is held as it is given.
    assert step_ways({"any_of": [{"all_of": [{"talk": ORIK}, {"check": "intimidate", "target": ORIK}]}]}) == [
        ([{"check": "intimidate", "target": ORIK}], "")]
    assert step_ways({"all_of": [{"talk": ORIK}, {"give": "seal", "target": ORIK}]}) == [
        ([{"give": "seal", "target": ORIK}], "")]


def test_a_place_one_way_of_the_stage_before_leads_to_is_nothing_more_asked() -> None:
    """The Hollowmere playtest: going to the camp was one of two ways, so "lay the tag beside the board", there, was
    done by walking in."""
    document, lead = _with_lead(_document())
    stages = [dict(stage) for stage in _package()["stages"]]
    stages[0] = {**stages[0], "ways": [
        {"label": "Go to the grove", "conditions": [{"kind": "reach", "subject": GROVE}], "gives": ["ledger"]},
        {"label": "Ask Liora", "conditions": [{"kind": "talk", "subject": LIORA}],
         "sets": [{"fact": "found", "value": True}]}]}
    stages[1] = {**stages[1], "ways": [{**stages[1]["ways"][0], "conditions": [
        {"kind": "reach", "subject": GROVE}, {"kind": "hold", "subject": "ledger"}]}]}
    refused = story.fold_story(document, {"lead_id": lead, "package": _package(stages=stages)}).refused
    assert "asks nothing done of the hero" in refused


def test_a_step_told_as_something_the_hero_does_is_not_done_by_the_act_that_opened_it() -> None:
    """The same, of a story already stored: the arrival does the one step, and the next turn there the other."""
    document, quest_id = _under_way()
    row = _row(document, quest_id)
    row["steps"] = [{"id": "a", "summary": "Go to the grove", "all_of": [{"reach": GROVE}]},
                    {"id": "b", "summary": "Lay it by the board", "told": "The names match.", "all_of": [{"reach": GROVE}]},
                    {"id": "c", "summary": "Tell Liora", "all_of": [{"talk": LIORA}]}]
    row["progress"], row["reveal_stage"] = {"stage": 0}, 2
    _sim(document)["player_state"]["location_id"] = GROVE
    document, _, lines = _progress(document, [])
    assert _row(document, quest_id)["progress"]["stage"] == 1 and "The names match." not in lines
    document, _, lines = _progress(document, [])
    assert _row(document, quest_id)["progress"]["stage"] == 2 and "The names match." in lines


def test_somebody_to_speak_with_where_nothing_takes_them_is_spoken_with_where_they_are() -> None:
    document, quest_id = _under_way()
    row = _row(document, quest_id)
    row["steps"] = [{"id": "a", "summary": "Press Orik at the grove", "all_of": [{"reach": GROVE}, {"talk": ORIK}]},
                    {"id": "b", "summary": "Tell Liora", "all_of": [{"talk": LIORA}]}]
    row["progress"] = {"stage": 0}
    simulation = _sim(document)
    simulation["player_state"]["location_id"] = VILLAGE
    simulation["world_model"]["npcs"][ORIK]["location_id"] = VILLAGE
    said = [c.DialogueExchanged(npc_id=ORIK)]
    after, _, _ = _progress(document, said)
    assert _row(after, quest_id)["progress"]["stage"] == 1
    # So is one to be talked round there: the way asks for the try alone, and is where the hero may try it.
    pressed = [{"reach": GROVE}, {"check": "persuade", "target": ORIK}]
    assert hero_ways(simulation, {"id": "a", "all_of": pressed})[0][1] == pressed[1:]
    # Somebody whose day does take them there is waited for there.
    simulation["world_model"]["routines"].append({"npc_id": ORIK, "schedule": [
        {"from_hour": 20, "to_hour": 23, "location_id": GROVE, "activity": "smoking under the trees"}]})
    assert not [change for change in _progress(document, said)[1] if change.type == "quest_step_completed"]
    assert hero_ways(simulation, {"id": "a", "all_of": pressed})[0][1] == pressed


def test_a_giver_doesnt_thank_the_hero_for_an_ending_kept_from_them() -> None:
    from app.apps.rpg.rules import people_memory
    from app.apps.rpg.rules.dialogue.quests_told import _hero_quests

    def ended(said_to: str) -> tuple[list, dict, list]:
        document, quest_id = _under_way()
        row = _row(document, quest_id)
        giver = row.get("giver_id") or row.get("offered_by")
        assert giver == LIORA
        row["steps"] = [{"id": "a", "summary": "Decide who hears of it", "any_of": [
            {"label": "tell her", "told": "She hears it out.", "all_of": [{"talk": LIORA}]},
            {"label": "say nothing", "told": "It stays between you.", "all_of": [{"talk": ORIK}]}]}]
        row["progress"] = {"stage": 0}
        row["chapters"] = row["chapter"] = 1
        document = _apply(document, [c.MemoryNoted(npc_id=LIORA, memory_id="m1", day=1, kind="promised", subject=quest_id,
                                                   text="The hero promised to find the ledger.", importance=4, status="open")])
        document, changes, _ = _progress(document, [c.DialogueExchanged(npc_id=said_to)])
        assert _row(document, quest_id)["status"] == "completed"
        noted = people_memory.witnessed(_sim(document), changes, revision=9)
        told = _hero_quests(_sim(document), _sim(document)["world_model"], LIORA)
        thanks = [change for change in changes if change.type == "regard_changed" and change.npc_id == LIORA]
        return thanks, {(change.kind, change.status) for change in noted}, list(told)

    thanks, noted, told = ended(LIORA)
    assert thanks and noted == {("saw", ""), ("promised", "kept")}
    assert "never_told_how_it_ended" not in told[-1]
    thanks, noted, told = ended(ORIK)
    assert not thanks and noted == {("promised", "void")}
    assert told[-1]["never_told_how_it_ended"] is True


def test_somebody_the_last_step_could_be_taken_with_knows_how_it_ended() -> None:
    from app.apps.rpg.rules.dialogue.quests_told import _hero_quests

    other = "npc:brindle-gearwing"

    def told_orik(said_to: str, giver_way: bool) -> list[dict]:
        document, quest_id = _under_way()
        row = _row(document, quest_id)
        row["steps"] = [{"id": "a", "summary": "Stop the cart", "any_of": [
            {"label": "turn the carter", "told": "He turns it.", "all_of": [{"check": "persuade", "target": ORIK}]},
            {"label": "call it back", "told": "It is called back.", "all_of": [{"talk": other}]},
            *([{"label": "tell her", "told": "She hears.", "all_of": [{"talk": LIORA}]}] if giver_way else [])]}]
        row["progress"], row["chapters"], row["chapter"] = {"stage": 0}, 1, 1
        row["endings"] = [{"key": "e1", "told": "The cart is back in the yard.", "when": {}}]
        document, _, _ = _progress(document, [c.DialogueExchanged(npc_id=said_to)])
        assert _row(document, quest_id)["status"] == "completed"
        return list(_hero_quests(_sim(document), _sim(document)["world_model"], ORIK))

    assert told_orik(other, giver_way=False)[-1]["how_it_ended"] == "The cart is back in the yard."
    # Kept from the giver, it is known only to whom it was taken with.
    assert not any("how_it_ended" in row for row in told_orik(other, giver_way=True))


def test_a_new_person_lives_where_the_storys_ways_ask_for_them() -> None:
    document, lead = _with_lead(_document())
    package = _package()
    package["people"][0].pop("schedule")
    package["stages"][2]["ways"][1] = {"label": "Win Tamsin over", "conditions": [
        {"kind": "reach", "subject": GROVE}, {"kind": "talk", "subject": "npc:broker"}]}
    _, changes = _folded(document, lead, package)
    assert next(change for change in changes if change.type == "invention_added"
                and change.name == "Tamsin Reed").row["location_id"] == GROVE
    package["people"][0]["schedule"] = [{"from_hour": 8, "to_hour": 20, "location_id": GROVE, "activity": "counting"}]
    _, changes = _folded(document, lead, package)  # their day takes them there: their home stays as written
    assert next(change for change in changes if change.type == "invention_added"
                and change.name == "Tamsin Reed").row["location_id"] == VILLAGE


def test_what_lapses_a_held_story_an_untaken_offer_and_a_lead_with_no_story() -> None:
    document, lead = _with_lead(_document())
    lapsed, _ = story.story_turn(_sim(_clock(document, 540 + DAY)), [])
    assert [(change.type, change.outcome) for change in lapsed] == [("lead_used", "lapsed")]
    document, lead = _with_lead(_document())
    document, _ = _folded(document, lead)
    quest_id = "gm:rpg_JLsRpC3rYtUWXQa5:story-5"
    _sim(document)["player_state"]["location_id"] = VILLAGE  # away from Liora
    held, _ = story.story_turn(_sim(_clock(document, 540 + 2 * DAY)), [])
    assert [(change.type, change.status) for change in held] == [("quest_status_changed", "expired")]
    document, _ = _with_lead(_document())
    document, _ = _folded(document, lead)
    offered = _apply(document, story.story_turn(_sim(document), [])[0])
    minute = _row(offered, quest_id)["offered_at_minute"]
    untaken, _ = story.story_turn(_sim(_clock(offered, minute + DAY)), [])
    assert [(change.type, change.status) for change in untaken] == [("quest_status_changed", "expired")]


def test_a_turns_report_carries_a_storys_private_changes_by_type_and_ids_only() -> None:
    document, lead = _with_lead(_document())
    _, changes = _folded(document, lead)
    report = json.dumps([story.public_change(change).model_dump(mode="json") for change in changes])
    assert TRUTH not in report and "Keep the debt buried" not in report and "Orik was the last" not in report
    assert "Tamsin Reed" in report  # an invention's name is its change's own; its row and play are not
    assert story.public_change(c.FactSet(fact_id="quest:gm:x:warned", value=True, known=False)).value == ""


def test_a_story_fails_when_its_stages_time_runs_out_or_its_chance_is_gone() -> None:
    document, quest_id = _under_way(minute=600)
    _row(document, quest_id)["progress"] = {"stage": 2}  # the stage with 48 hours to it
    _clock(document, 600 + 47 * 60)
    still, _, _ = _progress(document, [])
    assert _row(still, quest_id)["status"] == "active"
    _clock(document, 600 + 48 * 60)
    failed, _, lines = _progress(document, [])
    assert _row(failed, quest_id)["status"] == "failed" and lines[-1].endswith("the time for it ran out.")
    document, lead = _with_lead(_document())
    document, _ = _folded(document, lead, _package(fail_when={"warned": True}))
    gone = story.story_fact(quest_id, "warned")
    held = _apply(document, [c.FactSet(fact_id=gone, value=True, known=False)])
    assert [(change.type, change.status) for change in story.story_turn(_sim(held), [])[0]] == [
        ("quest_status_changed", "expired")]  # offered never: its chance went before its giver came
    offered = _apply(document, story.story_turn(_sim(document), [])[0])
    offered = _apply(offered, [c.QuestStatusChanged(quest_id=quest_id, status="active"),
                               c.FactSet(fact_id=gone, value=True, known=False)])
    after, _, lines = _progress(offered, [])
    assert _row(after, quest_id)["status"] == "failed" and lines[-1].endswith("the chance for it is gone.")


def test_a_storys_own_cast_is_never_filed_for_the_worlds_review(monkeypatch) -> None:
    from types import SimpleNamespace

    from app.apps.rpg.rules.inventions import fold_invention
    from app.apps.rpg.session import lore_review

    document, lead = _with_lead(_document())
    document, _ = _folded(document, lead)
    invented = fold_invention(document, {"family": "person", "name": "Mara Vell", "description": "A ferry hand.",
                                         "play": {"location_id": VILLAGE}})
    document = _apply(document, invented.changes)
    filed: list[str] = []
    work = SimpleNamespace(
        world_scenarios=SimpleNamespace(get_world=lambda context, world_id: {"id": world_id}),
        rpg_lore_review=SimpleNamespace(file=lambda context, **row: filed.append(row["name"]) or row))
    monkeypatch.setattr(lore_review, "files_drafts", lambda world, guest: True)
    count = lore_review.file_inventions(work, SimpleNamespace(roles=()), campaign_id="c", document=document,
                                        folded={"folded": [{"kind": "gm_invent"}]})
    assert filed == ["Mara Vell"] and count == 1


def _written() -> dict:
    """The package as the job's model writes it: its new people with who they are (real-people.md, 1)."""
    package = _package()
    package["people"][0] |= {"pronouns": "she/her", "profile": {
        "bio": "She buys debts nobody else will touch. She sleeps badly.", "manner": "Counts under her breath.",
        "temperament": {"warmth": 2, "caution": 4, "greed": 4, "candour": 2, "temper": 2}, "interests": ["ledgers"],
        "values": ["thrift"], "wants": "Enough to retire on.", "shields": []}}
    return package


def test_the_story_job_asks_with_no_secret_and_stores_a_proposal_or_a_failure(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master import story_call

    secret = "she hears the Meridian Gate whisper the protagonist's true Earth name"
    document, lead = _with_lead(_document())
    _sim(document)["world_model"]["npcs"][LIORA]["secrets"] = [secret]
    _sim(document)["world_model"]["knowledge"][0]["facts"][0]["text"] = f"The ferry stopped; {secret}."
    asked: list[str] = []
    stored: list[tuple[str, dict]] = []

    class Gateway:
        def __init__(self, reply: str) -> None:
            self.reply = reply

        def generate(self, prompt: str, **_: object) -> str:
            asked.append(prompt)
            return self.reply

    monkeypatch.setattr(story_call, "_record", lambda session_id, document, proposal_id, kind, payload, reason:
                        stored.append((kind, payload)) or 1)
    monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway",
                        lambda: Gateway(json.dumps(_written())))
    assert story_call.write_story("s", document, lead)["reason"] == f"story:{lead}"
    assert secret not in asked[0] and "protagonist's true Earth name" not in asked[0]
    assert '"name":"Liora Fen"' in asked[0] and '"about":""' in asked[0]  # whom; the line telling a secret dropped
    assert stored == [("gm_story", {"lead_id": lead, "package": {**_written(), "profiles": 1}})]  # stamped by code
    monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway", lambda: Gateway("no"))
    story_call.write_story("s", document, lead)
    assert stored[-1] == ("gm_story", {"lead_id": lead, "failed": True})
    used = _apply(document, story.fold_story(document, stored[-1][1]).changes)
    assert story_call.write_story("s", used, lead)["reason"] == "no pending lead"  # an undone or used lead


def test_a_story_the_checks_refuse_is_mended_by_the_job_that_wrote_it(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master import story_call

    document, lead = _with_lead(_document())
    broken = _written()
    broken["stages"][0]["ways"][0] |= {"needs": "item", "conditions": [{"kind": "talk", "subject": LIORA, "about": ["ferry"]}]}
    why = story.fold_story(document, {"lead_id": lead, "package": {**broken, "profiles": 1}}).refused
    assert "an item way gives no item of the world" in why
    asked: list[str] = []
    stored: list[dict] = []
    replies = [broken, _written()]

    class Gateway:
        def generate(self, prompt: str, **_: object) -> str:
            asked.append(prompt)
            return json.dumps(replies[min(len(asked), len(replies)) - 1])

    monkeypatch.setattr(story_call, "_record", lambda session_id, document, proposal_id, kind, payload, reason:
                        stored.append(payload) or 1)
    monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway", Gateway)
    story_call.write_story("s", document, lead)
    assert len(asked) == 2 and "refused_because" not in asked[0] and why in asked[1]
    assert not story.fold_story(document, stored[0]).refused
    replies[1] = broken  # never mended: the lead is used up, not left waiting for a story the next turn drops
    asked.clear()
    assert story_call.write_story("s", document, lead)["dropped"] == [why]
    assert len(asked) == story_call.TRIES and stored[1] == {"lead_id": lead, "failed": True}


def test_a_committed_turn_queues_a_story_for_its_lead_and_a_chapter_for_a_story_waiting(monkeypatch) -> None:
    from app.apps.rpg.session.jobs import game_master_job as job

    document, quest_id = _under_way()
    _row(document, quest_id)["status"] = "awaiting_chapter"
    asked: list[tuple[str, str, int]] = []
    monkeypatch.setattr(job, "enqueue_game_master", lambda session_id, revision, why, **kwargs: asked.append(
        (why, kwargs["key"], kwargs["priority"])))
    job.queue_stories("s", [{"type": "lead_noted", "lead_id": "lead:7:npc:x"},
                            {"type": "quest_status_changed", "quest_id": quest_id, "status": "awaiting_chapter"},
                            {"type": "quest_status_changed", "quest_id": quest_id, "status": "completed"}], document, 7)
    assert asked == [("story:lead:7:npc:x", "rpg.game_master:story:lead:s:lead:7:npc:x", job.STORY_PRIORITY),
                     (f"chapter:{quest_id}:2", f"rpg.game_master:story:chapter:s:{quest_id}:2:7", job.STORY_PRIORITY)]


def test_the_players_view_shows_a_story_only_as_far_as_the_hero_has_come() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view

    document, quest_id = _under_way()
    held_doc, lead = _with_lead(_document())
    held_doc, _ = _folded(held_doc, lead)
    for viewed, status in ((player_session_view(document), "active"), (player_session_view(held_doc), None)):
        rows = [row for row in viewed["simulation_state"]["quest_state"]["quests"] if row.get("story")]
        text = json.dumps(viewed["simulation_state"]["quest_state"])
        assert TRUTH not in text and "Keep the debt buried" not in text
        assert [row["status"] for row in rows] == ([status] if status else [])
    assert _row(document, quest_id)["truth"] == TRUTH  # the campaign keeps it; only its view leaves it out


def test_a_package_folds_as_a_live_model_writes_it_roads_between_new_places_a_night_step_a_search_and_a_key_as_id() -> None:
    # Shapes a real model wrote (docs/measurements/rpg-story-quests-2026-12-06.json), each once refused.
    document, lead = _with_lead(_document())
    cellar = {"key": "cellar", "name": "Flooded Cellar", "description": "Water to the knee.", "roads": [{"to": "yard"}]}
    yard = {"key": "yard", "name": "Rope Yard", "description": "Coils of wet rope.",
            "roads": [{"to": "cellar"}, {"to": VILLAGE, "travel_time": "15 minutes"}]}
    broker = {**_package()["people"][0], "schedule": [
        {"from_hour": 8, "to_hour": 20, "location_id": VILLAGE, "activity": "counting coins"},
        {"from_hour": 20, "to_hour": 8, "location_id": "cellar", "activity": "hiding the books"}]}  # past midnight
    stages = _package()["stages"]
    stages[0]["ways"].append({"label": "Search the cellar", "conditions": [
        {"kind": "reach", "subject": "cellar"}, {"kind": "check", "subject": "search", "target": "cellar"}]})
    opposition = [{**_package()["opposition"][0], "npc": "npc:broker"}]  # its own key, written as an id
    stages[1]["ways"][0]["conditions"] = [{"kind": "talk", "subject": "orik-stonewake"}]  # a world's id, no prefix
    document, changes = _folded(document, lead, _package(places=[cellar, yard], people=[broker], stages=stages,
                                                         opposition=opposition))
    world = _sim(document)["world_model"]
    ids = {row["name"]: place_id for place_id, row in world["locations"].items()
           if row["name"] in {"Flooded Cellar", "Rope Yard"}}
    routes = {(route["from"], route["to"]) for route in world["routes"]}
    assert {(ids["Rope Yard"], VILLAGE), (ids["Flooded Cellar"], ids["Rope Yard"])} <= routes  # one road each way
    assert world["locations"][ids["Rope Yard"]]["exits"]["flooded cellar"] == ids["Flooded Cellar"]
    schedule = next(row["schedule"] for row in world["routines"] if row["npc_id"].endswith("tamsin-reed"))
    assert schedule[1] == {"from_hour": 20, "to_hour": 8, "location_id": ids["Flooded Cellar"],
                           "activity": "hiding the books"}
    quest = next(row for row in story.story_quests(_sim(document)))
    search = quest["steps"][0]["any_of"][1]["all_of"]
    assert search == [{"reach": ids["Flooded Cellar"]}, {"check": "search"}]  # matched on its kind where it is made
    assert quest["steps"][1]["all_of"] == [{"talk": ORIK}]
    # written without its reach, a check made on a place is still held to that place
    alone = [{**stages[0], "ways": [*stages[0]["ways"][:1], {"label": "Search the cellar", "conditions": [
        {"kind": "check", "subject": "search", "target": "cellar"}]}]}, *stages[1:]]
    held, _ = _folded(_with_lead(_document())[0], lead, _package(places=[cellar, yard], people=[broker], stages=alone,
                                                                 opposition=opposition))
    held_ids = {row["name"]: place_id for place_id, row in _sim(held)["world_model"]["locations"].items()}
    assert story.story_quests(_sim(held))[0]["steps"][0]["any_of"][1]["all_of"] == [
        {"check": "search"}, {"reach": held_ids["Flooded Cellar"]}]
    # A way that reaches one place keeps that reach alone: two places at once could never hold.
    elsewhere = [{**stages[0], "ways": [*stages[0]["ways"][:1], {"label": "Search from the yard", "conditions": [
        {"kind": "reach", "subject": "yard"}, {"kind": "check", "subject": "search", "target": "cellar"}]}]}, *stages[1:]]
    kept, _ = _folded(_with_lead(_document())[0], lead, _package(places=[cellar, yard], people=[broker],
                                                                 stages=elsewhere, opposition=opposition))
    kept_ids = {row["name"]: place_id for place_id, row in _sim(kept)["world_model"]["locations"].items()}
    assert story.story_quests(_sim(kept))[0]["steps"][0]["any_of"][1]["all_of"] == [
        {"reach": kept_ids["Rope Yard"]}, {"check": "search"}]
    assert [change.npc_id for change in changes if isinstance(change, c.GoalAdded)] == [
        next(npc_id for npc_id in world["npcs"] if npc_id.endswith("tamsin-reed"))]
    still = _package(places=[{**cellar, "roads": [{"to": "nowhere"}]}])
    assert "no place" in story.fold_story(_with_lead(_document())[0], {"lead_id": lead, "package": still}).refused
    unknown = [{**stages[0], "ways": [{"label": "Search", "conditions": [
        {"kind": "check", "subject": "search", "target": "npc:nobody"}]}]}, *stages[1:]]
    assert "nothing a check" in story.fold_story(_with_lead(_document())[0],
                                                  {"lead_id": lead, "package": _package(stages=unknown)}).refused
    # a check written as its own kind, or named by its skill, is that check
    named = [{**stages[0], "ways": [
        {"label": "Haggle", "conditions": [{"kind": "haggle", "subject": "broker"}]},
        {"label": "Look", "conditions": [{"kind": "check", "subject": "perception", "target": LIORA}]}]}, *stages[1:]]
    document, _ = _folded(_with_lead(_document())[0], lead, _package(stages=named))
    ways = story.story_quests(_sim(document))[0]["steps"][0]["any_of"]
    broker_id = next(npc_id for npc_id in _sim(document)["world_model"]["npcs"] if npc_id.endswith("tamsin-reed"))
    assert [way["all_of"] for way in ways] == [[{"check": "haggle", "target": broker_id}],
                                               [{"check": "notice", "target": LIORA}]]
    # a move written without its name ("whereabouts") is still a move
    bare = [{**_package()["endings"][0], "effects": [{"npc": "broker", "location": GROVE, "activity": "packing"}]},
            _package()["endings"][1]]
    assert not story.fold_story(_with_lead(_document())[0], {"lead_id": lead, "package": _package(endings=bare)}).refused


def test_a_package_is_refused_for_an_unknown_name_a_worlds_secret_a_contradiction_or_too_much() -> None:
    secret = "she hears the Meridian Gate whisper the protagonist's true Earth name"
    document, lead = _with_lead(_document())
    _sim(document)["world_model"]["npcs"][LIORA]["secrets"] = [secret]

    def refused(**changed) -> str:
        return story.fold_story(document, {"lead_id": lead, "package": _package(**changed)}).refused

    assert "no person" in refused(keeper="npc:nobody")
    assert refused(stakes=f"Liora fears that {secret}.") == "it names a secret of the world's"
    taken = story.story_fact("gm:rpg_JLsRpC3rYtUWXQa5:story-5", "found")
    _sim(document)["world_facts"] = {**_sim(document).get("world_facts", {}), taken: {"value": False}}
    assert refused().startswith("it contradicts")
    del _sim(document)["world_facts"][taken]
    four = [{"key": f"p{n}", "name": f"Person {n}", "location_id": VILLAGE} for n in range(4)]
    assert refused(people=four) == "at most 3 new people"
    moving = [{"npc": LIORA, "summary": "Lead the hero astray",
               "beats": [{"move": {"location": GROVE, "activity": "waiting"}}]}]
    _sim(document)["player_state"]["party_state"] = {"companions": [{"npc_id": LIORA}]}  # she walks with the hero
    assert refused(opposition=moving) == "an opposition beat moves a protected person"


def test_the_oppositions_beats_wait_for_the_quest_to_be_under_way_and_stop_when_it_ends() -> None:
    from app.apps.rpg.rules import routines

    document, quest_id = _under_way()
    broker = "gm:rpg_JLsRpC3rYtUWXQa5:tamsin-reed"
    goal = next(goal for routine in _sim(document)["world_model"]["routines"] if routine["npc_id"] == broker
                for goal in routine["goals"])
    beat = {**goal["beats"][0], "chance": 1.0}
    assert routines._ready(_sim(document), broker, beat, 1)
    ended = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="failed")])
    assert not routines._ready(_sim(ended), broker, beat, 1)
    held, lead = _with_lead(_document())
    held, _ = _folded(held, lead)
    assert not routines._ready(_sim(held), broker, beat, 1)  # held: not yet the hero's


# -- what the review found (2026-12-06) ---------------------------------------------------------------------------

def test_the_game_masters_facts_never_decide_a_storys_own() -> None:
    from app.apps.rpg.rules.consequences import fold_fact

    document, quest_id = _under_way()
    for name in ("warned", "returned", "revealed"):
        assert fold_fact(document, {"fact": story.story_fact(quest_id, name), "value": True}).refused.endswith(
            "is an outcome the world's author left to the hero")


def test_a_number_no_story_holds_is_refused_not_raised() -> None:
    from app.apps.rpg.narration.game_master.story_call import _parse

    document, lead = _with_lead(_document())
    for changed in ({"chapters": float("inf")}, {"reveal_stage": 10 ** 400}, {"stages": [
            {**stage, "deadline_hours": 10 ** 400} for stage in _package()["stages"]]}):
        assert story.fold_story(document, {"lead_id": lead, "package": _package(**changed)}).refused
    assert _parse('{"title": "x", "chapters": Infinity}') == {} and _parse('{"chapters": 1e999}') == {}
    assert _parse('{"title": "x", "chapters": 2}') == {"title": "x", "chapters": 2}


def test_a_set_aside_storys_next_chapter_comes_back_set_aside() -> None:
    document, quest_id = _under_way()
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="inactive"),
                                 c.QuestStatusChanged(quest_id=quest_id, status="awaiting_chapter")])
    chapter = [{"summary": f"Stage {n}", "ways": [{"label": "Go", "conditions": [
        {"kind": "reach", "subject": (VILLAGE, GROVE)[n % 2]}]}]} for n in range(3)]
    folded = story.fold_chapter(document, {"quest_id": quest_id, "chapter": 2, "stages": chapter})
    row = _row(_apply(document, folded.changes), quest_id)
    assert row["status"] == "inactive" and "resumes_as" not in row


def test_a_story_never_offered_is_not_on_the_outcome_card_as_it_expires() -> None:
    from app.apps.rpg.narration.presentation.outcome_facts import outcome_facts

    document, lead = _with_lead(_document())
    document, _ = _folded(document, lead)
    quest_id = "gm:rpg_JLsRpC3rYtUWXQa5:story-5"
    expired = [c.QuestStatusChanged(quest_id=quest_id, status="expired")]
    assert outcome_facts(expired, _apply(document, expired)) == ()
    assert "Ferryman" not in quest_id  # its id names no part of it


def test_a_storys_places_are_named_only_as_the_hero_comes_to_their_stage() -> None:
    document, quest_id = _under_way()
    row = _row(document, quest_id)
    row["steps"][1] = {**row["steps"][1], "all_of": [{"reach": GROVE}]}
    row["place_names"] = {GROVE: "Arrival Grove"}
    assert story.public_row(row)["places"] == []
    row["progress"] = {"stage": 1}
    assert story.public_row(row)["places"] == ["Arrival Grove"]


def test_no_lead_once_the_days_game_master_events_are_used_up() -> None:
    from app.apps.rpg.rules.direction import EVENTS_PER_DAY, counted

    document = _document()
    for _ in range(EVENTS_PER_DAY):
        document = _apply(document, [counted(_sim(document), "fact")])
    assert note_lead(_sim(document), LIORA, [c.KnowledgeShared(npc_id=LIORA, fact_id="ferry")], pledge=False,
                     topics=[], revision=3) == []


def test_the_newest_leads_are_kept_by_revision_not_by_key_order() -> None:
    from app.apps.rpg.foundation.state.reducer import LEADS_KEPT

    document = _document()
    for revision in (99, 1000, *range(2000, 2000 + LEADS_KEPT)):
        noted = c.LeadNoted(lead_id=lead_id(revision, LIORA), npc_id=LIORA, topic="ferry", kind="reveal", minute=540)
        document = _apply(document, [noted, c.LeadUsed(lead_id=noted.lead_id, outcome="lapsed")])
    kept = _sim(document)["direction"]["leads"]
    assert lead_id(1000, LIORA) not in kept and lead_id(2000 + LEADS_KEPT - 1, LIORA) in kept and len(kept) == LEADS_KEPT


def test_a_storys_reveal_way_may_say_the_truth_came_out_and_no_other_way_may() -> None:
    document, lead = _with_lead(_document())
    told = _package()
    told["stages"][1]["ways"][0]["sets"] = [{"fact": "revealed", "value": True}]  # the reveal stage: what the rules do
    document, changes = _folded(document, lead, told)
    quest = next(change for change in changes if isinstance(change, c.QuestAdded))
    assert "sets" not in quest.quest["steps"][1]
    document, lead = _with_lead(_document())
    early = _package()
    early["stages"][0]["ways"][0]["sets"].append({"fact": "revealed", "value": True})
    assert "the rules' own fact" in story.fold_story(document, {"lead_id": lead, "package": early}).refused


def test_a_stamped_package_needs_each_new_persons_profile_and_names_by_its_own_keys() -> None:
    from app.apps.rpg.foundation.state.changes import InventionAdded

    document, lead = _with_lead(_document())
    _, changes = _folded(document, lead)  # an older package: its person is played at 3, with no profile
    broker = next(change for change in changes if isinstance(change, InventionAdded) and change.family == "person")
    assert "profile" not in broker.row
    refused = story.fold_story(document, {"lead_id": lead, "package": {**_package(), "profiles": 1}}).refused
    assert "Tamsin Reed's profile" in refused
    profile = {"bio": "Grew up on the south bank and lost a boat to the flood.", "manner": "counts while talking",
               "temperament": {"warmth": 2, "caution": 4, "greed": 5, "candour": 2, "temper": 3},
               "shields": ["nobody", LIORA, LIORA, VILLAGE, ORIK]}
    # A shield naming no one ("nobody", a relative neither the world nor the package has) is dropped (Q-147), before
    # the three a profile keeps are counted, and a repeat counts once.
    people = [{**_package()["people"][0], "profile": profile}]
    knowledge = [{**_package()["knowledge"][0], "weight": 3, "concerns": ["broker", ORIK]}]
    after, changes = _folded(document, lead, {**_package(people=people, knowledge=knowledge), "profiles": 1})
    broker = next(change for change in changes if isinstance(change, InventionAdded) and change.family == "person")
    assert broker.row["profile"]["shields"] == [LIORA, VILLAGE, ORIK]
    assert broker.row["profile"]["temperament"]["greed"] == 5
    facts = [fact for row in _sim(after)["world_model"]["knowledge"] if row["npc_id"] == LIORA for fact in row["facts"]]
    told = next(fact for fact in facts if fact["text"].startswith("Orik was the last"))
    assert told["concerns"] == [broker.entry_id, ORIK] and told["weight"] == 3


def test_a_priced_fact_of_a_package_keeps_its_coins_by_value() -> None:
    document, lead = _with_lead(_document())
    knowledge = [{**_package()["knowledge"][0], "shares": "for_price", "price_copper": 35}]
    after, _ = _folded(document, lead, _package(knowledge=knowledge))
    facts = [fact for row in _sim(after)["world_model"]["knowledge"] if row["npc_id"] == LIORA for fact in row["facts"]]
    assert next(fact for fact in facts if fact.get("price"))["price"] == {"gold": 0, "silver": 3, "copper": 5}


@pytest.mark.parametrize("asked", [1, 0, 90000])
def test_a_price_outside_the_levels_band_is_brought_to_its_nearest_end(asked: int) -> None:
    from app.apps.rpg.rules.budgets import budget

    document, lead = _with_lead(_document())
    band = budget(_sim(document), 1).items["tool"].price_copper
    knowledge = [{**_package()["knowledge"][0], "shares": "for_price", "price_copper": asked}]
    after, _ = _folded(document, lead, _package(knowledge=knowledge))
    facts = [fact for row in _sim(after)["world_model"]["knowledge"] if row["npc_id"] == LIORA for fact in row["facts"]]
    price = next(fact for fact in facts if fact.get("price"))["price"]
    assert price["gold"] * 100 + price["silver"] * 10 + price["copper"] == (band.high if asked > band.high else band.low)


def test_a_thing_somebody_asks_a_price_for_does_not_lie_about_for_the_taking() -> None:
    """The Hollowmere playtest: the chit Dunmore sold for a gold piece also lay at his feet."""
    from app.apps.rpg.rules.quest.story_package import _not_lying_about

    lying = {"key": "ledger", "name": "Salt-Stained Ledger", "location_id": GROVE}
    sells = {"label": "Buy it of Orik", "gives": ["ledger"], "price_copper": 40, "conditions": [{"kind": "talk", "subject": ORIK}]}
    talks = {"label": "Ask Orik", "conditions": [{"kind": "talk", "subject": ORIK}]}
    lays = {"label": "Lay it down", "conditions": [{"kind": "hold", "subject": "ledger"}]}

    def lies(*stages: list[dict]) -> bool:
        return "location_id" in _not_lying_about({"stages": [{"ways": ways} for ways in stages]}, lying)

    assert not lies([sells, talks], [lays, talks]) and not lies([sells], [lays])
    assert lies([talks], [lays])  # nobody sells it
    assert lies([lays], [sells]) and lies([sells, talks], [lays])  # a stage would have no way for some heroes

    document, lead = _with_lead(_document())
    # "The clerk takes a few coppers" on a way of only walking in: nobody asks it, so it is no price (nor ever charged)
    walks = {"label": "Look it up", "price_copper": 40, "conditions": [{"kind": "reach", "subject": GROVE}]}
    stages = [{"summary": "Get the ledger", "ways": [{**sells, "needs": "item"}, talks]},
              {"summary": "Look it up", "ways": [walks, talks]},
              {"summary": "Settle the debt", "ways": [
                  {"label": "Give the ledger to Liora", "conditions": [{"kind": "give", "subject": "ledger", "target": LIORA}],
                   "sets": [{"fact": "returned", "value": True}]}, {**talks, "label": "Press Orik"}]},
              {"summary": "Hear it out", "ways": [talks]}]
    after, changes = _folded(document, lead, _package(stages=stages, reveal_stage=0))
    item = next(change for change in changes if getattr(change, "family", "") == "item")
    assert "location_id" not in item.play
    quest = next(row for row in _sim(after)["quest_state"]["quests"] if len(row.get("steps") or []) == 4)
    assert "price" not in quest["steps"][1]["any_of"][0]
    assert not any(row.get("item_id") == item.entry_id for rows in _sim(after).get("world_items", {}).get("by_location", {}).values()
                   for row in rows)


def test_what_to_do_next_names_the_ways_through_a_story() -> None:
    """The Hollowmere playtest: "What do I do next?" told what was at stake and by when, never what could be done."""
    from app.apps.rpg.rules.player.requests import _ways_on

    way = {"all_of": [{"talk": ORIK}], "told": "He tells you."}
    quest = {"quest_id": "q:1", "title": "The Ferry", "story": True, "status": "active", "progress": {"stage": 1},
             "steps": [{"id": "a", "summary": "Hear it", **way, "label": "Hear Orik out"},
                       {"id": "b", "summary": "End it", "any_of": [{**way, "label": "Ask Orik."}, {**way, "label": "Sink the boat"}]}]}
    simulation = _sim(_document())
    assert _ways_on(simulation, quest) == ["The Ferry: you could ask Orik; or sink the boat."]
    away = {**quest, "steps": [quest["steps"][0], {**way, "all_of": [{"reach": VILLAGE}, {"talk": ORIK}], "label": "Ask Orik"}]}
    assert _ways_on(simulation, away) == [f"The Ferry: you could ask Orik (at {_sim(_document())['world_model']['locations'][VILLAGE]['name']})."]
    assert _ways_on(simulation, {**quest, "status": "available"}) == [] == _ways_on(simulation, {**quest, "story": False})
