"""The writer of a life story's chapters (docs/rpg/design/life-stories.md, section 4, *Telling it*): off the turn's path.

Code has decided what happened, what the hero knows of it and what is open; the model only tells it. A job asks for the
title and text of one chapter from the brief (``rules/life_stories/brief.py``), with the one sentence the story is about
and which of the open things it turns on. The rules hold the reply against the brief (``telling.problems``), and then a
second, small call reads the two side by side for what no rule can see: something told that the brief doesn't give.
Three tries, each told why the one before was refused. What passes is stored as a proposal, which the next turn's fold
reads again. What doesn't is a failed try, asked for again later; nobody is given code's words while a model answers.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.narration.game_master.story_call import STORY_TIMEOUT_SECONDS, _parse, _record
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.apps.rpg.rules.life_stories import telling
from app.apps.rpg.rules.life_stories.brief import Brief, brief_of, digest, ways_of
from app.apps.rpg.rules.life_stories.closing import QUESTIONS
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
TRIES = 3
MAX_TOKENS = 1200
JUDGE_TIMEOUT_SECONDS = 60.0
JUDGE_MAX_TOKENS = 1200

_CHAPTER = prompt_template(
    "rpg.game_master.life_chapter", "2",
    "You write one chapter of a true story: what has been happening in the life of PERSON, somebody in the hero's "
    "world, told to the hero as 'you'. Everything in it is given to you below, and it is all that the hero knows. You "
    "choose what to say first and how to say it; you never add to it. "
    "WHAT IS THERE. ABOUT is what the story is about. HAPPENED is what this chapter tells, with when, and means says what "
    "it is to the story. OPEN is what is still unsettled now, each by a key. "
    "SO_FAR are the chapters before this one, each as things stood when it was told: go on from them, and don't tell "
    "them again. NO_LONGER_OPEN is what they had open and is over now: never tell it as open. LAST_HEARD is what they had "
    "open and the hero has heard nothing more of: where it is told, it is told as how things stood when they last heard, "
    "never as over and never as so today. CONCERN is the one thing the "
    "story has been about. THE_HERO_BEFORE_THIS is what the hero had done before it began. GOALS and "
    "WHAT_MATTERS_TO_THEM are what PERSON cares about. WAYS are things the hero could do now and what each would cost, "
    "for you to know what is at stake: never list them or recommend one. PEOPLE says who the others are. "
    "HOW IT IS TOLD. 2 to 5 short, plain sentences, in the manner of the world. Say who, by name, and what happened, "
    "then how it stands with them now. What they care about and what is open may have nothing to do with each other: "
    "say that one bears on the other only where what is given says so, or where it can't be otherwise (somebody who "
    "wants their house paid for, and is short of coin). Otherwise tell what is open, and leave the other out or let it "
    "stand by itself: never that a search is held up, that coin was meant for something, that one debt waits on "
    "another, or that a thing pulls against another. Lead with what the "
    "most telling thing in HAPPENED means for what the story is about, as its own means has it, and say it in the words "
    "of the case, never in those of the list ('this sets it back'): what they have now that they hadn't, or what is "
    "further off. What SO_FAR has said is known: don't say again what they care about, who the "
    "others are or what trade is like in the same words, only what this chapter changes in it. Give a sum where it "
    "matters, not each time. That nobody has told the hero why is said where it is the point of the chapter, and not "
    "where SO_FAR has said the like. Say it right after the thing it is said of. Say when a thing "
    "was as its own 'when' has it: 'ended today' is when it came to its end, and it began earlier. No fine writing, no comparisons, no moral. A chapter that is not the last "
    "ends on what is open, as it stands: no question to the reader and no hint of what will come. "
    "WHAT IT NEVER DOES. It adds no event, no cause, no person, no place, no number and no detail that isn't there: "
    "not what was said, not a look on a face, not how trade has been, not who else was hurt. If something isn't given, "
    "leave it out. 'Nobody has told you' is said only of what a line says it of, and never what anybody else was or "
    "wasn't told. Being short of coin is not owing it: 'owes' only where a line has a debt. It doesn't say what PERSON or "
    "anybody else feels or plans as a fact, only what the lines say of it, or what plainly follows from "
    "their being short, owing or at odds. It gives the hero no credit and no blame but what the lines give: 'with "
    "your help' only where a line says so, 'because you' only where a line says so. It never says what the hero wanted, "
    "felt or meant, and never what they should do. Don't tell what hasn't happened, hasn't changed or isn't owed, unless a line says so. It never calls them the hero or the player. Say he or she of "
    "somebody only where the lines do; otherwise use the name, or 'they'. "
    "THE LAST CHAPTER (CHAPTER.last) is 5 to 8 sentences and ends the story. It answers four questions, in whatever "
    "order reads best, from the lines ANSWERS has for each: where PERSON ended up, held against how it was when the "
    "hero first followed it (where); what has changed (changed); what is still open (open); and what the hero had to do "
    "with it, by what they did and what came of it, good or bad, without judging it (part). Choose from the lines, and "
    "let one sentence answer two where it can. An end can be a loss: say it plainly, and that nothing came of it where "
    "nothing did. What the lines say the hero doesn't know is told as that, never as over and never as fine. answers "
    "says for each of the four, by its key, the numbers of the sentences of text that answer it, counted from 1. "
    "concern is one line, a dozen words or so, that says what the whole story is about for PERSON: something they are "
    "trying to keep, get or mend, with what stands against it, as in 'keeping faith with her crew when she can't pay "
    "them'. Not an event, and nothing that isn't given. The first chapter writes it. A later one gives it again as it is, unless what HAPPENED "
    "changed what the story is about. title is at most 8 words, plain, not one of SO_FAR's, and names nothing that isn't given. goal is the key of the "
    "one of GOALS that the story turns on, or \"\". turns_on is the key of the one thing in OPEN that the chapter turns "
    "on, or \"\". "
    "PREVIOUS, when given, is your last draft and why it was refused: mend that, and keep what was right. "
    "Reply with JSON only: {{\"title\": \"...\", \"text\": \"...\", \"concern\": \"...\", \"goal\": \"G1\", "
    "\"turns_on\": \"O1\"}}, and for the last chapter also "
    "\"answers\": {{\"where\": [1], \"changed\": [2, 3], \"open\": [4], \"part\": [5]}}. " + WORLD_DATA_RULE + "\nCONTEXT: ",
)
_JUDGE = prompt_template(
    "rpg.game_master.life_chapter_judge", "2",
    "You check a chapter of a story against the brief it was written from. The chapter speaks to the hero as 'you'. "
    "Read it a sentence at a time, with the title and the concern, and ask of each: does BRIEF give this? "
    "HAPPENED is what the chapter tells, and OPEN is what is open now. SO_FAR is how things stood when each chapter was "
    "told, and may be out of date: NO_LONGER_OPEN is over now, LAST_HEARD is how things stood when the hero last heard of "
    "them, and what HAPPENED says goes before both. "
    "A problem is: an event, a cause, a reason, a person, a tie between people, a place, a sum, a time or a detail that "
    "BRIEF doesn't give; something told as over that BRIEF says is open, or as open that is over; something told of the "
    "wrong person or at the wrong time; two sentences of the chapter that can't both be true; a tie between two things "
    "that BRIEF only gives side by side ('the search is held up until the coin is found', 'the coin was meant for the "
    "workshop', 'until the debt is paid the shortfall stays'), also when SO_FAR made it; credit or blame for the hero that BRIEF doesn't give, or more of it than it gives; what the hero "
    "wanted or felt; a feeling or a plan of somebody's told as a fact when BRIEF has nothing like it. "
    "The lines of HAPPENED hold the hero's part too: 'with your help' and 'because you turned them from it' are given "
    "where a line there says them. Before you name a problem, look for it once more in every part of BRIEF. "
    "No problem is: the same thing in other words; leaving something out; the order; tone; what plainly follows for "
    "PERSON (short of coin, they may not keep their house paid); a fact from PERSON, "
    "SO_FAR, GOALS, WAYS or ANSWERS. "
    "When BRIEF has ANSWERS, the chapter is the last and has to answer four questions for somebody who reads it by "
    "itself: where PERSON ended up (where), what has changed (changed), what is still open, or that nothing is, or that "
    "the hero doesn't know (open), and what the hero had to do with it, or that they let it be (part). unanswered are "
    "the keys of those it doesn't answer. That it answers one with less than ANSWERS has is no fault. "
    "Reply with JSON only: {{\"problems\": [{{\"where\": \"the words in the chapter\", \"why\": \"what BRIEF says, or "
    "that it says nothing of it\"}}], \"unanswered\": []}}, with empty lists when there are none. " + WORLD_DATA_RULE + "\nCONTEXT: ",
)


def judged(gateway: Any, brief: Brief, made: Mapping[str, Any]) -> tuple[str, list[str]]:
    """(why the small call refuses a chapter, "" when it finds nothing; the questions a last chapter doesn't answer). A
    reply that can't be read is a refusal too, and a call that fails is raised: no model answered."""
    chapter = {"title": made.get("title"), "text": made.get("text"), "concern": made.get("wording")}
    prompt = world_prompt(_JUDGE, {"BRIEF": brief.data, "CHAPTER": {key: text for key, text in chapter.items() if text}})
    raw = _parse(_s(gateway.generate(prompt, timeout_s=JUDGE_TIMEOUT_SECONDS,
                                     provider_options={"temperature": 0.0, "max_tokens": JUDGE_MAX_TOKENS})))
    if not isinstance(raw.get("problems"), list):
        return "it couldn't be checked", []
    why = "; ".join(f"{_s(row.get('where'))!r}: {_s(row.get('why'))}" for row in map(_d, raw["problems"])
                    if _s(row.get("why")))[:900]
    return why, [key for key in QUESTIONS if key in _l(raw.get("unanswered"))] if brief.last else []


def written(gateway: Any, simulation: Mapping[str, Any], brief: Brief) -> tuple[dict[str, Any], list[str], bool]:
    """(a chapter both the rules and the judge took, or {}; why each refused try was; whether a model answered). A last
    chapter whose only fault is an answer it leaves out is taken after the last try, with what is ``missing``: no story
    is left without its end for that."""
    previous: dict[str, Any] = {}
    refusals: list[str] = []
    spare: dict[str, Any] = {}
    for _ in range(TRIES):
        prompt = world_prompt(_CHAPTER, {**brief.data, **({"PREVIOUS": previous} if previous else {})})
        try:
            draft = _parse(_s(gateway.generate(prompt, timeout_s=STORY_TIMEOUT_SECONDS,
                                               provider_options={"temperature": 0.8, "max_tokens": MAX_TOKENS})))
            made, why = telling.read(simulation, brief, draft) if draft else ({}, "it was no JSON object")
            missing = set(telling.unanswered(brief, draft)) if draft else set()
            if not why:
                why, more = judged(gateway, brief, made)
                missing |= set(more)
        except Exception:
            logger.warning("rpg_game_master_life_story_failed", exc_info=True)
            return spare, [*refusals, "the model failed"], bool(refusals)
        lacks = [key for key in QUESTIONS if key in missing]
        attach_outcome("malformed" if not draft else "refused" if why or lacks else "accepted")
        if not why and not lacks:
            return made, refusals, True
        if not why and (not spare or len(lacks) < len(spare["missing"])):
            spare = {**made, "missing": lacks}
        unsaid = f"it doesn't say {', '.join(QUESTIONS[key] for key in lacks)}" if lacks else ""
        refusals.append("; ".join(one for one in (why, unsaid) if one))
        previous = {"draft": draft, "refused_because": refusals[-1]}
    return spare, refusals, True


def _asked_already(session_id: str, story_id: str, n: int, told: str) -> bool:
    """Whether an answer for this very chapter waits for the next turn's fold."""
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import pending_proposals_of_kind

    return any((_s(row.get("story_id")), row.get("n"), _s(row.get("digest"))) == (story_id, n, told)
               for row in (_d(_d(one).get("payload")) for one in pending_proposals_of_kind(session_id, telling.KIND)))


@model_call("gm_life_chapter")
def write_life_chapter(session_id: str, document: Mapping[str, Any], story_id: str, n: int, revision: int = 0
                       ) -> dict[str, Any]:
    """Ask for a chapter's text and store it as a ``gm_life_chapter`` proposal, or the try as failed."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway

    simulation = _d(_sections.simulation_state_of(document))
    story, row = telling.waiting(simulation, story_id, n)
    if not row or _asked_already(session_id, story_id, n, digest(row)):
        return {"proposed": 0, "dropped": [], "reason": "no chapter waits"}
    ways = ways_of(simulation, story, row)
    gateway, refusals, failed = build_app_llm_gateway(), ["no model"], "none"
    made: dict[str, Any] = {}
    if gateway is not None:
        made, refusals, answered = written(gateway, simulation, brief_of(simulation, story, row, ways))
        failed = "" if made else "refused" if answered else "unreached"
    payload = {"story_id": story_id, "n": n, "digest": digest(row), "ways": ways,
               **({"chapter": made} if made else {"failed": failed})}
    stored = _record(session_id, document, f"life:{session_id}:{story_id}:{n}:{revision}", telling.KIND, payload,
                     "a chapter of a life story" if made else f"no chapter: {refusals[-1]}")
    return {"proposed": stored, "dropped": [] if made else refusals,
            "reason": f"life:{n}:{story_id}" if made else refusals[-1]}


__all__ = ["judged", "write_life_chapter", "written"]
