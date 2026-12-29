"""An overheard conversation's lines (docs/rpg/design/ambient-talk.md, section 8): how the writer's reply is read,
the check every reply must pass (Q-441), the prompt, and the job's two claimed calls."""
from __future__ import annotations

import contextlib
import sys
from typing import Any

import pytest

from app.apps.rpg.narration import talk_lines
from app.apps.rpg.narration.talk_lines import WorldWords, check, prompt, read_reply, without_directions, world_words
from app.apps.rpg.session.jobs import talk_lines_job

A, B = "npc:liora", "npc:orik"
NAMES = {A: "Liora", B: "Orik"}
PLAN = {
    "speakers": [A, B], "lead_speaker": A, "names": NAMES, "kind": "hook", "about": "fact:toll",
    "must_say": {"speaker": A, "text": "The reeve's man doubled the bridge toll", "purpose": "learn"},
    "may_say": {A: ["The bridge is old and needs mending"], B: ["Trade has been slow this season"]},
    "gist": "Liora tells Orik the bridge toll was doubled.",
}
WORLD = WorldWords(actors=frozenset({"liora", "orik", "harrow", "brightwater"}))


def _lines(text: str) -> list[dict[str, str]]:
    return read_reply(text, PLAN)


def _check(text: str, **kwargs: Any) -> str:
    return check(PLAN, _lines(text), names=NAMES, place="the Grove", world=WORLD, **kwargs)


def test_a_reply_is_read_by_its_speaker_marks() -> None:
    lines = _lines('A: "The reeve\'s man doubled the bridge toll."\n\n**B:** Doubled? That\'s steep.\nnobody: hm')
    assert [line["speaker"] for line in lines] == [A, B, ""]
    assert lines[0]["text"] == "The reeve's man doubled the bridge toll."


@pytest.mark.parametrize(("written", "said"), [
    ("The ferry is *not* running to the mill.", "The ferry is not running to the mill."),
    ("I *never* liked it.", "I never liked it."),
    ("*Nobody* came.", "Nobody came."),
    ("It was *wolves*.", "It was wolves."),
    ("**Three** of them.", "Three of them."),
    ("*sighs* The toll again.", "The toll again."),
    ("The toll again. *leans in closer*", "The toll again."),
    ("*softly laughing* Aye.", "Aye."),
    ("*shrugs*", ""),
    ("** *sighs* Aye.", "Aye."),
    ("(laughs) Aye.", "Aye."),
    ("They came (not that I saw).", "They came (not that I saw)."),
    ("He'll come. *Unless he's dead.*", "He'll come. Unless he's dead."),
    ("Who did it? *Bandits.*", "Who did it? Bandits."),
    ("He paid (allegedly).", "He paid (allegedly)."),
    ("They lost (two men).", "They lost (two men)."),
    ("*never* liked it.", "never liked it."),
    ("*quietly* Aye.", "Aye."),
    ("*nods* yes, two.", "yes, two."),
    ("*a long sigh* Aye.", "Aye."),
    ("*without looking up* Aye.", "Aye."),
    ("Aye (shrugs).", "Aye."),
])
def test_a_stage_direction_goes_and_a_word_said_with_weight_stays(written: str, said: str) -> None:
    """The review of 2026-12-19: a starred "not" was taken out, and the line said the opposite."""
    assert without_directions(written) == said


def test_lines_that_keep_to_the_plan_pass() -> None:
    assert _check("A: The reeve's man has doubled the bridge toll.\n"
                  "B: Doubled, you say? Trade has been slow enough this season.") == ""


