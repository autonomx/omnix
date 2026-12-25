"""A chapter's words (docs/rpg/design/life-stories.md, section 4, *Telling it*): what the writer is given, what the
rules refuse, how a chapter or a failed try gets into the campaign, and the job that asks for it."""
from __future__ import annotations

import json
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.narration.game_master import life_story_call
from app.apps.rpg.rules.life_stories import brief as briefs
from app.apps.rpg.rules.life_stories import events, opening, telling, turns, who
from tests.unit.rpg.test_life_stories_record import ALL, OWES, U, _begun, _fails, _heard, _hears
from tests.unit.rpg.test_life_stories_turns import _following, _open, _turn, _written
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _sim

SECRET = "Orik sold the archon's seal to the drowned choir."
FINE = {"problems": []}
FIRST = {"title": "Four Silver", "concern": "getting clear of a debt to a friend", "goal": "", "turns_on": "O1",
         "text": "Orik owes Liora Fen four silver. An inn that gives new arrivals a free night doesn't put coin by "
                 "quickly, and he hasn't paid it."}
SECOND = {"title": "It Wasn't Enough", "concern": "", "goal": "", "turns_on": "O1",
          "text": "Orik had something in hand, and it went wrong. You helped, and it wasn't enough. He still owes "
                  "Liora four silver."}


@pytest.fixture(autouse=True)
def _everybody_reached(monkeypatch) -> None:
    monkeypatch.setattr(who, "reached", lambda simulation: set(ALL))
    monkeypatch.setattr(opening, "may", lambda simulation: set(ALL))


def _brief(document: dict, ways=()) -> tuple[briefs.Brief, dict, dict]:
    simulation = _sim(document)
    [(story_id, n)] = telling.chapters_wanted(simulation)
    story, row = telling.waiting(simulation, story_id, n)
    return briefs.brief_of(simulation, story, row, ways), story, row


def _helped() -> dict:
    """The second chapter: the hero lent a hand with something of Orik's, and it failed."""
    document, _ = _turn(_written(_following())[0], _begun(), _hears(on=2), on=2)
    document, _ = _turn(document, c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=2,
                                                    did={"move": "help", "step": "s1"}), on=2)
    return _turn(document, _fails(on=5), on=5)[0]


def _payload(document: dict, draft: dict | None = None, **more: Any) -> dict[str, Any]:
    brief, story, row = _brief(document)
    made = {"chapter": telling.read(_sim(document), brief, draft)[0]} if draft else {}
    return {"story_id": story["id"], "n": row["n"], "digest": briefs.digest(row), "ways": [], **made, **more}


def _folded(document: dict, payload: dict) -> dict:
    made = telling.fold_chapter(document, payload)
    assert not made.refused, made.refused
    return _apply(document, made.changes)


# -- the brief ---------------------------------------------------------------------------------------------------------

def test_the_brief_of_the_first_chapter_is_who_they_are_and_what_is_open() -> None:
    brief, _, _ = _brief(_following(), ["Give Orik the coin: 4 silver"])
    assert brief.data["PERSON"]["name"] == "Orik Stonewake" and brief.data["PERSON"]["work"]
    assert brief.data["CHAPTER"] == {"n": 1, "first": True, "last": False}
    assert brief.data["OPEN"] == {"O1": "Orik Stonewake owes Liora Fen money. It would take 4 silver."}
    assert [row["name"] for row in brief.data["PEOPLE"]] == ["Liora Fen"]
    assert brief.data["WAYS"] == ["Give Orik the coin: 4 silver"]
    assert not {"SO_FAR", "HAPPENED", "LOOK_BACK", "HOW_IT_ENDS", "CONCERN"} & set(brief.data)
    assert brief.open_ids == {"O1": OWES} and OWES not in json.dumps(brief.data)


