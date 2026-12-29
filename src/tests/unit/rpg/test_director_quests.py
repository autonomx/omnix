"""Director quests: a story quest from a director's own brief (docs/rpg/design/director-quests.md)."""
from __future__ import annotations

import copy
import json
import time

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.direction import protected
from app.apps.rpg.rules.quest.limits import active_stories
from app.apps.rpg.rules.quest import director, story
from app.apps.rpg.rules.quest import limits as _limits
from tests.unit.rpg.test_story_quests import (
    DAY,
    GROVE,
    LIORA,
    ORIK,
    TRUTH,
    VILLAGE,
    _apply,
    _clock,
    _document,
    _progress,
    _row,
    _sim,
)

CAMPAIGN = "rpg_JLsRpC3rYtUWXQa5"
QUEST = f"gm:{CAMPAIGN}:director-d1"
BROKER = f"gm:{CAMPAIGN}:tamsin-reed"
LEDGER = f"gm:{CAMPAIGN}:salt-stained-ledger"
TWO = {"preset": "custom", "chapters": 2, "stages": 3, "ways": 2, "endings": 4, "people": 1, "places": 1, "items": 1,
       "creatures": 0}
MILL = "Orik burned the old mill to hide the grain he stole from the village"
BRIEF = ("The ferry stopped running and nobody will say why. Orik sold the ferry ledger to the river guild. "
         "A broker named Tamsin buys the village's debts.")


def _way(label: str, conditions: list, fact: str, value, told: str = "") -> dict:
    return {"label": label, "conditions": conditions, "sets": [{"fact": fact, "value": value}],
            **({"told": told} if told else {})}


def _package(**changed) -> dict:
    """A two-chapter story: every way's fact read later, the truth out at stage 2, four endings."""
    package = {
        "title": "The Ferryman's Debt", "premise": "The ferry stopped running, and nobody will say why.",
        "stakes": "The village is cut off from the south bank.", "truth": TRUTH, "keeper": ORIK,
        "people": [{"key": "broker", "name": "Tamsin Reed", "description": "A broker who buys the village's debts.",
                    "location_id": VILLAGE, "role": "broker",
                    "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": VILLAGE, "activity": "counting coins"}]}],
        "items": [{"key": "ledger", "name": "Salt-Stained Ledger", "description": "A water-marked book of accounts.",
                   "type": "trinket", "location_id": GROVE}],
        "chapters": [
            {"stages": [
                {"summary": "Find the ledger", "ways": [
                    _way("Search the grove", [{"kind": "hold", "subject": "ledger"}], "found", "grove"),
                    _way("Ask Liora", [{"kind": "talk", "subject": LIORA}], "found", "liora")]},
                {"summary": "Ask Orik about it", "ways": [
                    _way("Press Orik", [{"kind": "talk", "subject": ORIK}], "pressed", "hard", TRUTH),
                    _way("Persuade Orik", [{"kind": "check", "subject": "persuade", "target": ORIK}], "pressed",
                         "gently", TRUTH)]},
                {"summary": "Choose who keeps the ledger", "ways": [
                    _way("Give it to Liora", [{"kind": "give", "subject": "ledger", "target": LIORA}], "keeper", "liora"),
                    _way("Keep it", [{"kind": "hold", "subject": "ledger"}], "keeper", "hero")]}]},
            {"stages": [
                {"summary": "Cross to the south bank", "ways": [
                    _way("Row across", [{"kind": "fact", "subject": "found", "value": "grove"},
                                        {"kind": "reach", "subject": GROVE}], "crossed", "boat"),
                    _way("Swim across with Liora", [{"kind": "fact", "subject": "found", "value": "liora"},
                                             {"kind": "talk", "subject": LIORA}], "crossed", "swim")]},
                {"summary": "Face the broker", "ways": [
                    _way("Call her out", [{"kind": "fact", "subject": "pressed", "value": "hard"},
                                          {"kind": "talk", "subject": "broker"}], "broker", "beaten"),
                    _way("Strike a bargain", [{"kind": "fact", "subject": "pressed", "value": "gently"},
                                              {"kind": "regard", "subject": "broker", "at_least": 10}], "broker",
                         "bargained")]},
                {"summary": "Bring the news home", "ways": [
                    _way("Hurry back", [{"kind": "reach", "subject": VILLAGE}], "home", "fast"),
                    _way("Walk back with Liora", [{"kind": "talk", "subject": LIORA}], "home", "slow")]}]}],
        "reveal_stage": 1,
        "opposition": [{"npc": "broker", "summary": "Keep the debt buried", "beats": [
            {"chance": 0.5, "when": {"crossed": "boat"}, "rumour": "Someone watches the river."},
            {"chance": 0.5, "when": {"crossed": "swim"}, "rumour": "Someone asks after a swimmer."}]}],
        "knowledge": [{"npc": LIORA, "text": "Orik was the last to keep the ferry's accounts.", "shares": "freely"}],
        "endings": [
            {"title": "The ferry runs", "when": {"keeper": "liora", "broker": "beaten"}, "told": "The ferry runs."},
            {"title": "A quiet bargain", "when": {"broker": "bargained", "home": "slow"}, "told": "Tamsin waits."},
            {"title": "Home in time", "when": {"home": "fast", "keeper": "hero"}, "told": "The hero keeps it."},
            {"title": "The debt stands", "told": "The ferry stays tied up."}]}
    package.update(changed)
    return package


