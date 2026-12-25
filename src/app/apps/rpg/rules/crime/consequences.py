"""What people make of the hero's crimes: memories and regard (docs/rpg/design/crime-and-law.md, section 7, "One
owner for each consequence"). Pure.

``crime_consequences`` is the consequence step owned here (``session/turn/run.py``, just before ``witnessed``): it
reads only committed changes. The record, the fine and standing are ``record.identify``'s; the companions' bond is
``party_deeds``'s; an attack keeps the fight's own ``attacked`` and ``saw_an_attack``.

- **Regard:** theft or pickpocketing -15 for the victim and -5 for others who noticed; a return -5 (the owner).
- **Memories** (``kind="saw"``): ``stole`` (4 victim / 3 other), ``tried_to_steal`` (3 / 2), ``returned`` (3, the
  owner). The act's ``outcome`` picks between the deed and its try.
- **Places** (section 6): a trespass or a break-in, -5 for each who noticed (on entering, or coming on the hero later:
  ``ActNoticed``), with ``trespassed`` or ``broke_in`` (``tried_to_break_in`` for a lock that held); leaving after
  being asked to, -5 more and ``warned_off`` for whoever asked.
- **A building set on fire** (building-and-places.md, 4.2): -30 for its owner and -15 for others who noticed, with
  ``set_fire`` (5 / 4) or ``tried_to_set_fire`` (4 / 3).
- **Cheating at a game** (leisure.md, 2.5): -10 for the opponent who noticed and -5 for others, with ``cheated`` (3 / 3)
  or ``tried_to_cheat`` (3 / 2). An opponent who noticed has lost nothing, so they are never robbed by it.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    ActNoticed,
    ItemsReturned,
    MemoryNoted,
    OffenceSettled,
    QuestStatusChanged,
    RegardChanged,
    StateChange,
    VisitChanged,
)
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules.crime import law as L

STOLE = "stole"
TRIED_TO_STEAL = "tried_to_steal"
RETURNED = "returned"
TRESPASSED = "trespassed"
BROKE_IN = "broke_in"
TRIED_TO_BREAK_IN = "tried_to_break_in"
SET_FIRE = "set_fire"
TRIED_TO_SET_FIRE = "tried_to_set_fire"
CHEATED = "cheated"
TRIED_TO_CHEAT = "tried_to_cheat"
WARNED_OFF = "warned_off"
ARRESTED = "arrested"
JAILED = "jailed"
BRIBED = "bribed"
# (the victim's, anyone else's) importance (section 7)
IMPORTANCE = {STOLE: (4, 3), TRIED_TO_STEAL: (3, 2), RETURNED: (3, 3), TRESPASSED: (2, 2), BROKE_IN: (3, 3),
              TRIED_TO_BREAK_IN: (2, 2), WARNED_OFF: (2, 2), ARRESTED: (3, 3), JAILED: (2, 2), BRIBED: (3, 3),
              SET_FIRE: (5, 4), TRIED_TO_SET_FIRE: (4, 3), CHEATED: (3, 3), TRIED_TO_CHEAT: (3, 2)}
REGARD = {"theft": (-15, -5), "pickpocket": (-15, -5), "trespass": (-5, -5), "break_in": (-5, -5),
          "burn": (-30, -15), "cheat": (-10, -5)}
RETURN_REGARD = -5
STEALING = frozenset({"theft", "pickpocket"})
ENTERING = frozenset({"trespass", "break_in"})
AT_A_PLACE = ENTERING | {"burn"}  # done to a place, not a person
_EVENTS = {"trespass": (TRESPASSED, TRESPASSED), "break_in": (BROKE_IN, TRIED_TO_BREAK_IN),
           "burn": (SET_FIRE, TRIED_TO_SET_FIRE)}  # each one's deed and its try
_VERBS = {TRESPASSED: "came into", BROKE_IN: "forced the lock of", TRIED_TO_BREAK_IN: "tried the lock of",
          SET_FIRE: "set fire to", TRIED_TO_SET_FIRE: "tried to set fire to"}
WARNED_REGARD = -5


def _what(simulation: Mapping[str, Any], act: ActCommitted) -> str:
    taken = [_d(row) for row in act.taken]
    if act.kind == "pickpocket":
        return "coin"
    names = [_s(_d(row).get("name")) for row in taken]
    if not any(names):
        from app.apps.rpg.rules.interactions.items import inventory_items

        pack = {_s(_d(row).get("item_id")): _s(_d(row).get("name")) for row in inventory_items(simulation)}
        names = [pack.get(_s(row.get("item_id")), "") for row in taken]
    named = [name for name in names if name]
    return named[0] if named else "something"


def crime_consequences(simulation: Mapping[str, Any], applied: Sequence[StateChange], *, revision: int
                       ) -> tuple[list[StateChange], list[str]]:
    """The memories and regard of the turn's crimes, from the committed ``ActCommitted`` and ``ItemsReturned``."""
    from app.apps.rpg.rules.people_memory import memory_id, memory_per_person, today

    people = people_of(simulation)
    keep = memory_per_person(simulation)
    day = today(simulation)
    out: list[StateChange] = []

    def name_of(npc_id: str) -> str:
        return _s(_d(people.get(npc_id)).get("name")) or npc_id

    def note(npc_id: str, event: str, text: str, *, victim: bool, subject: str = "hero") -> None:
        if npc_id in people:
            out.append(MemoryNoted(npc_id=npc_id, memory_id=memory_id(revision, npc_id, f"crime:{event}"), day=day,
                                   kind="saw", subject=subject, event=event, text=text[:160],
                                   importance=IMPORTANCE[event][0 if victim else 1], keep=keep))

    def doer_of(act: Mapping[str, Any]) -> str:
        """Who did it, as whoever saw it says: the hero, or the companion whose power it was (powers.md, 8)."""
        return f"{name_of(_s(act.get('doer')))}, who travels with the hero," if _s(act.get("doer")) else "the hero"

    def at_a_place(npc: str, act: Mapping[str, Any]) -> None:
        """One who noticed the hero where they may not be, at a lock, or setting a fire."""
        if npc not in people:
            return
        kind = _s(act.get("kind"))
        event = _EVENTS[kind][0 if act.get("outcome") == "done" else 1]
        place = world_view(simulation).place(_s(act.get("place_id"))).name
        is_victim = npc == _s(act.get("victim_id"))
        where = "my place" if is_victim else place or "a place"
        note(npc, event, f"I saw {doer_of(act)} {_VERBS[event]} {where}" + (" uninvited." if event == TRESPASSED else "."),
             victim=is_victim)
        victim_delta, other_delta = REGARD[kind]
        out.append(RegardChanged(npc_id=npc, name=name_of(npc), delta=victim_delta if is_victim else other_delta,
                                 reason=f"crime:{kind}"))

    for change in applied:
        if isinstance(change, ActCommitted) and change.kind in STEALING:
            event = STOLE if change.outcome == "done" else TRIED_TO_STEAL
            what = _what(simulation, change)
            victim_name = name_of(change.victim_id) if change.victim_id in people else "a stall"
            victim_delta, other_delta = REGARD[change.kind]
            for row in change.decisions:
                npc = _s(_d(row).get("npc_id"))
                if npc not in people:
                    continue
                is_victim = npc == change.victim_id
                verb = "stole" if event == STOLE else "tried to steal"
                who = doer_of(change.model_dump())
                text = (f"{who[:1].upper()}{who[1:]} {verb} {what} from me." if is_victim else
                        f"I saw {who} {verb} {what} from {victim_name}.")
                note(npc, event, text, victim=is_victim)
                out.append(RegardChanged(npc_id=npc, name=name_of(npc), delta=victim_delta if is_victim else other_delta,
                                         reason=f"crime:{change.kind}"))
        elif isinstance(change, ActCommitted) and change.kind == "cheat":
            event, tried = (CHEATED, "cheat") if change.outcome == "done" else (TRIED_TO_CHEAT, "try to cheat")
            for npc in (_s(_d(row).get("npc_id")) for row in change.decisions):
                if npc not in people:
                    continue
                is_victim = npc == change.victim_id
                note(npc, event, "The hero tried to cheat me at a game." if is_victim else
                     f"I saw the hero {tried} {name_of(change.victim_id)} at a game.", victim=is_victim)
                out.append(RegardChanged(npc_id=npc, name=name_of(npc), delta=REGARD["cheat"][0 if is_victim else 1],
                                         reason="crime:cheat"))
        elif isinstance(change, ActCommitted) and change.kind in AT_A_PLACE:
            for row in change.decisions:
                at_a_place(_s(_d(row).get("npc_id")), change.model_dump())
        elif isinstance(change, ActNoticed):
            act = LB.act(L.state(simulation), change.act_id)
            if _s(act.get("kind")) in AT_A_PLACE:
                at_a_place(change.npc_id, act)
        elif isinstance(change, VisitChanged) and change.visit is None and change.ended.get("warned"):
            act = LB.act(L.state(simulation), _s(change.ended.get("act_id")))
            asked = next((_s(_d(row).get("npc_id")) for row in act.get("decisions") or ()
                          if _d(row).get("decision") == "warn"), "")
            if asked in people:
                place = world_view(simulation).place(_s(act.get("place_id"))).name
                note(asked, WARNED_OFF, f"I had to send the hero out of {place or 'my place'}.", victim=True)
                out.append(RegardChanged(npc_id=asked, name=name_of(asked), delta=WARNED_REGARD,
                                         reason="crime:warned_off"))
        elif isinstance(change, QuestStatusChanged) and change.status == "completed":
            out += pardoned(simulation, change.quest_id)
        elif isinstance(change, ItemsReturned) and change.by == "hero" and change.owner_id in people:
            act = LB.act(L.state(simulation), change.act_id)
            note(change.owner_id, RETURNED, "The hero gave back what they had stolen from me.", victim=True)
            if act:
                out.append(RegardChanged(npc_id=change.owner_id, name=name_of(change.owner_id), delta=RETURN_REGARD,
                                         reason="crime:returned"))
    return out, []


