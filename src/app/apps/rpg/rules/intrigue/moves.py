"""The ``stealth`` mechanic's rule (stealth-and-intrigue.md, section 16): what the hero can do unseen or as somebody
else here, each choice carried out by the module that owns it."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.rules.intrigue import free_ways, guise, hiding
from app.apps.rpg.rules.intrigue.guise import Done


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """(id, words) of every stealthy choice now, for the scene the reading picks from."""
    hidden = hiding.concealed(simulation) is not None
    return [*guise.choices(simulation),
            (hiding.OUT, "come out of hiding") if hidden else (hiding.HIDE, "hide here, so that nobody notices you"),
            *free_ways.choices(simulation)]


def to_read(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The choices the reading of a typed line picks from: the same, and those that can't be done now, so that the line
    is told why. With hiding the only one listed, "I pull my hood up" was read as that, and "I take the hood off" as
    nothing the rules know, which the narrator then told as done."""
    offered = choices(simulation)
    known = {choice for choice, _ in offered}
    never = [(guise.NONE, "cover your face or dress as somebody else in anything not listed here"),
             (guise.OFF, "take off a hood, a mask or a guise"), (hiding.OUT, "come out of hiding")]
    return [*offered, *(row for row in never if row[0] not in known)]


def act(simulation: Mapping[str, Any], target_id: str, *, turn_key: str = "", turn: int = 0) -> Done:
    if target_id.startswith(guise.PREFIX):
        return guise.act(simulation, target_id, turn_key=turn_key)
    if target_id == hiding.HIDE:
        tried = hiding.hide(simulation, turn_key=turn_key, turn=turn)
        return Done(tried.changes, tried.lines, minutes=tried.minutes, refused=tried.refused, rolls=tried.rolls)
    if target_id == hiding.OUT:
        changes, lines = hiding.come_out(simulation, turn=turn)
        return Done(changes, lines or ["You are not hiding."], refused=not changes)
    return Done(lines=["There is nothing like that to do here."], refused=True)


__all__ = ["act", "choices", "to_read"]
