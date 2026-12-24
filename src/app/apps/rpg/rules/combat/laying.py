"""What a power that leaves something puts on a fight's ground (docs/rpg/design/fight-tactics.md, 12): which squares it
would take, whether one who chooses for themselves would lay it there, and the laying. What the hero says of it is
``hero_leaves.py``'s; what comes of it afterwards is ``leftovers.py``'s and ``ground_harm.py``'s."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.rules.combat import distance, leftovers, summoning
from app.apps.rpg.rules.combat.runtime_core import participant
from app.apps.rpg.rules.powers import harm as harms
from app.apps.rpg.rules.powers.leavings import Leaves

Cell = tuple[int, int]


def squares_on(combat: Mapping[str, Any], ground: Any, user: str, leaves: Leaves | None, target: str, *,
               to: Cell | None = None) -> frozenset[Cell]:
    """The squares a hazard of theirs would take, laid under ``target`` (a big one where it is nearest them) or on the
    square ``to``; none for a power that leaves none, and in a fight without squares."""
    if leaves is None or not leaves.hazard or ground is None or not distance.on_the_grid(combat):
        return frozenset()
    middle = to or ground.area_of(combat, user, "burst", 0, target=target)[1]
    found: frozenset[Cell] = ground.hazard_on(middle, leaves.wide) if middle else frozenset()
    return found


def on_their_own(combat: Mapping[str, Any], ground: Any, user: str, cells: Iterable[Cell]) -> bool:
    """Whether one of the user's own side, themselves among them, stands on any of the squares."""
    foe, squares = distance.is_foe(combat, user), set(cells)
    return any(distance.is_foe(combat, one) == foe and not squares.isdisjoint(body)
               for one, body in ground.bodies(combat).items()) if squares else False


def worth_laying(combat: Mapping[str, Any], ground: Any, user: str, leaves: Leaves | None, target: str) -> bool:
    """Whether one who chooses for themselves would lay it under somebody for its own sake: it can touch them, none of
    the user's own side stands in it, and nothing lies there yet."""
    cells = squares_on(combat, ground, user, leaves, target)
    return (bool(cells) and leaves is not None and harms.stance(participant(dict(combat), target), leaves.harm) != "untouched"
            and not on_their_own(combat, ground, user, cells) and leftovers.burning(combat).isdisjoint(cells))


def shielding(combat: Mapping[str, Any], ground: Any, user: str, leaves: Leaves, far: int, named: str = ""
              ) -> tuple[list[Cell], str]:
    """The place of a barrier nobody gave a square for: before the one of the party ``named`` (the hero, when nobody
    is), against the foe nearest them, or the foe ``named``. No squares and why, where there is none."""
    foe = named if named and distance.is_foe(combat, named) else ""
    found: tuple[list[Cell], str] = ground.shielding(combat, user, "player" if foe or not named else named, leaves.squares,
                                                     far, foe=foe)
    return found


def lays(simulation: Mapping[str, Any], combat: dict[str, Any], ground: Any, user: str, leaves: Leaves | None, power: str,
         name: str, cells: Iterable[Cell], entries: list[dict[str, Any]]) -> None:
    """What the power leaves lies there from now on, and the ground knows it. It harms nobody as it is laid. The creature
    a power calls comes to the side of its user."""
    if leaves is not None and leaves.summons:
        summoning.comes(simulation, combat, ground, user, leaves, name, entries)
        return
    entry = leftovers.lay(combat, leaves, by=user, power=power, name=name, on=sorted(cells)) if leaves is not None else None
    if entry is not None:
        entries.append(entry)
        ground.read(combat)


__all__ = ["lays", "on_their_own", "shielding", "squares_on", "worth_laying"]