@pytest.mark.parametrize(("reply", "reason"), [
    ("A: The reeve's man doubled the bridge toll.", "write 2 to 6 lines"),
    ("A: The reeve's man doubled the bridge toll.\nA: The bridge is old.", "both A and B must speak"),
    ("B: Trade is slow.\nA: The reeve's man doubled the bridge toll.", "A speaks first"),
    ("A: The reeve's man doubled the bridge toll.\nC: Aye.", "every line must start with A: or B:"),
    ("A: The bridge is old.\nB: Trade has been slow.", "A never says MUST_SAY whole"),
    ("A: Did you hear?\nB: The reeve's man doubled the bridge toll.\nA: The reeve's man doubled the bridge toll.",
     "B says what A has to say before A says it"),
    ("A: The reeve's man doubled the bridge toll.\nB: The reeve's man doubled the bridge toll, and that's that.",
     "B repeats what A said as their own"),
    ("A: The reeve's man doubled the bridge toll, three times this year.\nB: Hm.", "adds a number"),
    ("A: The reeve's man doubled the bridge toll since spring.\nB: Hm.", "adds a time"),
    ("A: The reeve's man doubled the bridge toll for Harrow.\nB: Hm.", "adds someone or somewhere"),
    ("A: The reeve's man doubled the bridge toll because he steals the difference.\nB: Hm.",
     "adds a cause or a motive"),
    ("A: The reeve's man doubled the bridge toll.\nB: I'll pay it, I promise.", "a promise"),
    ("A: The reeve's man doubled the bridge toll.\nB: Doubled? From Liora, of all people, I'd not believe it. "
     "Brightwater's no better.", "adds someone or somewhere"),
])
def test_a_reply_that_strays_fails_with_its_reason(reply: str, reason: str) -> None:
    assert reason in _check(reply)


def test_b_may_repeat_what_a_said_once_a_has_said_it_as_a_s() -> None:
    assert _check("A: The reeve's man doubled the bridge toll.\n"
                  "B: So Liora says the reeve's man doubled the bridge toll.") == ""
    # ... and B's own list is B's: A may not say what only B holds.
    assert "adds" not in _check("A: The reeve's man doubled the bridge toll.\nB: Trade has been slow this season.")


def test_b_may_agree_with_what_both_hold() -> None:
    weather = "the sky is clear, and it is cold"
    plan = {**PLAN, "kind": "small_talk", "must_say": {"speaker": A, "text": weather},
            "may_say": {A: [weather], B: [weather]}}
    reply = "A: Clear sky this evening, and cold with it.\nB: Cold and clear, right enough."
    assert check(plan, read_reply(reply, plan), names=NAMES, place="the Grove", hour="evening", world=WORLD) == ""


def test_b_never_says_first_a_hook_about_the_speakers_themselves() -> None:
    plan = {**PLAN, "must_say": {"speaker": A, "text": "Orik owes Liora"}, "may_say": {A: [], B: []}}
    # the line is all but the speakers' own names: B saying it first is still A's line taken
    for reply in ("A: Did you hear?\nB: Orik owes Liora.\nA: Orik owes Liora.",
                  "A: Did you hear?\nB: Orik owes Liora, they say.\nA: Orik owes Liora."):
        assert "B says what A has to say before A says it" in check(
            plan, read_reply(reply, plan), names=NAMES, place="the Grove", hour="night", world=WORLD)


def test_a_secret_and_an_amount_fail() -> None:
    assert "secret" in _check("A: The reeve's man doubled the bridge toll.\nB: The miller poisoned the well.",
                              secrets=["The miller poisoned the well"])
    assert "price" in _check("A: The reeve's man doubled the bridge toll.\nB: Two silver for a cart now.")


def test_a_names_word_counts_only_written_as_a_name_and_idioms_claim_no_time() -> None:
    """Found by the model gate (2026-12-17): "the Open Ruin" is a place, "the door stood open" is not; "this time of
    year" and "a bed for the night" say no time."""
    world = WorldWords(actors=frozenset({"liora", "orik", "harrow", "open", "ruin"}))
    ok = ("A: The reeve's man doubled the bridge toll.\n"
          "B: Doubled? The bridge is a ruin, and the gate stands open this time of year. A bed for the night costs enough.")
    assert check(PLAN, _lines(ok), names=NAMES, place="the Grove", world=world) == ""
    named = "A: The reeve's man doubled the bridge toll.\nB: Doubled? They'll be paying it at the Open Ruin next."
    assert "adds someone or somewhere (open, ruin)" in check(PLAN, _lines(named), names=NAMES, place="the Grove",
                                                             world=world)
    assert "adds a time" in _check("A: The reeve's man doubled the bridge toll.\nB: Doubled? Since last year?")


def test_an_ordinary_word_at_a_lines_start_names_nobody() -> None:
    """Found by the model gate (2026-12-19): "Hand me that" is no place, though the world has a Hand of something."""
    world = WorldWords(actors=frozenset({"liora", "orik", "hand", "harrow"}))

    def said(line: str) -> str:
        return check(PLAN, _lines(f"A: The reeve's man doubled the bridge toll.\nB: {line}"), names=NAMES, place="the Grove",
                     world=world)

    assert said("Doubled. Hand me that rope. I'm half-asleep.") == ""
    assert "someone or somewhere (hand, harrow)" in said("Doubled. Hand Harrow would know.")
    assert "someone or somewhere (harrow)" in said("Harrow would know.")
    assert "someone or somewhere (hand)" in said("Ask the Hand about it.")