def test_a_later_one_has_what_happened_the_heros_part_and_the_chapters_before_it() -> None:
    brief, _, _ = _brief(_helped())
    [before] = brief.data["SO_FAR"]
    assert before["n"] == 1 and before["text"] and before["told"].endswith("days ago")
    [happened] = brief.data["HAPPENED"]
    assert happened["when"] == "ended today" and "You helped, and it wasn't enough." in happened["lines"]
    assert brief.sides == ("for",) and not brief.caused


def test_what_an_earlier_chapter_had_open_and_is_over_is_said_to_be_over() -> None:
    document = _helped()
    simulation = _sim(document)
    story, row = telling.waiting(simulation, _open(document)["id"], 2)
    assert "NO_LONGER_OPEN" not in briefs.brief_of(simulation, story, row).data
    over = {**events.event("trouble_over", OWES, "answered", 5, [TOMAS, ELARA], [OWES], {}, what="owes", about=ELARA),
            "learned": {"day": 5, "how": "told"}}
    paid = {**row, "open": [], "told": [*row["told"], over]}
    gone = ["Orik Stonewake owes Liora Fen money. It would take 4 silver."]
    assert briefs.brief_of(simulation, story, paid).data["NO_LONGER_OPEN"] == gone
    for unsure in ({"open": [{"id": f"x{at}", "what": "cell"} for at in range(3)]}, {"open": [], "end": "moved"}):
        assert "NO_LONGER_OPEN" not in briefs.brief_of(simulation, story, {**paid, **unsure}).data
    waiting = {**story, "events": [{**over, "named": True, "clear": True}]}  # learned, and left for the next chapter
    assert briefs.brief_of(simulation, waiting, {**row, "open": []}).data["NO_LONGER_OPEN"] == gone


def test_that_something_is_over_is_said_only_once_the_hero_has_learned_it() -> None:
    document = _helped()
    simulation = _sim(document)
    story, row = telling.waiting(simulation, _open(document)["id"], 2)
    over = events.event("trouble_over", OWES, "answered", 5, [TOMAS, ELARA], [OWES], {}, what="owes", about=ELARA)
    for unheard in (over, {**over, "learned": {"day": 9, "how": "told"}, "named": True},
                    {**over, "learned": {"day": 5, "how": "card"}}):  # never; later than this; not which one it was
        brief = briefs.brief_of(simulation, {**story, "events": [unheard]}, {**row, "open": []})
        assert "NO_LONGER_OPEN" not in brief.data
        assert brief.data["LAST_HEARD"] == ["Orik Stonewake owes Liora Fen money. It would take 4 silver."]


@pytest.mark.parametrize("end, over", [({"mended": True}, True), ({"worse": True}, False)])
def test_that_two_of_them_have_made_it_up_is_the_end_of_their_quarrel(end: dict[str, Any], over: bool) -> None:
    document = _helped()
    simulation = _sim(document)
    story, row = telling.waiting(simulation, _open(document)["id"], 2)
    quarrel = {"what": "trouble", "id": "q", "kind": "quarrel", "who": TOMAS, "about": ELARA, "sum": 0, "tried": []}
    story = {**story, "events": [], "chapters": [{**story["chapters"][0], "open": [quarrel]}, *story["chapters"][1:]]}
    plan = {"kind": "plan", "of": "u", "how": "worked", "day": 5, "who": [ELARA, TOMAS], "what": "", "end": end,
            "knows": ["who"], "hero": {}, "cause": {}}
    data = briefs.brief_of(simulation, story, {**row, "told": [plan], "open": []}).data
    assert data.get("NO_LONGER_OPEN" if over else "LAST_HEARD") == ["Orik Stonewake and Liora Fen have fallen out."]
    assert ("LAST_HEARD" if over else "NO_LONGER_OPEN") not in data


