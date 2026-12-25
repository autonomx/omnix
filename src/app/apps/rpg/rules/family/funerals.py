"""Funerals (belief-and-culture.md, section 11; Q-484, Q-524, Q-549): one a death, a reading; attending is family's act.

A death has a funeral only where family's kin news of it was sent (``KinNewsSent``): its recipients are who remember.
It is held in the dead's first home settlement, at their creed's ``primary`` observance place there (else in the
settlement itself), on the day after the earliest due day among the recipients whose home is in that settlement (with
none, the day after the news would reach that settlement). The home culture's ``funeral`` kind and words are what the
narrator is told; they move no one.

Attending (``FuneralAttended``) is offered there on that day only, once. A recipient whose news has reached them by
then remembers it at once; any other when their own news lands (``remembered``, from family's news step), never
before. Remembering is regard +5 (reason ``funeral``) and a memory, once a recipient and death (``FuneralRemembered``
closes the wait; a recipient who died first closes it unremembered).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    FuneralAttended, FuneralRemembered, MemoryNoted, RegardChanged, StateChange,
)
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.foundation.state.settlements import settlement_at

PREFIX = "funeral:"
REGARD = 5
MINUTES = 60
DEATHS = ("killed", "died")
IMPORTANCE = 3


def _name(simulation: Mapping[str, Any], person: str) -> str:
    return _s(_d(K.people(simulation).get(person)).get("name")) or "someone"


def _records(simulation: Mapping[str, Any], death: str) -> list[tuple[str, dict[str, Any]]]:
    """The kin news of ``death``, by record id."""
    news = _d(K.family_of(simulation).get("news"))
    return [(record_id, _d(row)) for record_id, row in sorted(news.items())
            if _s(_d(row).get("about")) == death and _s(_d(row).get("event")) in DEATHS]


def funeral(simulation: Mapping[str, Any], death: str) -> dict[str, Any]:
    """The funeral of ``death``: ``{"death", "settlement", "place", "day", "kind", "words"}``; {} with no kin news,
    and in a world with no creeds and no cultures, whose play this plan never changes (section 3)."""
    from app.apps.rpg.rules.belief import creeds as C
    from app.apps.rpg.rules.belief import cultures as U
    from app.apps.rpg.rules.belief import world as W
    from app.apps.rpg.rules.family.news import due_day

    if not W.any_belief(simulation):
        return {}

    records = _records(simulation, death)
    if not records:
        return {}
    home = C.first_home(simulation, death)
    settlement = settlement_at(simulation, home) or home
    creed_id = C.creed_of(simulation, death) if W.creeds(simulation) else ""
    place = (W.primary_place(simulation, creed_id, settlement) if creed_id else "") or settlement
    dues = [int(row.get("due") or 0) for _, row in records
            if settlement and (settlement_at(simulation, _s(row.get("home"))) or _s(row.get("home"))) == settlement]
    first = records[0][1]
    day = (min(dues) if dues else due_day(simulation, int(first.get("day") or 0), _s(first.get("place")),
                                          settlement)) + 1
    custom = _d(W.culture(simulation, U.culture_of(simulation, death)).get("funeral"))
    return {"death": death, "settlement": settlement, "place": place, "day": day,
            "kind": _s(custom.get("kind")), "words": _s(custom.get("words"))}


def _attended(simulation: Mapping[str, Any], death: str, day: int) -> bool:
    family = K.family_of(simulation)
    today = _d(family.get("funerals_today"))
    return death in _d(family.get("funerals")) or (today.get("day") == day and death in (today.get("deaths") or ()))


def _here(simulation: Mapping[str, Any], place: str) -> bool:
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    return bool(place) and (here == place or settlement_at(simulation, here) == place)


def held_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The funerals held where the hero stands today and not yet attended, by the dead's id."""
    day = K.today(simulation)
    deaths = sorted({_s(row.get("about")) for row in _d(K.family_of(simulation).get("news")).values()
                     if _s(_d(row).get("event")) in DEATHS and int(_d(row).get("due") or 0) >= day - 60})
    found = [funeral(simulation, death) for death in deaths if death]
    return [row for row in found if row and row["day"] == day and _here(simulation, row["place"])
            and not _attended(simulation, row["death"], day)]


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The funerals the hero may attend here now, as (choice id, name)."""
    return [(f"{PREFIX}{row['death']}", f"attend {_name(simulation, row['death'])}'s funeral")
            for row in held_here(simulation)]


def _remembrance(simulation: Mapping[str, Any], death: str, person: str, day: int) -> list[StateChange]:
    from app.apps.rpg.rules.people_memory import memory_id, memory_per_person

    name = _name(simulation, death)
    return [RegardChanged(npc_id=person, name=_name(simulation, person), delta=REGARD, reason="funeral", deed=death),
            MemoryNoted(npc_id=person, memory_id=memory_id(day, person, f"funeral:{death}"), day=day + 1, kind="saw",
                        subject=K.HERO, event=f"funeral:{death}", text=f"The hero came to {name}'s funeral."[:160],
                        importance=IMPORTANCE, keep=memory_per_person(simulation))]


def _as_themself(simulation: Mapping[str, Any], death: str) -> str:
    """Why the hero, as they go now, can't stand at a funeral ("" when they can): it is attended with one's own face and
    under one's own name (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.intrigue import gate
    from app.apps.rpg.rules.intrigue import state as S
    from app.apps.rpg.rules.routines import present_now

    if S.worn(simulation):
        return "A funeral is attended with your own face and under your own name."
    here = present_now(simulation)[1]
    for _, record in _records(simulation, death):
        to = _s(record.get("to"))
        if to in here and gate.fooled(simulation, to):
            return f"{_name(simulation, to)} only knows {gate.called(simulation, to)} here, not you."
    return ""