def test_a_person_called_by_an_ordinary_word_is_named_at_a_lines_start_too() -> None:
    """The review of 2026-12-19: in a world with a Grace, "Grace told the reeve" names her."""
    world = world_words({"npcs": {"npc:grace": {"name": "Grace Holloway"}, "npc:naia": {"name": "Naia of the Open Hand"}}})

    def said(line: str) -> str:
        return check(PLAN, _lines(f"A: The reeve's man doubled the bridge toll.\nB: {line}"), names=NAMES, place="the Grove",
                     world=world)

    assert "someone or somewhere (grace)" in said("Figures. Grace told the reeve to do it.")
    assert said("Figures. Hand me that rope.") == ""


def test_a_pairs_tone_is_shown_never_said() -> None:
    """A companion pair's must_say is how the two get on: the writer gets it as a TONE, and A need not say it."""
    pair = {**PLAN, "kind": "pair", "must_say": {"speaker": A, "text": "they snipe at each other", "purpose": "topic"}}
    text = prompt(pair, profiles={}, place="the Grove", hour="evening", world_voice={})
    assert '"TONE"' in text.rpartition("CONVERSATION: ")[2] and '"MUST_SAY"' not in text.rpartition("CONVERSATION: ")[2]
    sniping = "A: The bridge is old and needs mending, not that you'd notice.\nB: Trade has been slow, and so are you."
    assert check(pair, read_reply(sniping, pair), names=NAMES, place="the Grove", world=WORLD) == ""
    added = "A: The bridge is old.\nB: Trade was slow since Harrow came."
    assert "adds" in check(pair, read_reply(added, pair), names=NAMES, place="the Grove", world=WORLD)


def test_the_prompt_fences_world_text_and_carries_the_reason() -> None:
    text = prompt(PLAN, profiles={A: {"manner": "brisk"}, B: {}}, place="the Grove", hour="evening",
                  world_voice={"tone": "grim"}, reason="A speaks first")
    assert "MUST_SAY" in text and "The reeve's man doubled the bridge toll" in text
    # The reason quotes the refused lines: it comes before the fenced conversation, never after it.
    assert "A speaks first" in text
    assert text.index("Write them again, keeping to the rules.") < text.index("CONVERSATION: ")
    assert text.rstrip().endswith(prompt(PLAN, profiles={A: {"manner": "brisk"}, B: {}}, place="the Grove",
                                         hour="evening", world_voice={"tone": "grim"}).rpartition("CONVERSATION: ")[2])


@pytest.mark.parametrize(("must", "said"), [
    ("the hero won a fight against Harrow, 3 days ago", "Three days ago the hero won a fight against Harrow."),
    ("the hero won a fight against Harrow, 3 days ago", "3 days ago the hero won a fight against Harrow."),
    ("the hero won a fight against Harrow, 12 days ago", "Twelve days ago the hero won a fight against Harrow."),
])
def test_a_number_said_in_words_or_digits_is_the_same_number(must: str, said: str) -> None:
    plan = {**PLAN, "must_say": {"speaker": A, "text": must}}
    assert check(plan, read_reply(f"A: {said}\nB: Is that so?", plan), names=NAMES, place="the Grove",
                 world=WORLD) == ""
    wrong = said.replace("Three", "Four").replace("3", "4").replace("Twelve", "Eleven")
    assert "adds a number" in check(plan, read_reply(f"A: {wrong}\nB: Is that so?", plan), names=NAMES,
                                    place="the Grove", world=WORLD)


def test_the_hour_the_writer_was_told_adds_no_time() -> None:
    reply = "A: The reeve's man doubled the bridge toll.\nB: On a cold evening like this, too."
    assert _check(reply, hour="evening") == ""
    assert "adds a time" in _check(reply, hour="morning")
    tonight = "A: The reeve's man doubled the bridge toll.\nB: And on a cold night like tonight."
    assert _check(tonight, hour="night") == "" and "adds a time" in _check(tonight, hour="evening")


