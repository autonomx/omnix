"""A deep quest's scene read once more before it is shown (docs/rpg/design/deep-quests.md, section 6, item 4; Q-848).

Whoever plays such a quest looks closely, so a scratch the writer adds for colour becomes a clue with nothing behind
it. Being told not to add any doesn't bring them to none, so a second, small call reads the scene beside what its
writer was given and names what is odd in it and wasn't given. The scene is then written once more, told what, and what
is still odd in it is left out (``without``). The reader is given what the writer was given, and for a person's answer
what the hero has found as well: never what the hero hasn't found, so its answer can't tell it. When it can't be asked,
the scene is shown as it was written.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_list as _l, safe_str as _s
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
TIMEOUT_SECONDS = 12.0
MAX_TOKENS = 400

_READ = prompt_template(
    "rpg.narration_odd_check", "2",
    "You check one scene of a text role-playing game before the player reads it. SCENE is the scene. GIVEN is all its "
    "writer was told. TYPED is what the player typed.\n"
    "Name every odd thing SCENE tells that GIVEN does not hold. An odd thing is one a careful player would stop at and "
    "look into:\n"
    "- a mark, stain, message, note, sign, light or sound with no reason given\n"
    "- something missing, misplaced, moved, hidden, broken, locked or out of place\n"
    "- something that happened earlier and isn't explained, or an act nobody explains\n"
    "- a tie between people, or somebody watching, following, waiting for somebody or keeping something back\n"
    "- a person's account of where they were, or what they did, saw, heard or signed, at the time the hero asks about, "
    "even beside saying that they don't know\n"
    "- a hint that there is more to a thing, or that the hero missed something\n"
    "- a claim that a place, a spot or a thing is empty, hides nothing, or hides something\n"
    "- something the player made up in TYPED that SCENE treats as really there, without an ordinary reason for it\n"
    "These are not odd: anything GIVEN holds, in whatever words; weather, light and smells; ordinary noise, furniture, "
    "goods and work; wear that comes with the place; how a person looks, feels, moves or talks; a person who only says they "
    "don't know, or won't say; saying that nothing stands out, or that there is no such thing here; an ordinary reason "
    "given for what the player asked about.\n"
    "Reply with JSON only: {{\"odd\": [\"...\"]}}, each one the words of SCENE that tell the odd thing, copied exactly "
    "and no longer than its sentence. Reply {{\"odd\": []}} when there are none, as in most scenes. "
    + WORLD_DATA_RULE + "\n",
)


@model_call("odd_check")
def odd_things(text: str, given: Mapping[str, Any], typed: str) -> tuple[str, ...]:
    """The words of ``text`` that tell something odd its writer wasn't ``given``; none when nobody could be asked."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway

    gateway = build_app_llm_gateway()
    if gateway is None or not text.strip():
        return ()
    data = json.loads(json.dumps({"GIVEN": given, "TYPED": typed[:500], "SCENE": text}, default=str))
    try:
        raw = _s(gateway.generate(world_prompt(_READ, data), timeout_s=TIMEOUT_SECONDS, provider_options={
            "temperature": 0.0, "max_tokens": MAX_TOKENS, "chat_template_kwargs": {"enable_thinking": False}}))
    except Exception:
        logger.warning("rpg_odd_check_failed", exc_info=True)
        return ()
    named = _named(raw)
    if named is None:
        attach_outcome("malformed", "no list")
        return ()
    found = tuple(dict.fromkeys(quote for quote in named if _spans(text, quote)))
    attach_outcome("accepted", f"{len(found)} odd" if found else "")
    return found


def _named(raw: str) -> list[str] | None:
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    try:
        answer = json.loads(match.group(0)) if match else None
    except ValueError:
        return None
    rows = answer.get("odd") if isinstance(answer, dict) else None
    return [_s(row) for row in _l(rows) if _s(row).strip()] if isinstance(rows, list) else None


_APART = 200  # characters: the pieces of a quote that leaves words out stand no further from one another


def _words(piece: str) -> str:
    """The pattern of the words of ``piece``, whatever stands between them; "" for none."""
    words = re.findall(r"\w+", piece)
    return r"\b" + r"[\W_]+".join(map(re.escape, words)) + r"\b" if words else ""


def _spans(text: str, quote: str) -> list[tuple[int, int]]:
    """Where ``text`` holds the words of ``quote``, whatever its punctuation: all of them in a row, so that halting
    speech ("I... I heard") is found as it stands, or else the pieces round what it left out ("a cat ... a lock"), all
    of them, in order and near one another."""
    whole = _words(quote)
    if not whole:
        return []
    if found := [match.span() for match in re.finditer(whole, text, flags=re.IGNORECASE)]:
        return found
    pieces = [piece for part in re.split(r"\.\.\.|…", quote) if (piece := _words(part))]
    if len(pieces) < 2:
        return []
    apart = r".{0,%d}?" % _APART
    # Looked for from every place its first piece stands: the closest together is the one it means.
    near = min(re.finditer(f"(?={apart.join(f'({piece})' for piece in pieces)})", text, flags=re.IGNORECASE | re.DOTALL),
               key=lambda match: match.end(len(pieces)) - match.start(1), default=None)
    return [near.span(at) for at in range(1, len(pieces) + 1)] if near else []


# A sentence ends at its mark and any quotation mark or bracket after it, unless the next words go on in lower case
# ("Wait!" he says) or it was only a title's point (Mr. Lomax).
_ENDS = re.compile(r"(?<!\bMr)(?<!\bMrs)(?<!\bDr)(?<!\bSt)[.!?…]+[\"”’')\]]*\s+(?![a-z\s])")


def without(text: str, quotes: tuple[str, ...]) -> str:
    """``text`` less every sentence that holds one of the ``quotes``. A sentence of somebody's words leaves the
    quotation mark that opens or closes them, so what else they say is still quoted."""
    spans = [span for quote in quotes for span in _spans(text, quote)]
    out, start = "", 0
    for end in [*(match.end() for match in _ENDS.finditer(text)), len(text)]:
        sentence = text[start:end]
        start, first = end, start
        if not any(begins < end and ends > first for begins, ends in spans):
            out += sentence
            continue
        body = sentence.rstrip()
        mark, opens = _loose_mark(body, out)
        if opens:
            out += mark
        elif mark:  # their last words went: the mark closes what is left of them, or goes with the one that opened it
            left = out.rstrip()
            out = left[:-1] if left[-1:] in {'"', "“"} else left + mark + " "
        if "\n" in sentence[len(body):]:
            out = out.rstrip() + "\n\n"
    return out.strip()


def _loose_mark(sentence: str, before: str) -> tuple[str, bool]:
    """The quotation mark ``sentence`` opens or closes without its other one, and whether it opens."""
    if sentence.count('"') % 2:
        return '"', before.count('"') % 2 == 0
    curly = sentence.count("“") - sentence.count("”")
    return ("“", True) if curly > 0 else ("”", False) if curly < 0 else ("", False)


__all__ = ["odd_things", "without"]
