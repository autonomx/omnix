"""Something to do about a flood or a wildfire (docs/rpg/design/living-nature.md, 4.5). Pure.

An event brings at most ``MOST`` situations, on arriving under the open sky at a place it holds, at the one it begins
at, or one road from it. Each is an ordinary wayside situation whose card this rule writes: it is met, tried and ended
by ``rules/wayside.py``, and stands in no deck. The encounter keeps ``nature``: which event, and what a success does,
one thing of three:

- ``sooner``: the height is over a day earlier, and what the event would have come to after that is dropped;
- ``spared``: a settlement it comes to is hit on one building less (``rules/places/causes.py`` takes it off);
- ``brought``: somebody is brought out, who remembers it.

A card is offered only while what it promises can still happen.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import NatureEventChanged, NatureEventKnown, StateChange
from app.apps.rpg.rules.nature import land
from app.apps.rpg.rules.nature.course import DAY, HEIGHT, SIGN, events_of, stage, taken_at
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE
from app.apps.rpg.rules.wording import in_sentence

MOST = 2  # an event's situations, in all
CHANCE_K = 600  # that a place near one has something to do, in thousandths at Normal, asked once a stage
SOONER, SPARED, BROUGHT = "sooner", "spared", "brought"
_OPEN, _TOWN = "open", "town"


@dataclass(frozen=True)
class _Card:
    does: str
    title: str
    told: str
    check: str
    attempt: str
    success: str
    failure: str
    people: tuple[tuple[str, str, str], ...] = ()  # (name, calling, line): the first whose name nobody has
    stages: tuple[str, ...] = (SIGN, HEIGHT)
    where: str = ""  # open country or a settlement only


_FLOOD_CARDS = (
    _Card(SOONER, "The jam",
          "Timber and wreckage have jammed together here, and the water is backing up behind them.",
          "climb", "Climb out and break the jam",
          "The jam breaks up and goes down with the water. The country will be rid of it the sooner.",
          "The jam shifts under you, throws you against the timber and holds."),
    _Card(SPARED, "The bank",
          "The water is making for {settlement}. People are filling sacks to raise the bank, each in their own way, and "
          "the lowest stretch is left to nobody.",
          "persuade", "Get them working as one",
          "The bank goes up where it was lowest. There will be less harm done in {settlement} for it.",
          "They go on as they were. Part of the bank slides away under you, and stays low."),
    _Card(BROUGHT, "On the roof",
          "Somebody is on the roof of a shed with the water round its walls, waving to you with a coat.",
          "climb", "Get them down and across",
          "You get them down, and the two of you come through the water to dry ground.",
          "The water takes your feet from under you before you reach the wall. They get across later, on a door.",
          people=(("The carter from the roof", "carter", "Soaked and shaken, and still holding the coat."),
                  ("The miller from the roof", "miller", "Pale, polite, and unwilling to look at the water."),
                  ("The courier from the roof", "messenger", "Talks without stopping now that it is over.")),
          stages=(HEIGHT,)),
    _Card(BROUGHT, "A flock and one bridge",
          "A drover has a flock on the wrong bank and one narrow bridge, with the water close under its planks.",
          "notice", "Find the one the others follow",
          "You find the old ewe the rest go after and turn her onto the planks. The drover comes over last.",
          "The flock breaks back and knocks you down. The drover gets them over in the end, a few short.",
          people=(("The drover at the bridge", "drover", "Hoarse from shouting, and proud of every one of them."),
                  ("The drover's sister", "drover", "Knows each animal by its face and expects you to as well.")),
          where=_OPEN),
    _Card(BROUGHT, "The cellar",
          "Water is coming up through the floor of a cellar, and somebody is still down there among the crates.",
          "search", "Go down and find them",
          "You find them by their cough, behind the last of the crates, and bring them up the steps.",
          "The steps are slick and the light goes out. They come up by themselves, after you have been down for nothing.",
          people=(("The keeper of the cellar", "storekeeper", "Wet to the waist, counting what was saved."),
                  ("The lodger from the cellar", "lodger", "Owns two bags, and has both of them.")),
          where=_TOWN),
)
_FIRE_CARDS = (
    _Card(SOONER, "Bare ground",
          "The wind brings smoke. A strip of bare ground runs across the slope here, and it could be cut wide enough to "
          "stop a fire.",
          "search", "Find the line and cut a firebreak",
          "You cut where the ground does half the work. The fire will have the less to live on, and be out the sooner.",
          "You cut on the wrong side of the slope, and the sparks go over your head and your hands.", where=_OPEN),
    _Card(SPARED, "Wet roofs",
          "The fire is making for {settlement}. People are running with buckets, and getting in each other's way.",
          "persuade", "Make one line of them",
          "They stand in a line and the buckets go from hand to hand. There will be less harm done in {settlement} for it.",
          "Nobody will stand still for you. You are knocked off a ladder, and the roofs stay dry."),
    _Card(BROUGHT, "A voice in the smoke",
          "Somebody is calling from inside the smoke, not far off, and never twice from the same place.",
          "search", "Go in after the voice",
          "You go in low, find a sleeve, and walk them out by the way the wind comes from.",
          "The smoke turns you round and you come out where you went in, coughing. They find their own way, later.",
          people=(("The forager from the smoke", "forager", "Eyes streaming, and a full basket still on one arm."),
                  ("The surveyor from the smoke", "surveyor", "Certain that the map was wrong."),
                  ("The runaway from the smoke", "wanderer", "Thankful, and in no hurry to say from what they ran.")),
          stages=(HEIGHT,)),
    _Card(BROUGHT, "A flock and a fence",
          "A drover's flock has bunched against a fence with the smoke coming over it, and will not be driven either way.",
          "notice", "Find the one the others follow",
          "You find the old ewe the rest go after and walk her out along the fence. The flock comes behind.",
          "They break through the fence and over you. The drover gathers them up in the end, a few short.",
          people=(("The drover at the fence", "drover", "Hoarse from shouting, and proud of every one of them."),
                  ("The drover's brother", "drover", "Says little, and counts them twice.")),
          where=_OPEN),
)
_CARDS = {FLOOD: _FLOOD_CARDS, WILDFIRE: _FIRE_CARDS}


# -- what can still be done ----------------------------------------------------------------------------------------------
def _sooner(event: Mapping[str, Any], minute: int) -> bool:
    return int(event["after_from"]) - DAY >= max(minute, int(event["high_from"]) + DAY)


def _to_spare(simulation: Mapping[str, Any], event: Mapping[str, Any], minute: int) -> str:
    """The first settlement the event has still to come to, and that nobody has raised a bank for."""
    return next((_s(row.get("settlement")) for row in map(_d, _l(event.get("reached")))
                 if int(row.get("day") or 0) * DAY > minute and not row.get("saved")
                 and _name(simulation, _s(row.get("settlement")))), "")


def _name(simulation: Mapping[str, Any], settlement: str) -> str:
    """What a settlement is called: a place's own name, or the district's where a settlement is one; "" for neither."""
    from app.apps.rpg.rules.economy.events import REGION, SETTLEMENT, place_name

    if settlement in land.places(simulation):
        return in_sentence(place_name(simulation, SETTLEMENT, settlement))
    named = place_name(simulation, REGION, settlement)
    return "" if named == settlement else in_sentence(named)


def _can(simulation: Mapping[str, Any], event: Mapping[str, Any], does: str, minute: int) -> bool:
    if stage(event, minute) not in {SIGN, HEIGHT}:
        return False
    return _sooner(event, minute) if does == SOONER else does == BROUGHT or bool(_to_spare(simulation, event, minute))


def _near(simulation: Mapping[str, Any], event: Mapping[str, Any], here: str, minute: int) -> bool:
    """Whether the event is at a place, or one road from it."""
    held = {row["place_id"] for row in taken_at(event, minute)} or {_s(event["origin"])}
    return here in held or bool(held & set(land.joined(simulation, here)))


# -- the card ------------------------------------------------------------------------------------------------------------
def _made(simulation: Mapping[str, Any], event: Mapping[str, Any], card: _Card, here: str, minute: int,
          names: set[str]) -> dict[str, Any] | None:
    """The card as the wayside plays it; None when all who could be in it are people the world has already."""
    person = next((row for row in card.people if row[0].casefold() not in names), None)
    if card.people and person is None:
        return None
    settlement = _to_spare(simulation, event, minute) if card.does == SPARED else ""
    name = _name(simulation, settlement) if settlement else ""
    return {
        "card_id": f"nature:{event['id']}:{here}", "kind": "situation", "title": card.title,
        "told": card.told.format(settlement=name), "check": card.check, "hazard": True, "try": card.attempt,
        "success": card.success.format(settlement=name), "failure": card.failure,
        "strangers": [dict(zip(("name", "calling", "line"), person, strict=True))] if person else [],
        "nature": {"event_id": _s(event["id"]), "does": card.does, **({"settlement": settlement} if settlement else {})}}


def due(simulation: Mapping[str, Any]) -> dict[str, Any] | None:
    """What there is to do about an event where the hero has just arrived, or None: one a place, never two alike."""
    from app.apps.rpg.rules.inventions import _known_names
    from app.apps.rpg.rules.places.condition import is_building
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.weather import now

    events = [event for event in events_of(simulation) if len(_l(event.get("situations"))) < MOST]
    here = hero_location(simulation)
    if not events or not land.under_sky(simulation, here) or is_building(simulation, here):
        return None
    chance, minute = CHANCE_K * amount(simulation, "situation_encounters") // 100, now(simulation)
    town = _TOWN if land.settlement(simulation, here) else _OPEN
    for event in events:
        stands, been = stage(event, minute), [_d(row) for row in _l(event.get("situations"))]
        if stands not in {SIGN, HEIGHT} or any(row.get("place_id") == here for row in been):
            continue
        seed = f"nature|{int(_sections.rng_seed_of(simulation) or 0) % 2**64}|{event['id']}|{here}|{stands}|situation"
        if deterministic_roll(seed, 1, 1000) > chance or not _near(simulation, event, here, minute):
            continue
        names, done = _known_names(simulation), {row.get("does") for row in been}
        cards = [made for card in _CARDS[event["kind"]]
                 if stands in card.stages and card.where in ("", town) and card.does not in done
                 and _can(simulation, event, card.does, minute)
                 and (made := _made(simulation, event, card, here, minute, names)) is not None]
        if cards:
            return cards[deterministic_roll(f"{seed}|which", 0, len(cards) - 1)]
    return None


# -- what it does --------------------------------------------------------------------------------------------------------
def _event(simulation: Mapping[str, Any], event_id: str) -> dict[str, Any] | None:
    return next((event for event in events_of(simulation) if event["id"] == event_id), None)


def opened(simulation: Mapping[str, Any], card: Mapping[str, Any]) -> list[StateChange]:
    """The event has brought this situation, and the hero knows of the event by it."""
    from app.apps.rpg.rules.nature.known import known_of, learned
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.rules.weather import now

    nature = _d(card.get("nature"))
    event = _event(simulation, _s(nature.get("event_id")))
    if event is None:
        return []
    row = {"place_id": hero_location(simulation), "does": _s(nature.get("does"))}
    changes: list[StateChange] = [NatureEventChanged(event_id=event["id"], event={
        **event, "situations": [*_l(event.get("situations")), row]})]
    known: NatureEventKnown | None = None
    if not known_of(event)["stage"]:
        minute = now(simulation)
        known = learned(event, stage(event, minute), minute, at={_s(event["origin"]): stage(event, minute)})
    return [*changes, *([known] if known is not None else [])]


def still(simulation: Mapping[str, Any], encounter: Mapping[str, Any]) -> bool:
    """Whether what the encounter promises can still be done; True for one that is of no event."""
    from app.apps.rpg.rules.weather import now

    nature = _d(encounter.get("nature"))
    if not nature:
        return True
    event, minute, does = _event(simulation, _s(nature.get("event_id"))), now(simulation), _s(nature.get("does"))
    if event is None or not _can(simulation, event, does, minute):
        return False
    return does != SPARED or _to_spare(simulation, event, minute) == nature.get("settlement")


def shortened(event: Mapping[str, Any]) -> dict[str, Any]:
    """An event whose height ends a day sooner: the places and settlements it had still to come to by then stay, the
    rest are dropped, and with them where their creatures would have gone."""
    after = int(event["after_from"]) - DAY
    taken = [_d(row) for row in _l(event["taken"]) if int(_d(row)["from"]) < after]
    held = {row["place_id"] for row in taken}
    return {**event, "after_from": after, "ends": int(event["ends"]) - DAY, "taken": taken,
            "reached": [_d(row) for row in _l(event.get("reached")) if int(_d(row)["day"]) * DAY < after],
            "refuges": [_d(row) for row in _l(event.get("refuges")) if _d(row).get("place_id") in held]}


def won(simulation: Mapping[str, Any], encounter: Mapping[str, Any]) -> list[StateChange]:
    """What a success does to the event; who was brought out thinks better of the hero by the wayside's own rule."""
    nature = _d(encounter.get("nature"))
    event, does = _event(simulation, _s(nature.get("event_id"))), nature.get("does")
    if event is None or does not in {SOONER, SPARED}:
        return []
    if does == SOONER:
        changed = shortened(event)
    else:
        changed = {**event, "reached": [
            {**_d(row), "saved": 1} if _d(row).get("settlement") == nature.get("settlement") else _d(row)
            for row in _l(event.get("reached"))]}
    return [NatureEventChanged(event_id=event["id"], event=changed)]


__all__ = ["BROUGHT", "CHANCE_K", "MOST", "SOONER", "SPARED", "due", "opened", "shortened", "still", "won"]
