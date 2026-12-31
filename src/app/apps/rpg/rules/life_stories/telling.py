"""A chapter's text, once it has been written (docs/rpg/design/life-stories.md, section 4, *Telling it*). Pure.

``chapters_wanted`` are the chapters whose text is to be asked for. ``read`` makes a chapter of what the model
answered, and ``problems`` holds it against its brief, as the narrator's claims are held against the turn: nobody and
no number the brief doesn't have, no credit and no blame the record doesn't give, nothing the hero is said to have
wanted, no order to the player and no secret. What only a reader can see, a second call is asked
(``narration/game_master/life_story_call.py``). ``fold_chapter`` holds it against the campaign as it is by then.

Code's own words are used only when no model can be reached. A text that is refused is asked for again.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.foundation.state.changes import LifeStoryTold
from app.apps.rpg.foundation.state.proposals import Folded, refused
from app.apps.rpg.rules.life_stories import part, plain
from app.apps.rpg.rules.life_stories.brief import Brief, brief_of, digest
from app.apps.rpg.rules.life_stories.closing import QUESTIONS
from app.apps.rpg.rules.secrets import names_a_secret

KIND = "gm_life_chapter"
TRIES = 3  # refused as often as this, it is asked for once a day
UNREACHED = 3  # no model answered as often as this in a row: it is told in code's words
TITLE_WORDS, CONCERN_MOST = 8, 140
ROOM = {False: (2, 6, 700), True: (4, 9, 1000)}  # sentences from and to, and characters: the last chapter has more

_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
_BREAK = re.compile(r"(?<=[.!?])[\"'”’)]*\s+")
_STARTS = ".!?:\"“‘(\n—–"
_UNITS = {word: at for at, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen".split())}
_TENS = {word: at * 10 for at, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
_NUMBERS = {**_UNITS, **_TENS, "dozen": 12, "hundred": 100, "thousand": 1000}
_COMMON = frozenset("the old young big little brother sister father mother captain doctor lord lady master sergeant "
                    "uncle aunt saint sir madam".split())
_WANTED = re.compile(r"\byou(?:'d|'ve| had| have| only| never| always| just)* (?:want(?:ed)?|hoped?|meant?|intend(?:ed)?|"
                     r"tried|felt|feel|thought|wish(?:ed)?|believed?|decided?|chose|choose|planned|regret(?:ted)?)\b", re.I)
_ORDER = re.compile(r"\byou (?:must|should|need to|have to|ought|had better)\b", re.I)
_BECAUSE = re.compile(r"\b(?:because (?:of )?you|(?:thanks|owing|due) to you|your doing|your fault|you caused)", re.I)
_HELPED = re.compile(r"(?<!without )(?:\bwith your help|\byour help|\byou(?: have| had|'ve)? helped)\b", re.I)
_SPITE = re.compile(r"\b(?:in spite of (?:you|what you)|despite (?:you|what you)|you(?: have| had|'ve)? stood against)", re.I)
_OTHERS_TOLD = re.compile(r"\b(?:nobody|no one|no-one|none) (?:has |had |have )?(?:ever |yet )?told (?!you\b)", re.I)
_UNTOLD = re.compile(r"\b(?:nobody|no one|no-one) (?:has |had |have )?(?:ever |yet )?(?:told|said)\b", re.I)
_UNKNOWN = re.compile(r"\bnobody has told you\b|\byou don't know\b", re.I)
_EPITHET = re.compile(r"\b(?:of|the)\b", re.I)
_DAYS_AGO = re.compile(r"\b([\w-]+) days? (?:ago|before|earlier|since)\b", re.I)
_OUTSIDE = re.compile(r"\bthe (?:hero|player|reader|story|chapter|brief)\b", re.I)


# -- which are to be written -------------------------------------------------------------------------------------------

def _rows(story: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(story.get("chapters")) or [_d(story.get("last"))] if _d(row)]


def _due(row: Mapping[str, Any], day: int) -> bool:
    return not _s(row.get("text")) and (int(row.get("tries") or 0) < TRIES or int(row.get("tried_day") or 0) != day)


def chapters_wanted(simulation: Mapping[str, Any]) -> list[tuple[str, int]]:
    """(story id, chapter) of the first chapter of each story that has no text and may be asked for today."""
    book, day = B.part_of(_sections.life_stories_of(simulation)), K.today(simulation)
    out = []
    for story in [*B.stories(book), *book[B.OVER]]:
        row = next((row for row in _rows(story) if _due(row, day)), None)
        if row:
            out.append((_s(story.get("id")), int(row.get("n") or 0)))
    return out


def waiting(simulation: Mapping[str, Any], story_id: str, n: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """(the story, the chapter) where the chapter has no text yet; ({}, {}) otherwise."""
    book = B.part_of(_sections.life_stories_of(simulation))
    kept: list[Mapping[str, Any]] = [*B.stories(book), *book[B.OVER]]
    story = next((row for row in kept if _s(row.get("id")) == story_id), {})
    row = next((row for row in _rows(story) if row.get("n") == n and not _s(row.get("text"))), {})
    return (dict(story), row) if row else ({}, {})


# -- what was written, held against its brief --------------------------------------------------------------------------

def _tokens(text: str) -> list[str]:
    return [re.sub(r"['’]s?$", "", word).casefold() for word in _WORD.findall(text)]


def _numbers(text: str) -> set[int]:
    """The numbers in it, in digits or words ("twenty-five" is one of them)."""
    found = {int(digits) for digits in re.findall(r"\d+", text)}
    run: list[int] = []
    for word in [*re.findall(r"[a-z]+|[^a-z\s-]", text.casefold()), ""]:
        if word in _NUMBERS:
            value = _NUMBERS[word]
            if run and value >= 100:
                run[-1] *= value
            elif run and run[-1] % 10 == 0 and run[-1] >= 20 and value < 10:
                run[-1] += value
            else:
                run.append(value)
        else:
            found |= set(run)
            run = []
    return found


def _capitals(text: str) -> list[str]:
    """The words written with a capital that don't begin a sentence: names, as a rule."""
    out = []
    for match in _WORD.finditer(text):
        before = text[:match.start()].rstrip(" ")
        if match.group()[0].isupper() and before and before[-1] not in _STARTS:
            out.append(re.sub(r"['’]s?$", "", match.group()))
    return [word for word in out if word.casefold() not in ("i", "you", "your")]


