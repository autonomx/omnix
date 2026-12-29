"""What a person's written answer offers the hero (docs/rpg/design/dialogue.md, "The line"): only what the plan holds.

The writer is told never to offer, hand over or set out anything the plan does not hold (no meal, drink, bed or gift
the game has not got), and does now and then (the 2026-12-06 replays: "the hot pot is yours to help yourself to",
"there's a pot of broth and bread, and I'd say that's a fair offer", from a speaker who sells only repairs). An offer
can be worded any way, so the writer ends its answer with an ``OFFERS:`` line (``session/turn/dialogue.py``) listing
what it offers, each matched to what the plan holds or to nothing; the reading is a proposal, and the rules here
decide (owner, 2026-12-06: by meaning, not a list of phrases, and in the same call, within the F3 call budget). Pure.
"""
from __future__ import annotations

import json
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.dialogue.plan import DialoguePlan

MAX_OFFERS = 6  # a reading that lists more is read no further


def holdings(plan: DialoguePlan) -> list[str]:
    """What the plan holds for the speaker to offer the hero, as the reader is shown it (numbered from 1): what they
    sell (with its price when it was asked about), what they tell for a price, the work on the board they
    keep, the quest they offer, what they pay for one of theirs that ends as they speak, and what a quest's step has
    them do or hand over."""
    priced = {name: ware for name, ware in zip(plan.ware_names, plan.wares)}
    held = [f"for sale: {priced.get(name, name)}" for name in plan.sells]
    held += [f"to tell, for a price: {told}" for told in plan.for_a_price]
    held += [f"work on their board: {line}" for line in plan.board[1:]]
    if plan.quest_offer.get("title"):
        held.append(f"a quest: {plan.quest_offer['title']}")
    held += [f"their pay for what the hero did: {step['they_pay_now']}" for step in plan.settled_now
             if step.get("they_pay_now")]
    # What a quest's step has them do is theirs to do as they speak: a drink the story has them pour is no offer
    # made up, and an answer that pours it was written twice for nothing (the Hollowmere playtest).
    held += [f"what they do as the quest moves on: {row['what_follows']}" for row in plan.settled_now
             if row.get("what_follows")]
    held += [f"theirs to hand over now: {thing}" for row in plan.settled_now for thing in row.get("they_hand_over") or ()]
    return held


def read_offers(raw: Any) -> list[dict[str, Any]] | None:
    """The reader's answer, ``{"offers": [{"thing": ..., "holds": n}]}``, as a list; ``None`` when it is not one
    (no reading: the answer stands as written). Only the first JSON object is read: a line the writer added after it
    (a ``REMEMBERS:`` line, its mark misspelled) does not undo the reading."""
    text = _s(raw)
    found = text.find("{")
    try:
        answer = json.JSONDecoder().raw_decode(text, found)[0] if found >= 0 else None
    except ValueError:
        return None
    offers = _d(answer).get("offers")
    if not isinstance(offers, list):
        return None
    return [dict(row) for row in offers[:MAX_OFFERS] if isinstance(row, dict) and _s(row.get("thing")).strip()]


def offered_beyond(reading: list[dict[str, Any]], held: list[str]) -> tuple[str, ...]:
    """What the answer offers that the plan does not hold: each offer the reader matched to none of ``held`` (its
    number out of range, or not a number)."""
    beyond: list[str] = []
    for row in reading:
        number = row.get("holds")
        if not (isinstance(number, int) and not isinstance(number, bool) and 1 <= number <= len(held)):
            beyond.append(_s(row.get("thing")).strip()[:80])
    return tuple(beyond)


__all__ = ["MAX_OFFERS", "holdings", "offered_beyond", "read_offers"]
