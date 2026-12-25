"""Walking away in a fight, and what it costs (docs/rpg/design/fight-tactics.md, 5): the blows of the one whose reach
somebody leaves, a walk over the map carried out, and one who flees struck at as they go."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.rules import perks
from app.apps.rpg.rules.combat import afflictions, distance, ground_harm, leftovers, nerve
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.blows import strike
from app.apps.rpg.rules.combat.fighters import member_shoots
from app.apps.rpg.rules.fight_core import participant
from app.apps.rpg.rules.combat.tactics import last_striker, ordered_back

Cell = tuple[int, int]
Conditions = dict[str, list[dict[str, Any]]]


def strikes_early(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, actor_id: str,
                  struck_id: str = "player") -> list[dict[str, Any]]:
    """A foe that one of the hero's side walks away from makes the blows of its next turn at once (action-points.md, 6):
    each its whole points would pay for, at full strength: those by hand, and of one with none its shots, without the
    disadvantage of shooting someone so close. It makes none when that turn comes. They stop if the one it strikes
    falls."""
    if not distance.can_react(combat, actor_id) or distance.waiting(combat, actor_id):
        return []
    actor = participant(combat, actor_id)
    actor["reacted"] = actor["struck_early"] = True
    named, once = points.attacks_of(actor), int(actor.get("once_a_turn") or 0)
    made: list[dict[str, Any]] = []
    shoots = not distance.strikes_too(actor)
    for number, attack in enumerate(points.attacks_used(actor, points.foes(actor), shoots=shoots), 1):
        struck = strike(simulation, combat, conditions, actor_id, struck_id, kind="early_blow", attack=attack,
                        number=number, ranged=shoots, once=once if named else 0)
        once = 0 if struck["hit"] else once
        made.append({**struck, "early": True})
        if int(participant(combat, struck_id).get("hp") or 0) <= 0:
            break
    return made


def _by_hand(simulation: Mapping[str, Any], combat: dict[str, Any], striker: str) -> bool:
    """Whether one of the hero's side has something to strike with by hand: one who holds only a bow hasn't
    (fight-tactics.md, 5)."""
    if striker == "player":
        return distance.strikes_by_hand(simulation)
    row = participant(combat, striker)
    return not member_shoots(simulation, striker) if row.get("side") == "party" else distance.strikes_too(row)


def reacts(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, striker: str,
           foe_id: str) -> dict[str, Any] | None:
    """The free blow of one of the hero's side at a foe that leaves their reach (edge-reactions-and-sustain.md, 3.1),
    once between their turns; ``None`` when they have none to give. Whether they reach it is for whoever asks."""
    if not distance.can_react(combat, striker) or distance.waiting(combat, striker):
        return None
    if not _by_hand(simulation, combat, striker):
        return None
    if ordered_back(combat, striker) and foe_id != last_striker(combat, at={striker}, side="enemy"):
        return None  # told to hang back, they strike only one who attacks them
    participant(combat, striker)["reacted"] = True
    return strike(simulation, combat, conditions, striker, foe_id, kind="reaction")


def strikes_back(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, foe_id: str,
                 missed: Mapping[str, Any]) -> dict[str, Any] | None:
    """The hero's blow at a foe whose own, by hand and at them, has just ``missed`` (perks-and-styles.md, 4.2,
    ``answer``): with the one reaction, for half its damage, or all of it with the mastery. ``None`` when there is none.
    Blows drawn by the hero walking away aren't answered, nor are shots, powers and areas: nobody asks here for those."""
    if missed.get("hit") or missed.get("target_id") != "player" or not distance.is_foe(combat, foe_id):
        return None
    perk = perks.with_weapon(simulation, "answer", perks.in_hand(simulation))
    if perk is None or not distance.in_the_fight(participant(combat, foe_id)) or not distance.gets_to(combat, "player", foe_id):
        return None
    if not distance.can_react(combat, "player") or distance.waiting(combat, "player") or not distance.strikes_by_hand(simulation):
        return None
    participant(combat, "player")["reacted"] = True
    blow = strike(simulation, combat, conditions, "player", foe_id, kind="answer", halved=not perk.stronger)
    return {**blow, "perks": [*_l(blow.get("perks")), perk.acted("you struck back")]}