def attend(simulation: Mapping[str, Any], death: str) -> RequestOutcome:
    """The hero attends ``death``'s funeral: there, on its day, once."""
    day = K.today(simulation)
    row = funeral(simulation, death)
    if not row or row["day"] != day or not _here(simulation, row["place"]):
        return RequestOutcome(lines=["There is no funeral here today."], refused=True, minutes=0)
    if _attended(simulation, death, day):
        return RequestOutcome(lines=["You have been to that funeral already."], refused=True, minutes=0)
    if stranger := _as_themself(simulation, death):
        return RequestOutcome(lines=[stranger], refused=True, minutes=0)
    made: list[StateChange] = []
    waiting: list[str] = []
    for _, record in _records(simulation, death):
        to = _s(record.get("to"))
        if record.get("status") == "due":
            waiting.append(to)
        elif record.get("status") == "delivered" and K.alive(simulation, to):
            made += _remembrance(simulation, death, to, day)
    name = _name(simulation, death)
    told = f" ({row['words']})" if row["words"] else ""
    return RequestOutcome(changes=[FuneralAttended(death=death, day=day, place=row["place"],
                                                   recipients=sorted(set(waiting))), *made],
                          lines=[f"You attend {name}'s funeral{told}."], minutes=MINUTES)


def remembered(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int, *, delivered: bool
               ) -> list[StateChange]:
    """A landing news record's recipient remembering the hero at the funeral they attended (Q-549): once, as the
    news reaches them; a recipient who died first closes the wait unremembered."""
    death, to = _s(row.get("about")), _s(row.get("to"))
    waiting = _d(_d(K.family_of(simulation).get("funerals")).get(death)).get("waiting") or ()
    if _s(row.get("event")) not in DEATHS or to not in waiting:
        return []
    return [FuneralRemembered(death=death, npc_id=to),
            *(_remembrance(simulation, death, to, day) if delivered else [])]


__all__ = ["MINUTES", "PREFIX", "REGARD", "attend", "choices", "funeral", "held_here", "remembered"]
