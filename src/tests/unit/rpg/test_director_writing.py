"""Director quests: the writer's calls, the drafts as a director sees them, an author's edits and stories folded at a
campaign's creation (docs/rpg/design/director-quests.md)."""
from __future__ import annotations

import copy
import json

import pytest

from app.apps.rpg.edge.api.feature_routes.rpg_director_routes import _refused
from app.apps.rpg.genesis.worlds import author_stories
from app.apps.rpg.narration.game_master import director_call
from app.apps.rpg.rules.quest import director
from app.apps.rpg.session import director_drafts
from tests.unit.rpg.test_story_quests import GROVE, LIORA, ORIK, TRUTH, VILLAGE, _document, _row, _sim

MILL = "Orik burned the old mill to hide the grain he stole from the village"


def _way(label: str, conditions: list, fact: str, value: str, told: str = "") -> dict:
    return {"label": label, "conditions": conditions, "sets": [{"fact": fact, "value": value}],
            **({"told": told} if told else {})}


def _fact(fact: str, value: str) -> dict:
    return {"kind": "fact", "subject": fact, "value": value}


def _talk(who: str) -> dict:
    return {"kind": "talk", "subject": who}


def _reach(where: str) -> dict:
    return {"kind": "reach", "subject": where}


# A two-chapter story played by walking and talking (the playthrough plays it): each stage's ways read the stage
# before's choice, the last stage's choice its ending.
WALK = {
    "title": "The Silent Ferry", "premise": "The ferry has not run since spring, and Liora wants to know why.",
    "stakes": "The village is cut off from the south bank.", "truth": TRUTH, "keeper": ORIK, "reveal_stage": 1,
    "chapters": [
        {"stages": [
            {"summary": "Set out on the matter", "ways": [
                _way("Walk to Starfall Village", [_reach(VILLAGE)], "road", "walked"),
                _way("Ask Liora about the ferry", [_talk(LIORA)], "road", "asked")]},
            {"summary": "Learn what happened to the ferry", "ways": [
                _way("Ask Orik about the ferry", [_fact("road", "walked"), _talk(ORIK)], "orik", "heard", TRUTH),
                _way("Hear Liora guess at the ferry", [_fact("road", "asked"), _talk(LIORA)], "orik", "guessed",
                     TRUTH)]},
            {"summary": "Take the news back", "ways": [
                _way("Return to the Arrival Grove", [_fact("orik", "heard"), _reach(GROVE)], "home", "grove"),
                _way("Talk it over with Liora", [_fact("orik", "guessed"), _talk(LIORA)], "home", "liora")]}]},
        {"stages": [
            {"summary": "Decide what to do", "ways": [
                _way("Tell Liora the whole story", [_fact("home", "grove"), _talk(LIORA)], "news", "told"),
                _way("Carry the news to the village", [_fact("home", "liora"), _reach(VILLAGE)], "news", "carried")]},
            {"summary": "Go back to the village", "ways": [
                _way("Walk back to Starfall Village", [_fact("news", "told"), _reach(VILLAGE)], "back", "village"),
                _way("Speak with Orik again", [_fact("news", "carried"), _talk(ORIK)], "back", "orik")]},
            {"summary": "Settle the ferry's fate", "ways": [
                _way("Tell Orik the ferry must run", [_fact("back", "village"), _talk(ORIK)], "done", "orik"),
                _way("Leave it to Liora", [_fact("back", "orik"), _talk(LIORA)], "done", "liora")]}]}],
    "opposition": [{"npc": ORIK, "summary": "Keep the ferry's story quiet", "beats": [
        {"chance": 0.5, "when": {"road": "walked"}, "rumour": "Someone asks why the hero came to the village."}]}],
    "endings": [{"title": "The ferry runs", "when": {"done": "orik"}, "told": "Orik promises the ferry will run."},
                {"title": "Liora's choice", "when": {"done": "liora"}, "told": "Liora takes the matter on herself."},
                {"title": "The ferry stays tied up", "told": "Nobody settles it, and the ferry stays tied up."}]}
