"""What the country and the place hold: a search of it, a hunt in it, and the sky over it."""
from __future__ import annotations

from app.apps.rpg.rules import exploration
from app.apps.rpg.rules.combat.fight import Opening, open_fight
from app.apps.rpg.rules.ecology import compose_encounter
from app.apps.rpg.rules.forecast import forecast
from app.apps.rpg.rules.powers.finding import followed
from app.apps.rpg.rules.quest.progress import check_asked
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.session.turn.acts.play import Play
from app.apps.rpg.session.turn.acts.trying import rolled
from app.apps.rpg.session.turn.resolved import came_to, done_in, refuse, Resolution


def explore(play: Play) -> Resolution:
    if play.planned.reason == "forecast":  # reading the sky
        return came_to(play.session, forecast(play.simulation), needs="standard_turn", paced=True)
    if play.planned.reason == "hunt":
        return _hunt(play)
    if check_asked(play.simulation, "search"):  # a quest's search of this place, read as a search of the area
        return rolled(play.instead(mechanic="check", target_id="", ticks=1, reason="search"))
    searched = exploration.explore(play.session)  # what is hidden here (EV-10)
    return done_in(play.session, searched.minutes, searched.changes, searched.lines, needs="standard_turn",
                   told=bool(searched.changes), paced=True, rolls=searched.rolls)


def _hunt(play: Play) -> Resolution:
    """A hunt (enemies.md, 15), and the fight with what it finds."""
    session, simulation = play.session, play.simulation
    hunted = exploration.hunt(simulation, play.planned.target_id, turn=int(play.turn_key))
    if hunted.refused:
        return refuse(session, hunted.lines)
    used_up = followed(simulation)  # the tracks a power read here (powers.md, 6)
    found = compose_encounter(simulation, place=hero_location(simulation), purpose="hunt", seed_key=play.turn_key,
                              among=(hunted.found,)) if hunted.found else None
    met = open_fight(simulation, Opening(encounter={**found, "hunted": True}), turn_key=play.turn_key) if found else None
    if met is None or met.refused:
        return done_in(session, hunted.minutes, used_up, hunted.lines, needs="standard_turn", paced=True, rolls=hunted.rolls)
    return done_in(session, hunted.minutes + met.minutes, [*used_up, *met.changes], [*hunted.lines, *met.lines],
                   needs="standard_turn", rolls=(*hunted.rolls, *(met.report.get("rolls") or ())))


__all__ = ["explore"]
