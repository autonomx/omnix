"""Word brought by travellers (living-world.md, section 3; Q-444 to Q-450). Pure.

Someone who comes from another settlement brings what their town was telling: a ``brought`` transmission, with its
``carrier``, released at the one settlement they come to on the day they come, and going no further. That is the
difference from the hero's ``carried`` (Q-421), which travels on by the word's weight.

- **What is brought:** the origin's tellings at ``here`` or ``near``, not by a brought transmission (a brought telling
  is never brought on), not held, of a word that still has a brought transmission left (at most ``BROUGHT_MOST``) and
  whose drop clock still runs, and improving on the destination; most notable first, then the newest.
- **Its band:** the worse of the origin's band one step down and the journey's own (``band_of_days``); naming as the
  bands keep it.
- **The carriers:** a caravan (its cargo taken at its departure, told at its arrival; ``caravans``, in word's day),
  a person a beat or the game master moves (``moved``, from the place before the move), and a traveller met on the
  road (``traveller_tells``: a hearing, ``how`` ``traveller``, never a transmission).
- **A lost caravan** brings nothing: its loss is word of its own at the destination, released on the day it was due.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, WordCaravansRead, WordTransmitted
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy.caravans import ARRIVED, LOST
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules.word.day import DROP_DAYS

KIND = "brought"
BROUGHT_MOST = 3  # brought transmissions a word has in all (Q-445)
CARAVAN_BRINGS, PERSON_BRINGS, TRAVELLER_TELLS = 3, 2, 2  # first values, tuned by the playthrough suite
CARGO_MOST = 6  # twice what a caravan brings: by its arrival the destination may have some already
PASSED_ON = ("here", "near")  # the tellings a carrier passes on
LOST_PREFIX = "caravan_lost:"


def step_down(band: str) -> str:
    bands = S.BANDS
    return bands[min(len(bands) - 1, (bands.index(band) if band in bands else 0) + 1)]


def brought_band(origin_band: str, journey_days: int) -> str:
    return Tl.worse(step_down(origin_band), Tl.band_of_days(max(0, int(journey_days))))


def _pending_sent(pending: Sequence[StateChange]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for change in pending:
        if isinstance(change, WordTransmitted):
            out.setdefault(change.word_id, []).append(dict(change.transmission))
    return out


def _row(simulation: Mapping[str, Any], word_id: str, sent: Mapping[str, list[dict[str, Any]]]) -> dict[str, Any]:
    row = S.word(simulation, word_id)
    if not row:
        return {}
    return {**row, "transmissions": [*S.transmissions(row), *sent.get(word_id, ())]}


def brought_count(row: Mapping[str, Any]) -> int:
    return sum(1 for item in S.transmissions(row) if _s(item.get("kind")) == KIND)


def clock_runs(row: Mapping[str, Any], day: int) -> bool:
    """Whether a word's drop clock (Q-425) still runs on ``day``: its last arrival plus ``DROP_DAYS`` not before it."""
    arrivals = [when for item in S.transmissions(row) for when in _d(item.get("reach")).values()
                if isinstance(when, int) and not isinstance(when, bool)]
    last = max(arrivals) if arrivals else int(row.get("day") or 0)
    return last + DROP_DAYS >= day


def candidates(simulation: Mapping[str, Any], origin: str, day: int, *, most: int | None = None,
               pending: Sequence[StateChange] = ()) -> list[dict[str, Any]]:
    """What ``origin`` was telling on ``day`` that a carrier passes on, most notable first, then the newest: each
    ``{word, band, named, weight}``. ``most``: a caravan's cargo, packed before what its destination will have is known;
    a person or a traveller is read as they come, so theirs isn't cut here. ``pending``: changes of this step not yet
    reduced (the day's releases)."""
    if not origin:
        return []
    sent = _pending_sent(pending)
    held = S.part(simulation, S.HELD)
    found = []
    for word_id in sorted(set(S.words(simulation)) | set(sent)):
        row = _row(simulation, word_id, sent)
        if not row or word_id in held or brought_count(row) >= BROUGHT_MOST or not clock_runs(row, day):
            continue
        own = {**row, "transmissions": [item for item in S.transmissions(row) if _s(item.get("kind")) != KIND]}
        told = Tl.telling(own, origin, day)
        if not told or told["band"] not in PASSED_ON:
            continue
        found.append({"word": word_id, "band": told["band"], "named": bool(told["named"]),
                      "weight": int(told["weight"]), "made": int(row.get("day") or 0)})
    found.sort(key=lambda item: (-item["weight"], -item["made"], item["word"]))
    return [{key: item[key] for key in ("word", "band", "named", "weight")} for item in found[:most]]


def _improves(row: Mapping[str, Any], destination: str, day: int, band: str, named: bool) -> bool:
    there = Tl.telling(row, destination, day)
    if not there:
        return True
    return Tl.better(band, _s(there.get("band"))) or (named and there.get("named") is not True)