WALK_SIZE = {"preset": "custom", "chapters": 2, "stages": 3, "ways": 2, "endings": 3, "people": 0, "places": 0,
             "items": 0, "creatures": 0}
WALK_BRIEF = ("Liora wants to know why the ferry has not run since spring. Ask Orik about the ferry in the village. "
              "In the end Orik promises the ferry will run.")


def walk_draft(**changed) -> dict:
    return {"draft_id": "p1", "director": "player", "brief": WALK_BRIEF,
            "options": {"size": WALK_SIZE, "giver": LIORA, "sealed": False}, **changed}


def walk_answers(package: dict | None = None) -> list[str]:
    """The model's answers for ``package``: the first call's (all but the later chapters), then each chapter's."""
    package = copy.deepcopy(package or WALK)
    chapters = package.pop("chapters")
    return [json.dumps({**package, "stages": chapters[0]["stages"]}),
            *(json.dumps({"stages": chapter["stages"]}) for chapter in chapters[1:])]


class _Model:
    def __init__(self, *answers: str) -> None:
        self.answers, self.prompts = list(answers), []

    def __call__(self, prompt: str, tokens: int) -> str:
        self.prompts.append(prompt)
        return self.answers.pop(0) if self.answers else ""


def _with_secret() -> dict:
    document = _document()
    _sim(document)["world_model"]["npcs"][ORIK]["secrets"] = [MILL]
    return document


# -- the writer ---------------------------------------------------------------------------------------------------

def test_a_story_is_written_a_call_a_chapter_and_checked_whole_never_shown_a_worlds_secret() -> None:
    model, done = _Model(*walk_answers()), []
    written = director_call.write_draft(_with_secret(), walk_draft(), generate=model, progress=done.append)
    assert written["ready"], written["report"]
    assert len(model.prompts) == 2 and done == [{"calls": 2, "done": 1}, {"calls": 2, "done": 2}]
    assert [row["where"] for row in written["report"]["placed"]] == ["premise", "ending: The ferry runs"]
    assert written["report"]["quest_id"].endswith(":director-p1") and written["report"]["repaired"] == 0
    assert all(MILL not in prompt for prompt in model.prompts)
    assert '"CHAPTER":2' in model.prompts[1] and "The Silent Ferry" in model.prompts[1]


def test_a_refusal_in_a_later_chapter_is_repaired_once_by_writing_that_chapter_again() -> None:
    wrong = copy.deepcopy(WALK)
    wrong["chapters"][1]["stages"][0]["ways"][0]["sets"] = [{"fact": "road", "value": "told"}]
    first, broken = walk_answers(wrong)
    model = _Model(first, broken, walk_answers()[1])
    written = director_call.write_draft(_document(), walk_draft(), generate=model)
    assert written["ready"] and written["report"]["repaired"] == 1
    assert len(model.prompts) == 3 and "YOUR LAST ANSWER WAS REFUSED: chapter 2 writes road" in model.prompts[2]
    # Refused again: the draft fails with the reason, to be regenerated.
    failed = director_call.write_draft(_document(), walk_draft(), generate=_Model(first, broken, broken, broken))
    assert not failed["ready"] and failed["report"]["category"] == "story"
    assert failed["report"]["reason"].startswith("chapter 2 writes road")


def test_a_storys_calls_are_recorded_with_what_came_of_them() -> None:
    from app.apps.rpg.foundation import model_records

    def recorded(*answers: str) -> list[dict]:
        model = _Model(*answers)

        def generate(prompt: str, tokens: int) -> str:
            call = model_records.begin("generate", (prompt,), {}, provider=None)
            answer = model(prompt, tokens)
            model_records.finish(call, result=answer)
            return answer

        with model_records.recording_required() as recording:
            director_call.write_draft(_document(), walk_draft(), generate=generate)
        assert {record.kind for record in recording.records} == {"gm_director"}
        return [record.outcome for record in recording.records]

    wrong = copy.deepcopy(WALK)
    wrong["chapters"][1]["stages"][0]["ways"][0]["sets"] = [{"fact": "road", "value": "told"}]
    (first, broken), mended = walk_answers(wrong), walk_answers()[1]
    unread, *refused, accepted = recorded(first, "not json", broken, mended)
    assert unread == {"outcome": "malformed"} and accepted == {"outcome": "accepted"}
    assert [row["outcome"] for row in refused] == ["refused", "refused"]  # both chapters: the story was refused whole
    assert all(row["reason"].startswith("chapter 2 writes road") for row in refused)


