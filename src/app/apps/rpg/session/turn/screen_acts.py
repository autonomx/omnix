"""What the play screen's panels do (structured.py): the pack, the hotbar and the ability tree, the game master's panel,
the settings, a story thread, what someone is up to, and an undo or a return to a save point. Each asks the mechanic's
owning rule and answers with the turn it makes, or why it cannot be done now."""
from __future__ import annotations

import logging
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.session.turn.asked import Act, Answer, Asked, button, noted, Refused, refused_by
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.acts.powers import let_go as _let_go, spent_in_a_fight, thrown_at
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.resolved import done_in, next_turn, Resolution
from app.apps.rpg.foundation.state.reads import is_hardcore

logger = logging.getLogger(__name__)

_LOADOUT = {"use": "use_item", "equip": "equip", "drop": "drop", "unequip": "unequip",
            "hand": "equip", "take_back": "unequip"}  # a member's gear: the item rule's (party.md, 5)


def loadout(asked: Asked) -> Answer:
    """A pack action from the play screen's loadout (use, equip, take off, drop): the item rule's, its lines the game's
    own (no model call)."""
    from app.apps.rpg.rules.interactions.items import (
        ItemOutcome, drop_item, equip_item, hand_to_member, in_a_fight, inventory_items, item_by_name, take_back,
        unequip_item, use_item,
    )

    session, action, simulation = asked.session, asked.action, asked.simulation
    verb, member, turn_key = _s(action.get("action")), _s(action.get("target")), str(asked.turn)
    rule = {"use": lambda simulation, item_id: use_item(simulation, item_id, turn_key=turn_key), "equip": equip_item,
            "drop": drop_item, "unequip": unequip_item,
            "hand": lambda simulation, item_id: hand_to_member(simulation, item_id, member),
            "take_back": lambda simulation, item_id: take_back(simulation, item_id, member)}[verb]
    # The panel names the stack it shows (its id, or its name as shown), never a line to read.
    item_id = _s(action.get("item_id")) or (_s(action.get("item_name")) if verb == "take_back"  # the member's
                                             else item_by_name(simulation, _s(action.get("item_name"))))
    waits = in_a_fight(simulation, verb, item_id) if asked.fighting else ""
    if waits:
        return Refused("loadout_refused", waits)
    threw = thrown_at(session, item_id) if verb == "use" else None  # a bomb, at the foe the fight picks
    outcome = ItemOutcome() if threw is not None else rule(simulation, item_id)
    if outcome.refused:
        return refused_by("loadout_refused", outcome)
    answer = {"kind": "loadout", "action": verb, "item_name": _s(action.get("item_name")),
              "detail": " ".join(threw.lines if threw is not None else outcome.lines)}
    if asked.fighting or threw is not None:
        # In a fight it costs points, as the same thing said does (action-points.md, 3).
        item = next((row for row in inventory_items(simulation) if _s(row.get("item_id")) == item_id), {})
        resolution = replace(threw or spent_in_a_fight(session, outcome, use=item if verb == "use" else None),
                             action_result=answer)
        if resolution.refused:
            return refused_by("loadout_refused", resolution)
    else:
        resolution = done_in(session, outcome.minutes, outcome.changes, outcome.lines, rolls=outcome.rolls, told=False,
                             needs="standard_turn" if outcome.minutes else None, action_result=answer)
    mechanic = _LOADOUT[verb]
    return Act(PlannedAction(mechanic=mechanic, ticks=0, reason="loadout"),  # type: ignore[arg-type]
               button(mechanic, reason="loadout"), resolution)


