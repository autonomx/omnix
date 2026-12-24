"""A turn spent on a beast (docs/rpg/design/living-nature.md, 5.2 and 5.3): a later day's try at winning one with food,
what the hero tells the animal they have or does for it, and what the scene offers of both. The first try is a way out of
a fight (``rules/combat/ways_out.handle``)."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.animal_book import WITH
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
from app.apps.rpg.rules.nature import animals, winning
from app.apps.rpg.rules.nature.course import DAY
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution_acts import Resolution, next_turn, timed_changes

PREFIX = "animal:"
HANDLE = f"{PREFIX}{winning.KIND}"


def tending(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    """The turn of an ``animal`` plan."""
    simulation = _d(_sections.simulation_state_of(session))
    if planned.reason == winning.KIND:
        return _handled(session, simulation)
    done = animals.act(simulation, planned.reason, name=planned.slots.animal_name, minute=clock(simulation))
    if done.refused:
        return Resolution([next_turn(session)], done.lines, refused=True, told=False)
    return Resolution(timed_changes(session, done.changes, done.minutes), done.lines, minutes=done.minutes,
                      needs="standard_turn", paced=True)


def _handled(session: Mapping[str, Any], simulation: Mapping[str, Any]) -> Resolution:
    """A try on a day after the first, with no meeting; a beast that turns on the hero is met then and there."""
    from app.apps.rpg.rules.combat.fight import fight

    turn_key = str(next_turn(session).turn_count)
    tried = winning.again(simulation, day=clock(simulation) // DAY, turn_key=turn_key)
    if tried.refused:
        return Resolution([next_turn(session)], [tried.refused], refused=True, told=False)
    changes, lines, rolls, minutes = list(tried.changes), list(tried.lines), tried.rolls, winning.MINUTES
    if tried.turned:
        met = fight(simulation, action="confront", encounter=winning.comes_at(simulation), turn_key=turn_key)
        if met is not None:
            changes, lines, minutes = [*changes, *met.changes], [*lines, *met.lines], minutes + met.minutes
            rolls = (*rolls, *(met.report.get("rolls") or ()))
    return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, needs="standard_turn",
                      action_result={"kind": "check", **tried.record}, paced=True, rolls=rolls)


def _card(verb: str, label: str, command: str, **more: Any) -> Suggestion:
    from app.apps.rpg.session.turn.suggestions import card

    return card(label, command, "animal", f"{PREFIX}{verb}", group="more", **more)


def fight_card(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> Suggestion | None:
    """Handling the foe of a meeting before any blow, with the food it would take; none without a day's food for it."""
    from app.apps.rpg.session.turn.suggestions import card

    foe = winning.willing(simulation, combat)
    if not foe or winning.animal_kept(simulation):
        return None
    definition = winning.definition_of(simulation, _s(foe.get("definition_id")))
    food, name = winning.food_said(simulation, definition), _s(foe.get("name"))
    return card(f"Handle the {name} ({food})", f"I hold out food to the {name}.", "animal", HANDLE) if food else None


def instead(simulation: Mapping[str, Any], asks: Iterable[str]) -> Suggestion:
    """The answer to "this ends what you began with the other one": the same try, that said."""
    from app.apps.rpg.session.turn.suggestions import card

    name = _s(winning.attempt(simulation).get("name")) or "other one"
    go_on = card(f"Give up on the {name}", "I hold out food to it all the same.", "animal", HANDLE)
    return go_on.model_copy(update={"action": {**go_on.action, "leaving": list(asks)}})


def _handle_card(simulation: Mapping[str, Any]) -> Suggestion | None:
    held, today = winning.attempt(simulation), clock(simulation) // DAY
    if not held or not winning.near_it(simulation) or winning.tried_today(simulation, today):
        return None
    food = winning.food_said(simulation, winning.definition_of(simulation, _s(held.get("creature"))))
    name, left = _s(held.get("name")), winning.days_left(simulation, today)
    if not food:
        return None
    return _card(winning.KIND, f"Handle the {name} ({food})", f"I hold out food to the {name}.",
                 reason="the last day for it" if left == 1 else f"{left} days left")


