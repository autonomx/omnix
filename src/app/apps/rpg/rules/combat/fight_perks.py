"""What the hero's perks change in a fight (docs/rpg/design/perks-and-styles.md, 4.2): who takes a blow aimed at a
companion, the first steps of a turn, what stays held through a heavy blow, a foe nobody has hurt, and the points a
felled foe gives back. ``rules/perks.py`` says which perks work with the weapon in hand; the blow, the walk and the turn
ask here and apply what they are told. The marks this keeps live on the fight's own section and go with it.

The blow struck back after a foe's miss is ``walking.strikes_back``, beside the other blow struck between the hero's
turns: both use the one reaction."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import perks
from app.apps.rpg.rules.combat import distance, hero_turn
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.fight_core import HURT, WATCHED, living_actor_ids, participant
from app.apps.rpg.rules.combat.tactics import guard_of, steps_in

TRIED = "tried_by_hero"  # on a foe's row: the hero has tried a blow at them in this fight
HOLD_KEPT = "hold_kept"  # on the fight: its first heavy blow has already left the hero what they hold
STEPS, PRESSED_ON = "steps", "press_on"  # what ``hero_turn`` counts of a turn


# -- who takes a blow ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Taken:
    """Who takes a blow, a shot or a power aimed at one person, settled before its roll: nobody looks again after."""

    who: str
    guard: str = ""  # whoever guards the one it was aimed at, when they take it
    perk: perks.Perk | None = None  # the hero's ``step_between``, when it is why the hero takes it
    braced: int = 0  # what a guard who is ready for it adds to their defence (fight-tactics.md, 7)

    @property
    def halved(self) -> bool:
        return self.perk is not None and self.perk.stronger


def takes(simulation: Mapping[str, Any], combat: dict[str, Any], striker: str, target_id: str) -> Taken:
    """Who takes what ``striker`` aims at ``target_id``: whoever guards them; else, for a companion a foe strikes at,
    the hero whose perk it is, who can react and stands beside them, which spends the reaction; else they do. A companion
    who guards on the map has stepped in for this round with it, so ask only for a blow that is struck."""
    guard = guard_of(combat, target_id)  # the one guard rule, either side (combat.md, part 1)
    if guard:
        return Taken(guard, guard=guard, braced=steps_in(combat, guard))
    if target_id == "player" or not distance.is_foe(combat, striker) or _s(participant(combat, target_id).get("side")) != "party":
        return Taken(target_id)
    perk = perks.with_weapon(simulation, "step_between", perks.in_hand(simulation))
    if perk is None or not distance.strikes_by_hand(simulation) or not distance.can_react(combat, "player") \
            or not _near(combat, striker, target_id):
        return Taken(target_id)
    participant(combat, "player")["reacted"] = True
    return Taken("player", perk=perk)


def _near(combat: Mapping[str, Any], foe_id: str, ward: str) -> bool:
    """Whether the hero stands where they can step between: on the map beside the companion. In a text fight everyone
    of one side counts as near, so there the foe is beside the hero, or both fight one foe hand to hand."""
    if distance.on_the_grid(combat):
        return ward in distance.beside_own(combat, "player")
    fought = set(distance.engaged_with(combat, "player"))
    return foe_id in fought or bool(fought & set(distance.engaged_with(combat, ward)))


# -- a foe nobody has hurt -----------------------------------------------------------------------------------------------
def enter(simulation: Mapping[str, Any], combat: dict[str, Any]) -> None:
    """Each command of a fight: while the hero has a perk that asks for it, the fight marks who has been hurt and whom
    the hero has struck at. A foe who came into it hurt is marked, and a perk bought in the middle of a fight reads
    what the hero already tried from the fight's log."""
    if not any(perk.keeps == "fresh_foe" for perk in perks.rows(simulation)):
        combat.pop(WATCHED, None)
        return
    foes = [participant(combat, foe) for foe in living_actor_ids(combat, "enemy")]
    for row in foes:
        if int(row.get("hp") or 0) < int(row.get("max_hp") or 0):
            row[HURT] = True
    if not combat.get(WATCHED):
        combat[WATCHED] = True
        for entry in map(_d, _l(combat.get("combat_log"))):
            if _s(entry.get("actor_id")) == "player" and "hit" in entry and not entry.get("power") and not entry.get("bomb"):
                tried(combat, _s(entry.get("target_id")))


