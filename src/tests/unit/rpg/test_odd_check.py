"""A deep quest's scene is read once more before it is shown (deep-quests.md, section 6, item 4; Q-848)."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from app.apps.rpg.foundation import llm_app_gateway
from app.apps.rpg.narration import odd_check
from app.apps.rpg.narration.narration_drafts import narration_draft_active, narration_draft_context
from app.apps.rpg.narration.narrative_engine import (
    DeterministicBeatPlanner,
    NarrativeBlock,
    PresentationProfile,
    TurnPresentationRequest,
    WriterResult,
    write_validate_repair,
)
from app.apps.rpg.narration.narrative_engine.idempotent_service import _PRESENTATION_CONTEXT
from app.apps.rpg.narration.odd_check import odd_things, without
from app.apps.rpg.rules.dialogue.plan import DialoguePlan, plan_changes, without_untold
from app.apps.rpg.rules.quest import telling
from app.apps.rpg.session.turn import dialogue
from tests.support.narrative_evidence_fixtures import bran_fixture_evidence

SCRATCH = "A fresh scratch runs across the door."


# --- the reader ---------------------------------------------------------------------------------------------------

def _gateway(monkeypatch, answer):
    prompts: list[str] = []

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            prompts.append(prompt)
            if isinstance(answer, Exception):
                raise answer
            return answer

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    return prompts


def test_only_words_the_scene_holds_are_odd(monkeypatch) -> None:
    prompts = _gateway(monkeypatch, 'Here: {"odd": ["a fresh  scratch runs across", "a bloody knife", "", 3]}')
    assert odd_things(f"Rain falls. {SCRATCH}", {"beats": ["the door"]}, "look") == ("a fresh  scratch runs across",)
    assert SCRATCH in prompts[0] and "the door" in prompts[0] and "look" in prompts[0]


@pytest.mark.parametrize("answer", ["", "{}", '{"odd": "x"}', "{broken", "[]", RuntimeError("down"), TimeoutError()])
def test_a_reader_who_gives_no_list_leaves_the_scene_as_written(monkeypatch, answer) -> None:
    _gateway(monkeypatch, answer)
    assert odd_things(SCRATCH, {}, "") == ()


def test_nobody_to_ask_leaves_the_scene_as_written(monkeypatch) -> None:
    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: None)
    assert odd_things(SCRATCH, {}, "") == ()


# --- leaving a sentence out ---------------------------------------------------------------------------------------

@pytest.mark.parametrize(("text", "quote", "left"), [
    (f"Rain falls. {SCRATCH} You wait.", "fresh scratch", "Rain falls. You wait."),
    ("Rain falls.", "a scratch", "Rain falls."),
    (SCRATCH, "a fresh scratch", ""),
    ("Mr. Lomax hides a key. He smiles.", "hides a key", "He smiles."),
    ('"Wait!" he says, hiding a key. He smiles.', "hiding a key", "He smiles."),
    ("Rain falls.\n\nA key is gone.\n\nYou wait.", "key is gone", "Rain falls.\n\nYou wait."),
    ("Rain falls. A key is gone.\n\nYou wait.", "key is gone", "Rain falls.\n\nYou wait."),
    ("A cat, black as coal, sits by a broken lock. It purrs.", "a cat ... a broken lock", "It purrs."),
    # Somebody's words stay quoted, whichever sentence of them goes.
    ('Juno shrugs. "Somebody was here. I sell bolts. Ask Mara." She turns.', "somebody was here",
     'Juno shrugs. "I sell bolts. Ask Mara." She turns.'),
    ('Juno shrugs. "I sell bolts. Somebody was here. Ask Mara." She turns.', "somebody was here",
     'Juno shrugs. "I sell bolts. Ask Mara." She turns.'),
    ('Juno shrugs. "I sell bolts. Somebody was here." She turns.', "somebody was here",
     'Juno shrugs. "I sell bolts." She turns.'),
    ('Juno shrugs. "Somebody was here." She turns.', "somebody was here", "Juno shrugs. She turns."),
    ('Juno shrugs. "Somebody was here. He ran." She turns.', "somebody was here. he ran", "Juno shrugs. She turns."),
    ("Juno shrugs. “Somebody was here. I sell bolts.” She turns.", "somebody was here",
     "Juno shrugs. “I sell bolts.” She turns."),
    ("Juno shrugs. “I sell bolts. Somebody was here.” She turns.", "somebody was here",
     "Juno shrugs. “I sell bolts.” She turns."),
])
def test_the_sentence_that_tells_it_goes_and_the_rest_stands(text, quote, left) -> None:
    assert without(text, (quote,)) == left


HALTING = 'Dell rubs his neck. "I worked that shift. I... I heard somebody in the cab. Ask Wil, I say." The crane creaks.'


@pytest.mark.parametrize(("text", "quote", "left"), [
    (HALTING, "I... I heard somebody in the cab.", 'Dell rubs his neck. "I worked that shift. Ask Wil, I say." The crane creaks.'),
    (HALTING, "I heard ... in the cab", 'Dell rubs his neck. "I worked that shift. I... Ask Wil, I say." The crane creaks.'),
    ("The rain falls. The glove is dry.", "The ... bloodied glove", "The rain falls. The glove is dry."),
    ("A lock hangs broken. A cat sits.", "a cat ... broken", "A lock hangs broken. A cat sits."),
])
def test_a_quote_that_leaves_words_out_takes_only_the_sentence_it_means(text, quote, left) -> None:
    assert without(text, (quote,)) == left


def test_two_pieces_of_speech_keep_their_own_marks() -> None:
    text = '"No. Somebody was here." She turns. "Go on. He ran. Leave me."'
    assert without(text, ("somebody was here", "he ran")) == '"No." She turns. "Go on. Leave me."'


# --- the narrator -------------------------------------------------------------------------------------------------

def _setup(**metadata):
    request = TurnPresentationRequest(
        request_id="request:odd", turn_id="turn:odd", campaign_id="campaign:odd", player_input="How is the road?",
        actor_ids=("npc:bran",), target_actor_id="npc:bran", presentation_profile=PresentationProfile.FAST,
        metadata={"response_mode": "dialogue", "read_for_odd": True, **metadata})
    evidence = bran_fixture_evidence()
    return request, DeterministicBeatPlanner().plan(request, evidence), evidence


class _Writer:
    """Tells ``extra`` in the last beat of each try, the last entry again after that."""

    def __init__(self, *extra: str) -> None:
        self.extra, self.requests, self.drafts = list(extra), [], []

    def write(self, request, plan, evidence) -> WriterResult:
        extra = self.extra[min(len(self.requests), len(self.extra) - 1)]
        self.requests.append(request)
        self.drafts.append(narration_draft_active())
        blocks = []
        for index, beat in enumerate(plan.beats):
            text = "Bran pauses." if index else "Bran looks up."
            text = f"Bran waits {index} breaths." if index > 1 else text
            blocks.append(NarrativeBlock(
                block_id=f"block:{beat.beat_id}", beat_id=beat.beat_id, sequence=beat.sequence, kind=beat.kind,
                purpose=beat.purpose, text=f"{text} {extra}".strip() if index == 0 else text, speaker_id=beat.speaker_id,
                evidence_refs=beat.evidence_refs, claim_refs=beat.required_claim_refs))
        return WriterResult(blocks=tuple(blocks), source="structured_provider")


def _reads(monkeypatch, *named: str) -> list[tuple[str, dict, str]]:
    read: list[tuple[str, dict, str]] = []

    def odd(text, given, typed):
        read.append((text, dict(given), typed))
        return tuple(name for name in named if name in text)

    monkeypatch.setattr(odd_check, "odd_things", odd)
    return read


def _text(result) -> str:
    return " ".join(block.text for block in result.writer_result.blocks)


def test_a_scene_with_nothing_odd_is_shown_as_written_and_drafts_nothing(monkeypatch) -> None:
    request, plan, evidence = _setup()
    read, writer = _reads(monkeypatch), _Writer("")
    with narration_draft_context("session:odd", "submit:odd"):
        result = write_validate_repair(request, plan, evidence, writer=writer)
        assert narration_draft_active()
    assert "Bran looks up." in _text(result) and len(writer.requests) == len(read) == 1 and writer.drafts == [False]
    assert read[0][2] == "How is the road?"
    assert not {"forbidden_rules", "player_input", "revision_feedback"} & set(read[0][1]) and read[0][1]["beats"]


def test_an_odd_scene_is_written_once_more_told_what_was_odd(monkeypatch) -> None:
    request, plan, evidence = _setup()
    read, writer = _reads(monkeypatch, "A latch hangs loose."), _Writer("A latch hangs loose.", "")
    result = write_validate_repair(request, plan, evidence, writer=writer)
    assert "latch" not in _text(result) and len(writer.requests) == len(read) == 2
    told = json.dumps(writer.requests[1].metadata["narrative_revision_feedback"])
    assert "A latch hangs loose." in told and "odd_thing_told" in told
    assert "latch" not in json.dumps(read[1][1], default=str)  # what was odd never counts as given


def test_what_is_odd_twice_is_left_out(monkeypatch) -> None:
    request, plan, evidence = _setup()
    _reads(monkeypatch, "A latch hangs loose."), (writer := _Writer("A latch hangs loose."))
    result = write_validate_repair(request, plan, evidence, writer=writer)
    assert "latch" not in _text(result) and "Bran looks up." in _text(result) and len(writer.requests) == 2
    assert result.writer_result.source == "structured_provider" and not result.fallback_used
    assert "odd_thing_left_out" in result.validation.repair_history


def test_a_scene_with_nothing_left_falls_back_to_the_rules_own_words(monkeypatch) -> None:
    request, plan, evidence = _setup()
    _reads(monkeypatch, "Bran looks up.")
    result = write_validate_repair(request, plan, evidence, writer=_Writer(""))
    assert "Bran looks up." not in _text(result) and _text(result) and result.fallback_used


def test_a_scene_of_no_deep_quest_is_not_read(monkeypatch) -> None:
    request, plan, evidence = _setup(read_for_odd=False)
    read, writer = _reads(monkeypatch, "A latch hangs loose."), _Writer("A latch hangs loose.")
    with narration_draft_context("session:odd", "submit:odd"):
        write_validate_repair(request, plan, evidence, writer=writer)
    assert not read and all(writer.drafts)


def test_a_scene_is_read_whatever_talk_it_is_told_with(monkeypatch) -> None:
    """Every scene of the game's carries a dialogue context: it is no sign of an answer already read."""
    request, plan, evidence = _setup(dialogue_quality_context={"mode": "general", "speaker_ids": []})
    read = _reads(monkeypatch)
    write_validate_repair(request, plan, evidence, writer=_Writer(""))
    assert len(read) == 1