def _strangers(simulation: Mapping[str, Any], text: str, known: set[str]) -> list[str]:
    """People and places of the world the text names and the brief doesn't. An epithet names nobody by itself: a title
    may have an open hand in it, in a world with a Naia of the Open Hand."""
    words = set(re.findall(r"[^\W\d_]+", text))
    out = []
    for row in K.people(simulation).values():
        name = _s(_d(row).get("name"))
        parts = [one for one in re.findall(r"[^\W\d_]+", _EPITHET.split(name)[0]) if len(one) > 2 and one.casefold() not in _COMMON]
        whole = name in text and not {one.casefold() for one in _tokens(name)} <= known
        if name and whole or any(one in words and one[0].isupper() and one.casefold() not in known for one in parts):
            out.append(name)
    for row in _d(_d(_sections.world_model_of(simulation)).get("locations")).values():
        name = _s(_d(row).get("name"))
        if len(name) > 3 and name in text and not {one.casefold() for one in _tokens(name)} <= known:
            out.append(name)
    return out


def _secret(brief: Brief, pieces: Iterable[str]) -> bool:
    """Whether a sentence of it tells a secret that no line of the brief comes near by itself."""
    told = [piece for piece in pieces if piece and names_a_secret(piece, brief.secrets)]
    if not told:
        return False
    words = brief.lines()
    held = [secret for secret in brief.secrets if not any(names_a_secret(line, [secret]) for line in words)]
    return any(names_a_secret(piece, held) for piece in told)


