"""A journey chosen on the world map: a structured action's turn (session/turn/run.py)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.session.turn.planning import PlannedAction, means_fields
from app.apps.rpg.session.turn.request import TurnRequest
from app.apps.rpg.session.turn.resolution import Resolution


def _map_door(door: Any, coat: str) -> str:
    """Why the map's journey stops at a door, and how to say what one means to do about it."""
    ways = " Say so if you mean to go in anyway, or to sneak in." if door.ask else ""
    return " ".join(door.lines) + (f" {coat}" if coat else "") + ways


def map_travel_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A journey chosen on the world map: the travel rule's, its lines the game's own; a road that cannot be taken
    refuses the request, with no turn taken."""
    from app.apps.rpg.rules.intrigue.doors import map_line
    from app.apps.rpg.session.turn.hidden import out_first
    from app.apps.rpg.session.turn.resolution import journey, law_around, trespassed, went_to
    from app.apps.rpg.session.turn.run import run_planned_turn
    from app.apps.rpg.session.turn.travel import resolve_travel

    planned = PlannedAction(mechanic="travel", target_id=_s(action.get("location_id")), reason="map_travel",
                            confirmed=action.get("confirm_supplies") is True, **means_fields(action))
    from app.apps.rpg.rules.crime.cells import held
    from app.apps.rpg.rules.crime.trespass import entry

    if held(_d(_sections.simulation_state_of(session))):  # the cells hold the hero (crime-and-law.md, 10)
        return {"ok": False, "error": "map_travel_refused", "status_code": 409,
                "detail": "You are in the cells. Wait out the day, serve the rest, or try to get out."}
    from app.apps.rpg.session.turn import bed

    ill = bed.refusal(session, planned)
    if ill:  # too ill for the road (disease-and-medicine.md, section 8)
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": ill}

    goal = went_to(planned)
    # The map can't say how one goes in, so a coat is left out of it at every hour (stealth-and-intrigue.md, 4).
    door = entry(_d(_sections.simulation_state_of(session)), goal, dressed=False)  # crime-and-law.md, 6
    coat = map_line(_d(_sections.simulation_state_of(session)), goal)
    if door is not None:  # locked, or a place the hero may not be: said in words, not chosen on the map
        detail = _map_door(door, coat)
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": detail}
    travel = resolve_travel(planned, session)
    if travel.refused and travel.choices:  # asked first (needs.md): the play screen asks, and sends it confirmed
        return {"ok": False, "error": "travel_supplies_confirm", "status_code": 409, "detail": " ".join(travel.lines),
                **({"shortfall": dict(travel.stock), "offered_turn": _sections.turn_count_of(session)}
                   if travel.stock.get("ration") or travel.stock.get("waterskin") else {})}
    if travel.refused:
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": " ".join(travel.lines)}
    from app.apps.rpg.session.turn.world_tick import clock_minute

    door = entry(_d(_sections.simulation_state_of(session)), goal, dressed=False,
                 arrives=clock_minute(session) + int(travel.minutes or 0))  # shut by the time the road gets there
    if door is not None:
        detail = _map_door(door, coat)
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": detail}
    from dataclasses import replace

    from app.apps.rpg.rules.routines import hero_location

    # A visit left behind ends; the law comes first, as on any turn (an arrest waiting, a stop, a report).
    def went(plan: PlannedAction, way: Any) -> Resolution | None:
        done = out_first(plan, session, lambda out: law_around(
            plan, out, lambda current: trespassed(current, journey(current, way, told=False), plan)))
        if done is None:  # never: a journey always resolves
            return None
        ended, _ = reduce(dict(session), done.changes)  # where the hero is: arrived, or taken in after a death
        return replace(done, action_result={
            "kind": "map_travel", "current_location_id": hero_location(_d(_sections.simulation_state_of(ended))),
            "detail": " ".join(done.lines)})

    resolution = went(planned, travel)
    if resolution is None:
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": " ".join(travel.lines)}
    reading = IntentCandidate(family="move", target_id=planned.target_id, target_kind="place", confidence=1.0,
                              reason="map_travel")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution,
                            resolve=lambda plan: went(plan, resolve_travel(plan, session)))