def as_it_flees(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, foe_id: str) -> list[dict[str, Any]]:
    """The free blows at a foe that turns to flee, in the fight's order until it falls: of each of the party and the
    guards whose hand gets to it on the map, and of the hero alone in a text fight."""
    made: list[dict[str, Any]] = []
    ours = set(distance.for_the_hero(combat)) if distance.on_the_grid(combat) else {"player"}
    for striker in distance.in_turn_order(combat):
        if striker not in ours or not distance.gets_to(combat, striker, foe_id):
            continue
        struck = reacts(simulation, combat, conditions, striker, foe_id)
        if struck:
            made.append(struck)
            if not distance.in_the_fight(participant(combat, foe_id)):
                break
    return made


def goes(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: Conditions, ground: Any, actor_id: str,
         path: Iterable[Cell], blows: list[dict[str, Any]], *, stoops: int | None = None) -> tuple[Cell, ...]:
    """Somebody other than the hero walks over the map. Whoever's reach a step leaves strikes before it is taken: a foe
    makes its next turn's blows, and one of the hero's side gives a free one. What burns on a square harms them as they
    come onto it (section 12). Who is beside whom is read again before a blow: whoever guards the walker, or steps in for
    them, does so from beside where they are by then. A walker brought down lies where they were. ``stoops``: from which square on a big one
    goes stooping (section 9). How far they came."""
    path, row, burns = tuple(path), participant(combat, actor_id), bool(leftovers.hazards(combat))
    foe = distance.is_foe(combat, actor_id)

    def stands(at: int) -> None:
        row["cell"] = list(path[at])
        if stoops is not None and at >= stoops and not row.get("stooping"):
            row["stooping"] = True
            entry = {"kind": "stoops", "round": int(combat.get("round") or 1), "actor_id": actor_id}
            combat.setdefault("combat_log", []).append(entry)
            blows.append(entry)

    def went(to: int) -> tuple[Cell, ...]:
        """The squares of its way, the one it stooped on once."""
        return tuple(cell for at, cell in enumerate(path[:to]) if at != stoops or not at or cell != path[at - 1])

    for step, left in enumerate(ground.leaves(combat, path, walker=actor_id, stoops=stoops), 1):
        for other in left:
            stands(step - 1)
            ground.read(combat)
            if foe:
                free = reacts(simulation, combat, conditions, other, actor_id)
                made = [free] if free else []
            else:
                made = strikes_early(simulation, combat, conditions, other, actor_id)
            if not made:
                continue
            blows.extend(made)
            blows.extend(nerve.tested(combat))
            if not distance.in_the_fight(row):
                ground.read(combat)
                return went(step)
        if burns:
            stands(step)
            if ground_harm.burn(simulation, combat, ground, actor_id, blows):
                blows.extend(nerve.tested(combat))
                if not distance.in_the_fight(row):
                    ground.read(combat)
                    return went(step + 1)
    stands(len(path) - 1)
    ground.read(combat)
    return went(len(path))


def stands_up(combat: dict[str, Any], ground: Any, actor_id: str, toward: str) -> None:
    """One that stoops stands up as its turn begins, for nothing and drawing no blow, where there is room for its body
    (section 9); else it goes on stooping, and so does one that is held where it is."""
    row = participant(combat, actor_id)
    if not row.get("stooping") or ground is None or afflictions.has(row, "pinned"):
        return
    cell = ground.upright(combat, actor_id, toward)
    if cell is None:
        return
    if _l(row.get("post")) == _l(row.get("cell")):
        row["post"] = list(cell)
    row["cell"] = list(cell)
    row.pop("stooping")
    ground.read(combat)


__all__ = ["as_it_flees", "goes", "reacts", "stands_up", "strikes_back", "strikes_early"]