def _draft(package: dict | None = None, **changed) -> dict:
    return {"draft_id": "d1", "director": "player", "brief": BRIEF,
            "options": {"size": TWO, "giver": LIORA, "sealed": False}, "package": package or _package(), **changed}


def _chapter(package: dict, number: int) -> list:
    return package["chapters"][number - 1]["stages"]


def _refused(document: dict, package: dict, **changed) -> director.Refused:
    with pytest.raises(director.Refused) as caught:
        director.check_director(document, _draft(package, **changed))
    return caught.value


# -- the size and the brief ---------------------------------------------------------------------------------------

def test_a_size_is_a_preset_or_the_directors_own_numbers_within_epics() -> None:
    assert director.size_of({"size": "short"}).ways == 2 and director.size_of({}).name == "standard"
    custom = director.size_of({"size": {"preset": "custom", "chapters": 9, "stages": 1, "ways": 7, "people": -2}})
    assert (custom.chapters, custom.stages, custom.ways, custom.people) == (4, (3, 3), 4, 0)
    limits = director.limits_of(director.SIZES["epic"])
    assert limits.strict and limits.ways == (4, 4) and limits.endings == (4, 4)


def test_a_brief_splits_into_its_sentences_a_short_one_joined_to_the_one_before() -> None:
    assert director.brief_points("The ferry stopped running last spring. Why? Nobody in the whole village will say "
                                 "what happened.") == [
        "The ferry stopped running last spring. Why?", "Nobody in the whole village will say what happened."]
    assert director.brief_points("  \n ") == []
    assert len(director.brief_points(". ".join(f"Point {n} concerns the old ferry crossing" for n in range(40)))) \
        == director.MAX_POINTS


# -- the whole check ----------------------------------------------------------------------------------------------

def test_a_whole_story_folds_with_its_later_chapter_stored_and_its_points_placed() -> None:
    checked = director.check_director(_document(), _draft())
    assert checked.quest_id == QUEST
    assert [change.type for change in checked.changes] == [
        "invention_added", "invention_added", "secret_added", "goal_added", "knowledge_added", "quest_added"]
    row = checked.row
    assert row["director"] == "player" and row["giver_id"] == LIORA and row["chapters"] == 2
    assert [step["id"] for step in row["steps"]] == ["c1s1", "c1s2", "c1s3"]
    assert [step["id"] for step in row["stored_chapters"][0]] == ["c2s1", "c2s2", "c2s3"]
    assert row["stored_chapters"][0][1]["any_of"][0]["all_of"][1] == {"talk": BROKER}  # resolved to the campaign's id
    # Code's reward: two chapters of a band at 1.6 times the level's base.
    assert row["pay"] == 3.2 and row["reward"]["xp"] == round(60 * 3.2)
    assert [(point["where"], point["path"]) for point in checked.placed] == [
        ("premise", "every"), ("truth", "every"), ("person: Tamsin Reed", "every")]
    assert "lead_id" not in row and not any(change.type in {"lead_used", "direction_tracked"} for change in checked.changes)