def tried(combat: dict[str, Any], foe_id: str) -> None:
    """The hero has tried a blow at this foe, hit or miss."""
    if combat.get(WATCHED) and distance.is_foe(combat, foe_id):
        participant(combat, foe_id)[TRIED] = True


def fresh(simulation: Mapping[str, Any], combat: Mapping[str, Any], foe_id: str) -> perks.Perk | None:
    """The hero's perk for a first blow at ``foe_id``, whom nobody has hurt in this fight and they haven't struck at."""
    row = participant(dict(combat), foe_id)
    if not combat.get(WATCHED) or not distance.is_foe(combat, foe_id) or row.get(HURT) or row.get(TRIED) \
            or int(row.get("hp") or 0) < int(row.get("max_hp") or 0):
        return None
    return perks.with_weapon(simulation, "fresh_foe", perks.in_hand(simulation))


# -- what the hero holds -------------------------------------------------------------------------------------------------
def keeps_hold(simulation: Mapping[str, Any], combat: dict[str, Any]) -> perks.Perk | None:
    """The perk that leaves the hero what they hold through this heavy blow, the first of the fight; it isn't used up
    while they hold nothing."""
    held = _d(combat.get("held"))
    if not held or held.get("ended") or combat.get(HOLD_KEPT):
        return None
    perk = perks.with_weapon(simulation, "keep_hold", perks.in_hand(simulation))
    if perk:
        combat[HOLD_KEPT] = True
    return perk


# -- the turn's points ---------------------------------------------------------------------------------------------------
def free_steps(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> int:
    """How many points of ordinary movement are still free this turn: the turn's first ones, whatever paid for them."""
    if perks.with_weapon(simulation, "first_steps", perks.in_hand(simulation)) is None:
        return 0
    return max(0, points.FREE_STEPS - hero_turn.times(combat, STEPS))


def step_price(simulation: Mapping[str, Any], combat: Mapping[str, Any], cost: int) -> int:
    """What a walk that costs ``cost`` takes of the hero's points, less what is free."""
    return max(0, int(cost) - free_steps(simulation, combat))


def pay_steps(simulation: Mapping[str, Any], combat: dict[str, Any], cost: int) -> int:
    """The hero walks: what it takes of their points, paid. A walk with another weapon in hand counts too, so taking
    the right one in hand later doesn't make the third point the first."""
    price = step_price(simulation, combat, cost)
    if any(perk.keeps == "first_steps" for perk in perks.rows(simulation)):
        hero_turn.count(combat, STEPS, by=int(cost))
    hero_turn.pay(combat, price)
    return price


def press_on(simulation: Mapping[str, Any], combat: dict[str, Any], blow: Mapping[str, Any]) -> dict[str, Any]:
    """A blow of the hero's own turn brought a foe down: the points it gives back, once a turn and never above what the
    turn began with. What the blow's record keeps of it; {} without the perk, when nothing is given back, or for a
    charge, which takes the whole turn whatever it began with."""
    perk = perks.with_weapon(simulation, "press_on", perks.in_hand(simulation)) if blow.get("defeated") else None
    if perk is None or hero_turn.times(combat, PRESSED_ON) or participant(combat, "player").get("charging"):
        return {}
    back = hero_turn.gives_back(combat, points.PRESS_ON[perk.stronger])
    if not back:
        return {}
    hero_turn.count(combat, PRESSED_ON)
    return {"points_back": back, "perks": [*_l(blow.get("perks")), perk.acted(f"{back} point{'' if back == 1 else 's'} back")]}


__all__ = ["HOLD_KEPT", "TRIED", "Taken", "enter", "free_steps", "fresh", "keeps_hold", "pay_steps", "press_on",
           "step_price", "takes", "tried"]