def bring(simulation: Mapping[str, Any], *, origin: str, destination: str, day: int, journey_days: int,
          carrier: str, most: int, words: Sequence[Mapping[str, Any]] | None = None,
          pending: Sequence[StateChange] = ()) -> list[WordTransmitted]:
    """The brought transmissions a carrier from ``origin`` makes at ``destination`` on ``day``: of ``words`` (a
    caravan's cargo) or of what the origin tells now, those improving on the destination, at most ``most``."""
    if not origin or not destination or origin == destination:
        return []
    offered = list(words) if words is not None else candidates(simulation, origin, day, pending=pending)
    out: list[WordTransmitted] = []
    for item in offered:
        word_id = _s(item.get("word"))
        sent = _pending_sent([*pending, *out])
        row = _row(simulation, word_id, sent)
        if not row or brought_count(row) >= BROUGHT_MOST:
            continue
        band = brought_band(_s(item.get("band")), journey_days)
        named = item.get("named") is True
        kept_named = named and band in Tl.KEEPS_NAMES
        if not _improves(row, destination, day, band, kept_named if not S.about_hero(row) else named):
            continue
        out.append(WordTransmitted(word_id=word_id, transmission={
            "kind": KIND, "carrier": carrier, "origin": origin, "day": day,
            "weight": max(1, min(5, int(item.get("weight") or 1))), "named": named,
            "start_band": step_down(_s(item.get("band")) or "here"), "teller": "world",
            "reach": {destination: day}, "days": {destination: max(0, int(journey_days))}}))
        if len(out) >= most:
            break
    return out


# -- a person moved ------------------------------------------------------------------------------------------------

def moved(simulation: Mapping[str, Any], npc_id: str, to_place: str, *, day: int,
          pending: Sequence[StateChange] = ()) -> list[WordTransmitted]:
    """A person a beat or the game master moves (Q-446, Q-447) brings up to ``PERSON_BRINGS`` words from the
    settlement they were in before the move to the one it takes them to, on the move's day. A made person at home
    with no place is read at their row's place."""
    world = T.world_of(simulation)
    where = routines.whereabouts(simulation, routines.clock(simulation)).get(npc_id)
    place = (where.location_id if where else "") or _s(_d(_d(world.get("npcs")).get(npc_id)).get("location_id"))
    origin, destination = settlement_of(world, place), settlement_of(world, to_place)
    if not origin or not destination or origin == destination:
        return []
    days = T.days_to(simulation, origin, destination)
    return bring(simulation, origin=origin, destination=destination, day=day, journey_days=max(1, days),
                 carrier=f"person:{npc_id}", most=PERSON_BRINGS, pending=pending)


# -- a traveller on the road ---------------------------------------------------------------------------------------

def traveller_tells(simulation: Mapping[str, Any], *, place: str, toward: str = "", day: int | None = None
                    ) -> tuple[list[StateChange], list[str]]:
    """A traveller met on the road tells the hero up to ``TRAVELLER_TELLS`` words of the settlement they come from
    (the one the hero's journey heads for, else the nearest by open path): a hearing at the brought band, ``how``
    ``traveller``, never a transmission (Q-448)."""
    world = T.world_of(simulation)
    day = R.day_of(simulation) if day is None else day
    origin = settlement_of(world, toward) if toward else ""
    if not origin:
        origin = T.nearest_settlement(simulation, place)[0]
    if not origin:
        return [], []
    journey = T.days_to(simulation, origin, place)
    journey = T.NO_ROUTE_DAYS if journey < 0 else journey
    heard: dict[str, dict[str, Any]] = {}
    changes: list[StateChange] = []
    lines: list[str] = []
    for item in candidates(simulation, origin, day):
        row = S.word(simulation, item["word"])
        band = brought_band(item["band"], journey)
        named = item["named"] and band in Tl.KEEPS_NAMES
        if named and S.about_hero(row) and row.get("true") is not False:
            continue  # "They bring word: You did a service for the captain": no news to the one who did it
        made, said = R.hear(simulation, row, settlement=origin, day=day, how="traveller", heard=heard,
                            telling={"band": band, "named": named, "weight": item["weight"]})
        if made:
            changes += made
            lines += [said] if said else []
        if len(lines) >= TRAVELLER_TELLS:
            break
    return changes, lines


# -- caravans, in word's day ---------------------------------------------------------------------------------------

