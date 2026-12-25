"""On what, and on whom, a life story opens (docs/rpg/design/life-stories.md, section 4, *Opening*; Q-1003). Pure.

``deeds`` are what the hero did in a turn for somebody's trouble or wish, or against it, with whose it is: only that
opens a story by itself. ``concern`` is what it would be about: a trouble or a wish the hero knows of, or a debt between
the two of them, still open at the turn's end. What was settled in the same moment opens nothing.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.foundation.state.aspirations_book import ENDED as WISH_OVER, WORDS
from app.apps.rpg.foundation.state.changes import (
    AspirationLearned, AspirationMoved, HeroPartChanged, LoanChanged, PeaceMoved, StateChange, TroubleEased,
)
from app.apps.rpg.rules.aspirations.further import CARRIED
from app.apps.rpg.rules.life_stories import bearing as M
from app.apps.rpg.rules.life_stories import part, who
from app.apps.rpg.foundation.state import causes_book as causes
from app.apps.rpg.rules.life_stories import events as E

TROUBLE, WISH, DEBT = M.TROUBLE, M.WISH, M.DEBT
AGAIN_DAYS = 60  # before somebody whose story is over may have one about something else
SIDING = ("take_side", "took_against")  # a side taken between two: neither for what a story is about nor against it
# What came of the hero's moves between two people, as what they did for each: (for the first, for the other).
_BETWEEN = {"ready": ("speak_for", ""), "refused": ("speak_for", ""), "mended": ("bring_together", "bring_together"),
            "worse": ("bring_together", "bring_together"), "passed": ("pass_on", "passed_to"), "sided": SIDING}
_URGED = dict(zip(WORDS, (part.FOR, part.AGAINST)))


def deeds(before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange], day: int
          ) -> list[tuple[str, dict[str, Any]]]:
    """What the hero did, in the turn's order: whose trouble or wish it was about, and ``{"id", "day", "move", "side",
    "coins", "ids"}``, and ``with`` whom for what they did between two."""
    from app.apps.rpg.rules.economy.credit import loans
    from app.apps.rpg.rules.undertakings.peace import pair_id
    from app.apps.rpg.rules.undertakings.troubles import troubles

    known = {**troubles(before), **troubles(after)}
    eased = {one.trouble_id for one in changes if isinstance(one, TroubleEased) and one.by == E.HERO}
    out: list[tuple[str, dict[str, Any]]] = []

    def did(npc_id: str, of: str, move: str, side: str, ids: Sequence[str], coins: int = 0, other: str = "") -> None:
        if npc_id and npc_id != E.HERO and (side or move in SIDING):
            out.append((npc_id, {"id": f"{move}:{of}:{day}", "day": day, "move": move, "side": side,
                                 "ids": [one for one in ids if one], **({"coins": coins} if coins else {}),
                                 **({"with": other} if other else {})}))

    for change in changes:
        if isinstance(change, HeroPartChanged) and change.did:
            row = E.undertaking_of(after, change.undertaking_id) or E.undertaking_of(before, change.undertaking_id)
            trouble_id, wish_id = E.why_ids(row)
            move = _s(change.did.get("move"))
            if move in E.GIVING and trouble_id in eased:
                continue  # the coin says it itself, below
            did(_s(_d(known.get(trouble_id)).get("who")) if trouble_id else E.leader_of(row), change.undertaking_id, move,
                part.side_of(change.did), [change.undertaking_id, trouble_id, wish_id], int(change.did.get("coins") or 0))
        elif isinstance(change, TroubleEased) and change.by == E.HERO and change.cause.get("kind") == causes.GIFT:
            did(_s(_d(known.get(change.trouble_id)).get("who")), change.trouble_id, "gift", part.FOR,
                [change.trouble_id], change.coins)
        elif isinstance(change, LoanChanged) and change.loan_id not in loans(before):
            row = _d(change.record)
            if _s(row.get("lender")) == E.HERO:
                did(_s(row.get("borrower_id")), change.loan_id, "lend", part.FOR,
                    [change.loan_id, _s(row.get("trouble"))], int(row.get("principal") or 0))
        elif isinstance(change, AspirationLearned) and change.how in WORDS:
            did(change.npc_id, change.aspiration_id, change.how, _URGED[change.how], [change.aspiration_id])
        elif isinstance(change, AspirationMoved) and change.turn == "named":  # a teacher or a pupil found for them
            did(change.npc_id, change.id, "carry" if change.step.get("hero") == CARRIED else "name_one", part.FOR,
                [change.id])
        elif isinstance(change, PeaceMoved) and change.turn in _BETWEEN:
            pair = pair_id(change.npc_id, change.other_id)
            moves = zip((change.npc_id, change.other_id), _BETWEEN[change.turn], (change.other_id, change.npc_id))
            for npc_id, move, other in reversed(list(moves)):  # the one it was done for comes last
                if move:
                    did(npc_id, pair, move, part.SIDES.get(move, ""), change.over, other=other)
    return out


def noted(kept: Mapping[str, Any], done: Sequence[tuple[str, Mapping[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    """The last things the hero did with each person, with ``done`` among them: the person they did something for
    longest ago makes room."""
    out = {npc: [dict(_d(row)) for row in _l(rows)] for npc, rows in _d(kept).items()}
    for npc, row in done:
        rows = out.get(npc, [])
        same = next((one for one in rows if one["id"] == row["id"]), None)
        if same is not None:  # the same again that day: one entry, with all its coin
            row = {**row, **({"coins": coins} if (coins := int(same.get("coins") or 0) + int(row.get("coins") or 0))
                             else {})}
        out[npc] = [*(one for one in rows if one is not same), dict(row)][-B.DEEDS_EACH:]
    while len(out) > B.DEEDS_PEOPLE:
        del out[min(out, key=lambda npc: (int(out[npc][-1].get("day") or 0), npc))]
    return out


def debts(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.economy.credit import loans

    return [{**row, "id": key} for key, row in sorted(loans(simulation).items()) if row.get("state") == "open" and (
        _s(row.get("lender")) == E.HERO and _s(row.get("borrower_id")) == npc_id
        or _s(row.get("borrower")) == E.HERO and _s(row.get("lender_id")) == npc_id)]


def concern(simulation: Mapping[str, Any], npc_id: str, ids: Collection[str] | None = None) -> dict[str, Any]:
    """``{"kind", "id", "row"}`` of what a story about them would be about, {} when there is nothing: the latest of
    their troubles the hero knows of, then what they want, then a debt with the hero. ``ids`` narrows it to what the
    hero has just had a part in."""
    found = [(TROUBLE, _s(row.get("id")), row) for row in sorted(
        who.troubles_known(simulation, npc_id), key=lambda row: (-int(row.get("since") or 0), _s(row.get("id"))))]
    if wish := who.wish_known(simulation, npc_id):
        found.append((WISH, _s(wish.get("id")), wish))
    found += [(DEBT, row["id"], row) for row in sorted(debts(simulation, npc_id), key=lambda row: (
        -int(row.get("start") or 0), row["id"]))]
    return next(({"kind": kind, "id": of, "row": dict(row)} for kind, of, row in found if ids is None or of in ids), {})


def allowed(over: Sequence[Mapping[str, Any]], npc_id: str, concern_id: str, day: int) -> bool:
    """Whether the stories that are over let this one open: the same concern only when the hero has learned something
    new about it, another only some time later or for the same reason."""
    theirs = [row for row in over if _s(row.get("npc_id")) == npc_id and not row.get("closed")]
    if any(concern_id in _l(row.get("ids")) and not row.get("again") for row in theirs):
        return False
    return not theirs or bool(theirs[-1].get("again")) or day - int(theirs[-1].get("day") or 0) >= AGAIN_DAYS


def may(simulation: Mapping[str, Any]) -> set[str]:
    """Those a story may open on, if there is something to open it on."""
    from app.apps.rpg.rules.aspirations.kinds import met

    return {npc_id for npc_id in who.reached(simulation) if met(simulation, npc_id)}


def opened(simulation: Mapping[str, Any], npc_id: str, about: Mapping[str, Any], day: int, *, by: str,
           done: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The story as it opens, from one picture of how things stand (``opened``): the concern as a copy, what the hero
    knew of the person (``picture``), and what the hero has done with them."""
    from app.apps.rpg.rules.life_stories import picture

    about = {key: about[key] for key in ("kind", "id", "row")}
    concerned = M.concern_of(about["kind"], about["id"], about["row"])
    return {"id": f"life:{npc_id}:{day}", "npc_id": npc_id, "since": day,
            "opened": {**about, "day": day, "by": by, "picture": picture.taken(simulation, npc_id, day),
                       "deeds": [dict(one) for one in done]},
            "concern": concerned, "ids": M.begun_with(concerned), "goal": "", "wording": [], "events": [], "chapters": []}


__all__ = ["AGAIN_DAYS", "DEBT", "SIDING", "TROUBLE", "WISH", "WISH_OVER", "allowed", "concern", "debts", "deeds", "may", "noted", "opened"]