def test_a_chapter_before_it_without_its_words_is_given_by_its_facts() -> None:
    document, _ = _turn(_following(), _begun(), _hears(on=2), on=2)
    document, _ = _turn(document, _fails(on=5), on=5)
    simulation = _sim(document)
    story, row = telling.waiting(simulation, _open(document)["id"], 2)
    [before] = briefs.brief_of(simulation, story, row).data["SO_FAR"]
    assert before["not_written_yet"] and "owes Liora Fen" in before["facts"][0]


def test_what_the_hero_hasnt_heard_and_what_is_secret_is_in_no_brief() -> None:
    document = _following()
    person = document["simulation_state"]["world_model"]["npcs"][TOMAS]
    person["secrets"] = [SECRET]
    person["description"] = f"He keeps the inn. {SECRET}"
    document, _ = _turn(document, _begun(), on=2)  # nobody has told them of it
    brief, _, _ = _brief(document)
    assert "archon" not in json.dumps(brief.data) and "something in hand" not in json.dumps(brief.data)
    assert SECRET in brief.secrets
    told = telling.read(_sim(document), brief, {**FIRST, "text": f"{SECRET} Orik owes Liora Fen four silver."})[1]
    assert "doesn't know" in told


# -- what the rules refuse ---------------------------------------------------------------------------------------------

def test_a_chapter_that_keeps_to_its_brief_is_taken_and_its_keys_become_ids() -> None:
    document = _following()
    made, why = telling.read(_sim(document), _brief(document)[0], FIRST)
    assert not why and made["lead"] == OWES and made["goal"] == "" and made["wording"] == FIRST["concern"]
    document = _helped()
    assert telling.read(_sim(document), _brief(document)[0], {**SECOND, "turns_on": "O9"})[1] == ""


@pytest.mark.parametrize("changed, why", [
    ({"title": ""}, "title of its own"),
    ({"title": "What Orik Stonewake Owes"}, "title of its own"),
    ({"title": "The Long and Very Sad Story of the Innkeeper Orik"}, "title of its own"),
    ({"text": "Orik still owes Liora."}, "2 to 5 sentences"),
    ({"text": "It went wrong. The debt stands as it did."}, "never names Orik"),
    ({"text": "Orik still owes Liora. He has to find nine silver by spring."}, "has no 9"),
    ({"text": "Orik still owes Liora. He has to find 2 silver more."}, "has no 2"),
    ({"text": "Orik still owes Liora. Now Bertram has heard of it."}, "says nothing of Bertram"),
    ({"text": "Orik still owes Liora. It went wrong because of you."}, "came of what you did"),
    ({"text": "Orik still owes Liora. In spite of what you did, it went wrong."}, "you were against it"),
    ({"text": "Orik still owes Liora. You wanted him free of it."}, "what you wanted"),
    ({"text": "Orik still owes Liora. You should lend him the coin."}, "tells the player what to do"),
    ({"text": "Orik still owes Liora. The hero helped him."}, "outside the tale"),
    ({"text": "Orik still owes Liora. Nobody has told Orik what brought it about."}, "you that nobody told"),
    ({"text": "Orik still owes Liora. Three days ago he had something in hand."}, "was 3 days ago"),
])
def test_what_no_brief_gave_is_refused_and_says_why(changed, why) -> None:
    document = _helped()
    assert why in telling.read(_sim(document), _brief(document)[0], {**SECOND, **changed})[1]


def test_help_the_record_doesnt_have_is_no_credit_and_somebody_of_the_world_is_no_stranger() -> None:
    document, _ = _turn(_written(_following())[0], _begun(), _hears(on=2), on=2)
    document, _ = _turn(document, _fails(on=5), on=5)
    simulation, brief = _sim(document), _brief(document)[0]
    assert "you helped" in telling.read(simulation, brief, SECOND)[1]
    other = simulation["world_model"]["npcs"][MIRI]["name"]
    assert other in telling.read(simulation, brief, {**SECOND, "text": f"Orik still owes Liora. {other} knows."})[1]