def rewind(asked: Asked) -> Answer:
    """An undo, or a return to a save point (rewind.md): the earlier revision's game, put back as a new revision."""
    from app.apps.rpg.foundation.state.changes import RevisionRestored
    from app.apps.rpg.session.turn.fighting import way_back
    from app.apps.rpg.session.turn.rewind import undo_target
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    if is_hardcore(asked.simulation):
        return Refused("rewind_refused", "There is no going back in a hardcore campaign.")
    name = _s(asked.action.get("save_point"))
    context = current_tenant()
    with unit_of_work() as work:
        if name:
            target = next((point["revision"] for point in work.rpg.save_points(context, asked.session_id)
                           if point["name"] == name), None)
        else:
            target = undo_target(work.rpg.turn_history(context, asked.session_id), asked.revision)
        earlier = work.rpg.document_at_revision(context, asked.session_id, target) if target is not None else None
        if earlier is not None:
            from app.apps.rpg.session.campaign_state import upcast_if_outdated

            try:
                earlier = upcast_if_outdated(earlier)  # an earlier version's game, in the shape this one plays
            except ValueError:  # it does not upgrade (a pydantic ValidationError): that moment cannot be rebuilt
                logger.warning("rpg_rewind_revision_not_upgradable session=%s revision=%s", asked.session_id, target,
                               exc_info=True)
                earlier = None
        work.rollback()
    if target is None:
        return Refused("rewind_refused",
                       f'There is no save point named "{name}".' if name else "There is no turn to undo.")
    if earlier is None:
        return Refused("rewind_refused", "That moment can no longer be rebuilt from the campaign's history.")
    said = f'You return to the save point "{name}".' if name else "You return to the moment before your last turn."
    resolution = Resolution([RevisionRestored(source_revision=target, document=earlier)], [said], told=False,
                            map_event=way_back(earlier, target),  # the hero's square is the map's, not the document's
                            action_result={"kind": "rewind", "restored_revision": target, "save_point": name,
                                           "detail": said})
    return Act(PlannedAction(mechanic="rewind", ticks=0, reason="save_point" if name else "undo"),
               button(reason="rewind"), resolution)


def ability(asked: Asked) -> Answer:
    """An ability from the play screen's hotbar or ability tree, in a fight or not: the ability rule's turn, its lines
    the game's own."""
    planned = PlannedAction(mechanic="ability", target_id=_s(asked.action.get("ability")), ticks=0,
                            second_target_id=_s(asked.action.get("target")), reason="hotbar")
    resolution = resolve_turn(planned, asked.session, asked.text)
    if resolution.refused:
        return refused_by("ability_refused", resolution)
    resolution = replace(resolution, told=asked.fighting and resolution.told, action_result={  # the turn it ends is told
        "kind": "ability", "ability": planned.target_id, "detail": " ".join(resolution.lines)})
    return Act(planned, button("ability", target_id=planned.target_id, reason="hotbar"), resolution)


def let_go(asked: Asked) -> Answer:
    """What the hero holds, let go of from the play screen: no turn and no time."""
    held = _s(asked.action.get("ability"))
    resolution = _let_go(asked.session, held)
    if resolution.refused:
        return refused_by("let_go_refused", resolution)
    return Act(PlannedAction(mechanic="let_go", target_id=held, ticks=0, reason="button"), button(reason="let_go"),
               resolution)


def hotbar(asked: Asked) -> Answer:
    """A hotbar slot given an ability, or cleared, from the play screen."""
    from app.apps.rpg.rules.ability_use import set_hotbar

    slot, chosen = _s(asked.action.get("slot")), _s(asked.action.get("ability"))
    return noted("hotbar", set_hotbar(asked.session, slot, chosen),
                 PlannedAction(mechanic="hotbar", ticks=0, reason="hotbar"), slot=slot, ability=chosen)


def grow(asked: Asked) -> Answer:
    """The hero's growth from the play screen's tree (ability-trees.md): points spent on a skill's rank, an ability or
    an attribute, or a service of someone here (an augment installed or taken out, a respec, a power taught). What
    cannot be done now is answered with what it still needs."""
    from app.apps.rpg.rules.player.progression import spend
    from app.apps.rpg.rules.player.services import resolve as serve
    from app.apps.rpg.rules.powers.learning import learn

    if asked.fighting:  # As a line saying it is (``planning._plan``): no growing, and no hour at the ripperdoc's.
        return Refused("growth_in_a_fight", "Not in the middle of a fight: finish it first.")
    action, session = asked.action, asked.session
    choice = _s(action.get("choice")) or (f"ability:{_s(action.get('ability'))}" if action.get("ability") else "")
    learnt = choice.startswith("learn:")  # a power taught by someone here (powers.md, section 9)
    service = learnt or choice.partition(":")[0] in {"install", "remove", "respec"}
    grown = (learn if learnt else serve)(session, choice) if service else spend(session, choice)
    if grown.refused:
        return refused_by("growth_refused", grown, growth=grown.detail)
    kind = "learn_power" if learnt else "growth_service" if service else "growth"
    answer = {"kind": kind, **grown.detail, "detail": " ".join(grown.lines)}
    if service:
        resolution = done_in(session, grown.minutes, grown.changes, grown.lines, told=False, action_result=answer)
    else:
        resolution = Resolution([next_turn(session), *grown.changes], grown.lines, told=False, action_result=answer)
    return Act(PlannedAction(mechanic=kind if service else "grow", ticks=0, reason=kind),  # type: ignore[arg-type]
               button("grow", reason=kind), resolution)


