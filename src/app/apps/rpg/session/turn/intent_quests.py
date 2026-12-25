"""What a line says of the hero's quests that the model's reading missed: a quest of the log given up, set aside or
taken up again by its title, and what somebody spoken to can tell of, named in the line itself (dynamic-quests.md, 7;
deep-quests.md, 3). Read by ``session/turn/intent.py`` after the model has answered."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView

# What is left of a line that manages a quest when its title is taken out, by what it does to it. Each alone.
_MANAGES = (
    ("abandon", re.compile(r"(?:abandon|drop|quit|give up(?: on)?|walk away from|let go of) _")),
    ("inactive", re.compile(r"(?:set|put|leave) (?:_ aside|aside _)")),
    ("active", re.compile(r"(?:take|pick) (?:_ (?:back )?up|(?:back )?up _)|resume _|(?:go back|return) to _")),
)
_AROUND = re.compile(r"\b(?:i|i'll|i'm going to|i will|i want to|i'd like to|please|the|my|quest|job|gig|called|again|for now|for later)\b")
# The player's own log, looked into: every other game calls it a journal.
_LOG_OPENED = re.compile(r"(?:i )?(?:check|open|read|look (?:at|in|into|through)|consult|show(?: me)?|review) "
                         r"(?:my|the) (?P<book>(?:quest )?(?:journal|log)|quests)(?: again)?")
# A question about one of them that names nobody and nothing else: "What do I have to do for Old Debts?"
_LOG_ASKED = re.compile(r"(?:what|what's|whats|where|who|how)(?: (?:do|does|is|are|am|should|must|can|have|has|need|needs|to|for|in|"
                        r"with|about|next|go|find|finish|start|complete|left|still|now|want|wants|ask|asks|of|me|supposed|on|get|"
                        r"done|see|going|it|about))* _(?: (?:now|next|again|about|need|needs|ask|asks|want|wants|of|me|to|do|done|left|still))*")
_MATTERS_MOST = 2

_LOG_TOLD = IntentCandidate(family="status", confidence=1.0, reason="model_reading", asks=True,
                            slots=ReadingSlots(status=("quests",)))


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def quest_managed(simulation: Mapping[str, Any], text: str) -> IntentCandidate | None:
    """The log itself, opened; or a quest of it named by its title and nothing else said but what becomes of it: "I drop The Empty Shift"
    was read as a thing dropped, and ten minutes went by on nothing."""
    said = " ".join(text.casefold().replace("\u2019", "'").strip(" .!").split())
    if opened := _LOG_OPENED.fullmatch(said):
        # "I check my journal" was told the pack, and nothing of the quests; a journal they carry is that journal.
        carried = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
        if not any(opened["book"].split()[-1] in _plain(_s(_d(row).get("name"))).split() for row in carried):
            return _LOG_TOLD
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        title = " ".join(_s(quest.get("title")).casefold().replace("\u2019", "'").split())
        if not title or title not in said or quest.get("status") not in {"active", "inactive", "awaiting_chapter"}:
            continue
        rest = " ".join(_AROUND.sub(" ", said.replace(title, " _ ", 1)).split())
        if _LOG_ASKED.fullmatch(rest.rstrip(" ?")):
            return _LOG_TOLD  # a man at his bench was asked it, and said the slip was Nell's business
        for action, pattern in _MANAGES:
            if pattern.fullmatch(rest):
                return IntentCandidate(family="quest", target_id=_s(quest.get("quest_id") or quest.get("id")),
                                       target_kind="quest", confidence=1.0, reason="model_reading",
                                       slots=ReadingSlots(quest_action=action))
    return None


def with_matters(reading: IntentCandidate, them: SceneEntity | None, text: str) -> IntentCandidate:
    """``reading``, a line said to ``them``, with what it asks about where the model named nothing they can tell of:
    a matter of theirs two of whose words are in the line ("Wil, was Lomax up on crane four last night?" named the
    street and the crane's cab, and the docker who was there said he had been asleep)."""
    if reading.family != "talk" or them is None or them.kind != "person":
        return reading
    theirs = {topic for topic, _ in them.topics}
    if theirs & set(reading.slots.topics):
        return reading
    said = f" {_plain(text)} "

    def named(about: str) -> int:
        words = {_plain(part) for part in about.split(",")}
        return sum(1 for part in words if part and f" {part} " in said)

    found = sorted(((named(about), topic) for topic, about in them.topics if named(about) > 1),
                   key=lambda row: -row[0])[:_MATTERS_MOST]
    if not found:
        return reading
    return replace(reading, slots=reading.slots.model_copy(
        update={"topics": tuple(dict.fromkeys([*(topic for _, topic in found), *reading.slots.topics]))}))


def as_reported(reading: IntentCandidate, scene: SceneView, simulation: Mapping[str, Any]) -> IntentCandidate:
    """``reading``, a word to a fixer of a job of theirs that only waits to be reported, as the report of it: "Nell, I
    found the name under the paint" was talk, and she said "say it straight, then" and paid nothing."""
    if reading.family != "talk" or reading.asks:
        return reading
    done = {_s(entity.entity_id).rpartition("|")[2]: entity.entity_id for entity in scene.of("broker", here=True)
            if entity.entity_id.startswith("broker:report:")}
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        job = done.get(_s(quest.get("opportunity_id")))
        if job and _s(quest.get("giver_id")) == reading.target_id and _s(quest.get("quest_id")) in reading.slots.topics:
            return replace(reading, family="broker", target_id=job, target_kind="broker", slots=ReadingSlots())
    return reading


__all__ = ["quest_managed", "as_reported", "with_matters"]
