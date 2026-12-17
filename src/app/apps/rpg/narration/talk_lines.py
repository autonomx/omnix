"""The lines of an overheard conversation (docs/rpg/design/ambient-talk.md, section 8): the prompt the writer is
given, how its reply is read, and the check every line must pass before it is shown.

The writer is told each speaker's public profile, their own ``must_say`` (the lead's) and ``may_say``, the topic,
the order, the gist, the place and the hour. It writes two to six lines, each marked with its speaker by the reply's
form (``A:`` the lead, ``B:`` the other), never by quotes in prose.

**The check** (Q-441) is code's, over the reply as a whole and line by line, in order:

- both speakers speak, the lead first;
- the lead states the ``must_say`` **whole**: every part of it (who, what, to whom, how many, when) is in the lead's
  lines, the other speaker never says it first, and repeats it only as the lead's;
- every claim a line adds is on **its speaker's** lists, or was said earlier in the thread by the one whose it is: a
  number (or a "tripled"), a time ("since spring"), a cause or motive ("because ..."), or one of the world's people,
  places or groups;
- no secret, no price, promise, offer or threat.

A failing reply is asked again once, with the reason (the RPG's rule: no canned line while the model is up).
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_data
from app.prompts import prompt_template

PROMPT_VERSION = "3"
MIN_LINES, MAX_LINES = 2, 6
TIMEOUT_SECONDS = 45.0
_PROMPT = prompt_template(
    "rpg.talk_lines", PROMPT_VERSION,
    "You write a few lines of talk overheard in a role-playing campaign: two people talking among themselves, "
    "not to the hero. Speaker A leads and speaks first; speaker B answers. Write 2 to 6 short lines, each on its "
    "own line, starting with A: or B:, at least one for each. When A has a MUST_SAY, A says it in their own words, "
    "whole: every part of it and every name, number and time in it, adding nothing to it; it may be a note (a want, a "
    "worry) rather than a sentence, so A says what it means as a person would, never reading it out. When A has a TONE instead, it is how the two get "
    "on: let it show in what they say, never say it. Each speaker says only what is on their own MAY_SAY list, or "
    "what the other already said, as the other's. Never add a cause, a motive, a number, a time or a person that "
    "their list does not hold. B never says MUST_SAY before A does, and never adds to it. B answers A as people do "
    "(a question, a doubt, agreement, a remark from their own MAY_SAY), not by repeating A's words. Add no detail of "
    "your own: no other day, season, count, place or reason. Use a MAY_SAY item only "
    "where it fits the talk; never recite the place or a list. No prices, no promises, no offers of work, no "
    "threats. The hero is there but says nothing. Speak in the speakers' own manner and the world's voice. Reply "
    "with the lines only. " + WORLD_DATA_RULE + "\nCONVERSATION: ",
)
_LINE = re.compile(r"^\s*\**\s*([AB])\s*\**\s*[:\-–—]\s*(.+?)\s*$")
_WORD = re.compile(r"[a-z0-9']+")
_POSSESSIVE = re.compile(r"'s\b")
_STOP = frozenset("""a an and are as at be been but by for from had has have he her him his i in is it its of on or
she that the their them they this to was were will with you your me my we our us so do did does not no nor if then
than there here what who whom how when where why which just all any some aye yes well oh ah now too very more much
can could would should may might must shall ll re ve s t d m don didn isn wasn aren weren won hasn haven hadn""".split())
_NUMBERS = frozenset("""two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen
sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred hundreds thousand
thousands dozen dozens score twice thrice double doubled triple tripled quadruple quadrupled half halved""".split())
_TIMES = frozenset("""yesterday tomorrow tonight spring summer autumn fall winter monday tuesday wednesday thursday
friday saturday sunday january february march april june july august september october november december week weeks
month months year years dawn dusk midnight noon morning evening night""".split())
_CAUSES = re.compile(r"\b(?:because|on account of|due to|so that|in order to|to pay for|to cover)\b(.*?)(?:[.;!?]|$)")
_FORBIDDEN = re.compile(r"\b(?:i promise|i swear|i'?ll pay|i will pay|i'?ll give you|i will give you|take the job|"
                        r"take on the job|we'?ll pay|reward(?:s|ed)?|or else|i'?ll kill|i will kill|you'?ll regret)\b")
_OFFERING = re.compile(r"\b(?:i can sell|i'?ll sell|for sale|i have work|there'?s work for you|i could use your help)\b")
_IDIOMS = re.compile(r"\b(?:this|that) time of (?:the )?year\b|\bfor the night\b", re.IGNORECASE)  # no time claimed
_NAME = re.compile(r"\b[A-Z][A-Za-z'\u2019-]*")
_ATTRIBUTION = frozenset({"says", "said", "say", "saying", "tells", "told", "heard", "reckon"})


def _stem(word: str) -> str:
    word = word.strip("'")
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


# A number said in words is the number in digits: "three days ago" and "3 days ago" are one claim. ("one" is left a
# word: "no one", "the one who".)
_DIGITS = {word: str(value) for value, word in enumerate("""zero one two three four five six seven eight nine ten eleven
twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty""".split()) if word not in {"zero", "one"}}
_DIGITS.update({word: str(10 * tens) for tens, word in enumerate("thirty forty fifty sixty seventy eighty ninety".split(),
                                                                start=3)})


def _tokens(text: str) -> list[str]:
    """The words of ``text``, lower case, a possessive's ``'s`` dropped (``Brightwater's`` is ``brightwater``), a
    number written in words as its digits."""
    found = _WORD.findall(_POSSESSIVE.sub("", text.casefold().replace("\u2019", "'")))
    return [_DIGITS.get(word, word) for word in found]


def words(text: str) -> set[str]:
    """The content words of ``text``, stemmed (``doubled`` and ``double`` are one); a number's digits are kept, one
    digit or many."""
    return {_stem(word) for word in _tokens(text) if word not in _STOP and (len(word) > 1 or word.isdigit())}


def _raw(text: str) -> set[str]:
    return set(_tokens(text))


@dataclass(frozen=True)
class WorldWords:
    """The world's people, places and groups as words: one of them named in a line is a claim (an actor)."""

    actors: frozenset[str] = frozenset()


NO_WORLD = WorldWords()


def world_words(world: Mapping[str, Any]) -> WorldWords:
    found: set[str] = set()
    for key in ("npcs", "locations", "groups"):
        for row in _d(world.get(key)).values():
            found |= {word for word in words(_s(_d(row).get("name"))) if len(word) > 3}
    return WorldWords(actors=frozenset(found))


def read_reply(text: str, plan: Mapping[str, Any]) -> list[dict[str, str]]:
    """The reply's lines, each with its speaker's id (``A`` the lead, ``B`` the other); a line of neither is kept as
    a speaker of none, so the check refuses the reply."""
    lead = _s(plan.get("lead_speaker"))
    other = next((_s(npc) for npc in _l(plan.get("speakers")) if _s(npc) != lead), "")
    found: list[dict[str, str]] = []
    for raw in _s(text).splitlines():
        if not raw.strip():
            continue
        match = _LINE.match(raw)
        if match is None:
            found.append({"speaker": "", "text": raw.strip()})
            continue
        said = match.group(2).strip().strip('"').strip("“”").strip()
        if said:
            found.append({"speaker": lead if match.group(1) == "A" else other, "text": said})
    return found


def _covered(must: set[str], said: set[str]) -> float:
    return len(must & said) / len(must) if must else 1.0


def _anchors(text: str, world: WorldWords) -> set[str]:
    """The parts of a statement that make it the statement it is: its numbers, times and named people, places and
    groups (who, how many, when); each must be said, as stated."""
    raw = _raw(text)
    return ({_stem(word) for word in raw if word in _NUMBERS or word in _TIMES or word.isdigit()}
            | (words(text) & world.actors))


def _added(text: str, grounded: set[str], world: WorldWords) -> tuple[str, list[str]]:
    """The first kind of claim ``text`` adds that ``grounded`` doesn't hold: a number, a time or an actor (a word of
    the world's names, written as a name: "the Open Ruin", not "the door stood open")."""
    text = _IDIOMS.sub(" ", text)
    capitals = _raw(" ".join(_NAME.findall(text)))
    loose = [word for word in sorted(_raw(text)) if _stem(word) not in grounded]
    for kind, test in (("a number", lambda word: word in _NUMBERS or word.isdigit()),
                       ("a time", lambda word: word in _TIMES),
                       ("someone or somewhere", lambda word: _stem(word) in world.actors and word in capitals)):
        if added := [word for word in loose if test(word)]:
            return kind, added
    return "", []


def check(plan: Mapping[str, Any], lines: Sequence[Mapping[str, str]], *, names: Mapping[str, str],
          place: str = "", hour: str = "", secrets: Iterable[str] = (), coins: tuple[Any, ...] = (),
          world: WorldWords = NO_WORLD) -> str:
    """Why the lines fail the conversation's plan, or "" when they pass (section 8). ``hour`` is the time of day the
    writer was told (``WHEN``): saying it adds nothing."""
    from app.apps.rpg.rules.dialogue.plan import names_an_amount
    from app.apps.rpg.rules.secrets import names_a_secret

    lead = _s(plan.get("lead_speaker"))
    speakers = [_s(npc) for npc in _l(plan.get("speakers"))]
    other = next((npc for npc in speakers if npc != lead), "")
    if not MIN_LINES <= len(lines) <= MAX_LINES:
        return f"write {MIN_LINES} to {MAX_LINES} lines"
    if any(_s(line.get("speaker")) not in speakers for line in lines):
        return "every line must start with A: or B:"
    if not {lead, other} <= {_s(line.get("speaker")) for line in lines}:
        return "both A and B must speak"
    if _s(lines[0].get("speaker")) != lead:
        return "A speaks first"
    must_text = _s(_d(plan.get("must_say")).get("text"))
    may = _d(plan.get("may_say"))
    if _tone(plan):  # a pair's TONE is shown, never said: nothing to state, and its words are both speakers'
        may = {npc: [*_l(may.get(npc)), must_text] for npc in speakers}
        must_text = ""
    must, anchors = words(must_text), _anchors(must_text, world)
    # who is talking, where and when ("tonight" is the night the writer was told)
    shared = words(" ".join([*map(_s, names.values()), place, hour, "tonight" if "night" in hour else ""]))
    held = {lead: must | shared, other: set(shared)}
    for speaker in (lead, other):
        held[speaker] |= words(" ".join(_s(text) for text in _l(may.get(speaker))))
    beyond = must - shared
    b_holds = bool(beyond) and _covered(beyond, held[other] - shared) >= 0.6
    lead_name = words(_s(names.get(lead)))
    said_by_lead: set[str] = set()
    said = False
    secrets = [secret for secret in secrets if secret]
    for index, line in enumerate(lines, start=1):
        speaker, text = _s(line.get("speaker")), _s(line.get("text"))
        mine = words(text)
        if secrets and names_a_secret(text, secrets):
            return f"line {index} tells a secret"
        if names_an_amount(text, coins) or _FORBIDDEN.search(text.casefold()):
            return f"line {index} names a price, a promise, an offer or a threat"
        # B saying MUST_SAY is A's line taken, unless B's own list holds it too (small talk's weather, a deed both
        # saw): measured on what MUST_SAY says beyond the common ground (the speakers' names, the place, the hour)
        if speaker == other and must and _covered(must, mine) >= 0.6 and not b_holds:
            if not said:
                return f"line {index}: B says what A has to say before A says it"
            if not (lead_name & mine or _raw(text) & _ATTRIBUTION or "?" in text):
                return f"line {index}: B repeats what A said as their own; say it as A's"
        grounded = held[speaker] | (said_by_lead if speaker == other else set())
        kind, added = _added(text, grounded, world)
        if kind:
            return f"line {index} adds {kind} ({', '.join(added)}) its speaker does not hold"
        for clause in _CAUSES.findall(text.casefold()):
            if words(clause) - grounded:
                return f"line {index} adds a cause or a motive its speaker does not hold"
        if speaker == lead:
            said_by_lead |= mine
            said = said or (anchors <= said_by_lead and _covered(must, said_by_lead) >= 0.6)
    if must and not said:
        return "A never says MUST_SAY whole: every name, number and time in it, and what happened"
    return ""


def check_also(text: str, *, own: Sequence[str], heard: Sequence[Mapping[str, Any]], names: Iterable[str],
               place: str = "", hour: str = "", secrets: Iterable[str] = (), coins: tuple[Any, ...] = (),
               world: WorldWords = NO_WORLD) -> str:
    """Why the other speaker's one added line can't stand (ambient-talk.md, 6), or "" when it can: checked against
    their own (``own``) and, attributed, what was heard here; no secret, no price, promise, offer or threat. A line
    that fails is dropped, and the answer stands without it."""
    from app.apps.rpg.rules.dialogue.plan import names_an_amount
    from app.apps.rpg.rules.secrets import names_a_secret

    if not text.strip():
        return "no line"
    secrets = [secret for secret in secrets if secret]
    if secrets and names_a_secret(text, secrets):
        return "it tells a secret"
    if names_an_amount(text, coins) or _FORBIDDEN.search(text.casefold()) or _OFFERING.search(text.casefold()):
        return "it names a price, a promise, an offer or a threat"
    grounded = words(" ".join([*own, *(_s(row.get("text")) for row in heard),
                               *(_s(row.get("said_by")) for row in heard), *names, place, hour]))
    kind, added = _added(text, grounded, world)
    if kind:
        return f"it adds {kind} ({', '.join(added)})"
    for clause in _CAUSES.findall(text.casefold()):
        if words(clause) - grounded:
            return "it adds a cause or a motive"
    return ""


def _tone(plan: Mapping[str, Any]) -> bool:
    """A companion pair's ``must_say`` is how the two get on (``rules/ambient_talk._pair_topic``): a tone to show."""
    return _s(plan.get("kind")) == "pair"


def prompt(plan: Mapping[str, Any], *, profiles: Mapping[str, Any], place: str, hour: str,
           world_voice: Mapping[str, Any], reason: str = "") -> str:
    """The writer's prompt: the plan and each speaker's public profile, fenced as world data."""
    lead = _s(plan.get("lead_speaker"))
    other = next((_s(npc) for npc in _l(plan.get("speakers")) if _s(npc) != lead), "")
    names = _d(plan.get("names"))
    may = _d(plan.get("may_say"))
    conversation = {
        "WHERE": place, "WHEN": hour, "TOPIC": _s(plan.get("kind")).replace("_", " "), "GIST": _s(plan.get("gist")),
        "WORLD": dict(world_voice),
        "A": {"name": _s(names.get(lead)), "profile": _d(profiles.get(lead)),
              ("TONE" if _tone(plan) else "MUST_SAY"): _s(_d(plan.get("must_say")).get("text")),
              "MAY_SAY": list(_l(may.get(lead)))},
        "B": {"name": _s(names.get(other)), "profile": _d(profiles.get(other)), "MAY_SAY": list(_l(may.get(other)))},
    }
    # The refusal's reason quotes the refused lines' words: it goes before the fenced data, as the dialogue writer's
    # does, never after it.
    retry = f"YOUR LAST LINES WERE REFUSED: {reason}. Write them again, keeping to the rules.\n" if reason else ""
    return _PROMPT.text.removesuffix("CONVERSATION: ") + retry + "CONVERSATION: " + world_data(conversation)


__all__ = ["MAX_LINES", "MIN_LINES", "PROMPT_VERSION", "TIMEOUT_SECONDS", "WorldWords", "check", "check_also", "prompt",
           "read_reply", "world_words", "words"]
