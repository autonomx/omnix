"""Two members as each other sees them (party.md, 8): pair regard, and "Her or me". Pure.

Each pair of members has a regard from -50 to 50 (``party_state.pair_regard``, keyed by their ids in order). Until a
deed moves it, it is what their leanings make it: +5 for each leaning they share, -5 for each they hold opposite
(``baseline``). At each deed both saw and both judged, it moves +2 when they judge it alike and -2 when one approves
and the other objects (``pair_deeds``, from the deeds rule). Below ``SNIPING`` they snipe at camp (the banter call's).

A pair already below ``ULTIMATUM`` that the next deed splits brings an ultimatum: the member of the lower bond (on a
tie, the one who joined later) tells the hero to choose. It is a card of three answers (``answer``): keep one (the
other leaves, ``rival``), keep the one who asked (the other leaves), or refuse (the one who asked leaves). It stays
open until the next rest: resting without answering is refusing (``lapsed``). Code decides who stays; the narration
only tells it.
"""
from __future__ import annotations

from itertools import combinations
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    CompanionLeft,
    PairRegardChanged,
    StateChange,
    UltimatumAnswered,
    UltimatumOpened,
)
from app.apps.rpg.rules.party.members import active_members, bond
from app.apps.rpg.rules.player.requests import RequestOutcome

SHARED, OPPOSITE = 5, -5  # a leaning held alike, or held opposite
ALIKE, SPLIT = 2, -2  # a deed both judged alike, or one approved and the other objected
LOWEST, HIGHEST = -50, 50
SNIPING = -20  # below this they snipe at camp
ULTIMATUM = -40  # below this the next deed that splits them brings "Her or me"


def _party(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))


def key(first: str, second: str) -> str:
    """A pair's key: their ids in order."""
    return "|".join(sorted((first, second)))


def baseline(simulation: Mapping[str, Any], first: str, second: str) -> int:
    """What their leanings make of each other before any deed: +5 a shared leaning, -5 an opposite one."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    theirs = dict(profile_of(simulation, second).leanings)
    total = 0
    for name, stance in profile_of(simulation, first).leanings:
        if name in theirs:
            total += SHARED if theirs[name] == stance else OPPOSITE
    return max(LOWEST, min(HIGHEST, total))


def regard(simulation: Mapping[str, Any], first: str, second: str) -> int:
    """The pair's regard as it stands: what deeds made it, else their leanings'."""
    stored = _d(_party(simulation).get("pair_regard")).get(key(first, second))
    return int(stored) if isinstance(stored, int) and not isinstance(stored, bool) else baseline(simulation, first, second)


def ultimatum(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The open "Her or me", or {}: who asked (``npc_id``) and of whom (``rival_id``)."""
    return _d(_party(simulation).get("ultimatum"))


def _joined_order(simulation: Mapping[str, Any]) -> list[str]:
    return [_s(row.get("npc_id")) for row in active_members(simulation)]


def _asks(simulation: Mapping[str, Any], first: str, second: str, bonds: Mapping[str, int]) -> tuple[str, str]:
    """Who makes the ultimatum: the lower bond, on a tie the one who joined later; and the rival."""
    order = _joined_order(simulation)
    maker = min((first, second), key=lambda npc_id: (bonds.get(npc_id, bond(simulation, npc_id)),
                                                      -order.index(npc_id) if npc_id in order else 0))
    return maker, second if maker == first else first


