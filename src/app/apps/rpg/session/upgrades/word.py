"""Version 53 (docs/rpg/design/news-and-reputation.md, section 15): word.

What a campaign is given once:

- **The section,** ``simulation_state.word``, every key present. A campaign with no turn played (a new one, built at an
  older version and upcast) begins with word: its record complete. One already running is marked ``upgraded``, with
  everyone in the world's people at the upgrade (``people_before``) and those already dead (``dead_before``): deeds done
  before it left no record (sections 7, 9).
- **Its rumours, moved:** each group of copies sharing a stem becomes one word, ``act: told``, its source, text and text
  id and the facts its beat set, with one ``release`` per settlement that held a copy, on the upgrade day, reaching
  only itself; a copy at a place in no settlement goes to the nearest settlement by open path. The hero's ``heard`` for
  a rumour any copy of which was heard: band ``here``, as named as it was told. ``active_rumors`` is then gone.
- **Crime's notice** for each open case without one, from today's figures (the old ``word_days`` over every route, two
  way, 60 minutes where a time can't be read), so no warrant already known somewhere stops being known, or starts.

No word is made for the past: deeds already done stay in memories, and fame starts at 0. Deterministic and
idempotent: a document with the section is left as it is.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.settlements import settlement_of

MINUTES_PER_DAY = 24 * 60
OLD_NO_ROUTE_DAYS = 3


def _clock(simulation: dict[str, Any]) -> int:
    value = _d(simulation.get("environment")).get("absolute_minutes")
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def legacy_word_days(world: dict[str, Any], from_place: str, to_place: str) -> int:
    """The law's word before version 53 (crime-and-law.md): 0 within one settlement, else the shortest route's days
    over every route, at least 1; 3 with no route."""
    from app.apps.rpg.rules.crime.law import route_minutes

    one, other = settlement_of(world, from_place) or from_place, settlement_of(world, to_place) or to_place
    if one == other:
        return 0
    minutes = route_minutes(world, from_place, to_place)
    if minutes is None:
        return OLD_NO_ROUTE_DAYS
    return max(1, -(-minutes // MINUTES_PER_DAY))


def _notices(simulation: dict[str, Any]) -> None:
    from app.apps.rpg.foundation.state import law_book as LB
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.word.travel import unit

    law = _sections.law_of(simulation)
    if not isinstance(law, dict):
        return
    world = _d(_sections.world_model_of(simulation))
    cases = _d(law.get(LB.CASES))
    for law_id, held in sorted(cases.items()):
        if not isinstance(held, dict):
            continue
        places = sorted({_s(row.get("location_id")) for row in L.rows(world) if L.law_of_row(row) == law_id} - {""})
        for incident_id, case in sorted(held.items()):
            if not isinstance(case, dict) or case.get("status") != LB.OPEN or case.get("notice"):
                continue
            origin = _s(case.get("place_id"))
            notice: dict[str, int] = {}
            for place in places:
                notice.setdefault(unit(world, place), legacy_word_days(world, origin, place))
            held[incident_id] = {**case, "notice": {key: notice[key] for key in sorted(notice)}}


def _settlement_for(simulation: dict[str, Any], place: str) -> str:
    from app.apps.rpg.rules.word.travel import nearest_settlement

    world = _d(_sections.world_model_of(simulation))
    return settlement_of(world, place) or nearest_settlement(simulation, place)[0]


def _rumours(simulation: dict[str, Any], section: dict[str, Any], day: int) -> None:
    from app.apps.rpg.rules.routines import beat_by_address
    from app.apps.rpg.rules.word.records import word_row

    groups: dict[str, list[dict[str, Any]]] = {}
    for row in _l(_sections.active_rumors_of(simulation)):
        row = _d(row)
        stem = _s(row.get("rumour_id")).partition("@")[0]
        if stem and (_s(row.get("text")) or _s(row.get("text_id"))):
            groups.setdefault(stem, []).append(row)
    minute = day * MINUTES_PER_DAY
    for stem, rows in groups.items():
        places = [_s(row.get("place_id")) for row in rows if _s(row.get("place_id"))]
        settlements = list(dict.fromkeys(settlement for settlement in (_settlement_for(simulation, place)
                                                                       for place in places) if settlement))
        beat = beat_by_address(simulation, _s(rows[0].get("text_id")))
        facts = [{"fact": _s(_d(fact).get("fact")), "to": _s(_d(fact).get("told_to")) or "near"}
                 for fact in _l(_d(beat).get("sets")) if _s(_d(fact).get("fact"))]
        text = _s(rows[0].get("text")) or _s(_d(beat).get("rumour"))
        word = word_row(word_id=stem, act="told", day=day, minute=minute, source=_s(rows[0].get("source")) or "rumour",
                        place=places[0] if places else "", settlement=settlements[0] if settlements else "",
                        text=text, text_id=_s(rows[0].get("text_id")), facts=facts, told_at=places)
        word["transmissions"] = [{"kind": "release", "origin": settlement, "day": day, "weight": 1, "named": True,
                                  "start_band": "here", "teller": "world", "reach": {settlement: day},
                                  "days": {settlement: 0}} for settlement in settlements]
        section["words"][stem] = word
        if any(row.get("heard") is True for row in rows) and settlements:
            section["heard"][stem] = {"band": "here", "named": True, "day": day, "settlement": settlements[0],
                                      "how": "asked"}


def upgrade_word(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import word_book as S

    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict) or isinstance(_sections.word_of(simulation), dict):
        return document
    day = _clock(simulation) // MINUTES_PER_DAY
    section = S.empty()
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    if _sections.turn_count_of(document) > 0:  # a running campaign: its deeds before now left no record
        section[S.RECORDS] = {"upgraded": True, "day": day, "people_before": sorted(people),
                              "dead_before": sorted(npc for npc, row in people.items()
                                                    if isinstance(row, dict) and row.get("dead") is True)}
    else:
        section[S.RECORDS] = {**section[S.RECORDS], "day": day}
    _rumours(simulation, section, day)
    simulation.pop("active_rumors", None)
    _notices(simulation)
    simulation["word"] = section
    return document


__all__ = ["legacy_word_days", "upgrade_word"]
