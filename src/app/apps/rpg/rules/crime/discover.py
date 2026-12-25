"""A theft, a fire and a killing nobody saw (docs/rpg/design/crime-and-law.md, section 12). Pure.

What the hero did unseen is found later, in the law's tick: a short count, an empty strongbox or a missing floor thing
when the one robbed (or the place's household) is next there awake; a forced lock when its owner next comes; a
finished person when anyone's day next brings them there; a building set on fire (building-and-places.md, 4.2) by
anyone awake in its settlement. Each is ``IncidentKnown``, discovered and anonymous: the law
knows it happened, not who did it, so no warrant and no fine. It keeps the act's own incident id, so a later report or
recognition identifies the same case. Word of it goes about the place and its settlement, with no name.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules import whose_place
from app.apps.rpg.rules.crime import record as R
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.world_view import WorldView
from app.apps.rpg.foundation.state.settlements import settlement_of

FOUND = frozenset({"theft", "break_in", "burn", "killing", "jailbreak"})
WORD = {"theft": "Someone robbed {victim} at {place}, and nobody saw who.",
        "break_in": "Someone forced a lock at {place}, and nobody saw who.",
        "burn": "Someone set fire to {place}, and nobody saw who.",
        "killing": "{victim} was found dead at {place}, and nobody saw who did it.",
        "jailbreak": "Someone broke a prisoner out of the cells at {place}, and nobody saw who."}
FOUND_LINE = {"theft": "{finder} finds something missing, and looks around.",
              "break_in": "{finder} finds the lock forced.",
              "burn": "{finder} finds that the fire was set.",
              "killing": "{finder} finds the body.",
              "jailbreak": "{finder} finds a cell standing open."}


def _finders(world: Mapping[str, Any], act: Mapping[str, Any]) -> list[str]:
    """Who would find it: for a theft or a forced lock, the one robbed and the place's household; for a cell that
    stands empty, the law's own guards too; for a killing or a fire, anyone
    (``[]``)."""
    if _s(act.get("kind")) in {"killing", "burn"}:
        return []
    victim = _s(act.get("victim_id"))
    if _s(act.get("kind")) == "jailbreak":
        guards = [_s(npc) for row in L.rows(world) if L.law_of_row(row) == act.get("law_id") for npc in _l(row.get("npc_ids"))]
        return list(dict.fromkeys([*guards, *whose_place.household(world, _s(act.get("place_id")))]))
    return list(dict.fromkeys([*([victim] if victim else []), *whose_place.household(world, _s(act.get("place_id")))]))


def _settlement_places(world: Mapping[str, Any], place_id: str) -> list[str]:
    settlement = settlement_of(world, place_id)
    if not settlement:
        return [place_id]
    return [place_id, *sorted(other for other in _d(world.get("locations"))
                              if other != place_id and settlement_of(world, other) == settlement)]


def discoveries(simulation: Mapping[str, Any], *, before: int, after: int, pending: Sequence[StateChange] = ()
                ) -> tuple[list[StateChange], list[str]]:
    """The tick's part: the hero's unseen acts found by ``after``, each an anonymous incident and a rumour; never one
    ``pending`` (the tick's earlier steps) already makes known."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.word import records as word_records
    from app.apps.rpg.foundation.state import word_book as word_state
    from app.apps.rpg.rules.word.travel import unit

    section = L.state(simulation)
    world = L.world_of(simulation)
    people = _d(world.get("npcs"))
    party = set(routines.companions(simulation))
    where: dict[str, Any] | None = None
    here = routines.hero_location(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    known_now, _ = R.pending_cases(pending)
    for act_id, act in sorted(_d(section.get(LB.ACTS)).items()):
        act = _d(act)
        kind, law_id, place = _s(act.get("kind")), _s(act.get("law_id")), _s(act.get("place_id"))
        if kind not in FOUND or not law_id or not place or act.get("outcome") != "done":
            continue
        if (_int(act.get("minute")) >= after or LB.case(section, law_id, R.incident_of(act_id))
                or R.incident_of(act_id) in known_now):
            continue
        if kind == "theft" and not act.get("taken"):
            continue
        if any(_s(_d(row).get("npc_id")) == _s(act.get("victim_id")) for row in act.get("decisions") or ()):
            continue  # the one robbed saw it, and decided what to do about it (section 7)
        if where is None:
            where = routines.whereabouts(simulation, after, since=before)
        wanted = _finders(world, act)
        dead = _s(act.get("victim_id")) if kind == "killing" else ""
        seen_from = set(_settlement_places(world, place)) if kind == "burn" else {place}  # a fire shows across a town
        finder = next((npc for npc, at in sorted(where.items()) if at.location_id in seen_from and npc in people
                       and npc not in party and npc != dead and (not wanted or npc in wanted)
                       and not N.asleep(world, npc, after)), "")
        if not finder:
            continue
        incident = R.incident_of(act_id)
        changes.append(R.known(law_id, incident, kind, act_id=act_id, how="discovered", place_id=place,
                               victim_id=_s(act.get("victim_id")), value=_int(act.get("value")),
                               day=after // L.MINUTES_PER_DAY, simulation=simulation))
        names = {"victim": _s(_d(people.get(_s(act.get("victim_id")))).get("name")) or "someone",
                 "place": WorldView(world).place(place).called("a place"),
                 "finder": _s(_d(people.get(finder)).get("name")) or "Someone"}
        # Word of it (news-and-reputation.md, section 9): the deed's word, struck or unseen, gets a ``found``
        # transmission from its settlement, named for no one; a killing's is its death's. One not made yet (found in
        # the turn it was done, before the deed step; or done before word) is made here as the hero's own deed.
        victim = _s(act.get("victim_id"))
        word_id = f"death:{victim}" if kind == "killing" and victim else f"crime:{incident}"
        day = after // L.MINUTES_PER_DAY
        settlement = unit(world, place)
        records = word_state.records(simulation)
        before_word = records.get("upgraded") is True and _int(act.get("day")) < _int(records.get("day"))
        if before_word and not word_records.exists(simulation, word_id, changes):
            # an act from before word (an upgraded campaign): no word for the past, only the town's talk of it
            changes += word_records.told(simulation, word_id, WORD[kind].format(**names),
                                         _settlement_places(world, place), source="crime", day=day, minute=after,
                                         named=False, hero_hears=False, pending=changes)[0]
        elif not word_records.exists(simulation, word_id, changes):
            deed = "finished" if kind == "killing" else "robbed" if kind in {"theft", "pickpocket"} else (
                "burned" if kind == "burn" else "offence")
            about = [place] if kind == "burn" else [victim] if victim else []
            changes.append(word_records.made(word_records.word_row(
                word_id=word_id, act=deed, day=_int(act.get("day")), minute=_int(act.get("minute")), source="crime",
                actor="hero", subjects=about, place=place, settlement=settlement,
                base_weight=word_records.base_weight(simulation, deed, about),
                described="", incident=incident)))  # nobody saw who: told as "someone"
        if not before_word:
            changes += word_records.found(simulation, word_id, settlement=settlement, day=day, minute=after,
                                          pending=changes)
        if place == here:
            lines.append(FOUND_LINE[kind].format(**names))
    return changes, lines


__all__ = ["FOUND", "discoveries"]