def test_a_little_over_the_budget_is_no_fault(monkeypatch) -> None:
    request, plan, evidence = _setup(read_for_odd=False)
    most = plan.word_budget[1]
    writer = _Writer(" ".join(f"Rain{at} falls." for at in range(most // 2)))
    result = write_validate_repair(request, plan, evidence, writer=writer)
    assert most < len(_text(result).split()) <= most * 1.25 and len(writer.requests) == 1


def test_a_scene_far_too_long_is_written_once_more_and_then_shown(monkeypatch) -> None:
    """What would stand in for it is the rules' own words, dice and all."""
    request, plan, evidence = _setup(read_for_odd=False)
    most = plan.word_budget[1]
    writer = _Writer(" ".join(f"Rain{at} falls." for at in range(most)))
    result = write_validate_repair(request, plan, evidence, writer=writer)
    assert len(writer.requests) == 2 and not result.fallback_used and len(_text(result).split()) > most
    told = json.dumps(writer.requests[1].metadata["narrative_revision_feedback"])
    assert f"at most {most} are wanted" in told


class _FailsTheSecondTime(_Writer):
    def write(self, request, plan, evidence) -> WriterResult:
        if self.requests:
            self.requests.append(request)
            raise TimeoutError
        return super().write(request, plan, evidence)


def test_a_scene_only_too_long_stands_when_its_second_writing_fails(monkeypatch) -> None:
    request, plan, evidence = _setup()
    read = _reads(monkeypatch, "Rain3 falls.")
    writer = _FailsTheSecondTime(" ".join(f"Rain{at} falls." for at in range(plan.word_budget[1])))
    result = write_validate_repair(request, plan, evidence, writer=writer)
    assert not result.fallback_used and "Rain2 falls." in _text(result) and "Rain3 falls." not in _text(result)
    assert len(read) == 1 and len(writer.requests) == 2, "read all the same, and never written a third time"


def test_the_first_writing_is_cut_when_the_second_has_nothing_left(monkeypatch) -> None:
    request, plan, evidence = _setup()
    names = ["A latch hangs loose."]
    monkeypatch.setattr(odd_check, "odd_things", lambda text, *_: (
        ("A latch hangs loose.",) if "latch" in text else tuple(part for part in ("Bran looks up. A stain spreads.",) if part in text)))
    result = write_validate_repair(request, plan, evidence, writer=_Writer(*names, "A stain spreads."))
    assert not result.fallback_used and "Bran looks up." in _text(result)
    assert not {"latch", "stain"} & set(_text(result).replace(".", "").split())


def test_the_flag_is_no_part_of_a_requests_identity() -> None:
    assert "read_for_odd" in _PRESENTATION_CONTEXT


# --- a person's answer --------------------------------------------------------------------------------------------

def _answers(monkeypatch, *answers: str) -> list[dict]:
    asked: list[dict] = []

    def write(_plan, _scene, _text, *, again="", offered=(), **_kwargs):
        asked.append({"again": again, "offered": offered, "draft": narration_draft_active()})
        return answers[len(asked) - 1] if len(asked) <= len(answers) else None

    monkeypatch.setattr(dialogue, "_write_line", write)
    return asked


PLAN = DialoguePlan(speaker_id="npc:juno", speaker_name="Juno Vale")
ODD_LINE = 'Juno shrugs. "I sell bolts. Somebody was here last night." She turns.'


def test_an_odd_answer_is_asked_for_again_told_what_was_odd(monkeypatch) -> None:
    read = _reads(monkeypatch, "Somebody was here last night.")
    asked = _answers(monkeypatch, 'Juno shrugs. "I only sell bolts."')
    shown = dialogue._answer(PLAN, {"place": "the yard"}, "who was here?", ODD_LINE, {"looked_into": {"odd": ["x"]}})
    assert shown.words == "I only sell bolts." and len(read) == 2
    assert asked == [{"again": "odd", "offered": ("Somebody was here last night.",), "draft": False}]
    assert read[0][1]["looked_into"] == {"odd": ["x"]} and read[0][1]["place"] == "the yard"


@pytest.mark.parametrize("second", [ODD_LINE, None, ""])
def test_an_answer_odd_twice_is_shown_without_it(monkeypatch, second) -> None:
    _reads(monkeypatch, "Somebody was here last night.")
    _answers(monkeypatch, *([] if second is None else [second]))
    shown = dialogue._answer(PLAN, {}, "who was here?", ODD_LINE, {"looked_into": {}})
    assert shown.shown and shown.words == "I sell bolts." and shown.scene == 'Juno shrugs. "I sell bolts." She turns.'
    assert shown.replies == ()


CLUE = "Nobody was up four last night. We had the picket right under it till dawn, and Lomax was on it with us."
TELLS = DialoguePlan(speaker_id="npc:wil", speaker_name="Wil Tarrow", reveals=(CLUE,), revealed_ids=("clue:picket",),
                     revealed_texts=(CLUE,))
DENIES = 'Wil shrugs. "I was asleep before the bell, so I don\'t know."'
OWNS = 'Wil looks up. "All right. We held the picket till dawn, right under the crane, and nobody went up."'


def test_what_they_have_to_tell_is_asked_for_when_the_answer_leaves_it_out(monkeypatch) -> None:
    asked = _answers(monkeypatch, OWNS)
    assert dialogue._answer(TELLS, {}, "who was up there?", DENIES).words.startswith("All right.")
    assert [row["again"] for row in asked] == ["reveal"]
    assert without_untold(TELLS, OWNS) is TELLS


def test_what_is_never_said_is_not_told(monkeypatch) -> None:
    _answers(monkeypatch, DENIES)
    shown = dialogue._answer(TELLS, {}, "who was up there?", DENIES)
    assert shown.shown and shown.words.startswith("I was asleep")
    left = without_untold(TELLS, shown.words)
    assert not left.reveals and not left.revealed_ids and not plan_changes(left)
    paid = replace(TELLS, granted=("the picket",))  # what an ask met bought is theirs, however it was put
    assert without_untold(paid, shown.words) is paid


def test_an_answer_that_was_only_odd_is_not_shown(monkeypatch) -> None:
    _reads(monkeypatch, "Somebody was here last night.")
    _answers(monkeypatch, 'Juno nods. "Somebody was here last night."')
    assert not dialogue._answer(PLAN, {}, "who?", 'Juno nods. "Somebody was here last night."', {"looked_into": {}}).shown


def test_the_other_speakers_word_goes_when_it_is_odd_and_the_answer_stands(monkeypatch) -> None:
    plan = DialoguePlan(speaker_id="npc:juno", speaker_name="Juno Vale", joining={"also": {"speaker": "Dell"}})
    _reads(monkeypatch, "That lock looks forced.")
    asked = _answers(monkeypatch)
    shown = dialogue._answer(plan, {}, "who?", 'Juno nods. "I sell bolts."\nALSO: That lock looks forced.', {"looked_into": {}})
    assert shown.shown and shown.words == "I sell bolts." and shown.also == "" and not asked


def test_an_answer_is_never_cut_of_what_the_turn_records_as_told(monkeypatch) -> None:
    """The plan's own line then tells it."""
    plan = DialoguePlan(speaker_id="npc:juno", speaker_name="Juno Vale", reveals=("Tarrow slept in the crane cab.",))
    told = 'Juno nods. "Tarrow slept up in that crane cab. I sell bolts."'
    _reads(monkeypatch, "Tarrow slept up in that crane cab.")
    _answers(monkeypatch, told)
    assert not dialogue._answer(plan, {}, "who?", told, {"looked_into": {}}).shown


def test_an_answer_outside_a_deep_quests_scenes_is_not_read(monkeypatch) -> None:
    read = _reads(monkeypatch, "Somebody was here last night.")
    asked = _answers(monkeypatch)
    assert dialogue._answer(PLAN, {}, "who?", ODD_LINE).words == "I sell bolts. Somebody was here last night."
    assert not read and not asked


# --- which scenes -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("questions", "odd", "spots", "read"), [
    (["q"], [], False, True), ([], ["mark"], True, True), ([], ["mark"], False, False), ([], [], True, False)])
def test_the_scenes_of_a_deep_quest_are_read(monkeypatch, questions, odd, spots, read) -> None:
    monkeypatch.setattr(telling, "questions", lambda _simulation: questions)
    monkeypatch.setattr(telling, "odd", lambda _simulation: odd)
    monkeypatch.setattr(telling.spots, "keeps_spots", lambda *_args: spots)
    assert telling.read_before_shown({}) is read


def test_the_scene_that_closes_the_last_question_is_read(monkeypatch) -> None:
    monkeypatch.setattr(telling, "questions", lambda _simulation: [])
    monkeypatch.setattr(telling, "odd", lambda _simulation: ["mark"])
    monkeypatch.setattr(telling.spots, "keeps_spots", lambda *_args: False)
    assert telling.read_before_shown({}, ["layer_settled"]) and not telling.read_before_shown({}, ["time_passed"])