def test_untold_is_said_only_where_the_brief_says_it() -> None:
    document = _following()
    text = f"{FIRST['text']} Nobody has told you how the debt came to be."
    assert "leave out what isn't given" in telling.read(_sim(document), _brief(document)[0], {**FIRST, "text": text})[1]


def test_an_epithet_in_a_title_names_nobody() -> None:
    document = _following()
    document["simulation_state"]["world_model"]["npcs"]["npc:naia"] = {"name": "Naia of the Open Hand"}
    brief = _brief(document)[0]
    assert not telling.read(_sim(document), brief, {**FIRST, "title": "Still Open"})[1]
    for title in ("Naia Waits", "Naia of the Open Hand"):
        assert "nothing of Naia" in telling.read(_sim(document), brief, {**FIRST, "title": title})[1]


def test_the_first_chapter_says_what_the_story_is_about() -> None:
    document = _following()
    assert "in concern" in telling.read(_sim(document), _brief(document)[0], {**FIRST, "concern": ""})[1]


@pytest.mark.parametrize("text, numbers", [
    ("twenty-five days, 12 silver", {25, 12}), ("two hundred and five", {200, 5}), ("a dozen", {12}),
    ("one or two", {1, 2}), ("nobody", set())])
def test_a_number_is_one_in_digits_or_in_words(text, numbers) -> None:
    assert telling._numbers(text) == numbers


# -- into the campaign -------------------------------------------------------------------------------------------------

def test_the_words_are_kept_with_the_chapter_and_never_told_again() -> None:
    document = _following()
    payload = _payload(document, FIRST)
    document = _folded(document, payload)
    story = _open(document)
    assert (story["chapters"][0]["title"], story["wording"][0]["text"]) == (FIRST["title"], FIRST["concern"])
    assert telling.chapters_wanted(_sim(document)) == [] and telling.fold_chapter(document, payload).refused
    with pytest.raises(ChangeRejected):
        _apply(document, [c.LifeStoryTold(story_id=story["id"], n=1, title="Again", text="And again.", day=2)])


def test_what_was_written_for_another_state_of_it_isnt_its_text() -> None:
    document = _following()
    assert telling.fold_chapter(document, {**_payload(document, FIRST), "digest": "x"}).refused
    assert telling.fold_chapter(document, {**_payload(document, FIRST), "story_id": "life:npc:nobody:1"}).refused
    changed = _payload(document, FIRST)
    changed["chapter"]["text"] += " You wanted it so."
    assert "what you wanted" in telling.fold_chapter(document, changed).refused


def test_refused_three_times_it_is_asked_for_once_a_day_and_never_told_in_codes_words() -> None:
    document = _following()
    for _ in range(telling.TRIES):
        assert telling.chapters_wanted(_sim(document))
        document = _folded(document, _payload(document, failed="refused"))
    assert telling.chapters_wanted(_sim(document)) == []
    document, _ = _turn(document, on=2)
    assert telling.chapters_wanted(_sim(document))
    document = _folded(document, _payload(document, failed="refused"))
    assert not _open(document)["chapters"][0]["text"]
    assert "tries" not in _open(_folded(_turn(document, on=3)[0], _payload(_turn(document, on=3)[0], FIRST)))["chapters"][0]


def test_with_no_model_to_be_reached_code_tells_it_plainly() -> None:
    document = _following()
    assert _open(_folded(document, _payload(document, failed="none")))["chapters"][0]["text"]
    for _ in range(telling.UNREACHED - 1):
        document = _folded(document, _payload(document, failed="unreached"))
    assert not _open(document)["chapters"][0]["text"]
    broken = _folded(document, _payload(document, failed="refused"))  # one that answered: the count begins again
    broken, _ = _turn(broken, on=2)
    assert not _open(_folded(broken, _payload(broken, failed="unreached")))["chapters"][0]["text"]
    assert "owes Liora Fen" in _open(_folded(document, _payload(document, failed="unreached")))["chapters"][0]["text"]