def test_the_writer_is_told_how_each_speaks_and_what_goes_on_between_them() -> None:
    """Q-675: the same person sounds the same in talk that matters as in small talk."""
    import random

    from app.apps.rpg.rules import chatter
    from tests.unit.rpg.test_chatter import HERE, ORIK, RHEA, _scene

    simulation, first, second = _scene(ORIK, RHEA), ORIK, RHEA
    plan = {**PLAN, "speakers": [first, second], "lead_speaker": first}
    writing = talk_lines_job._writing(simulation, plan, HERE)
    spoken = chatter.how_they_speak(simulation, first, second, [])
    assert spoken["manner"] and writing["profiles"][first]["manner"] == spoken["manner"]
    assert writing["moment"] in talk_lines.MOMENTS and writing["moment"] == talk_lines_job._writing(simulation, plan, HERE)["moment"]
    assert talk_lines.moment_of({**PLAN, "kind": "pair"}, random.Random(1)) in talk_lines.PAIR_MOMENTS
    text = prompt(plan, profiles=writing["profiles"], place="the Square", hour="evening", world_voice={}, moment=writing["moment"])
    assert writing["moment"] in text and spoken["manner"] in text


def test_the_hero_is_called_by_name_by_those_who_know_it_and_a_stranger_by_the_rest() -> None:
    from tests.unit.rpg.test_chatter import LIORA, ORIK, _scene

    simulation = _scene(LIORA, ORIK)
    simulation.setdefault("player_state", {})["name"] = "Wren Ashlock"
    plan = {**PLAN, "speakers": [LIORA, ORIK], "lead_speaker": LIORA, "kind": "the_hero",
            "must_say": {"text": "the hero won a fight against the Red Hand, yesterday"},
            "may_say": {LIORA: [], ORIK: ["the hero won a fight against the Red Hand"]}}
    simulation["dialogue"] = {}
    unknown = talk_lines_job._as_they_say(simulation, plan)
    assert unknown["must_say"]["text"].startswith("the stranger") and "hero" not in str(unknown["may_say"])
    simulation["dialogue"] = {"knows_hero_name": [LIORA, ORIK]}
    known = talk_lines_job._as_they_say(simulation, plan)
    assert known["must_say"]["text"].startswith("Wren Ashlock") and known["may_say"][ORIK][0].startswith("Wren Ashlock")


def test_a_speakers_own_saying_claims_nothing_even_where_a_place_has_its_word() -> None:
    world = WorldWords(actors=frozenset({"count", "liora", "orik"}))
    lines = _lines("A: Count it. The reeve's man doubled the bridge toll.\nB: Aye.")
    assert "someone or somewhere" in check(PLAN, lines, names=NAMES, world=world)
    sayings = talk_lines.sayings({A: {"manner": 'Short phrases, and says "Count it" before a hard fact.'}, B: {}})
    assert sayings == {A: "Count it", B: ""}
    assert check(PLAN, lines, names=NAMES, world=world, sayings=sayings) == ""


def test_a_stage_direction_is_no_part_of_a_line() -> None:
    assert [line["text"] for line in _lines("A: (sighs) The toll again.\nB: *shrugs* Aye.")] == ["The toll again.", "Aye."]


# -- the job: two claimed calls at most, only while the conversation is listed -------------------------------------


class _Rows:
    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.pruned: list[tuple[int, list[str], list[str]]] = []

    def make(self, _context, _campaign, conversation, *, revision, minute):
        self.rows.setdefault(conversation, {"calls": 0, "closed": False, "lines": None, "job": ""})

    def set_job(self, _context, _campaign, conversation, job_id):
        self.rows[conversation]["job"] = job_id

    def claim(self, _context, _campaign, conversation):
        row = self.rows.get(conversation)
        if row is None or row["closed"] or row["calls"] >= 2:
            return None
        row["calls"] += 1
        return row["calls"]

    def store(self, _context, _campaign, conversation, lines):
        row = self.rows.get(conversation)
        if row is None or row["closed"] or row["lines"] is not None:
            return False
        row["lines"] = list(lines)
        return True

    def close(self, _context, _campaign, conversation):
        row = self.rows.get(conversation)
        if row is not None and row["lines"] is None:
            row["closed"] = True

    def undone_jobs(self, _context, _campaign):
        return [row["job"] for row in self.rows.values() if not row["closed"] and row["lines"] is None and row["job"]]

    def prune(self, _context, _campaign, *, revision, listed, live_jobs):
        self.pruned.append((revision, list(listed), list(live_jobs)))