def pair_deeds(simulation: Mapping[str, Any], judged: Mapping[tuple[str, str], int], *,
               bonds: Mapping[str, int], turn: int) -> tuple[list[StateChange], list[str]]:
    """What the turn's deeds did between members: ``judged`` holds each member's judgement of each deed they saw
    ((member, deed) -> the move, by sign), and ``bonds`` their bond after it. Pair regard moves; a splitting deed for a
    pair already below ``ULTIMATUM`` opens "Her or me" when none is open."""
    members = [npc_id for npc_id in _joined_order(simulation)]
    deeds = list(dict.fromkeys(deed for _, deed in judged))
    made: list[StateChange] = []
    lines: list[str] = []
    opened = bool(ultimatum(simulation))
    names = {_s(row.get("npc_id")): _s(row.get("name")) or _s(row.get("npc_id")) for row in active_members(simulation)}
    for first, second in combinations(sorted(members), 2):
        before = regard(simulation, first, second)
        now, split_by = before, ""
        for deed in deeds:
            one, other = judged.get((first, deed), 0), judged.get((second, deed), 0)
            if not one or not other:
                continue
            alike = (one > 0) == (other > 0)
            now = max(LOWEST, min(HIGHEST, now + (ALIKE if alike else SPLIT)))
            if not alike:
                split_by = split_by or deed
        if now != before:
            made.append(PairRegardChanged(first=first, second=second, regard=now, delta=now - before,
                                          deed=split_by or deeds[0]))
        if split_by and before < ULTIMATUM and not opened:
            maker, rival = _asks(simulation, first, second, bonds)
            made.append(UltimatumOpened(npc_id=maker, rival_id=rival, deed=split_by, opened_at=turn))
            lines.append(f"{names[maker]} has had enough of {names[rival]}: \"It's {names[rival]} or me.\" "
                         "You must choose before you next rest.")
            opened = True
    return made, lines


def answer(simulation: Mapping[str, Any], npc_id: str, *, refuse: bool = False) -> RequestOutcome:
    """The hero answers "Her or me": keeps ``npc_id`` (one of the two), or refuses to choose. Who leaves is the
    rules'."""
    from app.apps.rpg.rules.party.join import home

    open_ = ultimatum(simulation)
    if not open_:
        return RequestOutcome(lines=["No one has asked you to choose."], refused=True, minutes=0)
    maker, rival = _s(open_.get("npc_id")), _s(open_.get("rival_id"))
    if not refuse and npc_id not in {maker, rival}:
        return RequestOutcome(lines=["That is not one of the two you must choose between."], refused=True, minutes=0)
    leaving = maker if refuse or npc_id == rival else rival
    kept = "" if refuse else npc_id
    names = {_s(row.get("npc_id")): _s(row.get("name")) or _s(row.get("npc_id")) for row in active_members(simulation)}
    told = (f"You will not choose between them. {names.get(maker, maker)} leaves your party." if refuse
            else f"You keep {names.get(kept, kept)}. {names.get(leaving, leaving)} leaves your party.")
    return RequestOutcome([UltimatumAnswered(kept=kept, leaving=leaving),
                           CompanionLeft(npc_id=leaving, reason="rival", home_id=home(simulation, leaving))], [told])


def lapsed(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """An open ultimatum at a rest, unanswered, is refused: the one who asked leaves. One whose two are no longer
    both in the party is over, and closed (one told to wait is still in it: waiting puts off no choice)."""
    from app.apps.rpg.foundation.state.changes import RestTaken
    from app.apps.rpg.rules.routines import companions

    open_ = ultimatum(simulation)
    if not open_:
        return [], []
    maker, rival = _s(open_.get("npc_id")), _s(open_.get("rival_id"))
    if not {maker, rival} <= set(companions(simulation)):
        return [UltimatumAnswered(kept="", leaving="")], []
    if not any(isinstance(change, RestTaken) for change in changes):
        return [], []
    refused = answer(simulation, maker, refuse=True)
    return list(refused.changes), [line.replace("You will not choose between them.",
                                                "You rested without choosing.") for line in refused.lines]


__all__ = ["ALIKE", "HIGHEST", "LOWEST", "OPPOSITE", "SHARED", "SNIPING", "SPLIT", "ULTIMATUM", "answer", "baseline",
           "key", "lapsed", "pair_deeds", "regard", "ultimatum"]
