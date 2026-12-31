"""Family's consequence step (section 3), after romance's: the ties that follow from the turn's committed changes.

- romance's ``committed`` with no partner tie to that person makes a ``couple`` tie, ``kin:committed:<person>:<day>``;
  one that already has a partner tie (any state) stands as it is (Q-398);
- ``RomanceEnded`` with a ``couple`` ends the tie, ``parted``; with a ``wed`` spouse it is the ending party's request
  to end the marriage (section 6, the marriage step); with a ``separated`` spouse nothing;
- a grandfathered conflict (Q-407) is told once, at the first turn after the upgrade, and resolved when either
  romance ends: the one left, if it remains committed, gets its ``couple`` tie of that day;
- the people the upgrade found to be children (section 4) are told once;
- ``RomanceEnded`` by a wed spouse is their request to end the marriage (``MarriageAsked``), granted by the day rule
  when it still stands the next day (Q-404); one by the hero at a wed spouse is the hero ending it;
- a ``HoldingChanged`` ending the home's holding (sold, given up, seized) loses the home the same turn (section 7).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.family_book import DEATH_CHANGES
from app.apps.rpg.foundation.state.changes import (
    ConflictResolved, ConflictTold, HoldingChanged, KinTied, KinUntied, MarriageAsked, RebandedTold,
    RegardChanged, RomanceEnded, RomanceStageChanged, StateChange,
)
from app.apps.rpg.foundation.state.kin import conflicts
from app.apps.rpg.rules.economy.property import HELD, HOUSE, OWN, RENT, holdings
from app.apps.rpg.rules.family.acts import end_marriage
from app.apps.rpg.rules.family.home import home_lost, home_of, moved_to
from app.apps.rpg.rules.family.news import estates, heard_memories, news_of, word_passing
from app.apps.rpg.rules.family.scenes import scenes


def couple_tie(npc_id: str, day: int) -> dict[str, Any]:
    a, b = sorted((K.HERO, npc_id))
    return {"id": f"kin:committed:{npc_id}:{day}", "kind": "partner", "a": a, "b": b, "state": "couple",
            "since": day, "source": "made"}


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(K.people(simulation).get(npc_id)).get("name")) or npc_id


def family_consequences(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
                        revision: int = 0, seen: Mapping[str, Any] | None = None,
                        whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """The turn's family changes (``simulation`` as romance's step leaves it) and their lines: kin's word passed, the
    turn's news sent and the estates of the dead (both read before a death's ties end, which follow), landed news
    heard, then the ties romance's vows and endings make. ``whom``: whom each took the hero for (intrigue's reading)."""
    from app.apps.rpg.rules.party.romance import stage_of

    passed = word_passing(simulation, changes)
    settled = estates(simulation, changes)
    sent = news_of(simulation, changes, seen=seen, whom=whom)
    heard = heard_memories(simulation, changes, revision=revision)
    resolved: set[str] = set()
    made: list[StateChange] = [*passed, *settled, *sent, *heard]
    ending = {change.tie_id for change in sent if isinstance(change, KinUntied)}  # a death's ties end once
    lines: list[str] = []
    held = conflicts(simulation)
    for change in changes:
        if isinstance(change, RomanceStageChanged) and change.stage == "committed":
            npc = change.npc_id
            if npc in held or K.partner_tie(simulation, K.HERO, npc):
                continue  # a conflict's later vow has no tie; an existing partner tie stands as it is
            if K.partner_free(simulation, K.HERO, "couple", other=npc) or K.partner_free(
                    simulation, npc, "couple", other=K.HERO):
                continue  # romance's ask refuses this; a vow from elsewhere makes no second partner
            made.append(KinTied(tie=couple_tie(npc, K.today(simulation))))  # family's day, not romance's (one more)
        elif isinstance(change, RomanceEnded):
            npc = change.npc_id
            tie = K.partner_tie(simulation, K.HERO, npc)
            if tie.get("state") == "couple" and _s(tie.get("id")) not in ending:
                made.append(KinUntied(tie_id=_s(tie.get("id")), day=change.day, why="parted"))
            elif tie.get("state") == "wed" and _s(tie.get("id")) not in ending:
                made += _marriage_asked(simulation, change, tie)
            if npc in held:  # the later vow ended: the earlier keeps its tie
                made.append(ConflictResolved(npc_id=npc))
                resolved.add(npc)
                lines.append(f"Only one vow binds you now: {_name(simulation, npc)} is no longer one of them.")
            elif held and tie:  # the tied vow ended: the later one, if it stands, gets its tie
                for other in sorted(set(held) - resolved):
                    resolved.add(other)
                    remains = stage_of(simulation, other) == "committed"
                    made.append(ConflictResolved(npc_id=other, tie=couple_tie(other, change.day) if remains else {}))
                    if remains:
                        lines.append(f"Only one vow binds you now: to {_name(simulation, other)}.")
    lost = _home_lost(simulation, changes, lines)
    made += lost or _home_bought(simulation, changes, lines)
    made += in_laws(simulation, changes)

    if not lost:  # a home lost this turn is no home to rest at (it would be set again from the turn's start)
        together, said = scenes(simulation, changes)  # home rests, family scenes, gifts (sections 7, 8)
        made += together
        lines += said
    for change in changes:  # a death resolves a conflict as an ending does (Q-407)
        dead = _s(getattr(change, "npc_id", "")) if change.type in DEATH_CHANGES else ""
        if not dead or not held:
            continue
        if dead in held and dead not in resolved:
            made.append(ConflictResolved(npc_id=dead))
            resolved.add(dead)
        elif dead not in held and K.partner_tie(simulation, K.HERO, dead):
            for other in sorted(set(held) - resolved):
                resolved.add(other)
                remains = stage_of(simulation, other) == "committed" and K.alive(simulation, other)
                made.append(ConflictResolved(npc_id=other, tie=couple_tie(other, K.today(simulation)) if remains
                                             else {}))
                if remains:
                    lines.append(f"Only one vow binds you now: to {_name(simulation, other)}.")
    untold = sorted(npc for npc, row in held.items() if not _d(row).get("told") and npc not in resolved)
    if untold:
        made.append(ConflictTold(npc_ids=tuple(untold)))
        lines.append("You are bound to two people. One of these must end before either can go further.")
    rebanded = _d(K.family_of(simulation).get("rebanded"))
    quiet = sorted(npc for npc, row in rebanded.items() if not _d(row).get("told"))
    if quiet:
        made.append(RebandedTold(npc_ids=tuple(quiet)))
        names = ", ".join(_name(simulation, npc) for npc in quiet)
        lines.append(f"{names}: too young for the road or the fight, they have gone home to their own.")
    return made, lines


IN_LAW_REASONS = frozenset({"in_law", "kin_word", "kin_killed", "kin_attacked", "kin_quest", "marriage_left",
                            "child_taken_in"})


def in_laws(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[StateChange]:
    """How the hero treats a spouse moves their kin (section 9, Q-391): a breach of the spouse's trust moves each
    in-law's by half, toward zero; a breaking deed against the spouse is their request to end the marriage."""
    spouse = K.current_partner(simulation, K.HERO)
    if not spouse or _s(K.partner_tie(simulation, K.HERO, spouse).get("state")) != "wed":
        return []
    relations = _d(simulation.get("relationship_state"))
    made: list[StateChange] = []
    for change in changes:
        if not (isinstance(change, RegardChanged) and change.npc_id == spouse and change.delta < 0
                and change.reason not in IN_LAW_REASONS and not change.guise and not change.held):
            continue
        if change.reason == "breaking_deed" and spouse not in _d(K.family_of(simulation).get("requests")):
            made.append(MarriageAsked(npc_id=spouse, day=K.today(simulation), why="breaking deed"))
        for kin in sorted(K.close_kin(simulation, spouse)):
            if kin != K.HERO and isinstance(relations.get(kin), Mapping) and int(change.delta / 2):
                made.append(RegardChanged(npc_id=kin, name=_name(simulation, kin), delta=int(change.delta / 2),
                                          reason="in_law"))
    return made