def test_the_last_chapter_of_one_that_is_over_is_written_like_the_others() -> None:
    document, _ = _turn(_written(_following())[0], c.TroubleSettled(trouble_id=OWES, how="paid", day=5), on=5)
    document, _ = _turn(document, _heard(OWES, TOMAS, "over", 6, instead=(OWES,)), on=6)
    brief, story, _ = _brief(document)
    assert brief.data["CHAPTER"]["last"] and set(brief.data["ANSWERS"]) == {"where", "changed", "open", "part"}
    assert story["earlier"] and "What Orik Stonewake owed is paid." in brief.data["HAPPENED"][0]["lines"]
    draft = {"title": "Paid", "text": "Orik works where he did. What he owed Liora is paid. Nothing of it is left "
                                      "open. You knew of it, and let it be.", "concern": "", "goal": "", "turns_on": "",
             "answers": {"where": [1], "changed": [2], "open": [3], "part": [4]}}
    assert telling.unanswered(brief, draft) == []
    assert telling.unanswered(brief, {**draft, "answers": {"where": [1], "changed": [9], "open": [], "part": [True]}}
                              ) == ["changed", "open", "part"]
    told = turns.book_of(_sim(_folded(document, _payload(document, draft))))[B.OVER][-1]
    assert told["last"]["title"] == "Paid" and "earlier" not in told and "missing" not in told["last"]


def _over() -> dict:
    document, _ = _turn(_written(_following())[0], c.TroubleSettled(trouble_id=OWES, how="paid", day=5), on=5)
    return _turn(document, _heard(OWES, TOMAS, "over", 6, instead=(OWES,)), on=6)[0]


LAST = {"title": "Paid", "text": "Orik works where he did. What he owed Liora is paid. Nothing of it is left open. You "
                                 "knew of it, and let it be.", "concern": "", "goal": "", "turns_on": ""}


def test_codes_own_last_chapter_answers_from_the_whole_story_as_the_brief_does() -> None:
    brief, story, row = _brief(_over())
    text = telling.plainly(_over()["simulation_state"], story, row).text
    assert "chapters" not in story, "one that is over keeps its last alone"
    assert brief.data["ANSWERS"]["open"] == ["Nothing of it is left open."]
    assert all(line in text for lines in brief.data["ANSWERS"].values() for line in lines)


def test_a_last_chapter_that_leaves_a_question_out_is_asked_for_again_and_told_which(monkeypatch, stored) -> None:
    model = _Model({**LAST, "answers": {"where": [1], "changed": [2]}}, FINE,
                   {**LAST, "answers": {"where": [1], "changed": [2], "open": [3], "part": [4]}}, FINE)
    _ask(monkeypatch, model, _over())
    asked_again = next(one for one in model.asked[1:] if '"PREVIOUS"' in one)
    assert "it doesn't say what is still open, what the hero had to do with it" in asked_again
    assert "missing" not in stored[0]["payload"]["chapter"]


def test_one_that_never_says_everything_is_told_with_what_it_left_out_in_codes_words(monkeypatch, stored) -> None:
    lacks = {**LAST, "answers": {"where": [1], "changed": [2], "open": [3]}}
    document = _over()
    _ask(monkeypatch, _Model(lacks, FINE, lacks, FINE, lacks, FINE), document)
    assert stored[0]["payload"]["chapter"]["missing"] == ["part"]
    last = turns.book_of(_sim(_folded(document, stored[0]["payload"])))[B.OVER][-1]["last"]
    assert last["title"] == "Paid" and last["missing"] == ["part"]


# -- the job -----------------------------------------------------------------------------------------------------------

class _Model:
    """Answers each call from a list, and keeps what it was asked."""

    def __init__(self, *replies: Any) -> None:
        self.replies: Iterator[Any] = iter(replies)
        self.asked: list[str] = []

    def generate(self, prompt: str, **_: Any) -> str:
        self.asked.append(prompt)
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