def test_a_point_the_story_drops_refuses_it_and_one_on_a_single_path_is_placed_as_such() -> None:
    document = _document()
    dropped = _refused(document, _package(), brief=BRIEF + " A lighthouse keeper sings to the drowned every night.")
    assert dropped.category == "binding" and "point 4" in dropped.reason
    assert dropped.reason.endswith("Put the whole point in one place (the premise, the stakes, the truth or one stage's summary), "
                                   "in its own words")
    # A point half told names where it nearly landed, so the repair can finish it there.
    with pytest.raises(director.Refused) as half:
        director.bind(["The ferryman drowned crossing the river at night."],
                      [("premise", "every", "The ferryman drowned."), ("the stakes", "every", "Grain rots.")])
    assert half.value.reason.startswith("point 1 is not in the story: The ferryman drowned crossing the river at night. "
                                        "(nearest: premise, which holds too little of it). Put the whole point")
    placed = director.check_director(document, _draft(brief="Swim across with Liora, whatever it costs.")).placed
    assert placed == [{"point": "Swim across with Liora, whatever it costs.",
                       "where": "chapter 2, stage 1: Swim across with Liora", "path": "one", "score": 0.6}]


def test_the_size_is_a_ceiling_and_a_floor_and_strict_where_a_story_is_cut() -> None:
    document = _document()
    one_way = copy.deepcopy(_package())
    one_way["chapters"][0]["stages"][0]["ways"] = one_way["chapters"][0]["stages"][0]["ways"][:1]
    assert _refused(document, one_way).reason.startswith("each stage has a summary and 2 to 2 ways, not c")
    assert _refused(document, _package(chapters=_package()["chapters"][:1])).category == "size"
    beats = [{"chance": 0.5, "rumour": f"Rumour {n}."} for n in range(9)]
    too_many = _package(opposition=[{"npc": "broker", "summary": "Bury it", "beats": beats}])
    assert _refused(document, too_many).reason.startswith("at most")
    assert _refused(document, _package(endings=_package()["endings"][1:])).reason == "a story has 4 to 4 endings"


def test_a_later_chapter_may_not_write_an_earlier_chapters_or_a_beats_fact_nor_two_stages_one() -> None:
    document = _document()
    package = copy.deepcopy(_package())
    _chapter(package, 2)[2]["ways"][0]["sets"] = [{"fact": "keeper", "value": "liora"}]
    assert "chapter 2 writes" in _refused(document, package).reason
    package = copy.deepcopy(_package())
    package["opposition"][0]["beats"][0]["sets"] = [{"fact": "home", "value": "fast"}]
    assert "an earlier chapter or the opposition" in _refused(document, package).reason
    package = copy.deepcopy(_package())
    _chapter(package, 1)[2]["ways"][1]["sets"] = [{"fact": "found", "value": "grove"}]
    assert _refused(document, package).reason == "two stages of chapter 1 write found"


def test_every_ending_is_reachable_across_chapters_by_a_search_over_setters() -> None:
    document = _document()
    endings = copy.deepcopy(_package()["endings"])
    endings[0]["when"] = {"keeper": "liora", "home": "fast", "broker": "beaten", "crossed": "boat", "found": "grove"}
    assert "more than 4" in _refused(document, _package(endings=endings)).reason
    endings = copy.deepcopy(_package()["endings"])
    endings[0]["when"] = {"keeper": "liora", "home": "nowhere"}
    assert "which nothing sets so" in _refused(document, _package(endings=endings)).reason
    # An epic's twenty stages of four ways: the search is over setters, not the 4^20 paths.
    stages = [{"id": f"s{n}", "any_of": [{"all_of": [], "sets": [{"fact": f"quest:x:f{n}", "value": way}]}
                                         for way in range(4)]} for n in range(20)]
    endings = [{"title": "e", "when": {"quest:x:f0": 3, "quest:x:f9": 1, "quest:x:f19": 2}}, {"title": "last"}]
    started = time.perf_counter()
    director.endings_reachable("x", stages, [], endings)
    assert time.perf_counter() - started < 0.5
    clash = [{"title": "e", "when": {"quest:x:f0": 3, "quest:x:f0b": 1}}, {"title": "last"}]
    stages[0]["any_of"][1]["sets"].append({"fact": "quest:x:f0b", "value": 1})
    with pytest.raises(director.Refused, match="cannot take together"):
        director.endings_reachable("x", stages, [], clash)
    # A way taken brings what its own fact conditions read: f1 = 0 is set only by a way that needs f0 = 0.
    stages[1]["any_of"][0]["all_of"] = [{"fact": "quest:x:f0", "value": 0}]
    director.endings_reachable("x", stages, [], [{"title": "e", "when": {"quest:x:f0": 0, "quest:x:f1": 0}},
                                                 {"title": "last"}])
    with pytest.raises(director.Refused, match="cannot take together"):
        director.endings_reachable("x", stages, [], [{"title": "e", "when": {"quest:x:f0": 3, "quest:x:f1": 0}},
                                                     {"title": "last"}])
    # A chain of twenty stages, each way reading the stage before's: still quick.
    chain = [{"id": f"s{n}", "any_of": [{"all_of": [{"fact": f"quest:x:c{n - 1}", "value": way}] if n else [],
                                         "sets": [{"fact": f"quest:x:c{n}", "value": way}]} for way in range(4)]}
             for n in range(20)]
    started = time.perf_counter()
    director.endings_reachable("x", chain, [], [{"title": "e", "when": {"quest:x:c19": 2}}, {"title": "last"}])
    with pytest.raises(director.Refused, match="cannot take together"):
        director.endings_reachable("x", chain, [], [{"title": "e", "when": {"quest:x:c19": 2, "quest:x:c0": 1}},
                                                    {"title": "last"}])
    assert time.perf_counter() - started < 0.5


