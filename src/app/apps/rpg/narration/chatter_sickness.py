"""The check on what chatter says of sickness (disease-and-medicine.md, section 9; Q-745).

A talk is given at most one real sickness and whose it is (``rules/health/talk.py``). ``problem`` refuses a line that
says anyone is ill when none was given, that says it of somebody else than the one given, that counts the sick or says
how an outbreak is going, and any word of a cure: none is ever given. It reads plain phrases, never meaning: a pronoun
can't be told apart from another, so "he" said of somebody else gets through, and chatter's model gate counts those.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.narration.talk_lines import words

# Ordinary talk that only borrows the words.
_IDLE = re.compile(
    r"\b(?:sick (?:and tired )?of|(?:worried|homes?|love|bored|car|sea)[ -]?sick|sick to (?:death|the back teeth)|sick jokes?|"
    r"mak(?:e|es|ing) (?:me|you|him|her|us|them) (?:sick|ill)|ill at ease|ill[ -](?:luck|will|wind|omen|manners|humou?r|temper(?:ed)?|"
    r"fitting|fated|mannered|advised|gotten|used|made|spent)|(?:speak|think|spoke|thought) ill of|cough(?:ed|s|ing)? (?:it |that |them )?up|fever pitch|"
    r"cabin fever|spring fever|(?:get|getting|got) over (?:yourself|himself|herself|here|there)|(?:can(?:'t|not)|couldn't|never|won't|don't) (?:quite )?(?:get|got) over)\b", re.I)

# Being ill, in plain words; what tells of many or names a trouble is here too, so that it is judged at all.
_ILL = re.compile(
    r"\b(?:ill|illness(?:es)?|sick(?!le)(?:ness|ly|bed)?|poorly|unwell|under the weather|fever(?:s|ish|ed)?|(?:a|that|the|this|my|your|his|her|no|bad|dry|wet|same) cough|"
    r"cough(?:s|ing|ed)|flu|pox|grippe|plagues?|outbreaks?|epidemics?|contagio\w+|quarantined?|infect(?:ed|ion|ions|ious)|festering|"
    r"laid up|bedridden|deathbed|took to (?:my|your|his|her|their|the) bed|in (?:my|your|his|her|their )?\s?bed with|"
    r"throwing up|threw up|vomit(?:ing|ed)?|(?:can't|cannot|couldn't|won't) keep (?:\w+ ){1,3}down|"
    r"(?:went|gone|going|came|come) down with|down with (?:the|a|something)|went down (?:on )?(?:mon|tues|wednes|thurs|fri|satur|sun|yester)day|"
    r"caught (?:something|it from|a chill)|coming down with)\b", re.I)

# An illness by name: said only where its word was given.
_NAMED = re.compile(r"\b(fever|cough|flu\b|pox|grippe|plague|flux\b|infect|outbreak|epidemic|contagio|quarantin|fester|vomit)", re.I)

_PERSON = r"(?:i|you|he|she|they|who|we)"
_CURED = re.compile(
    r"\b(?:cured(?! (?:(?:the|a|her|his|my|your|own|that|some) )?(?:ham|hams|meat|meats|leather|hide|hides|pork|fish|bacon|beef|sausage))|(?:a|the|no) cure\b(?! for (?:boredom|you|that mouth|stupid\w*))|"
    r"recover(?:ed|ing|s|y)|on the mend|"
    r"(?:'m|'re|'s|am|are|is|was|were|be|been|now) (?:well |all |nearly |almost |finally |just )?(?:over (?:it|the worst|the fever|that cough|the cough|the flu)|past the worst|back on (?:my|your|his|her|their) feet)|"
    r"(?:got|gotten|getting) over (?:it\b|(?:that|the|her|his) (?:fever|cough|flu|sickness|illness|worst|pox|infection))|sh(?:ook|aken|aking) (?:it|that|the \w+) off|sh(?:ook|aken|aking) off (?:the|that|it)|"
    r"(?:fever|cough|flu|sickness|illness|pox|infection)(?:'s| is| has| was)? (?:finally |all |already |just )?(?:broke|broken|gone|down|passed|passing|cleared|left|lifted|over)|"
    r"feel(?:s|ing)? (?:much |a lot |a bit |a little |so much |any )?better|"
    rf"(?:{_PERSON}(?:'m|'re|'s| am| are| is| was| looks?| seems?)|(?-i:(?!That|It|This|There|What|Which|Here|Nothing|Everything)[A-Z])\w+(?:'s| is| looks| seems)) (?:looking |doing |much |a lot |a bit |a little |all |so much )*better(?=\s*(?:now|today|already|this morning|[.!?,;]|$))|"
    r"up and about|(?:pulled|pull|come|came) through (?:it\b|the (?:fever|sickness|worst)|in the end)|(?:is|are|'s|'re) (?:well|healthy) again|good as new|fought it off)", re.I)

_MANY = re.compile(r"\b(?:every(?:one|body|where)|people|folks?|all over|they(?:'re| are) (?:all|falling|dropping|going)|(?:is|are|'re) all|going (?:a)?round|"
                   r"in (?:the|this|our) (?:town|city|village|streets?|quarter|docks|harbou?r)|half|whole|(?:the )?sick\b(?= (?:are|lie|were|in|keep))|the others|both)\b", re.I)
_COUNTED = re.compile(
    r"\b(?:every(?:one|body)|every (?:\w+ )?(?:house|street|door|family|one|home)|half|whole|most|dozens?|scores?|hundreds?|thousands?|\d+|two|three|four|five|six|"
    r"seven|eight|nine|ten|twelve|twenty|thirty|forty|fifty|numbers?|more (?:and more|every|each|of them|than|people|today|by)|another (?:one|two|house)|spread(?:s|ing)?|"
    r"worse|worsening|eas(?:es|ed|ing)|slow(?:s|ed|ing)|dying down|less(?:ening)?|fewer|peak(?:ed|ing)?|nearly over|the worst|"
    r"(?:is|are|'re|were|was) all|all (?:of (?:them|us)|down))\b", re.I)

_VERB = (r"(?:'s|is|was|has|had|'d|be|been|looks?|looked|seems?|seemed|sounds?|sounded|fell|fall|falls|took|takes|went|goes|gets?|got|caught|came|lies|lay|"
         r"can't|cannot|couldn't|won't|isn't|wasn't|hasn't|never|still|keeps?|kept|threw|coughs?|coughed)")
_CLAUSE = re.compile(r"[.!?;,…]+|\s[-–—]+\s|\b(?:but|because|while|though|although|so|since|when|if)\b", re.I)
_TAG = re.compile(r"^\s*(?:are|is|was|were|did|do|does|have|has|had|am)(?:n't)? (i|you|he|she|they|we)\b", re.I)
_REFERS = re.compile(
    r"\b(?P<self>i(?=\b)|me|myself)\b|\b(?P<you>you|yourself|ya)\b|\b(?P<one>he|she|they|who|him|them|himself|herself)\b|\b(?P<we>we|us)\b|"
    rf"\b(?P<det>my|your|his|her|their|our|the|that|this|some|an|a|another)\s+(?P<noun>(?:[a-z][a-z-]*\s+){{0,2}}?[a-z][a-z-]*)(?=\s*{_VERB}\b)|"
    r"\b(?P<own>my|your|his|her|their|our)\b|"
    rf"\b(?P<name>(?-i:[A-Z])[a-z'-]*?[a-z])(?=\s*{_VERB}\b)", re.I)
_NOT_NAMES = frozenset("he she it that this there they what who here everyone everybody someone somebody nobody anyone fever cough "
                       "flu pox plague sickness illness something nothing one all which where how why still never and or now".split())
_ANYONE = frozenset("man woman girl boy lad lass one fellow poor thing dear old soul".split())  # they say nothing of who
_TROUBLE = re.compile(r"^(?:.*\s)?(?:fever|cough|flu|pox|grippe|plague|flux|sickness|illness|infection|thing|town|city|village|whole \w+)$", re.I)


def _plain(text: str) -> str:
    return _IDLE.sub(" ", text.replace("’", "'"))


def _named_ok(text: str, held: set[str]) -> str:
    """An illness named that nobody was given, or ""."""
    for found in _NAMED.finditer(text):
        stem = found.group(1).casefold()
        if not any(word.startswith(stem[:5]) for word in held):
            return stem
    return ""


def _subject(clause: str, start: int, end: int, after: str) -> re.Match[str] | None:
    """Who a clause says is ill: the nearest one named before the word, else the first after it, else a tag's
    ("still coughing, are you?")."""
    found = [match for match in _REFERS.finditer(clause)
             if not (match["noun"] and _TROUBLE.match(match["noun"]))
             and not (match["name"] and match["name"].casefold() in _NOT_NAMES)]
    before = [match for match in found if match.start() < max(start, 1)]
    if before:
        return before[-1]
    later = [match for match in found if match.start() >= end]
    if later:
        return later[0]
    tag = _TAG.match(after)
    return _REFERS.match(tag.group(1)) if tag else None


def _is_theirs(who: re.Match[str], *, speaker: str, other: str, sickness: Any, kin: Mapping[str, re.Pattern[str]]) -> bool:
    """Whether the one a clause speaks of can be the one whose sickness was given."""
    whose, called = sickness.whose, sickness.called
    if not whose:  # the town's: nobody's own
        return False
    det = (who["det"] or who["own"] or "").casefold()
    if who["self"] or (who["own"] and det == "my"):
        return whose == speaker
    if who["you"] or (who["own"] and det == "your"):
        return whose == other
    if who["we"] or det == "our" and who["own"]:
        return False
    if who["one"] or who["own"]:  # he, she, his, her: never one of the two talking
        return whose not in {speaker, other}
    if who["name"]:
        return who["name"].casefold().removesuffix("'s") in {part.casefold() for part in sickness.name.split()}
    noun = _s_words(who["noun"])
    if whose in {speaker, other}:
        return False
    theirs = called.get(other if det == "your" else speaker, frozenset())
    if det in {"my", "your", "our"}:
        return bool(noun & set(theirs)) or any(tie in theirs and pattern.search(who["noun"]) for tie, pattern in kin.items())
    if det in {"his", "her", "their"}:
        return False
    return bool(noun & set(theirs)) or noun <= _ANYONE


def _s_words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.casefold()))


def _others_named(text: str, sickness: Any, *, listener: str, names: Mapping[str, str]) -> bool:
    """Whether the line names one of those it may name who isn't the sick one. The listener called by name is aside."""
    sick = {part.casefold() for part in sickness.name.split()}
    for npc, name in names.items():
        for part in (word for word in name.split() if len(word) > 2 and word.casefold() not in sick):
            rest = text
            if npc == listener:
                rest = re.sub(rf"(?:^|(?<=[.!?,;]))\s*{re.escape(part)}\s*(?=[,.!?;]|$)", " ", rest)
            if re.search(rf"\b{re.escape(part)}\b", rest):
                return True
    return False