class _Work:
    def __init__(self, store: _Rows, listed: list[str]) -> None:
        self.rpg_talk_lines = store
        self.listed = listed
        self.rpg = self
        self.jobs = self

    def get_campaign(self, _context, _campaign, *, read_only=False):
        assert read_only
        open_ = {conversation: {"place": "loc:grove", "minute": 600} for conversation in self.listed}
        return {"revision": 7, "state": {"simulation_state": {"ambient_talk": {"open": open_, "heard": [], "recent": []}}}}

    def live_job_ids(self, _context, ids):
        return list(ids)

    def commit(self) -> None:
        pass


class _Model:
    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.prompts: list[str] = []

    def generate(self, text: str, **_kwargs: Any) -> str:
        self.prompts.append(text)
        return self.replies.pop(0)


@pytest.fixture
def job(monkeypatch):
    store, listed = _Rows(), ["talk:7:loc:grove"]

    @contextlib.contextmanager
    def unit():
        yield _Work(store, listed)

    monkeypatch.setattr(sys.modules["app.persistence.unit_of_work"], "unit_of_work", unit)
    monkeypatch.setattr(sys.modules["app.runtime.tenant_context"], "current_tenant", lambda: object())
    monkeypatch.setattr(talk_lines_job, "_writing", lambda simulation, plan, place: {
        "profiles": {}, "place": "the Grove", "secrets": [], "coins": (), "words": WORLD, "voice": {}})
    store.make(None, "c", "talk:7:loc:grove", revision=7, minute=600)

    def run(replies: list[str]):
        model = _Model(replies)
        monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway", lambda: model)
        request = talk_lines_job.RpgTalkLinesJobInput(session_id="c", conversation_id="talk:7:loc:grove", revision=7,
                                                     place_id="loc:grove", minute=600, plan=PLAN)
        return talk_lines_job.write_lines(request), model

    run.store, run.listed = store, listed
    return run


GOOD = "A: The reeve's man has doubled the bridge toll.\nB: Doubled? Trade has been slow enough this season."


def test_good_lines_are_stored_after_one_claimed_call(job) -> None:
    report, model = job([GOOD])
    row = job.store.rows["talk:7:loc:grove"]
    assert report == {"outcome": "written"} and row["calls"] == 1 and len(model.prompts) == 1
    assert [line["speaker"] for line in row["lines"]] == [A, B]


def test_a_refused_reply_is_asked_again_once_with_its_reason(job) -> None:
    report, model = job(["B: Trade is slow.\nA: The reeve's man doubled the bridge toll.", GOOD])
    assert report == {"outcome": "written"} and job.store.rows["talk:7:loc:grove"]["calls"] == 2
    assert "A speaks first" in model.prompts[1] and "REFUSED" not in model.prompts[0]


def test_two_refusals_spend_the_budget_and_no_third_call_is_made(job) -> None:
    bad = "B: Trade is slow.\nA: The reeve's man doubled the bridge toll."
    report, model = job([bad, bad, GOOD])
    assert report["outcome"] == "refused" and len(model.prompts) == 2
    again, model = job([GOOD])  # a retry, a duplicate worker: no claim is left
    assert again == {"outcome": "no call left"} and model.prompts == []


def test_a_conversation_no_longer_listed_makes_no_call(job) -> None:
    job.listed.clear()
    report, model = job([GOOD])
    assert report == {"outcome": "not live"} and model.prompts == []
    assert job.store.rows["talk:7:loc:grove"]["calls"] == 0


def test_a_row_never_made_makes_no_call(job) -> None:
    job.store.rows.clear()
    report, model = job([GOOD])
    assert report == {"outcome": "no call left"} and model.prompts == []


def test_the_handler_closes_a_row_left_without_lines_and_prunes(job, monkeypatch) -> None:
    bad = "B: Trade is slow.\nA: The reeve's man doubled the bridge toll."
    job([bad, bad])
    request = talk_lines_job.RpgTalkLinesJobInput(session_id="c", conversation_id="talk:7:loc:grove", revision=7,
                                                 place_id="loc:grove", minute=600, plan=PLAN)
    monkeypatch.setattr(talk_lines_job, "write_lines", lambda _request: {"outcome": "no call left"})
    run = type("Run", (), {"input": request, "attempt": 1, "final_attempt": False})()
    talk_lines_job.run_talk_lines_job(run)
    assert job.store.rows["talk:7:loc:grove"]["closed"] is True
    assert job.store.pruned == [(7, ["talk:7:loc:grove"], [])]