def preference(asked: Asked) -> Answer:
    """A wish for the story the game master's panel offered and the player confirmed (EV-0)."""
    from app.apps.rpg.rules.direction import note_preference

    kind = _s(asked.action.get("kind"))
    return noted("preference", note_preference(asked.simulation, kind, _s(asked.action.get("value"))),
                 PlannedAction(mechanic="note_preference", ticks=0, reason=kind))


def direction(asked: Asked) -> Answer:
    """A direction the player gave the game master from its panel, or one they withdrew (game-master-directions.md):
    noted; the game master is asked after the turn commits."""
    from app.apps.rpg.rules.direction import give_direction, withdraw_direction

    withdrawn = _s(asked.action.get("withdraw"))
    outcome = (withdraw_direction(asked.simulation, withdrawn) if withdrawn
               else give_direction(asked.simulation, _s(asked.action.get("text")),
                                   turn=_sections.played_turns_of(asked.session) + 1))
    # a wish for the story, in words
    return noted("direction", outcome, PlannedAction(mechanic="note_preference", ticks=0, reason="direction"))


def settings(asked: Asked) -> Answer:
    """The campaign's settings changed from the play screen's panel (settings.md)."""
    from app.apps.rpg.rules.settings import change

    return noted("settings", change(asked.simulation, _d(asked.action.get("settings"))),
                 PlannedAction(mechanic="settings", ticks=0, reason="settings"))


def story_arc(asked: Asked) -> Answer:
    """A choice a story thread offers (main-story.md, 3 and 6): Retry or Let it go, Begin or Decline."""
    from app.apps.rpg.rules.arc.choices import choose

    choice = _s(asked.action.get("choice"))
    return noted("story_arc", choose(asked.simulation, _s(asked.action.get("thread_id")), choice,
                                     revision=asked.revision),
                 PlannedAction(mechanic="story_arc", ticks=0, reason=choice))


def undertaking(asked: Asked) -> Answer:
    """The hero's move in what someone is up to (undertakings.md, sections 8 and 9): listening closer to two people's
    talk, or one of the moves of section 9 on an undertaking the hero knows of."""
    from app.apps.rpg.rules.undertakings import beside
    from app.apps.rpg.rules import undertaking_figures as F
    from app.apps.rpg.rules.undertakings.finding import listen
    from app.apps.rpg.rules.undertakings.moves import MOVES, move
    from app.apps.rpg.rules.undertakings.played import MOVES as DAY_MOVES

    action, turn, simulation = asked.action, asked.turn, asked.simulation
    name, turn_key = _s(action.get("move")), f"turn:{asked.turn}"
    out: list[StateChange] = []
    said: list[str] = []
    if name != "listen":  # said or done to somebody's face: out of hiding first (stealth-and-intrigue.md, 10)
        from app.apps.rpg.rules.intrigue.hiding import come_out

        out, said = come_out(simulation, turn=turn)
        simulation = _d(_sections.simulation_state_of(reduce(asked.session, out)[0])) if out else simulation
    if name == "listen":
        done = listen(simulation, conversation_id=_s(action.get("conversation_id")),
                      speakers=[_s(npc) for npc in _l(action.get("speakers"))][:2], turn_key=turn_key, turn=turn,
                      revision=asked.revision)
    elif name in MOVES or name in DAY_MOVES:
        done = move(simulation, name, undertaking_id=_s(action.get("undertaking_id")), target=_s(action.get("target")),
                    step=_s(action.get("step")), choice=_s(action.get("choice")), price=action.get("price") is True,
                    turn_key=turn_key, money=_s(action.get("money")))
    elif name in beside.MOVES:  # coin for a trouble, or a teacher named for a wish, by its id
        done = beside.move(simulation, name, trouble_id=_s(action.get("trouble_id")), target=_s(action.get("target")),
                           money=_s(action.get("money")), turn_key=turn_key)
    else:
        return Refused("undertaking_refused")
    if done.refused:
        return refused_by("undertaking_refused", done)
    resolution = done_in(asked.session, F.MOVE_MINUTES[name], [*out, *done.changes], [*said, *done.lines],
                         needs="standard_turn", paced=True, rolls=done.rolls,
                         action_result={"kind": "undertaking", "move": name, "detail": " ".join(done.lines)})
    return Act(PlannedAction(mechanic="undertaking", ticks=1, reason=name), button(reason="undertaking"), resolution)


__all__ = ["ability", "direction", "grow", "hotbar", "let_go", "loadout", "preference", "rewind", "settings", "story_arc",
           "undertaking"]