def test_a_fact_nothing_reads_is_mended_in_the_chapter_after_the_one_that_sets_it() -> None:
    dangling = copy.deepcopy(WALK)
    dangling["chapters"][0]["stages"][2]["ways"][0]["sets"].append({"fact": "lantern", "value": "lit"})
    first, second = walk_answers(dangling)
    model = _Model(first, second, second, second)
    failed = director_call.write_draft(_document(), walk_draft(), generate=model)
    assert not failed["ready"] and "in c1s3 sets lantern" in failed["report"]["reason"]
    assert len(model.prompts) == 4  # chapter 1 kept: each repair is chapter 2's call, told to read it there
    assert all('"CHAPTER":2' in prompt and "in c1s3 sets lantern" in prompt and "Chapter 1 is kept as written" in prompt
               and "Mend it in this chapter" in prompt for prompt in model.prompts[2:])
    assert "Chapter 1 is kept" not in failed["report"]["reason"]  # the hint is the writer's, never shown


def test_an_unreadable_answer_or_a_failed_call_is_asked_again_alone_keeping_the_chapters_before_it() -> None:
    model = _Model("not json", *walk_answers())
    assert director_call.write_draft(_document(), walk_draft(), generate=model)["ready"]
    assert len(model.prompts) == 3 and "not readable JSON" in model.prompts[1]
    first, second = walk_answers()
    model = _Model(first, "not json", second)  # chapter 2 unreadable: chapter 2 alone is asked again
    assert director_call.write_draft(_document(), walk_draft(), generate=model)["ready"]
    assert len(model.prompts) == 3 and '"CHAPTER":2' in model.prompts[2] and "The Silent Ferry" in model.prompts[2]
    unreadable = director_call.write_draft(_document(), walk_draft(), generate=_Model("no", "still no", "never"))
    assert unreadable["report"]["reason"] == "an answer was not readable JSON of the asked shape"

    answers, prompts = [first, None, second], []

    def times_out_once(prompt: str, tokens: int) -> str:  # chapter 2's first call times out
        prompts.append(prompt)
        answer = answers.pop(0)
        if answer is None:
            raise TimeoutError
        return answer

    written = director_call.write_draft(_document(), walk_draft(), generate=times_out_once)
    assert written["ready"] and written["report"]["repaired"] == 1
    assert len(prompts) == 3 and '"CHAPTER":2' in prompts[2] and "REFUSED" not in prompts[2]

    def broken(prompt: str, tokens: int) -> str:
        raise TimeoutError

    assert director_call.write_draft(_document(), walk_draft(), generate=broken)["report"] == {
        "category": "story", "reason": "the model could not write it"}


def test_a_fault_outside_the_models_call_is_not_asked_again() -> None:
    model = _Model(*walk_answers())

    def progress(done: dict) -> None:
        raise RuntimeError("the draft's row could not be saved")

    with pytest.raises(RuntimeError):
        director_call.write_draft(_document(), walk_draft(), generate=model, progress=progress)
    assert len(model.prompts) == 1


def test_a_repair_whose_answer_is_unreadable_is_asked_again_with_its_reason() -> None:
    wrong = copy.deepcopy(WALK)
    wrong["chapters"][1]["stages"][0]["ways"][0]["sets"] = [{"fact": "road", "value": "told"}]
    first, broken = walk_answers(wrong)
    model = _Model(first, broken, "not json", walk_answers()[1])
    written = director_call.write_draft(_document(), walk_draft(), generate=model)
    assert written["ready"] and written["report"]["repaired"] == 2 and len(model.prompts) == 4
    assert all('"CHAPTER":2' in prompt and "REFUSED: chapter 2 writes road" in prompt for prompt in model.prompts[2:])