def told_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """What the hero can tell the animal they have, or do for it, as things stand: the play screen's Party panel."""
    row = animals.animal(simulation)
    if not row:
        return []
    who, offered = animals.called(simulation, row), []
    if animals.at_hand(simulation):
        if int(row.get("cared_day") or 0) < clock(simulation) // DAY:
            offered.append(_card("care", f"See to {who}", f"I spend half an hour with {who}."))
        if row.get("place") == WITH:
            offered.append(_card("stay", f"Tell {who} to stay", f"I tell {who} to stay here."))
        else:
            offered.append(_card("come", f"Call {who}", f"I call {who} to my side."))
        offered.append(_card("let_be", f"Tell {who} to be at ease", f"I tell {who} to be at ease.") if row.get("guards")
                       else _card("guard", f"Tell {who} to guard you", f"I tell {who} to guard me."))
    offered.append(_card("let_go", f"Let {who} go", f"I let {who} go for good."))
    return offered


def _pressed(document: Mapping[str, Any], rows: Iterable[Suggestion]) -> list[dict[str, Any]]:
    """Scene cards as the play screen's own panels play them: the label, the line the log keeps and the reading."""
    from app.apps.rpg.session.turn.suggestions import dealt

    return [{"label": row["label"], "command": row["command"], "card": row["action"]} for row in dealt(document, list(rows))]


def _fighting(simulation: Mapping[str, Any]) -> bool:
    return _d(_sections.combat_state_of(simulation)).get("active") is True


def panel_card(document: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's animal in the Party panel (section 8), with what it can be told now; {} for none."""
    from app.apps.rpg.rules.nature.animal_told import card

    simulation = _d(_sections.simulation_state_of(document))
    return card(simulation, [] if _fighting(simulation) else _pressed(document, told_cards(simulation)))


def handling_here(document: Mapping[str, Any]) -> dict[str, Any]:
    """The beast being won with food, for the "Around you" strip at the place it keeps to (section 8): the days it
    stands at and those left, and the try, or why there is none now. {} elsewhere, and while a fight is on."""
    simulation = _d(_sections.simulation_state_of(document))
    held, today = winning.attempt(simulation), clock(simulation) // DAY
    if not held or _fighting(simulation) or not winning.near_it(simulation):
        return {}
    name, won, left = _s(held.get("name")), len(held.get("days") or ()), winning.days_left(simulation, today)
    offered = _handle_card(simulation)
    waits = "" if offered else "It has had enough of you for today." if winning.tried_today(simulation, today) else (
        winning.lacking(winning.definition_of(simulation, _s(held.get("creature"))), name))
    return {"name": name, "far": f"knows you {won} of {winning.DAYS_NEEDED} days; "
                                 + ("this is the last day for it." if left == 1 else f"{left} days are left to win it."),
            **({"waits": waits} if waits else {}), "offers": _pressed(document, [offered] if offered else [])}


def animal_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The scene's own: a try at the beast being won, and seeing to the animal once a day where it is the worse for wear
    (the rest is on its card in the Party panel)."""
    offered = [row] if (row := _handle_card(simulation)) else []
    kept = animals.animal(simulation)
    if kept and int(kept.get("hp") or 0) < int(kept.get("max_hp") or 0):
        offered += [row for row in told_cards(simulation) if row.action.get("target_id") == f"{PREFIX}care"]
    return offered


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What a typed line can be aimed at: each act by its id and what it is, in words."""
    combat = _d(_sections.combat_state_of(simulation))
    foe = winning.willing(simulation, combat) if combat.get("active") is True else {}
    held = winning.attempt(simulation)
    name = _s(foe.get("name")) or (_s(held.get("name")) if held and combat.get("active") is not True else "")
    out = [(HANDLE, f"hold out food to the {name} to win its trust")] if name else []
    row = animals.animal(simulation)
    if row:
        who = animals.called(simulation, row)
        out += [(f"{PREFIX}{verb}", words) for verb, words in (
            ("stay", f"tell {who} to stay here"), ("come", f"call {who} to the hero's side"),
            ("guard", f"tell {who} to guard the hero"), ("let_be", f"tell {who} to stop guarding"),
            ("care", f"see to {who}: groom it, dress its wounds, spend time with it"),
            ("name", f"give {who} a name"), ("let_go", f"let {who} go for good"))]
    return out


__all__ = ["HANDLE", "PREFIX", "animal_cards", "choices", "fight_card", "handling_here", "instead", "panel_card",
           "tending", "told_cards"]