def test_a_way_whose_fact_nothing_later_reads_refuses_the_story() -> None:
    package = copy.deepcopy(_package())
    _chapter(package, 2)[0]["ways"][0]["sets"] = [{"fact": "rafted", "value": "yes"}]
    _chapter(package, 2)[2]["ways"][1]["sets"].append({"fact": "walked", "value": "slow"})
    refused = _refused(_document(), package)
    reason = refused.reason
    assert "'Row across' in c2s1 sets rafted" in reason and "'Walk back with Liora' in c2s3 sets walked" in reason
    assert refused.call == 2  # in the last chapter: mended there
    # Set in chapter 1 and read nowhere: mended where it should be read, the chapter after (the setter is kept).
    early = copy.deepcopy(_package())
    _chapter(early, 1)[0]["ways"][0]["sets"] = [*_chapter(early, 1)[0]["ways"][0].get("sets", []),
                                                {"fact": "lantern", "value": "lit"}]
    assert _refused(_document(), early).call == 2
    # A value nothing names still decides (it takes another way, or the last ending): read by its fact.
    package = copy.deepcopy(_package())
    _chapter(package, 2)[0]["ways"][0]["sets"] = [{"fact": "crossed", "value": "raft"}]
    director.check_director(_document(), _draft(package))


def test_the_truth_may_come_out_in_a_later_chapter_and_not_before() -> None:
    document = _document()
    package = copy.deepcopy(_package(reveal_stage=4))
    for way in _chapter(package, 1)[1]["ways"]:
        way.pop("told")
    _chapter(package, 2)[1]["ways"][0]["told"] = TRUTH
    _chapter(package, 2)[2]["ways"][0]["told"] = f"Back home, all know {TRUTH}."  # after the reveal: allowed
    assert director.check_director(document, _draft(package)).row["reveal_stage"] == 4
    _chapter(package, 2)[0]["ways"][0]["told"] = TRUTH  # before it
    assert _refused(document, package).reason == "its hidden truth comes out before its reveal, in stage c2s1"


def test_a_point_naming_a_worlds_secret_is_refused_before_any_call_except_an_authors_own() -> None:
    document = _document()
    _sim(document)["world_model"]["npcs"][ORIK]["secrets"] = [MILL]
    held = director.world_secrets(_sim(document))[0]
    assert held == {"npc_id": ORIK, "name": "Orik Stonewake", "secret": MILL}
    assert director.secret_points(_sim(document), ["Nothing here.", held["secret"]]) == [1]
    refused = _refused(document, _package(), brief=f"{BRIEF} {held['secret']}")
    assert refused.category == "secret"
    # An author's story about that very secret (Q-39): it is the truth, its holder the keeper.
    package = copy.deepcopy(_package())
    for way in _chapter(package, 1)[1]["ways"]:
        way["told"] = held["secret"]
    checked = director.check_director(document, _draft(
        package, director="author", draft_id="ferry", brief=f"The ferry stopped running and nobody will say why. "
                                                            f"{held['secret']}",
        secret={"npc_id": held["npc_id"], "secret": held["secret"]}))
    assert checked.quest_id == f"gm:{CAMPAIGN}:story-ferry"
    assert checked.row["truth"] == held["secret"] and checked.row["keeper_id"] == held["npc_id"]
    assert "reward" not in checked.row  # paid when offered
    assert not any(change.type == "secret_added" for change in checked.changes)
    with pytest.raises(director.Refused, match="no secret its person keeps"):
        director.check_director(document, _draft(package, director="author", draft_id="x",
                                                 secret={"npc_id": LIORA, "secret": "made up"}))