def test_a_point_the_model_says_a_quest_cannot_do_fails_the_draft_unless_the_director_insists() -> None:
    first, second = walk_answers()
    cannot = json.dumps({**json.loads(first), "cannot": [{"point": 2, "reason": "a quest cannot make Orik promise"}]})
    failed = director_call.write_draft(_document(), walk_draft(), generate=_Model(cannot, second))
    assert not failed["ready"] and failed["report"] == {
        "category": "cannot", "point": 2, "reason": "point 2: a quest cannot make Orik promise"}
    insisted = walk_draft(options={**walk_draft()["options"], "insist": [2]})
    assert director_call.write_draft(_document(), insisted, generate=_Model(cannot, second))["ready"]


def test_a_brief_naming_a_secret_is_refused_before_any_call_and_an_authors_own_secret_is_shown_to_the_writer() -> None:
    model = _Model(*walk_answers())
    refused = director_call.write_draft(_with_secret(), walk_draft(brief=f"{WALK_BRIEF} {MILL}."), generate=model)
    assert refused["report"]["category"] == "secret" and refused["report"]["point"] == 3 and not model.prompts
    # An author's story about Orik's secret (Q-39): the writer sees it, as the truth to build on.
    model = _Model(*walk_answers())
    director_call.write_draft(_with_secret(), walk_draft(director="author", secret={"npc_id": ORIK, "secret": MILL},
                                                         brief=f"{WALK_BRIEF} {MILL}."), generate=model)
    assert model.prompts and '"SECRET":{"keeper":"npc:orik-stonewake"' in model.prompts[0]


# -- what a director sees -----------------------------------------------------------------------------------------

def _ready_row(**changed) -> dict:
    written = director_call.write_draft(_document(), walk_draft(), generate=_Model(*walk_answers()))
    return {"draft_id": "p1", "scope": "campaign", "status": "ready", "brief": WALK_BRIEF,
            "options": walk_draft()["options"], "package": written["package"],
            "report": {**written["report"], "points": written["points"]}, "previous": {}, "progress": {}, **changed}


def test_an_open_draft_is_shown_whole_and_a_sealed_one_its_premise_first_stage_and_points_alone() -> None:
    shown = director_drafts.view(_ready_row(), _document())
    assert shown["story"]["truth"] == TRUTH and len(shown["story"]["chapters"]) == 2
    assert shown["giver"] == "Liora Fen" and shown["reward"]["xp"] > 0 and shown["size"]["chapters"] == 2
    sealed = _ready_row(options={**walk_draft()["options"], "sealed": True})
    hidden = director_drafts.view(sealed, _document())
    assert hidden["sealed"] and set(hidden["story"]) == {"title", "premise", "first_stage", "points_placed"}
    assert TRUTH not in json.dumps(hidden) and "Leave it to Liora" not in json.dumps(hidden)
    failed = director_drafts.view({**sealed, "status": "failed", "package": {},
                                   "report": {"category": "story", "reason": f"{TRUTH} is not reachable"}})
    assert failed["refused"] == {"category": "story"}
    folded = director_drafts.view(sealed, refusal=f"story: {TRUTH}")
    assert folded["fold_refused"] == {"category": "story"} and TRUTH not in json.dumps(folded)


def test_a_draft_service_error_is_a_404_for_something_missing_and_a_409_with_its_detail_otherwise() -> None:
    missing = _refused(director_drafts.DraftError("director_draft_not_found"))
    assert missing.status_code == 404 and missing.detail == {"ok": False, "error": "director_draft_not_found"}
    busy = _refused(director_drafts.DraftError("director_stories_under_way:2"))
    assert busy.status_code == 409 and busy.detail == {"ok": False, "error": "director_stories_under_way", "detail": "2"}