def pardon_of(simulation: Mapping[str, Any], quest_id: str) -> str:
    """The law a quest's completion pardons (its row's ``pardon``, section 11), or ""."""
    from app.apps.rpg.foundation.state import access as _sections

    for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        if _s(row.get("quest_id") or row.get("id")) == quest_id:
            law_id = _s(row.get("pardon"))
            return law_id if law_id in L.watch_laws(L.world_of(simulation)) else ""
    return ""


def pardoned(simulation: Mapping[str, Any], quest_id: str) -> list[StateChange]:
    """A pardon quest done: every open offence of its law settled ``pardoned``; the tick then withdraws its bounty."""
    law_id = pardon_of(simulation, quest_id)
    settled = [_s(row.get("incident_id")) for row in L.open_offences(simulation, law_id)] if law_id else []
    return [OffenceSettled(law_id=law_id, incident_ids=settled, how="pardoned")] if settled else []


def deeds_of(applied: Sequence[StateChange]) -> list[tuple[str, str]]:
    """The crimes the members with the hero saw, as (kind, act id), for ``party_deeds``' table (section 13)."""
    return [(change.kind, change.act_id) for change in applied
            if isinstance(change, ActCommitted) and change.companions]


__all__ = ["IMPORTANCE", "REGARD", "crime_consequences", "deeds_of"]

_ = _l