def test_an_error_closes_the_row_only_on_the_last_attempt(job, monkeypatch) -> None:
    from app.jobs.handlers import RetryableJobError

    def broken(_request):
        raise RuntimeError("the store went away")

    monkeypatch.setattr(talk_lines_job, "write_lines", broken)
    request = talk_lines_job.RpgTalkLinesJobInput(session_id="c", conversation_id="talk:7:loc:grove", revision=7)
    for attempt, final in ((1, False), (2, True)):
        run = type("Run", (), {"input": request, "attempt": attempt, "final_attempt": final})()
        with pytest.raises(RetryableJobError):
            talk_lines_job.run_talk_lines_job(run)
        assert job.store.rows["talk:7:loc:grove"]["closed"] is final


def test_queue_lines_makes_the_row_before_the_job_and_records_its_id(monkeypatch) -> None:
    store, order = _Rows(), []

    @contextlib.contextmanager
    def unit():
        yield _Work(store, [])

    class _Jobs:
        def create_job_once(self, request, *, idempotency_key):
            order.append(("job", idempotency_key, "talk:7:loc:grove" in store.rows))
            return type("Job", (), {"id": "job-1"})()

    monkeypatch.setattr(sys.modules["app.persistence.unit_of_work"], "unit_of_work", unit)
    monkeypatch.setattr(sys.modules["app.runtime.tenant_context"], "current_tenant", lambda: object())
    result = {"turn_pipeline": {"changes": [
        {"type": "conversation_heard", "conversation_id": "talk:7:loc:grove", "place_id": "loc:grove", "minute": 600,
         "plan": PLAN}, {"type": "location_changed"}]}}
    assert talk_lines_job.queue_lines("camp-1", result, 7, job_store=_Jobs()) == ["talk:7:loc:grove"]
    assert order == [("job", "rpg.talk_lines:camp-1:talk:7:loc:grove", True)]
    assert store.rows["talk:7:loc:grove"]["job"] == "job-1"


def test_talk_lines_constants_match_the_plan() -> None:
    assert (talk_lines.MIN_LINES, talk_lines.MAX_LINES) == (2, 6)
    assert talk_lines_job.MAX_ATTEMPTS == 2 and talk_lines_job.PRIORITY == 3


def test_a_shortened_turn_reply_never_drops_the_strip_silently() -> None:
    from app.apps.rpg.narration.presentation.turn_response_budget import enforce_turn_response_budget

    strip = {"shown": True, "threads": [{"id": "talk:7:loc:grove", "gist": "Liora tells Orik.", "state": "written",
                                         "lines": [{"speaker": A, "text": "x" * 400}]}]}
    payload = {"ok": True, "contract_version": "rpg_turn_response_v2", "session_id": "c",
               "visible_response": {"plain_text": "y" * 1000}, "around_you": strip, "huge": "z" * 60_000}
    compacted = enforce_turn_response_budget(payload, max_bytes=8_000)
    kept = compacted["around_you"]
    assert kept["lines_dropped"] is True and kept["threads"][0]["id"] == "talk:7:loc:grove"
    assert "lines" not in kept["threads"][0]  # the rail reads them by id
    tiny = enforce_turn_response_budget(payload, max_bytes=2_400)
    assert tiny["around_you"] == {"dropped": True}  # the rail re-reads the session


def test_the_also_line_is_read_apart_and_checked_against_its_speaker() -> None:
    from app.apps.rpg.narration.talk_lines import check_also
    from app.apps.rpg.session.turn.dialogue import _also_split, _remembers_split, _replies_split

    raw = ('She sets down the cup. "It stopped in spring."\nOFFERS: {"offers": []}\nREMEMBERS: {"memories": []}\n'
           'ALSO: "So Liora says. I never use it."\nREPLIES: {"replies": ["Why?"]}')
    rest, replies = _replies_split(raw)
    rest, also = _also_split(rest)
    rest, memories = _remembers_split(rest)
    assert also == "So Liora says. I never use it." and replies == ["Why?"] and memories == []
    assert "ALSO" not in rest and "So Liora says" not in rest  # never in the addressee's scene
    heard = [{"said_by": "Liora", "text": "The ferry stopped running last spring."}]
    assert check_also(also, own=["I never use the ferry"], heard=heard, names=["Orik", "Liora"]) == ""
    assert "a time" in check_also("It stopped in winter.", own=[], heard=heard, names=["Orik"])
    assert "offer" in check_also("There's work for you, if you want it.", own=[], heard=heard, names=["Orik"])
    assert check_also("", own=[], heard=heard, names=[]) == "no line"
    # where they stand and the hour the scene is at add nothing
    assert check_also("Cold in the Grove this evening.", own=[], heard=heard, names=["Orik"], place="the Grove",
                      hour="evening") == ""


