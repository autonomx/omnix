"""Proclamations and battle tellings (politics.md, section 24). Pure.

A committed decision or battle the hero is near is a **moment** (``moments``): a decision of the polity governing the
place the hero stands in, or one they rule, and a battle at their settlement or fought by a polity they rule, from the
last day closed. After the commit the game master's job asks the model for a telling of it: a herald's proclamation, a
soldier's account (``narration/game_master/telling_call``). The telling is a proposal (``politics_telling``) the next
turn folds in through ``fold_telling``, which checks its claims by subject (Q-14): a battle's telling may not give the
win to the side that lost or the loss to the side that won; a decision's may not say a proposal was chosen that was
not; and none may carry a number (a count, a sum, a day: code sets those). Accepted, the telling is kept on the hero's
politics record (the last ``KEPT``), shown on the polity card; refused, it is dropped with the reason.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import HeroPoliticsMoved
from app.apps.rpg.foundation.state.proposals import Folded, refused
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.authorities import sovereign_of

KEPT = 5
TEXT_MOST = 600
_WON = re.compile(r"\b(won|wins|win|victor\w*|triumph\w*|prevail\w*|carried the field|put .* to flight)\b")
_LOST = re.compile(r"\b(lost|loses|defeat\w*|routed|fled|flee\w*|broken|beaten|fell back)\b")
_DECIDED = re.compile(r"\b(decide\w*|decree\w*|pass\w*|chose|choos\w*|order\w*|proclaim\w*|resolv\w*|grant\w*)\b")
_DENIED = re.compile(r"\b(not|never|no|rejected|refused|instead of)\b")


def _names(simulation: Mapping[str, Any]) -> dict[str, str]:
    return {pid: _s(_d(row).get("name")) or pid for pid, row in S.polities(simulation).items()}


def moments(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The decisions and battles from the last day closed that the hero would hear told, by id."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.law import today
    from app.apps.rpg.rules.politics import government
    from app.apps.rpg.rules.politics.day import matter_words, proposal_words

    if not S.has_politics(simulation):
        return []
    since = today(simulation) - 1
    world = _d(_sections.world_model_of(simulation))
    location = routines.hero_location(simulation)
    here = settlement_of(world, location) or location
    near = {pid for pid, _ in government.rules(simulation)} | ({sovereign_of(simulation, here)} - {""})
    names = _names(simulation)
    places = {key: _s(_d(row).get("name")) or key for key, row in _d(world.get("locations")).items()}
    out = []
    for key, row in sorted(S.part(simulation, S.DECISIONS).items()):
        row = _d(row)
        pid = _s(row.get("polity"))
        if _int(row.get("day"), -9) < since or pid not in near or _s(row.get("outcome")) != "passed":
            continue
        out.append({"id": f"decision:{key}", "kind": "proclamation", "polity": names.get(pid, pid),
                    "issue": matter_words(simulation, row),
                    "decided": proposal_words(simulation, pid, _s(row.get("proposal")), _s(row.get("target")))})
    for wid, row in sorted(S.part(simulation, S.WARS).items()):
        last = _d(_d(row).get("last"))
        a, b = _s(_d(row).get("a")), _s(_d(row).get("b"))
        if _int(last.get("day"), -9) < since or not (_s(last.get("place")) == here or {a, b} & near):
            continue
        winner = _s(last.get("winner"))
        loser = b if winner == a else a
        out.append({"id": f"battle:{wid}:{_int(last.get('day'))}", "kind": "battle",
                    "place": places.get(_s(last.get("place")), _s(last.get("place"))),
                    "winner": names.get(winner, winner), "loser": names.get(loser, loser)})
    return out


def _works() -> list[str]:
    """The public works a telling could name, as it would: "a granary", "an infirmary"."""
    from app.apps.rpg.rules.places.authored import PUBLIC_WORKS

    return [f"{'an' if work.name[0] in 'aeiou' else 'a'} {work.name}" for work in PUBLIC_WORKS.values()]


def wrong_claims(text: str, moment: Mapping[str, Any]) -> list[str]:
    """What a telling claims that the moment does not bear out (Q-14, by subject)."""
    from app.apps.rpg.rules.politics.day import PROPOSAL_WORDS

    wrong = []
    if re.search(r"\d", text):
        wrong.append("a number (code sets counts and days)")
    for clause in re.split(r"[.;!?]|,\s*(?:but|and|while)\b", text.casefold()):
        if moment.get("kind") == "battle":
            winner, loser = _s(moment.get("winner")).casefold(), _s(moment.get("loser")).casefold()
            if _WON.search(clause) and loser and loser in clause and winner not in clause:
                wrong.append(f"{moment['loser']} did not win")
            if _LOST.search(clause) and winner and winner in clause and loser not in clause:
                wrong.append(f"{moment['winner']} did not lose")
        elif _DECIDED.search(clause) and not _DENIED.search(clause):
            decided = _s(moment.get("decided")).casefold()
            others = {words for words in _works() if words not in decided}
            for words in sorted({*PROPOSAL_WORDS.values(), *others} - {PROPOSAL_WORDS["works"]}):
                if words != decided and words.casefold() in clause and decided not in clause:
                    wrong.append(f"{words} was not decided")
    return sorted(set(wrong))


def fold_telling(document: Mapping[str, Any], payload: Mapping[str, Any]) -> Folded:
    """A telling of a moment, kept when its claims hold."""
    simulation = _d(_sections.simulation_state_of(document))
    moment = next((row for row in moments(simulation) if row["id"] == _s(payload.get("moment"))), None)
    text = " ".join(_s(payload.get("text")).split())
    if moment is None:
        return refused("no such moment now")
    if not text or len(text) > TEXT_MOST:
        return refused("no telling, or too long")
    wrong = wrong_claims(text, moment)
    if wrong:
        return refused("its claims: " + "; ".join(wrong))
    record = dict(S.part(simulation, S.HERO))
    told = [row for row in _l(record.get("tellings")) if _s(_d(row).get("moment")) != moment["id"]]
    from app.apps.rpg.rules.crime.law import today

    record["tellings"] = [*told, {"moment": moment["id"], "kind": moment["kind"], "text": text,
                                  "day": today(simulation)}][-KEPT:]
    return Folded(changes=[HeroPoliticsMoved(hero=record)])


__all__ = ["KEPT", "fold_telling", "moments", "wrong_claims"]