def _marriage_asked(simulation: Mapping[str, Any], change: RomanceEnded, tie: Mapping[str, Any]) -> list[StateChange]:
    """A wed spouse's romance ended: by them, their request to end the marriage; by the hero, the hero ending it
    (romance's ``part`` at a spouse, Q-404), with the leaver's cost."""
    if change.by == "them":
        if change.npc_id in _d(K.family_of(simulation).get("requests")):
            return []
        return [MarriageAsked(npc_id=change.npc_id, day=change.day, why=change.reason)]

    return list(end_marriage(simulation, change.npc_id, with_romance=False).changes)


def _home_lost(simulation: Mapping[str, Any], changes: Sequence[StateChange], lines: list[str]) -> list[StateChange]:
    holding = _s(home_of(simulation).get("holding_id"))
    for change in changes:
        if (isinstance(change, HoldingChanged) and holding and change.holding_id == holding
                and _s(change.record.get("state")) not in ("", "held")):
            lost, said = home_lost(simulation, K.today(simulation), _s(change.record.get("state")))
            lines += said
            return lost
    return []


def _home_bought(simulation: Mapping[str, Any], changes: Sequence[StateChange], lines: list[str]) -> list[StateChange]:
    """A house bought in the town where the hero's home is rented is their home from then on, its keeper and children
    with it."""
    home = home_of(simulation)
    rented = _d(holdings(simulation).get(_s(home.get("holding_id"))))
    if _s(rented.get("tenure")) != RENT:
        return []
    for change in changes:
        if not isinstance(change, HoldingChanged):
            continue
        row = change.record
        if (row.get("kind") == HOUSE and row.get("tenure") == OWN and row.get("state") == HELD
                and row.get("settlement") == rented.get("settlement") and change.holding_id not in holdings(simulation)):
            moved, said = moved_to(simulation, change.holding_id, row)
            lines += said
            return moved
    return []