def test_an_also_line_is_read_only_where_a_conversation_was_joined(monkeypatch) -> None:
    from app.apps.rpg.rules.dialogue.plan import DialoguePlan
    from app.apps.rpg.session.turn import dialogue

    raw = 'She nods. "The ferry stopped."\nALSO: "So she says."'
    plain = DialoguePlan(speaker_id=A, speaker_name="Liora")
    joined = DialoguePlan(speaker_id=A, speaker_name="Liora", joining={"conversation_id": "talk:1:loc:grove"})
    monkeypatch.setattr(dialogue, "_fault", lambda *args, **kwargs: ("", ()))
    assert dialogue._answer(plain, {}, "the ferry?", raw).also == ""
    assert dialogue._answer(joined, {}, "the ferry?", raw).also == "So she says."


def test_the_added_line_is_voiced_as_its_own_speaker() -> None:
    from app.apps.rpg.narration.narrative_engine.projections import scene_visible_response, with_also

    npc = {"speaker": "Liora", "speaker_id": A, "line": "It stopped.",
           "also": {"speaker_id": B, "speaker": "Orik", "line": "So she says."}}
    scene, quotes = with_also('She nods. "It stopped."', npc)
    assert scene.endswith('Orik adds, "So she says."')
    assert [(quote["speaker_id"], scene[quote["start"]:quote["end"]]) for quote in quotes] == [
        (A, '"It stopped."'), (B, '"So she says."')]
    shown = scene_visible_response('She nods. "It stopped."', npc)
    assert [message["speaker_id"] for message in shown["messages"]] == [A, B]
    assert [span["speaker_id"] for span in shown["voices"]["narration"]] == [A, B]


def test_an_also_line_that_only_says_the_speaker_stays_quiet_is_no_line() -> None:
    """Joining gate, 2026-12-17: the line writer wrote "ALSO: alone" (the prompt's words for staying quiet) and it was
    shown as the other speaker's line. Unquoted, a stay-quiet word or a single word is no line; a quoted one is."""
    from app.apps.rpg.session.turn.dialogue import _also_split

    for quiet in ("ALSO: alone", "ALSO: Alone.", "ALSO: (silent)", "ALSO: nothing", "ALSO:", "ALSO: they stay quiet"):
        rest, also = _also_split(f'"It stopped in spring."\n{quiet}')  # REPLIES is split off first
        assert also == "" and "ALSO" not in rest, quiet
    assert _also_split('"Aye."\nALSO: "Aye."')[1] == "Aye."  # quoted, it is said
    assert _also_split('"Aye."\nALSO: So Liora says, anyway.')[1] == "So Liora says, anyway."  # unquoted words still count


def test_nobody_calls_themselves_by_name() -> None:
    """Measured 2026-12-21: 4 of 45 conversations had the first speaker hail themselves, the writer having lost who A
    is. The name is dropped where the line opens with it, since the line was meant for the other, else it is refused."""
    toll = "The reeve's man doubled the bridge toll."
    hailed = f"A: Liora, you look tired. {toll}\nB: Doubled?"
    assert _lines(hailed)[0]["text"].startswith("You look tired.") and _check(hailed) == ""
    assert _check(f"A: Liora's got that look again. {toll}\nB: Doubled?") == (
        "line 1: Liora is the one saying it, so it is I and my, never Liora")
    assert _check(f"A: Orik, you look tired. {toll}\nB: Doubled, Liora?") == ""  # each calls the other
    plan = {**PLAN, "must_say": {"speaker": A, "text": "Liora owes Orik"}, "may_say": {A: [], B: []}}
    assert check(plan, read_reply("A: Liora owes Orik, they say.\nB: So I hear.", plan), names=NAMES,
                 world=WORLD) == ""  # what they were given to say has their name in it