# -- in play ------------------------------------------------------------------------------------------------------

def _another(draft_id: str) -> dict:
    """A second story of the same shape: its own truth, people and things (the first's are the campaign's now)."""
    text = json.dumps(_draft(draft_id=draft_id))
    for old, new in ((TRUTH, "Liora's brother drowned the ferryman over a gambling debt in the spring floods"),
                     ("Orik sold the ferry ledger to the river guild.", "Liora's brother drowned the ferryman."),
                     ("Tamsin Reed", f"Bram Holt {draft_id}"), ("Tamsin", "Bram"), ("tamsin-reed", "bram-holt"),
                     ("Salt-Stained Ledger", f"Tide Ledger {draft_id}"), ("The Ferryman's Debt", f"Debt {draft_id}")):
        text = text.replace(old, new)
    return json.loads(text)


def _accepted(document: dict | None = None, draft_id: str = "d1") -> dict:
    document = document or _document()
    folded = director.fold_director(document, _draft(draft_id=draft_id) if draft_id == "d1" else _another(draft_id))
    assert not folded.refused, folded.refused
    return _apply(document, folded.changes)


def test_an_accepted_draft_is_held_shown_waiting_and_taken_up_when_its_giver_is_here_never_lapsing() -> None:
    document = _accepted()
    row = _row(document, QUEST)
    assert row["status"] == "held"
    shown = story.public_row(row)
    assert shown["waiting_for"] == "Liora Fen" and "truth" not in shown and "stored_chapters" not in shown
    assert director.fold_director(document, _draft()).refused == "story: the draft is in the log already"
    # Ten days on, with Liora away: still held.
    simulation = _sim(_clock(document, 10 * DAY))
    present = {LIORA}
    assert director.held_turn(simulation, row, set(), {}) == ([], [])
    changes, lines = director.held_turn(simulation, row, present, {})
    assert [(change.type, change.status) for change in changes] == [("quest_status_changed", "active")]
    assert lines[0].startswith("Liora Fen is here: The Ferryman's Debt begins.")
    taken = _apply(document, changes)
    assert _row(taken, QUEST)["status"] == "active"


def test_a_held_director_quest_whose_giver_is_gone_expires() -> None:
    document = _accepted()
    del _sim(document)["world_model"]["npcs"][LIORA]
    changes, lines = director.held_turn(_sim(document), _row(document, QUEST), set(), {})
    assert [(change.type, change.status) for change in changes] == [("quest_status_changed", "expired")]
    assert lines == ["The Ferryman's Debt cannot begin: Liora Fen is gone."]


def test_held_director_quests_count_toward_the_stories_under_way() -> None:
    document = _accepted(draft_id="d1")
    document = _accepted(document, draft_id="d2")
    quests = _sim(document)["quest_state"]["quests"]
    assert active_stories(quests) == 2
    assert director.fold_director(document, _another("d3")).refused == "limit: 2 stories are under way"


def test_a_story_waiting_for_its_next_chapter_still_counts_as_under_way() -> None:
    # Its next chapter brings it back active: a third story taken meanwhile would make three (dynamic-quests.md, 6).
    waiting = {"id": "quest:a", "story": True, "status": "awaiting_chapter", "resumes_as": "active"}
    set_aside = {"id": "quest:b", "story": True, "status": "awaiting_chapter", "resumes_as": "inactive"}
    assert _limits.under_way(waiting) and not _limits.under_way(set_aside)
    assert active_stories([waiting, set_aside, {"id": "quest:c", "story": True, "status": "active"}]) == 2


def test_a_stored_chapter_folds_at_the_chapters_end_and_the_story_ends_only_after_the_last() -> None:
    document = _apply(_accepted(), [c.QuestStatusChanged(quest_id=QUEST, status="active")])
    _row(document, QUEST)["progress"] = {"stage": 2}
    document, changes, lines = _progress(document, [c.ItemRemoved(item_id=LEDGER, quantity=1, to_npc=LIORA)])
    assert [change.type for change in changes if change.type.startswith("quest_")][-1] == "quest_chapter_added"
    row = _row(document, QUEST)
    assert row["chapter"] == 2 and row["status"] == "active" and row["stored_chapters"] == []
    assert [step["id"] for step in row["steps"]][-3:] == ["c2s1", "c2s2", "c2s3"]
    assert any(line.startswith("The Ferryman's Debt, chapter done: Choose who keeps the ledger. Next: Cross to the south bank")
               for line in lines)


