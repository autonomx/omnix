"""A small country for the health tests: Brack (an inn, an infirmary with its healer, a square), Fenn a day's road off
with no healer, and a moor between them."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.settings import DEFAULTS

DAY = 1440
OSK, WEN, MIRA, DACE = "npc:osk", "npc:wen", "npc:mira", "npc:dace"
SQUARE, INN, INFIRMARY, FENN, MOOR = "loc:square", "loc:inn", "loc:infirmary", "loc:fenn", "loc:moor"


def _place(name: str, settlement: str = "", **row: Any) -> dict[str, Any]:
    return {"name": name, **({"land": {"kind": "town", "settlement": settlement}} if settlement
                             else {"land": {"kind": "wild"}}), **row}


def world() -> dict[str, Any]:
    routes = [(SQUARE, INN, 5), (SQUARE, INFIRMARY, 5), (SQUARE, MOOR, 240), (MOOR, FENN, 240)]
    return {
        "start_location_id": SQUARE,
        "locations": {SQUARE: _place("Brack Square", "Brack"), INN: _place("The Crow", "Brack"),
                      INFIRMARY: _place("The Infirmary", "Brack"), FENN: _place("Fenn", "Fenn"), MOOR: _place("The Moor")},
        "routes": [{"id": f"route:{a[4:]}-{b[4:]}", "from": a, "to": b, "travel_time": f"{minutes} minutes",
                    "minutes": minutes} for a, b, minutes in routes],
        "npcs": {OSK: {"name": "Osk", "role": "innkeeper", "location_id": INN},
                 WEN: {"name": "Wen", "role": "healer", "location_id": INFIRMARY},
                 MIRA: {"name": "Mira", "role": "scout", "location_id": SQUARE},
                 DACE: {"name": "Dace", "role": "guard", "location_id": SQUARE}},
        "providers": {OSK: {"npc_id": OSK, "location_id": INN, "service_kinds": ["lodging"]}},
        "items": [],
    }


def member(npc_id: str, *conditions: dict[str, Any], **row: Any) -> dict[str, Any]:
    return {"npc_id": npc_id, "name": npc_id[4:].title(), "role": "scout", "hp": 100, "max_hp": 100, "status": "active",
            "kind": "companion", "wage": 0, "joined_for": "", "joined_at": 0, "warned_at": 0, "offer_made": False,
            "conditions": [dict(held) for held in conditions], **row}


def campaign(*conditions: dict[str, Any], at: str = SQUARE, now: int = 10 * DAY + 600, sickness: str = "normal",
             members: tuple[dict[str, Any], ...] = (), settings: dict[str, Any] | None = None,
             money: int = 50) -> dict[str, Any]:
    purse = {"gold": 0, "silver": money, "copper": 0}
    simulation = {
        "tick": 10, "environment": {"absolute_minutes": now},
        "campaign_rules": {"settings": {**DEFAULTS, "sickness": sickness, **(settings or {})}},
        "player_state": {"location_id": at, "level": 1, "hp": 20, "max_hp": 20, "currency": dict(purse),
                         "conditions": [dict(row) for row in conditions],
                         "inventory_state": {"currency": dict(purse), "items": []},
                         "party_state": {"companions": [deepcopy(row) for row in members], "max_size": 3}},
        "present_npc_state": {"location_id": at, "present_npc_ids": []},
        "world_model": world(), "quest_state": {"quests": []},
    }
    return {"manifest": {"id": "session:t", "turn_count": 4, "session_id": "session:t"},
            "state": {"turn_count": 4, "title": "", "party": [], "relationships": [], "world": {}},
            "runtime_state": {"current_scene": {}, "state_revision": 7}, "simulation_state": simulation}


def ill(kind: str = "fever", *, grave_in: int | None = None, now: int = 10 * DAY + 600, **row: Any) -> dict[str, Any]:
    """An illness that has shown for a day, and (``grave_in``) turns grave that many minutes from now, for two days."""
    recovers = now + 4 * DAY if grave_in is None else now + grave_in + 2 * DAY
    return {"kind": C.ILLNESS, "illness": kind, "caught": now - 3 * DAY, "shows": now - DAY, "recovers": recovers,
            "ends": recovers + 2 * DAY, **({} if grave_in is None else {"grave": now + grave_in, "death_k": 1000}), **row}


def after(document: dict[str, Any], changes: list[Any]) -> dict[str, Any]:
    return reduce(document, changes)[0]


def crowd(document: dict[str, Any], size: int, place: str = SQUARE, stem: str = "t") -> list[str]:
    """That many more people living at a place, made as the world's own."""
    people = document["simulation_state"]["world_model"]["npcs"]
    made = [f"npc:{stem}{index:03}" for index in range(size)]
    people.update({npc: {"name": npc[4:].title(), "role": "weaver", "location_id": place} for npc in made})
    return made


def outbreak(settlement: str = "Brack", kind: str = "fever", *, begins: int = 10, rise: int = 5, peak: int = 5,
             wane: int = 10, severity: int = 3, basis: int = 30, **row: Any) -> dict[str, Any]:
    """An outbreak's record, its days given."""
    return {"id": f"{settlement}|{kind}|{begins}", "kind": kind, "settlement": settlement, "severity": severity,
            "begins": begins, "peak": begins + rise, "wanes": begins + rise + peak, "ends": begins + rise + peak + wane,
            "basis": basis, "cases": 0, "ill": 0, "source": "season", "reached": [], "exposed": {}, "peopled": True, **row}


def health(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"].setdefault("health", {})


def opened(document: dict[str, Any], *rows: dict[str, Any]) -> dict[str, Any]:
    """The document with these outbreaks open in it."""
    health(document).setdefault("outbreaks", {}).update({row["id"]: dict(row) for row in rows})
    return document


def lived(document: dict[str, Any], minutes: int, *, turns: int = 1, on_road: int = 0) -> dict[str, Any]:
    """The document after that much of the world's time, in so many equal turns."""
    from app.apps.rpg.session.turn.world_tick import world_tick

    for index in range(turns):
        changes, _, _ = world_tick(document, minutes=minutes // turns, turn_key=f"turn:{index}", on_road=on_road)
        document = after(document, changes)
    return document