def _caravans(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {key: _d(row) for key, row in sorted(_d(_d(_sections.world_economy_of(simulation)).get("caravans")).items())}


def _name(world: Mapping[str, Any], settlement: str) -> str:
    return _s(_d(_d(world.get("locations")).get(settlement)).get("name")) or settlement


def _lost(simulation: Mapping[str, Any], caravan_id: str, row: Mapping[str, Any], origin: str, destination: str,
          pending: Sequence[StateChange]) -> list[StateChange]:
    """A lost caravan's word (Q-449): weight 1, at its destination, made at the loss and released on the day it was
    due (a ``due`` row), in the world's words, written by code."""
    word_id = f"{LOST_PREFIX}{caravan_id}"
    if not destination or R.exists(simulation, word_id, pending):
        return []
    world = T.world_of(simulation)
    lost = int(row.get("ended") or row.get("loss_day") or 0)
    due = max(lost, int(row.get("arrives") or lost))
    text = f"The caravan from {_name(world, origin)} never came." if origin else "The caravan never came."
    record = R.word_row(word_id=word_id, act="lost", day=lost, minute=lost * T.MINUTES_PER_DAY, source="economy",
                        place=destination, settlement=destination, base_weight=1, text=text)
    return [R.made(record, due=[{"settlement": destination, "day": due, "weight": 1, "named": False,
                                 "kind": "release", "start_band": "here", "teller": "world"}])]


def caravans(simulation: Mapping[str, Any], *, day: int, pending: Sequence[StateChange] = ()) -> list[StateChange]:
    """Word's reading of the caravans (section 3), in word's day, before old word is dropped: each departure since
    ``brought_through`` takes its cargo (what its origin told at ``departed``); each arrival at its destination tells
    it; a homecoming, a loss or a row gone clears it, and a loss makes its own word. The day word first reads them
    is the cut-in day, read as done. ``pending``: the day's releases and exposures, not yet reduced."""
    section = S.section(simulation)
    cargo = {key: _d(row) for key, row in _d(section.get(S.CARGO)).items()}
    through = section.get(S.BROUGHT_THROUGH)
    if not isinstance(through, int) or isinstance(through, bool):
        return [WordCaravansRead(through=day)]  # the cut-in day: nothing on or before it is read
    if through >= day:
        return []

    world = T.world_of(simulation)
    rows = _caravans(simulation)
    taken: dict[str, dict[str, Any]] = {}
    cleared: list[str] = [key for key in sorted(cargo) if key not in rows]
    told: list[StateChange] = []
    for caravan_id, row in rows.items():
        origin, destination = T.unit(world, _s(row.get("origin"))), T.unit(world, _s(row.get("destination")))
        departed, ended = int(row.get("departed") or 0), int(row.get("ended") or 0)
        load = cargo.get(caravan_id)
        if load is None and through < departed <= day:
            load = {"origin": origin, "destination": destination, "departed": departed,
                    "words": candidates(simulation, origin, departed, most=CARGO_MOST, pending=pending)}
            fresh = True
        else:
            fresh = False
        state = _s(row.get("state"))
        ends_now = state in {ARRIVED, LOST} and through < ended <= day
        if ends_now and state == LOST:
            told += _lost(simulation, caravan_id, row, origin, destination, [*pending, *told])
        elif ends_now and load is not None and _s(row.get("at")) == _s(row.get("destination")):
            told += bring(simulation, origin=origin, destination=destination, day=ended,
                          journey_days=max(1, ended - departed), carrier=f"caravan:{caravan_id}",
                          most=CARAVAN_BRINGS, words=_d(load).get("words") or [], pending=[*pending, *told])
        if ends_now:
            if not fresh and caravan_id in cargo:
                cleared.append(caravan_id)
            continue  # a cargo taken and told in one reading is never stored
        if fresh and load is not None:
            taken[caravan_id] = load
    if not (taken or cleared or told):
        return []  # nothing read: no event lies between ``through`` and today, so moving it on changes nothing
    return [WordCaravansRead(through=day, taken=taken, cleared=sorted(set(cleared))), *told]


def pinned(simulation: Mapping[str, Any], pending: Sequence[StateChange] = ()) -> set[str]:
    """The words a caravan's cargo keeps from being dropped: in a stored cargo, in one taken this step, or brought
    this step (section 3)."""
    words = {_s(_d(item).get("word")) for load in S.part(simulation, S.CARGO).values()
             for item in _d(load).get("words") or ()}
    for change in pending:
        if isinstance(change, WordCaravansRead):
            words |= {_s(_d(item).get("word")) for load in change.taken.values() for item in _d(load).get("words") or ()}
        elif isinstance(change, WordTransmitted) and _s(change.transmission.get("kind")) == KIND:
            words.add(change.word_id)
    return words - {""}


__all__ = ["BROUGHT_MOST", "CARAVAN_BRINGS", "CARGO_MOST", "KIND", "LOST_PREFIX", "PERSON_BRINGS", "TRAVELLER_TELLS",
           "bring", "brought_band", "brought_count", "candidates", "caravans", "clock_runs", "moved", "pinned",
           "step_down", "traveller_tells"]
