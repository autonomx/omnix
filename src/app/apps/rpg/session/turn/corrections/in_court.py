"""Corrections of lines said before a court that is sitting (docs/rpg/design/stealth-and-intrigue.md, section 13): what the
hero tells the judge is their speech, a witness questioned is questioned there, and how it stands is told from the case.
Each was read as talk, and the hearing went on as if nothing had been said."""
from __future__ import annotations

import re

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules.crime import court, court_moves
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told

_THE_COURT = re.compile(r"\b(?:the|this) (?:court|judge|bench|magistrate|reeve|tribunal)\b|\byour honou?r\b", re.I)
_QUESTIONS = re.compile(r"^\W*i (?:(?P<notice>question|cross-examine|doubt|challenge)|(?P<intimidate>lean on|press|threaten|frighten|stare down))\b",
                        re.I)
_STANDS = re.compile(r"\b(?:stands?|standing|looks?|going)\b[^.?!]*\b(?:me|my (?:case|hearing|trial))\b|\bmy (?:case|hearing|trial)\b|"
                     r"\bcase against\b|\b(?:the|my) charges?\b", re.I)
_TELLS = re.compile(r"^\W*i (?:tell|say|answer|beg|ask|speak|swear|explain|plead|turn)\b", re.I)
_OF_ONESELF = re.compile(r"\b(?:i|me|my|mine|myself)\b", re.I)
_GUILTY = re.compile(r"\b(?:(?<!not )guilty|i (?:did|stole|took|hit|struck) it|i confess)\b", re.I)
_NOT_ME = re.compile(r"\b(?:not guilty|innocent|(?:never|didn['\u2019]?t|did not) (?:\w+ )?(?:do|did|touch(?:ed)?|take|took|steal|stole|hurt|hit|lay)|"
                     r"(?:was|is) ?n['\u2019]?t me|not me)\b", re.I)
_BY_THE_LAW = re.compile(r"\b(?:the|your|their) (?:law|charter|statutes?|custom|code)\b|\bprecedent\b|\blawful(?:ly)?\b", re.I)


def _choice(choice: str) -> ModelReading:
    return settled("law", f"law:{choice}", "law")


@correction("How does it stand against me?")
def how_it_stands(line: Line) -> ModelReading | None:
    """It was told as the hero's name in the town: before the court, their case is what is asked about."""
    if line.foes or not line.is_question or not court.standing_for(line.simulation):
        return None
    judge = _s(court.hearing(line.simulation).get("judge_id"))
    return told("stay") if line.called in ("", judge) and _STANDS.search(line.text) and not _TELLS.search(line.text) else None


@correction("I question Kerrow: how could they see through that snow?", "talk", "check", "look")
def witness_questioned(line: Line) -> ModelReading | None:
    """It was a chat with them about the weather, and what they had seen stood."""
    how = None if line.foes else _QUESTIONS.search(line.text)
    if how is None or not court.standing_for(line.simulation):
        return None
    who = line.called or _s(line.first.target_id if line.first else "")
    choice = f"question:{how.lastgroup}:{who}"
    return _choice(choice) if choice in dict(court_moves.choices(line.simulation)) else None


@correction("I tell the court that I was hungry, and I am sorry", "talk", "check")
def said_to_the_court(line: Line) -> ModelReading | None:
    """What the hero says of themself to the judge is their speech, or their plea: it was talk that changed nothing.
    Owning up is a plea, denying what they did a lie, and what leans on the law argues from it."""
    if line.foes or line.is_question or not court.standing_for(line.simulation):
        return None
    judge = _s(court.hearing(line.simulation).get("judge_id"))
    tells, target = _TELLS.search(line.text), _s(line.first.target_id if line.first else "")
    said = line.text[tells.end():] if tells else line.text
    tried = line.first.reason.removeprefix("check:") if line.first and line.first.family == "check" else ""
    to_the_court = line.called == judge or bool(_THE_COURT.search(line.text)) or (
        not line.called and (target == judge or not target and bool(tells or tried)))
    if not to_the_court or not (_OF_ONESELF.search(said) or tried in court_moves.SPEAK):
        return None
    kind = "deceive" if _NOT_ME.search(said) else "recall_lore" if _BY_THE_LAW.search(said) else \
        tried if tried in court_moves.SPEAK else "persuade"
    choice = "plead" if _GUILTY.search(said) and not _NOT_ME.search(said) else f"speak:{kind}"
    return _choice(choice) if choice in dict(court_moves.choices(line.simulation)) else None


__all__ = ["how_it_stands", "said_to_the_court", "witness_questioned"]