def _credit(brief: Brief, text: str) -> list[str]:
    out = []
    if _BECAUSE.search(text) and not brief.caused:
        out.append("it says something came of what you did, and the brief doesn't")
    if _HELPED.search(text) and part.FOR not in brief.sides:
        out.append("it says you helped, and the brief doesn't")
    if _SPITE.search(text) and part.AGAINST not in brief.sides:
        out.append("it says you were against it, and the brief doesn't")
    if match := _WANTED.search(text):
        out.append(f"it says what you wanted or felt ({match.group()!r}): say what you did, and no more")
    if match := _ORDER.search(text):
        out.append(f"it tells the player what to do ({match.group()!r})")
    if match := _OUTSIDE.search(text):
        out.append(f"it steps outside the tale ({match.group()!r}): the hero is 'you'")
    return out


def _when(brief: Brief, text: str) -> list[str]:
    """What it dates and the brief doesn't: "three days ago" of an earlier chapter is a month ago by now."""
    dated = " ".join(_s(_d(one).get(key)) for part_of, key in (("HAPPENED", "when"), ("SO_FAR", "told"))
                     for one in _l(brief.data.get(part_of)))
    wrong = sorted({day for one in _DAYS_AGO.findall(text) for day in _numbers(one)} - _numbers(dated))
    return [f"nothing it was given to tell was {day} days ago" for day in wrong]


def _sentences(text: str) -> list[str]:
    return [one for one in _BREAK.split(text) if one.strip()]


def problems(simulation: Mapping[str, Any], brief: Brief, made: Mapping[str, Any]) -> str:
    """Why a chapter can't be told as it is written, in a line; "" when these rules find nothing."""
    title, text, concern = _s(made.get("title")), _s(made.get("text")), _s(made.get("wording"))
    known, out = {word for line in brief.lines() for word in _tokens(line)}, []
    sentences = _sentences(text)
    if not title or len(title.split()) > TITLE_WORDS or title.casefold() in {one.casefold() for one in brief.titles}:
        out.append(f"it needs a title of its own, of at most {TITLE_WORDS} words")
    least, most, letters = ROOM[brief.last]
    if not least <= len(sentences) <= most or len(text) > letters:
        out.append(f"it needs {least} to {most - 1} sentences, and at most {letters} characters")
    if not (set(_tokens(brief.name)) - _COMMON or set(_tokens(brief.name))) & set(_tokens(text)):
        out.append(f"it never names {brief.name}: say how it stands with them")
    if brief.first and not concern and not brief.data.get("CONCERN"):
        out.append("the first chapter says what the story is about, in concern")
    if len(concern) > CONCERN_MOST or "\n" in concern:
        out.append(f"concern is one line of at most {CONCERN_MOST} characters")
    whole = "\n".join(one for one in (title, text, concern) if one)
    if new := sorted(_numbers(whole) - _numbers(" ".join(brief.lines())) - {0, 1, 2, 3}
                     | {int(one) for one in re.findall(r"\d+", whole)} - _numbers(" ".join(brief.lines()))):
        out.append(f"the brief has no {', '.join(map(str, new))}")
    names = [word for piece in (text, concern) for word in _capitals(piece) if word.casefold() not in known]
    if names := list(dict.fromkeys([*names, *_strangers(simulation, whole, known)])):
        out.append(f"the brief says nothing of {', '.join(names)}")
    if match := _OTHERS_TOLD.search(whole):
        out.append(f"it says what somebody else was told ({match.group().strip()!r}): it is you that nobody told")
    elif (match := _UNTOLD.search(whole)) and not any(_UNKNOWN.search(line) for line in brief.lines()):
        out.append(f"the brief doesn't say that something is untold ({match.group()!r}): leave out what isn't given")
    out += [*_when(brief, whole), *_credit(brief, whole)]
    if _secret(brief, [title, concern, *sentences]):
        out.append("it tells something the hero doesn't know")
    return "; ".join(out)


