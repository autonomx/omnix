"""Stolen goods recognized (docs/rpg/design/crime-and-law.md, section 14). Pure.

- **Known to a market** (``theft_known``, for a thing with an ``act_id``): the act fell under the law of the market's
  place, the law knows of the incident (a case, known or identified), and word of it has had time to arrive there
  (the case's stored notice, ``law.notice_days``). A thing without an ``act_id`` keeps the economy's built rule.
- **Recognized by an honest seller** offered it where its theft is known: they refuse it, and report it; the case is
  identified ``recognized`` if it wasn't. A fence buys it at 40% and says nothing (built).
- **Recognized by its owner** when offered it, or when they see it worn or wielded where they are with the hero (awake):
  the incident becomes known if it wasn't, and identified ``recognized``. They don't buy back their own.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def act_of(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    act_id = _s(item.get("act_id"))
    return {**LB.act(L.state(simulation), act_id), "act_id": act_id} if act_id else {}


def case_of(simulation: Mapping[str, Any], act: Mapping[str, Any]) -> dict[str, Any]:
    law_id, act_id = _s(act.get("law_id")), _s(act.get("act_id"))
    return LB.case(L.state(simulation), law_id, R.incident_of(act_id)) if law_id and act_id else {}


def known_at(simulation: Mapping[str, Any], item: Mapping[str, Any], place_id: str) -> bool:
    """Whether word of a marked thing's theft has reached ``place_id`` under the law there."""
    act = act_of(simulation, item)
    law_id = _s(act.get("law_id"))
    if not law_id or not place_id or L.law_at(simulation, place_id) != law_id:
        return False
    case = case_of(simulation, act)
    if not case:
        return False
    since = _int(case.get("known_day"))
    return L.today(simulation) >= since + L.notice_days(simulation, case, place_id)


def recognized(simulation: Mapping[str, Any], item: Mapping[str, Any], *, known_now: bool = False, by: str = ""
               ) -> list[StateChange]:
    """The thing's theft on the record as ``recognized``: its incident known (if it wasn't, nor is by a change this
    turn: ``known_now``) and identified (if it wasn't). [] when its act fell under no law, or the case is identified
    already. ``by`` (the owner, a dealer) taken in by the look the hero wears names nobody: the case is known with that
    look, if it had none (stealth-and-intrigue.md, section 8)."""
    from app.apps.rpg.rules.intrigue import marks, tie

    act = act_of(simulation, item)
    law_id = _s(act.get("law_id"))
    if not law_id:
        return []
    case = case_of(simulation, act)
    incident_id = R.incident_of(_s(act.get("act_id")))
    fooled = marks.unnamed(simulation, by)
    if case.get("identified"):  # nothing new, unless a court was told a lie about it (section 13 there)
        from app.apps.rpg.rules.crime import perjury

        return [] if fooled else perjury.comes_out(simulation, incident_id)
    changes: list[StateChange] = []
    had = R.guise_of(simulation, law_id, incident_id)
    if fooled:
        return [] if had and (case or known_now) else [
            R.known(law_id, incident_id, _s(act.get("kind")), act_id=_s(act.get("act_id")),
                    place_id=_s(act.get("place_id")), victim_id=_s(act.get("victim_id")), value=_int(act.get("value")),
                    day=L.today(simulation), simulation=simulation, guise=had or marks.shown_now(simulation, [by]))]
    if had:
        return tie.at_once(simulation, act, how="recognized") if _d(act.get("guise")) else tie.tie(
            simulation, law_id, _s(had.get("look")), how="recognized")
    if not case and not known_now:
        changes.append(R.known(law_id, incident_id, _s(act.get("kind")), act_id=_s(act.get("act_id")),
                               place_id=_s(act.get("place_id")), victim_id=_s(act.get("victim_id")),
                               value=_int(act.get("value")), day=L.today(simulation), simulation=simulation))
    return [*changes, *R.identify(simulation, law_id=law_id, incident_id=incident_id, kind=_s(act.get("kind")),
                                  how="recognized", value=_int(act.get("value")), sacred=R.sacred(simulation, act))]


def owner_of(item: Mapping[str, Any]) -> str:
    return _s(item.get("stolen_owner"))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(L.world_of(simulation).get("npcs")).get(npc_id)).get("name")) or "someone"


def offered_to_owner(simulation: Mapping[str, Any], item: Mapping[str, Any], buyer_id: str
                     ) -> tuple[list[StateChange], list[str]] | None:
    """The thing offered to the one it was stolen from: they know it, won't buy it, and it goes on the record. None
    when ``buyer_id`` is not its owner."""
    if not buyer_id or owner_of(item) != buyer_id or not _s(item.get("act_id")):
        return None
    name = _s(item.get("name")) or "thing"
    return (recognized(simulation, item, by=buyer_id),
            [f"{_name(simulation, buyer_id)} stares at the {name}: it is theirs, stolen from them, and they will "
             "not pay for their own. They mean to tell the watch."])


def refused_by_seller(simulation: Mapping[str, Any], item: Mapping[str, Any], place_id: str, seller_id: str = ""
                      ) -> tuple[list[StateChange], list[str]] | None:
    """An honest seller offered a marked thing whose theft is known here: refused, and reported. None otherwise."""
    if not known_at(simulation, item, place_id):
        return None
    name = _s(item.get("name")) or "thing"
    return (recognized(simulation, item, by=seller_id),
            [f"No honest dealer here will touch the {name}: word of its theft has gone round, and the dealer sends "
             "word to the watch."])


def seen_worn(simulation: Mapping[str, Any], *, pending: Sequence[StateChange] = ()
              ) -> tuple[list[StateChange], list[str]]:
    """Owners who see their stolen things on the hero, worn or wielded, where they are with the hero (awake): each
    thing recognized once (its case identified), with what ``pending`` (the same tick's changes) already records."""
    from app.apps.rpg.foundation.state.changes import IncidentKnown, OffenceIdentified

    known_now = {change.incident_id for change in pending if isinstance(change, IncidentKnown)}
    identified_now = {change.incident_id for change in pending if isinstance(change, OffenceIdentified)}
    from app.apps.rpg.rules.crime import notice as N
    from app.apps.rpg.rules.interactions.items import inventory_items, is_worn

    present = set(N.present(simulation, "").awake)
    changes: list[StateChange] = []
    lines: list[str] = []
    seen: set[str] = set()
    for item in inventory_items(simulation):
        owner, act_id = owner_of(item), _s(item.get("act_id"))
        incident = R.incident_of(act_id)
        if (not owner or owner not in present or act_id in seen or incident in identified_now
                or not is_worn(simulation, item)):
            continue
        made = recognized(simulation, item, known_now=incident in known_now, by=owner)
        if not made:
            continue
        seen.add(act_id)
        changes += made
        lines.append(f"{_name(simulation, owner)} sees the {_s(item.get('name')) or 'thing'} on you and knows it for "
                     "their own, stolen from them.")
    return changes, lines


__all__ = ["act_of", "case_of", "known_at", "offered_to_owner", "owner_of", "recognized", "refused_by_seller",
           "seen_worn"]