def test_options_keep_a_players_seal_and_an_authors_secret_and_nothing_else() -> None:
    raw = {"size": "epic", "sealed": True, "giver": LIORA, "insist": [1, 99, "2"], "secret": {"npc_id": ORIK,
                                                                                          "secret": MILL}, "x": 1}
    assert director_drafts.options_of(raw, "campaign") == {"size": "epic", "giver": LIORA, "insist": [1],
                                                           "sealed": True}
    assert director_drafts.options_of({**raw, "size": "huge"}, "world") == {
        "size": "standard", "giver": LIORA, "insist": [1], "secret": {"npc_id": ORIK, "secret": MILL}}


# -- an author's stories ------------------------------------------------------------------------------------------

def test_an_author_edits_text_only() -> None:
    package = author_stories.edited(WALK, [{"path": ["chapters", 0, "stages", 1, "summary"], "text": "Find Orik"},
                                           {"path": ["endings", 0, "told"], "text": "The ferry runs by dusk."}])
    assert package["chapters"][0]["stages"][1]["summary"] == "Find Orik"
    assert package["endings"][0]["told"] == "The ferry runs by dusk." and WALK["endings"][0]["told"] != "The ferry runs by dusk."
    for edit, error in (({"path": ["truth", "x"], "text": "y"}, "director_edit_not_text"),
                        ({"path": ["keeper"], "text": "npc:liora-fen"}, "director_edit_not_text"),
                        ({"path": ["chapters", 5, "stages", 0, "summary"], "text": "y"}, "director_edit_path_invalid"),
                        ({"path": ["title"], "text": "  "}, "director_edit_not_text")):
        with pytest.raises(ValueError, match=error):
            author_stories.edited(WALK, [edit])


def _story(key: str = "ferry", **changed) -> dict:
    return {"key": key, "brief": WALK_BRIEF, "options": {"size": WALK_SIZE, "giver": LIORA},
            "package": copy.deepcopy(WALK), "points": director.brief_points(WALK_BRIEF), "title": WALK["title"],
            **changed}


def test_a_new_campaign_folds_its_worlds_stories_held_for_their_giver_leaving_out_one_that_does_not_fit() -> None:
    unfit = _story("lost", options={"size": WALK_SIZE, "giver": "npc:nobody"})
    world = {"metadata": {author_stories.STORIES_KEY: [_story(), unfit]}}
    folded = author_stories.fold_author_stories(_document(), world)
    stories = [row for row in _sim(folded)["quest_state"]["quests"] if row.get("director")]
    assert [(row["quest_id"].rsplit(":", 1)[-1], row["director"], row["status"]) for row in stories] == [
        ("story-ferry", "author", "held")]
    row = _row(folded, stories[0]["quest_id"])
    assert "reward" not in row and row["sealed"] is False and row["truth"] == TRUTH
    assert author_stories.stories_of({"metadata": {author_stories.STORIES_KEY: [{"title": "no key"}]}}) == []


def test_an_authors_story_is_never_shown_whole_nor_while_it_waits_for_its_giver() -> None:
    folded = author_stories.fold_author_stories(_document(), {"metadata": {author_stories.STORIES_KEY: [_story()]}})
    row = next(row for row in _sim(folded)["quest_state"]["quests"] if row.get("director") == "author")
    assert director.whole_story(row) is None and director.held_row(row) is None
    from app.apps.rpg.rules.quest import story

    assert story.public_row(row) is None


def test_a_reward_is_the_middle_of_the_worlds_own_band_for_the_level_times_the_size() -> None:
    document = _document()
    # 100 copper, the middle of 40-160: 1 gold, at 10 copper a silver (it was once written as 1 silver, worth 10).
    assert director.reward_for(_sim(document), 1.0) == {"xp": 60, "currency": {"gold": 1, "silver": 0, "copper": 0}}
    _sim(document)["world_model"]["budgets"] = [{**director_budget_row(), "level": 1}]
    assert director.reward_for(_sim(document), 1.6)["xp"] == 160


def director_budget_row() -> dict:
    from app.apps.rpg.rules.budgets import derived

    row = derived(1).model_dump()
    row["quest_reward"] = {"copper": {"low": 50, "high": 150}, "xp": {"low": 50, "high": 150}, "items": 1}
    return row