def problem(text: str, *, speaker: str, other: str, names: Mapping[str, str], sickness: Any, about: set[str],
            kin: Mapping[str, str]) -> str:
    """What ``text`` says of sickness that wasn't given, or "". ``about`` is every word of the material; ``kin`` the
    words for each close tie."""
    plain = _plain(text)
    if _CURED.search(plain):
        return "a cure"
    cores = list(_ILL.finditer(plain))
    if not cores:
        return ""
    if sickness is None:  # only what their material itself says (what they both saw, old news)
        told = set().union(*(words(core.group(0)) or {core.group(0).casefold()} for core in cores))
        return "" if told <= about else "a sickness"
    held = {word.casefold() for word in (*about, *words(sickness.said), *_s_words(sickness.said))}
    if _named_ok(plain, held):
        return "a sickness that wasn't given"
    if sickness.whose:
        if _MANY.search(plain) or _COUNTED.search(plain) and re.search(r"\b(?:sick|ill|coughing) (?:people|folk|ones)\b", plain, re.I):
            return "many sick"
    elif _COUNTED.search(plain):
        return "how an outbreak goes"
    if _others_named(plain, sickness, listener=other, names=names):
        return "somebody else's sickness"
    patterns = {tie: re.compile(rf"\b(?:{said})\b", re.I) for tie, said in kin.items()}
    marks = [0, *(mark for found in _CLAUSE.finditer(plain) for mark in found.span()), len(plain)]
    clauses = [(marks[at], marks[at + 1]) for at in range(0, len(marks), 2)]
    for index, (start, end) in enumerate(clauses):
        clause = plain[start:end]
        after = plain[slice(*clauses[index + 1])] if index + 1 < len(clauses) else ""
        for core in _ILL.finditer(clause):
            who = _subject(clause, core.start(), core.end(), after)
            if who is None or not sickness.whose and who["one"] and _MANY.search(plain):
                continue  # nobody named; or "they", said of the town
            if not _is_theirs(who, speaker=speaker, other=other, sickness=sickness, kin=patterns):
                return "somebody else's sickness"
    return ""


__all__ = ["problem"]
