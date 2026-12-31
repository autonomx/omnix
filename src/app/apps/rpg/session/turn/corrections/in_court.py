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
# Owning up is said of oneself, outright, and nothing else is: what comes before the admission ("Mira swears I did it",
# "I ask you to prove I did it") and what goes on after it ("I took it back to its owner") may make it the opposite, so
# a plea begins with the admission and ends there, or goes on. "I am guilty" may go on with whatever the hero adds of
# themself; "I took it" only with need or being sorry, since "I took it, but I paid for it" is a defence.
_COURT = r"(?:the|this) (?:court|judge|bench|magistrate|reeve|tribunal)|your honou?r"
_IT = r"(?:it|this|that|theft|all (?:the )?charges|(?:the|this|that) (?:theft|crimes?|charges?|robbery|assault|murder|killing|deed))"
_ADMITS = re.compile(
    rf"i(?: am|'m| stand| plead) (?:(?:truly|wholly|entirely|fully|indeed) )?guilty(?: (?:as charged|(?:of|to) (?:all of )?{_IT}))?|guilty|"
    rf"(?:i admit )?(?:that )?i (?:(?:did|stole|took|hit|struck) it|stole (?:the|that|a|some|his|her|their) \w+)|i admit (?:(?:that )?i(?: am|'m) guilty|everything|{_IT})|"
    rf"i confess(?: to {_COURT})?(?: (?:it|everything|to (?:everything|{_IT})|(?:that )?i (?:did|stole|took|hit|struck) it))?|"
    r"it was me(?: who (?:did|stole|took) it)?", re.I)
_SORRY_FIRST = re.compile(r"(?:yes|it is true|it's true|forgive me|(?:i am|i'm) (?:so |very |truly )?sorry)[\s,.;:]+(?:but |and )?", re.I)
_GOES_ON = re.compile(r"[\s,.;:]*(?:(?:and|because|for|but|since|as) |[,.;:]\s*)(?:i|i'm|i'll|we|my|please|forgive|sorry|have mercy|mercy|ask|beg)\b", re.I)
_DEED = re.compile(r"\bi (?:did|stole|took|hit|struck)\b|\bit was me\b|^i admit (?!.*guilty)", re.I)
_SO_POOR = r"(?:hungry|starving|cold|freezing|desperate|poor|penniless|sick|ill|dying)"
_IN_NEED = re.compile(
    rf"[\s,.;:]*(?:(?:and|because|for|but|since|as) )?(?:(?:i|we)(?:'m| am| are| was| were) (?:\w+ )?(?:sorry|ashamed|{_SO_POOR})|"
    rf"my (?:\w+ )?\w+ (?:is|are|was|were) (?:\w+ )?{_SO_POOR}|i (?:regret|repent|beg|ask)|please|forgive|sorry|have mercy|mercy)\b", re.I)
_DEFENDS = re.compile(r"\b(?:paid|pay|bought|gave|given|found|back|returned?|borrowed|lent|leave|permission|allowed|let me|owed?|not|never|innocent)\b|n't\b", re.I)
_UNSAID = re.compile(r"\b(?:mine|my own|thought|believed|right|lies?|lying|jest(?:ing)?|jokes?|joking|if|would|says?|said|told|claims?)\b", re.I)
_NOT_ME = re.compile(r"\b(?:not guilty|i deny (?!nothing\b)|guilty of no(?:thing|ne)?\b|i(?: am|['\u2019]m| was) (?:never|not)(?: \w+){0,2} guilty|innocent|(?:never|didn['\u2019]?t|did not) (?:\w+ )?(?:do|did|touch(?:ed)?|take|took|steal|stole|hurt|hit|lay)|"
                     r"(?:was|is) ?n['\u2019]?t me|not me)\b", re.I)
_BY_THE_LAW = re.compile(r"\b(?:the|your|their) (?:law|charter|statutes?|custom|code)\b|\bprecedent\b|\blawful(?:ly)?\b", re.I)


def _owns_up(said: str, judge: tuple[str, ...]) -> bool:
    named = "|".join([_COURT, *(re.escape(word) for name in judge for word in (name, *name.split()) if word)])
    said = said.replace("\u2019", "'").strip(" \t\n.!,;:\"'\u201c\u201d")
    said = re.sub(rf"^(?:to )?(?:{named})\b[\s,:]*", "", said, flags=re.I)
    said = _SORRY_FIRST.sub("", re.sub(r"^that ", "", said.lstrip("\"'\u201c"), flags=re.I), count=1)
    admitted = _ADMITS.match(said)
    if admitted is None:
        return False
    rest = re.sub(rf"^,? *(?:{named}|sir|my lord|my lady)\b", "", said[admitted.end():], flags=re.I)
    if admitted[0].lower() == "i confess" and re.match(r"[\s,]+(?:i|i'm)\b", rest, re.I):
        return False  # "I confess, I am afraid"
    if not rest.strip(" .!,;:\"'\u201d"):
        return True
    if _DEED.search(admitted[0]):
        return bool(_IN_NEED.match(rest)) and not _DEFENDS.search(rest) and not _UNSAID.search(rest)
    return bool(_GOES_ON.match(rest)) and not _UNSAID.search(rest)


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
    said = line.text[tells.end():] if tells and "plead" not in tells[0].lower() else line.text
    tried = line.first.reason.removeprefix("check:") if line.first and line.first.family == "check" else ""
    to_the_court = line.called == judge or bool(_THE_COURT.search(line.text)) or (
        not line.called and (target == judge or not target and bool(tells or tried)))
    them = line.scene.entity(judge)
    owns_up = to_the_court and _owns_up(said, them.names if them else ())
    if not to_the_court or not (owns_up or _OF_ONESELF.search(said) or tried in court_moves.SPEAK):
        return None
    kind = "deceive" if _NOT_ME.search(said) else "recall_lore" if _BY_THE_LAW.search(said) else \
        tried if tried in court_moves.SPEAK else "persuade"
    choice = "plead" if owns_up else f"speak:{kind}"
    return _choice(choice) if choice in dict(court_moves.choices(line.simulation)) else None


__all__ = ["how_it_stands", "said_to_the_court", "witness_questioned"]
