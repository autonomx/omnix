"""What the hero might say next in a conversation (docs/rpg/design/dialogue.md, "Replies"): the play screen's Story
menu offers them, each filling the player's line to edit and send (owner, 2026-12-08).

The person's line is written with one more hidden last line, ``REPLIES:`` (``session/turn/dialogue.py``): a few
things the player might type next, from what was just said. They are a proposal; the rules here decide which are
offered: short, one line each, none twice, none the player's own words again, and none that names what the speaker
keeps to themself (the writer is shown the speaker's secrets so it can keep them). A reply changes nothing until the
player sends it, and then it is an ordinary turn, read like anything typed. Pure.
"""
from __future__ import annotations

import json
import re
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.dialogue.plan import (DialoguePlan, line_keeps_the_plan, line_names_a_wrong_price,
                                              names_an_amount)

MAX_REPLIES = 3  # offered after one exchange
MAX_REPLY_CHARS = 140  # a reply is a line the player might type, not a speech
_READ = 6  # a reading that lists more is read no further


def read_replies(raw: Any) -> list[str] | None:
    """The writer's ``{"replies": ["...", ...]}`` as a list; ``None`` when it is not one. Only the first JSON object
    is read."""
    text = _s(raw)
    found = text.find("{")
    try:
        answer = json.JSONDecoder().raw_decode(text, found)[0] if found >= 0 else None
    except ValueError:
        return None
    replies = _d(answer).get("replies")
    if not isinstance(replies, list):
        return None
    return [_s(row) for row in replies[:_READ] if isinstance(row, str)]


def offered_replies(plan: DialoguePlan, proposed: list[str] | None, said: str) -> tuple[str, ...]:
    """The replies the play screen offers, from the writer's proposal (``said``: the player's own line this turn)."""
    offered: list[str] = []
    seen = {_key(said)}
    for row in proposed or ():
        reply = _tidy(row)
        if (not reply or len(reply) > MAX_REPLY_CHARS or _key(reply) in seen or not line_keeps_the_plan(plan, reply)
                or _pays_for_nothing(plan, reply)):
            continue
        seen.add(_key(reply))
        offered.append(reply)
        if len(offered) == MAX_REPLIES:
            break
    return tuple(offered)


# Words of paying. Not "fine": "Fine, I'll go" is no payment.
_PAYING = re.compile(r"\b(?:pay|pays|paid|paying|toll|fee|fees|coin|coins)\b", re.IGNORECASE)


def _pays_for_nothing(plan: DialoguePlan, reply: str) -> bool:
    """Whether a reply offers coin this speaker isn't asking on this line (a real Vesper-9 run, 2026-12-09: Dex was
    offered "I'll pay the toll", the toll Pell had asked and been paid): where the plan prices something (an ask, wares
    asked about, a priced fact), a reply names no other price; where it prices nothing, a reply offers no coin."""
    if plan.asking or plan.wares or plan.for_a_price:
        return line_names_a_wrong_price(plan, reply)
    return bool(_PAYING.search(reply)) or names_an_amount(reply, plan.coins)


def _tidy(text: str) -> str:
    """One line, without a label, markdown or the quotes around it."""
    line = " ".join(text.split()).replace("*", "").strip()
    line = re.sub(r"^(?:\d+[.)]|[-•])\s*", "", line)
    line = re.sub(r"^(?:you|hero|player)\s*:\s*", "", line, flags=re.IGNORECASE)
    if len(line) >= 2 and line[0] in "\"“'" and line[-1] in "\"”'" and line.count(line[0]) <= 2:
        line = line[1:-1].strip()
    return line if re.search(r"[^\W\d_]", line) else ""


def _key(text: str) -> str:
    return re.sub(r"[^\w]+", " ", text.casefold()).strip()


__all__ = ["MAX_REPLIES", "MAX_REPLY_CHARS", "offered_replies", "read_replies"]
