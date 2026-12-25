"""The narrator's claims about who won a game, and who saw the hero cheat (docs/rpg/design/leisure.md, section 4). Pure.

A sum the turn doesn't have is refused by the claim check for coin already. Here it is the game itself: that the hero
won it, or lost it, or was seen cheating when the turn says that nobody noticed. What the turn tells decides; where it
tells of no game, what the campaign holds may bear a win out (a stake won, a contest won, a sitting today whose end isn't
written down). Rounds and throws are not looked at: a hero
who lost a game may well have won its first round. As in ``fact_claims``, a doubtful sentence passes, and only the
narrator's own words are read, never what somebody says.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import leisure_book as B
from app.apps.rpg.rules import leisure
from app.apps.rpg.rules.fact_claims import _CLAUSE, _SENTENCE, _SPOKEN, _hedged

WON, LOST, SEEN = "won", "lost", "seen"
SAYS = {WON: "that you won", LOST: "that you lost", SEEN: "that somebody noticed you cheating"}
_CHEATING = r"(?:cheat\w*|palm\w*|sleight|trick\w*|swap\w*|loaded (?:dice|die)|marked cards?|what you(?:['\u2019]ve| have)? (?:did|done))"
_NOTICED = re.compile(
    rf"\b(?:catch(?:es)?|caught|notice[sd]?|spots?|spotted|sees?|saw|seen|suspects?|suspected)\b(?:\s+[\w'\u2019]+){{0,4}}?\s+{_CHEATING}\b"
    rf"|\baccus(?:es|ed|ing)\s+you\b|\b(?:calls?|called)\s+you\s+a\s+cheat\b|\b(?:sees?|saw)\s+through\s+(?:you|it|the trick)\b",
    re.I)
_UNSEEN = re.compile(r"\bNobody notices it\b")
_NOBODY = re.compile(r"\b(?:nobody|no one|no-one|none|neither|never|not|without|nor|hardly|barely|unseen)\b|n['\u2019]t\b", re.I)
_TOLD = {  # how the rules' own lines say it (leisure._told, contests)
    WON: re.compile(r"\byou win(?! the (?:first|second|third|fourth) round)\b(?! your)|\byou won\b", re.I),
    LOST: re.compile(r"\b(?!you\b|nobody\b)[\w'\u2019-]+ wins\b|\byou lose\b|\byou are out\b|\byou lost\b", re.I),
}
_PLAIN = r"(?:game|match|contest|tournament|final|sitting|prize|pot|stakes?|wager|bet)"
# only these are taken by who won: a player takes the dice to throw, takes a bet to accept it, and a pot of stew to eat
_TAKEN = r"(?:the\s+)(?:\w+\s+)?(?:prize|pot(?!\s+of)|stakes)\b"
_HOW = r"(?:(?!nearly\b|hardly\b|scarcely\b)\w+ly\s+)?"  # "you nearly win" is no win


def facts(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The names of the world's games, and what the campaign bears out where a turn tells of no game."""
    if not leisure.world_of(simulation):
        return {}
    held, day = leisure.part(simulation), leisure.today(simulation)
    contests = [_d(row) for row in _d(held.get(B.CONTESTS)).values()]
    sat = any(_i(_d(row).get("day"), -1) >= day - 1 for row in _d(held.get(B.SITTINGS)).values())
    may = {*((WON, LOST) if sat else ()), *((WON,) if held.get(B.LAST_WIN) else ()),
           *(WON if row.get("winner") == "hero" else LOST for row in contests
             if row.get("entered") is True and row.get("result") == "decided")}
    return {"games": [_s(row.get("name")) for row in leisure.games(simulation)], "may": sorted(may)}


def _claims(games: Iterable[str]) -> dict[str, re.Pattern[str]]:
    names = "|".join(sorted((re.escape(re.sub(r"^(?:an?|the)\s+", "", name, flags=re.I)) for name in games if name),
                            key=len, reverse=True))
    what = rf"(?:(?:the|this|that|your|a|an|at)\s+){{0,2}}(?:\w+\s+)?(?:{_PLAIN}{'|' + names if names else ''})\b"
    return {
        WON: re.compile(rf"\byou(?:['\u2019]ve|\s+have)?\s+{_HOW}(?:(?:win|won)\s+{what}(?!\s+round)|(?:take|took)\s+{_TAKEN})"
                        rf"|\b(?:the\s+)?(?:prize|pot|stakes?|game|contest|{names or 'game'})\s+(?:is|are|was|were)\s+yours\b",
                        re.I),
        LOST: re.compile(rf"\byou(?:['\u2019]ve|\s+have)?\s+{_HOW}(?:lose|lost)\s+{what}(?!\s+round)", re.I),
    }


def claimed(text: str, known: Mapping[str, Any], evidence: Iterable[str] = ()) -> list[str]:
    """What ``text`` claims of a game that isn't so. ``evidence`` is what the turn tells, line by line."""
    told = " ".join(evidence)
    may = {what for what, pattern in _TOLD.items() if pattern.search(told)}
    if not may and not re.search(r"\bNobody wins\b|\bbreaks off the game\b", told):
        may = {_s(what) for what in _l(known.get("may"))}
    patterns = _claims([_s(name) for name in _l(known.get("games"))])
    found: list[str] = []
    unseen = _UNSEEN.search(told) is not None
    for sentence in _SENTENCE.split(_SPOKEN.sub(" ", text)):
        if sentence.rstrip().endswith("?"):
            continue
        for clause in _CLAUSE.split(sentence):
            if unseen and SAYS[SEEN] not in found and not _NOBODY.search(clause):
                noticed = _NOTICED.search(clause)
                if noticed is not None and not _hedged(clause, noticed, sentence):
                    found.append(SAYS[SEEN])
            for what, pattern in patterns.items():
                match = None if what in may or SAYS[what] in found else pattern.search(clause)
                if match is not None and not _hedged(clause, match, sentence):
                    found.append(SAYS[what])
    return found


__all__ = ["LOST", "SAYS", "SEEN", "WON", "claimed", "facts"]
