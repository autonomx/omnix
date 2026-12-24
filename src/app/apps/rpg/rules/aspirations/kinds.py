"""Working towards it (docs/rpg/design/npc-lives.md, sections 2 and 5). Pure.

**The next thing** is the first of an aspiration's needs that isn't true in the world today (``next_need``); if that
is only time (days of practice, days at the new work, a stall's next look), nothing is started. Undertakings' choice
asks for it only of someone with no open trouble they can do something about (``choose._candidates``), under the same
caps, one undertaking a person and the rest between two. An aspiration is never a motive for a lawless kind.

**The limits** (``due``), asked before something begins: one person once in 120 days for taking up an aspiration after
the first or changing it; one settlement once in 300 days divided by its named adults (never oftener than every five)
for the same, and for beginning a ``venture`` or an ``employment`` for an aspiration (``AspirationMoved.settlement``).

**Who a town can't lose:** whoever keeps a counter stays at it (they are never given ``own_place`` or
``better_work``), and so does the only one in their settlement who heals, mends or officiates.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import AspirationMoved, StateChange
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.aspirations import nature as N
from app.apps.rpg.rules.aspirations import trades as T
from app.apps.rpg.rules.health.healers import is_healer

PERSON_DAYS = 120
SETTLEMENT_DAYS = 300
SETTLEMENT_LEAST = 5
EVENING = 18
NEEDED = {"mending": re.compile(r"\b(smith|tinker|mender|repair|cobbler|wright)", re.I),
          "officiating": re.compile(r"\b(priest|priestess|officiant|cleric|celebrant|chaplain)", re.I)}


def _part(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.aspirations_of(simulation))


def room(simulation: Mapping[str, Any], npc_id: str, pending: Sequence[Any] = ()) -> str | None:
    """Room for someone's row: "" when they have one or the part isn't full; else the row it replaces (a dead
    person's first, then one whose aspiration ended, the oldest first); None when there is none to drop.
    ``pending`` are the aspiration changes already made in this pass, rows they add and rows they drop."""
    from app.apps.rpg.foundation.state import kinship as K

    people = _d(_part(simulation).get(B.PEOPLE))
    dropped = {_s(change.replaces) for change in pending if _s(change.replaces)}
    added = {_s(change.npc_id) for change in pending}
    kept = (set(people) - dropped) | added
    if npc_id in kept or len(kept) < B.PEOPLE_MOST:
        return ""
    gone = sorted((K.alive(simulation, _s(key)), int(_d(row).get("since") or 0), _s(key))
                  for key, row in people.items() if _s(key) in kept and _s(key) not in added
                  and (not K.alive(simulation, _s(key)) or _s(_d(row).get("state")) in B.ENDED))
    return gone[0][2] if gone else None


def met(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.hero_knowledge import known_entries

    return known_entries(simulation).get(npc_id) == "met"


def keep_past(simulation: Mapping[str, Any], npc_id: str) -> int:
    return B.PAST_MOST if met(simulation, npc_id) else 1


def adults(simulation: Mapping[str, Any], settlement: str) -> int:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.undertakings.people import residents

    return sum(1 for npc in residents(simulation).get(settlement) or () if not K.is_minor(simulation, npc))


def settlement_due(simulation: Mapping[str, Any], settlement: str, day: int) -> bool:
    count = adults(simulation, settlement)
    if not count:
        return False
    last = _d(_part(simulation).get(B.TURNED)).get(settlement)
    gap = max(SETTLEMENT_LEAST, -(-SETTLEMENT_DAYS // count))
    return last is None or day - int(last) >= gap


def person_due(simulation: Mapping[str, Any], npc_id: str, day: int) -> bool:
    """Whether a new direction is due for someone: never one before, or 120 days since the last was taken."""
    row = N.row_of(simulation, npc_id)
    return not row or day - int(row.get("since") or 0) >= PERSON_DAYS


def due(simulation: Mapping[str, Any], npc_id: str, settlement: str, day: int) -> bool:
    return person_due(simulation, npc_id, day) and settlement_due(simulation, settlement, day)


def needed_work(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """What someone's work gives a settlement that it can't do without: mending, officiating, healing."""
    from app.apps.rpg.rules.occupation import role_of

    role = role_of(simulation, npc_id)
    found = {need for need, words in NEEDED.items() if words.search(role)}
    if is_healer(simulation, npc_id):
        found.add("healing")
    return found


def essential_alone(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> bool:
    """Whether they are the only one in their settlement to heal, mend or officiate (section 5)."""
    from app.apps.rpg.rules.undertakings.people import residents

    mine = needed_work(simulation, npc_id)
    if not mine:
        return False
    others = set().union(*(needed_work(simulation, person) for person in residents(simulation).get(settlement) or ()
                           if person != npc_id))
    return bool(mine - others)


def _better(simulation: Mapping[str, Any], of: Mapping[str, Any], keeper: str, place: str) -> bool:
    """Whether a place to work is better in the one way named at the start."""
    from app.apps.rpg.rules.occupation import role_of, work_of

    way = _s(of.get("way"))
    theirs = work_of(simulation, keeper)
    if way == "evenings_free":
        return bool(theirs) and not any(end > EVENING for _, end in (theirs.hours or ((8, 17),)))
    if way == "trade":
        return _s(of.get("trade")) in T.of_job(role_of(simulation, keeper))
    if way == "away_from":
        them = work_of(simulation, _s(of.get("from")))
        return keeper != _s(of.get("from")) and not (them and them.place == place)
    return False


def job_is_better(simulation: Mapping[str, Any], npc_id: str, of: Mapping[str, Any]) -> bool:
    """Whether the work they have now is better in the way their aspiration names."""
    from app.apps.rpg.rules.occupation import jobs_of

    row = _d(jobs_of(simulation).get(npc_id))
    if _s(row.get("what")) != "hand":
        return False
    return _better(simulation, of, _s(row.get("for")), _s(row.get("where")))


def _tried(row: Mapping[str, Any], day: int) -> set[tuple[str, str]]:
    """The ways that still count as tried: a refusal more than 180 days old may be asked again (section 6)."""
    from app.apps.rpg.rules.aspirations.turns import recent

    return {(_s(one.get("need")), _s(one.get("with"))) for one in recent(row, day)}


def next_need(simulation: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any]) -> tuple[str, str, str]:
    """(need, the kind that answers it, what it is about) for the first thing still missing, or ('', '', '') when
    there is nothing to start: it is reached, or only time is left."""
    from app.apps.rpg.rules.economy import ventures

    wants, of = _s(wish.get("wants")), _d(wish.get("of"))
    if wants == "learn_trade":
        trade = _s(of.get("trade"))
        if T.able(simulation, npc_id, trade) or L.has_teacher(simulation, npc_id):
            return "", "", ""
        return "teacher", "learn", trade
    if wants == "better_work":
        if job_is_better(simulation, npc_id, of):
            return "", "", ""
        if _s(of.get("way")) == "trade" and not T.able(simulation, npc_id, _s(of.get("trade"))):
            return ("", "", "") if L.has_teacher(simulation, npc_id) else ("teacher", "learn", _s(of.get("trade")))
        return "place", "employment", ""
    if wants == "own_place":
        if ventures.sells(simulation, npc_id):
            return "", "", ""
        goods = _s(of.get("goods"))
        mine = T.able_in(simulation, npc_id)
        if "shopkeeping" not in mine and not any(goods in T.MAKES[trade] for trade in mine):
            return ("", "", "") if L.has_teacher(simulation, npc_id) else ("teacher", "learn", "shopkeeping")
        return "pitch", "venture", goods
    if wants == "pass_it_on":
        if L.pupils_of(simulation, npc_id):
            return "", "", ""
        return "pupil", "learn", _s(of.get("trade"))
    if wants in ("make_peace", "be_forgiven"):
        return "go_between", "make_peace", _s(of.get("with"))
    if wants == "mastery":
        trade = _s(of.get("trade"))
        if T.master(simulation, npc_id, trade) or L.has_teacher(simulation, npc_id):
            return "", "", ""
        return "teacher", "learn", trade
    return "", "", ""


def ways(simulation: Mapping[str, Any], npc_id: str, settlement: str, need: str, kind: str, about: str,
         wish: Mapping[str, Any], module: Any, day: int) -> list[tuple[str, list[str]]]:
    """The ways the kind could take here for this need, less those already tried with that person or place, and a
    teacher at odds with their master when they won't go against him."""
    from app.apps.rpg.rules.aspirations.turns import goes_to_rival
    from app.apps.rpg.rules.undertakings.people import residents

    tried = _tried(wish, day)
    if need == "pupil":
        found = []
        for pupil in residents(simulation).get(settlement) or ():
            wanted = N.aspiration_of(simulation, pupil)
            if (pupil == npc_id or ("pupil", pupil) in tried or T.able(simulation, pupil, about)
                    or L.has_teacher(simulation, pupil) or _s(wanted.get("wants")) != "learn_trade"
                    or _s(_d(wanted.get("of")).get("trade")) not in ("", about) or N.paused(simulation, pupil)):
                continue
            found.append((about, [pupil]))
        return found
    if need == "go_between":
        from app.apps.rpg.rules.undertakings.kinds.make_peace import between

        return [(about, [one]) for one in between(simulation, npc_id, about, settlement) if (need, one) not in tried]
    if need == "teacher" and _s(wish.get("wants")) == "mastery":  # only a master teaches one already able
        return [(about, [one]) for one in residents(simulation).get(settlement) or ()
                if T.master(simulation, one, about) and (need, one) not in tried
                and L.will_teach(simulation, one, npc_id, about) and goes_to_rival(simulation, npc_id, one)]
    trades = module.means(simulation, npc_id, settlement)
    if need == "teacher":
        return [(trade, people) for trade, people in trades if trade == about and people
                and (need, people[0]) not in tried and L.will_teach(simulation, people[0], npc_id, trade)
                and goes_to_rival(simulation, npc_id, people[0])]
    if need == "place":
        return [(place, people) for place, people in trades if people and (need, place) not in tried
                and _better(simulation, _d(wish.get("of")), people[0], place)]
    if need == "pitch":
        return [(group, keys) for group, keys in trades if group == about and (need, group) not in tried]
    return []


def candidates(simulation: Mapping[str, Any], npc_id: str, settlement: str, day: int, kinds: Mapping[str, Any]
               ) -> list[tuple[dict[str, Any], Any, list[tuple[str, list[str]]]]]:
    """What someone may begin today for their aspiration: (the need as a trouble-like row, the kind, its ways)."""
    from app.apps.rpg.rules.settings import ambitions

    if not ambitions(simulation) or N.paused(simulation, npc_id):
        return []
    wish = N.aspiration_of(simulation, npc_id)
    if not wish or _s(wish.get("state")) != "pursued" or room(simulation, npc_id) is None:
        return []
    if not wish.get("kept"):
        of = N.of_for(simulation, npc_id, _s(wish.get("wants")), wish.get("of"), day)
        if not of:
            return []
        wish = {**wish, "of": of}
    need, kind, about = next_need(simulation, npc_id, wish)
    module = kinds.get(kind)
    if not need or module is None or getattr(module, "LAWLESS", False):
        return []
    if kind in ("venture", "employment") and (not settlement_due(simulation, settlement, day)
                                              or essential_alone(simulation, npc_id, settlement)):
        return []
    found = ways(simulation, npc_id, settlement, need, kind, about, wish, module, day)
    if not found:
        return []
    row = {"id": "", "who": npc_id, "kind": _s(wish.get("wants")), "about": _s(_d(wish.get("of")).get("with")),
           "sum": 0, "state": "open", "aspiration": _s(wish.get("id")), "need": need, "wish": dict(wish)}
    return [(row, module, found)]


def acting(simulation: Mapping[str, Any], row: Mapping[str, Any], kind: str, settlement: str, day: int,
           pending: Sequence[Any] = ()) -> list[StateChange]:
    """An undertaking begun for an aspiration: its row is written (what it is of settled), and a venture or an
    employment is the settlement's turn."""
    wish = _d(row.get("wish"))
    npc_id = _s(row.get("who"))
    return [AspirationMoved(npc_id=npc_id, id=_s(wish.get("id")), wants=_s(wish.get("wants")),
                            of=dict(_d(wish.get("of"))), because=dict(_d(wish.get("because"))), turn="acting",
                            cause={"undertaking": kind, "need": _s(row.get("need"))},
                            settlement=settlement if kind in ("venture", "employment") else "",
                            replaces=room(simulation, npc_id, pending) or "", keep_past=keep_past(simulation, npc_id), day=day)]


__all__ = ["PERSON_DAYS", "SETTLEMENT_DAYS", "acting", "adults", "candidates", "due", "essential_alone", "needed_work",
           "job_is_better", "keep_past", "met", "next_need", "person_due", "room", "settlement_due", "ways"]