@pytest.fixture
def stored(monkeypatch) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    monkeypatch.setattr(life_story_call, "_record", lambda _session, _document, _id, kind, payload, _reason:
                        rows.append({"kind": kind, "payload": json.loads(json.dumps(payload))}) or 1)
    monkeypatch.setattr("app.apps.rpg.foundation.persistence.rpg_proposal_repository.pending_proposals_of_kind",
                        lambda _session, kind: [row for row in rows if row["kind"] == kind])
    return rows


def _ask(monkeypatch, model: _Model | None, document: dict) -> dict[str, Any]:
    monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway", lambda: model)
    [(story_id, n)] = telling.chapters_wanted(_sim(document))
    return life_story_call.write_life_chapter("s", document, story_id, n, 4)


def test_a_chapter_is_written_read_beside_its_brief_and_kept_once(monkeypatch, stored) -> None:
    document, model = _following(), _Model(FIRST, FINE)
    assert _ask(monkeypatch, model, document)["proposed"] == 1
    writer, judge = model.asked
    assert "Orik Stonewake owes Liora Fen money" in writer and "Orik Stonewake owes Liora Fen money" in judge
    assert FIRST["concern"] in judge and OWES not in writer + judge
    assert _open(_folded(document, stored[0]["payload"]))["chapters"][0]["text"] == FIRST["text"]
    assert _ask(monkeypatch, _Model(), document) == {"proposed": 0, "dropped": [], "reason": "no chapter waits"}


def test_each_try_is_told_why_the_last_was_refused(monkeypatch, stored) -> None:
    found = {"problems": [{"where": "doesn't put coin by quickly", "why": "BRIEF says nothing of his savings"}]}
    model = _Model({**FIRST, "text": "Orik owes. You should pay."}, FIRST, found, FIRST, FINE)
    report = _ask(monkeypatch, model, _following())
    assert "tells the player what to do" in model.asked[1] and '"PREVIOUS"' in model.asked[1]
    assert "nothing of his savings" in model.asked[3] and report["proposed"] and "chapter" in stored[0]["payload"]


@pytest.mark.parametrize("replies, failed", [
    (None, "none"), ((RuntimeError("down"),), "unreached"), (("no",) * 3, "refused"), ((FIRST, "no") * 3, "refused"),
    ((FIRST, RuntimeError("down")), "unreached"), (("no", RuntimeError("down")), "refused")])
def test_a_try_that_came_to_nothing_is_kept_as_what_it_was(monkeypatch, stored, replies, failed) -> None:
    _ask(monkeypatch, _Model(*replies) if replies else None, _following())
    assert [row["payload"].get("failed") for row in stored] == [failed]


def test_a_committed_turn_asks_for_each_chapter_without_its_words(monkeypatch) -> None:
    from app.apps.rpg.session.jobs import game_master_job as job

    queued: list[str] = []
    monkeypatch.setattr(job, "enqueue_game_master", lambda _session, _revision, why, **_: queued.append(why))
    document = _following()
    job.queue_life_stories("s", document, 9)
    assert queued == [f"life:1:{_open(document)['id']}"]
    job.queue_life_stories("s", _written(document)[0], 10)
    assert len(queued) == 1


def test_the_job_asks_for_the_chapter_it_was_queued_for(monkeypatch) -> None:
    from app.apps.rpg.session.jobs import game_master_job as job

    asked: list[tuple[Any, ...]] = []
    document = {"session_id": "s"}
    monkeypatch.setattr("app.apps.rpg.session.persistence.session_records.load_session_from_postgres", lambda _id: document)
    monkeypatch.setattr(life_story_call, "write_life_chapter", lambda *args: asked.append(args) or {"proposed": 1})
    run = SimpleNamespace(input=job.RpgGameMasterJobInput(session_id="s", revision=7, why="life:2:life:npc:bran:3"))
    job.run_game_master_job(run)
    assert asked == [("s", document, "life:npc:bran:3", 2, 7)]