def unanswered(brief: Brief, draft: Mapping[str, Any]) -> list[str]:
    """The questions a last chapter names no sentence of its own for, by key. Whether one truly answers, only a reader
    can say."""
    if not brief.last:
        return []
    count, said = len(_sentences(" ".join(_s(draft.get("text")).split()))), _d(draft.get("answers"))
    return [key for key in QUESTIONS if not any(
        isinstance(one, int) and not isinstance(one, bool) and 1 <= one <= count for one in _l(said.get(key)))]


def read(simulation: Mapping[str, Any], brief: Brief, draft: Mapping[str, Any]) -> tuple[dict[str, str], str]:
    """(the chapter a reply makes, why it can't be told). The keys it chose become ids: one that is on no list is no
    choice, and the first open thing leads."""
    made = {"title": _s(draft.get("title")).strip().rstrip("."), "text": " ".join(_s(draft.get("text")).split()),
            "wording": _s(draft.get("concern")).strip().rstrip(".") if brief.first or brief.news else "",
            "goal": brief.goal_ids.get(_s(draft.get("goal")).strip(), ""),
            "lead": brief.open_ids.get(_s(draft.get("turns_on")).strip(), "")}
    if made["wording"].casefold() == _s(brief.data.get("CONCERN")).casefold():
        made["wording"] = ""
    return made, problems(simulation, brief, made)


# -- into the campaign -------------------------------------------------------------------------------------------------

def plainly(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any]) -> LifeStoryTold:
    """The chapter in code's words, for a campaign with no model."""
    text = plain.chapter_text(simulation, story, row)
    return LifeStoryTold(story_id=_s(story.get("id")), n=int(row.get("n") or 1), title=text["title"][:120],
                         text=text["text"][:2000], day=K.today(simulation))


def _failed(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any], how: str) -> Folded:
    if how == "none" or how == "unreached" and int(row.get("unreached") or 0) + 1 >= UNREACHED:
        return Folded(changes=[plainly(simulation, story, row)])
    return Folded(changes=[LifeStoryTold(story_id=_s(story.get("id")), n=int(row.get("n") or 1),
                                         failed="unreached" if how == "unreached" else "refused",
                                         day=K.today(simulation))])


def fold_chapter(document: Mapping[str, Any], payload: Mapping[str, Any]) -> Folded:
    """A chapter's text into the campaign: refused when the chapter has one, or is no longer what it was written from,
    or it doesn't hold against the brief as the campaign makes it now."""
    simulation = _d(_sections.simulation_state_of(document))
    story, row = waiting(simulation, _s(payload.get("story_id")), int(payload.get("n") or 0))
    if not row:
        return refused("no such chapter waits for its text")
    if digest(row) != _s(payload.get("digest")):
        return refused("the chapter tells something else by now")
    if payload.get("failed"):
        return _failed(simulation, story, row, _s(payload.get("failed")))
    made = {key: _s(_d(payload.get("chapter")).get(key)) for key in ("title", "text", "wording", "goal", "lead")}
    brief = brief_of(simulation, story, row, _strings(payload.get("ways")))
    if why := problems(simulation, brief, made):
        return refused(why)
    return Folded(changes=[LifeStoryTold(
        story_id=_s(story.get("id")), n=int(row.get("n") or 1), title=made["title"], text=made["text"],
        wording=made["wording"], goal=made["goal"] if made["goal"] in brief.goal_ids.values() else "",
        lead=made["lead"] if made["lead"] in brief.open_ids.values() else "", day=K.today(simulation),
        missing=[key for key in QUESTIONS if key in _l(_d(payload.get("chapter")).get("missing"))])])


def _strings(value: Any) -> Sequence[str]:
    return [_s(row) for row in _l(value) if _s(row)]


__all__ = ["KIND", "TRIES", "UNREACHED", "chapters_wanted", "fold_chapter", "plainly", "problems", "read", "unanswered", "waiting"]