def test_a_draft_written_again_keeps_the_one_before_shown_and_sealed_and_hides_its_old_refusal() -> None:
    ready = _ready_row(options={**walk_draft()["options"], "sealed": True})
    rewriting = {**ready, "status": "writing", "busy": True, "options": {**ready["options"], "sealed": False},
                 "report": {"category": "story", "reason": f"{TRUTH} is not reachable"},
                 "previous": {"status": "ready", "package": ready["package"], "report": ready["report"],
                              "options": ready["options"]}}
    shown = director_drafts.view(rewriting, _document())
    assert shown["rewriting"] and shown["sealed"] and "refused" not in shown
    assert set(shown["story"]) == {"title", "premise", "first_stage", "points_placed"}
    assert TRUTH not in json.dumps(shown)


def test_custom_size_numbers_are_kept_whole_and_finite() -> None:
    options = director_drafts.options_of({"size": {"chapters": float("inf"), "stages": 4.7, "ways": True,
                                                   "endings": "3", "people": 1e9}}, "campaign")
    assert options["size"] == {"preset": "custom", "stages": 4, "people": 100}
    json.dumps(options, allow_nan=False)


def test_a_fold_refused_for_the_stories_under_way_says_so_by_its_own_category() -> None:
    shown = director_drafts.view(_ready_row(), refusal="limit: 2 stories are under way")
    assert shown["fold_refused"] == {"category": "limit", "reason": "2 stories are under way"}


def test_a_story_offered_may_be_declined_and_nothing_else_may() -> None:
    from app.apps.rpg.rules.player.requests import manage_quest

    simulation = {"quest_state": {"quests": [
        {"quest_id": "gm:c:story-ferry", "title": "The Silent Ferry", "story": True, "status": "available"},
        {"quest_id": "q:road", "title": "The Road", "status": "available"}]}}
    declined = manage_quest(simulation, "gm:c:story-ferry", "decline")
    assert [(change.type, change.status) for change in declined.changes] == [("quest_status_changed", "abandoned")]
    assert declined.lines == ["You decline The Silent Ferry."]
    assert manage_quest(simulation, "q:road", "decline").refused
    simulation["quest_state"]["quests"][0]["status"] = "active"
    assert manage_quest(simulation, "gm:c:story-ferry", "decline").lines == ["The Silent Ferry is not offered to you."]


def test_a_repair_goes_to_the_call_its_refusal_names() -> None:
    route = director_call._repair_call
    assert route("its hidden truth comes out before its reveal, in stage c2s1", "story", 3) == 2
    assert route("its hidden truth comes out before its reveal, in the premise", "story", 3) == 1
    assert route("point 1 is not in the story: X (nearest: chapter 3, stage 2: Y). Put", "binding", 4) == 3
    assert route("point 1 is not in the story: X (nearest: premise, which holds too little). Put", "binding", 4) == 4
    assert route("point 1 is not in the story: X (nearest: chapter 1, stage 2: Y). Put", "binding", 4) == 4
    assert route("its hidden truth comes out before its reveal, in stage c9s1", "story", 3) == 1  # no such chapter


def test_a_refused_choice_or_stage_names_its_stage_so_its_repair_goes_to_that_chapter() -> None:
    reason = "the way 'Row across' in c2s1 sets rafted, which nothing later reads"
    assert director_call._repair_call(reason, "story", 3) == 2
    # The way's label is the model's text: a chapter it names does not outrank the stage id.
    assert director_call._repair_call("the way 'Burn chapter 3 of the ledger' in c2s1 sets burned", "story", 3) == 2
    assert director_call._repair_call("each stage has a summary and 3 to 3 ways, not c3s2", "story", 3) == 3


def test_a_point_the_writer_cannot_answer_is_read_as_it_names_it() -> None:
    from app.apps.rpg.narration.game_master.director_call import _point

    assert [_point(value) for value in (2, "3", " 4 ", "three", "²", "٣", None, True, -1, 1.5)] == [2, 3, 4, 0, 0, 0, 0, 0, 0, 0]
