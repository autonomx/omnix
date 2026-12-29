"""What the hero carries: used, dropped, picked up, put on, taken off, and given away."""
from __future__ import annotations

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules.crime import visiting
from app.apps.rpg.rules.crime.steal import owned_floor_thing
from app.apps.rpg.rules.economy.carrying import handed_back
from app.apps.rpg.rules.interactions import items
from app.apps.rpg.rules.interactions.items import ItemOutcome
from app.apps.rpg.session.turn.acts.play import Play
from app.apps.rpg.session.turn.acts.powers import spent_in_a_fight, thrown_at
from app.apps.rpg.session.turn.crafts import handed_over
from app.apps.rpg.session.turn.looking import look_closer
from app.apps.rpg.session.turn.resolved import done_in, refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card


def use(play: Play) -> Resolution:
    planned, session, simulation = play.planned, play.session, play.simulation
    if planned.target_id and (closer := look_closer(planned, session)) is not None:  # using a text is reading it
        return closer
    if (threw := thrown_at(session, planned.target_id, planned.second_target_id)) is not None:
        return threw
    if (waits := _waits(play, "use")) is not None:
        return waits
    used = items.use_item(simulation, planned.target_id, turn_key=play.turn_key,  # seeds a sickness from spoiled food (needs.md)
                          on=planned.second_target_id or "", eaters=play.slots.topics)
    if planned.reason == "in_fight" and not used.refused:
        item = next((row for row in items.inventory_items(simulation) if _s(row.get("item_id")) == planned.target_id), {})
        return spent_in_a_fight(session, used, use=item)
    return _handled(play, used)


def drop(play: Play) -> Resolution:
    if (waits := _waits(play, "drop")) is not None:
        return waits
    return _handled(play, items.each_of(items.drop_item, play.simulation, play.planned.target_id, play.slots.also,
                                        quantity=play.slots.quantity, everything=play.slots.everything))


def take(play: Play) -> Resolution:
    planned = play.planned
    if (waits := _waits(play, "take")) is not None:
        return waits
    taken = items.each_of(items.pick_up, play.simulation, planned.target_id, play.slots.also,
                          quantity=play.slots.quantity, everything=play.slots.everything)
    if taken.refused and planned.reason != "in_fight" and (owned := owned_floor_thing(play.simulation, planned.target_id)):
        name = _s(owned.get("name")) or planned.target_id  # someone else's: a theft, asked first (crime-and-law.md, 6)
        return refuse(play.session, [*taken.lines, "Take it anyway?"],
                      choices=(card("Take it anyway", f"take the {name} anyway", "steal", planned.target_id),))
    return _handled(play, taken)


def equip(play: Play) -> Resolution:
    if (waits := _waits(play, "equip")) is not None:
        return waits
    return _handled(play, items.equip_item(play.simulation, items.best_of_its_name(play.simulation, play.planned.target_id)))


def unequip(play: Play) -> Resolution:
    if (waits := _waits(play, "unequip")) is not None:
        return waits
    return _handled(play, items.unequip_item(play.simulation, play.planned.target_id))


def give(play: Play) -> Resolution:
    if kept := visiting.refused(play.simulation, play.planned, play.slots):
        return refuse(play.session, [kept])
    thing = next((row for row in items.inventory_items(play.simulation) if _s(row.get("item_id")) == play.planned.target_id), {})
    if (back := handed_back(play.simulation, thing, play.planned.second_target_id or "")) is not None:
        changes, line, no = back
        return done_in(play.session, 0 if no else 5, changes, [line], refused=no, told=not no)
    planned, asked = handed_over(play.session, play.planned)
    if asked is not None:
        return asked
    given = items.give_item(play.simulation, planned.target_id, planned.second_target_id, quantity=play.slots.quantity,
                            everything=play.slots.everything)
    return done_in(play.session, given.minutes, given.changes, given.lines, refused=given.refused, told=not given.refused)


def _waits(play: Play, act: str) -> Resolution | None:
    """What no one has hands for in the middle of a fight."""
    said = items.in_a_fight(play.simulation, act, play.planned.target_id) if play.planned.reason == "in_fight" else ""
    return refuse(play.session, [said]) if said else None


def _handled(play: Play, outcome: ItemOutcome) -> Resolution:
    if play.planned.reason == "in_fight" and not outcome.refused:
        return spent_in_a_fight(play.session, outcome)
    return done_in(play.session, outcome.minutes, outcome.changes, outcome.lines, refused=outcome.refused,
                   told=not outcome.refused, rolls=outcome.rolls,
                   action_result={"kind": "check", **outcome.record} if outcome.record else None)


__all__ = ["drop", "equip", "give", "take", "unequip", "use"]