def test_a_stored_chapter_that_no_longer_fits_ends_the_story_by_its_facts() -> None:
    document = _apply(_accepted(), [c.QuestStatusChanged(quest_id=QUEST, status="active")])
    row = _row(document, QUEST)
    assert director.next_chapter(_sim(document), row, {}) is not None
    _sim(document)["world_model"]["locations"][GROVE]["hidden"] = True
    assert director.next_chapter(_sim(document), row, {}) is None
    held_otherwise = {f"quest:{QUEST}:crossed": {"value": "flight"}}
    _sim(document)["world_model"]["locations"][GROVE]["hidden"] = False
    assert director.next_chapter(_sim(document), row, held_otherwise) is None


def test_a_later_chapters_people_are_protected_and_the_whole_story_is_the_open_directors_alone() -> None:
    document = _accepted()
    assert BROKER in protected(_sim(document)) and LIORA in protected(_sim(document))
    row = _row(document, QUEST)
    whole = director.whole_story(row)
    assert whole["truth"] == TRUTH and len(whole["chapters"]) == 2 and whole["brief"][0]["where"] == "premise"
    assert director.whole_story({**row, "sealed": True}) is None
    assert TRUTH not in json.dumps(story.public_change(c.QuestAdded(quest_id=QUEST, quest=row)).model_dump())


def test_an_authors_story_is_offered_at_the_heros_level_then() -> None:
    document = _document()
    checked = director.check_director(document, _draft(director="author", draft_id="ferry"))
    document = _apply(document, checked.changes)
    row = _row(document, checked.quest_id)
    _sim(document)["player_state"]["level"] = 3
    changes, lines = director.held_turn(_sim(document), row, {LIORA}, {})
    assert [change.type for change in changes] == ["quest_status_changed", "quest_offered"]
    assert changes[1].reward == director.reward_for(_sim(document), 3.2) and changes[1].reward["xp"] == round(180 * 3.2)
    band = budget(_sim(document), 3).quest_reward.copper  # the coin adds up to what was meant, 10 copper a silver
    assert Purse.read(changes[1].reward["currency"]).total_copper == round((band.low + band.high) / 2 * 3.2)
    offered = _row(_apply(document, changes), checked.quest_id)
    assert offered["status"] == "available" and offered["reward"]["xp"] == round(180 * 3.2)
    assert lines == ["Liora Fen has a request: The Ferryman's Debt."]
    # An offer of an author's story does not lapse.
    later = _clock(_apply(document, changes), 5 * DAY)
    assert director.held_turn(_sim(later), _row(later, checked.quest_id), set(), {}) == ([], [])


def test_a_worlds_secret_in_the_story_is_refused_without_saying_where() -> None:
    # A player may read their open draft: a refusal naming the passage would point at the world's secret.
    document = _document()
    _sim(document)["world_model"]["npcs"][ORIK]["secrets"] = [MILL]
    package = copy.deepcopy(_package())
    _chapter(package, 1)[0]["summary"] = MILL
    assert _refused(document, package).reason == "it names a secret of the world's"


def test_a_choice_nothing_reads_is_sent_to_the_chapter_where_it_should_be_read() -> None:
    def stage(stage_id: str, fact: str = "") -> dict:
        return {"id": stage_id, "label": f"way {stage_id}", "all_of": [],
                **({"sets": [{"fact": fact, "value": "x"}]} if fact else {})}

    def refused(stages: list) -> director.Refused:
        with pytest.raises(director.Refused) as caught:
            director.no_cosmetic_choice(stages, [], [], {})
        return caught.value

    short = refused([stage("c1s1"), stage("c1s2", "f")])  # one chapter: the first call, its later stage or none
    assert (short.call, short.hint.startswith("Read each fact")) == (1, True)
    early = refused([stage("c1s1", "f1"), stage("c2s1"), stage("c3s1", "f3")])  # the earliest, read the chapter after
    assert early.call == 2 and early.hint.startswith("Chapter 1 is kept as written")
    late = refused([stage("c1s1"), stage("c2s1"), stage("c3s1"), stage("c4s1", "f4")])
    assert (late.call, late.hint.startswith("Read each fact")) == (4, True)
