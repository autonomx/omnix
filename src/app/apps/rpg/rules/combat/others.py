"""Everyone else's turns in a fight (docs/rpg/design/combat.md): the turn passed on, whom each strikes, a creature acting
as its kind does, and when the fight is over."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import held_abilities, rolls
from app.apps.rpg.rules.ranks import flee_share, rank_of
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
from app.apps.rpg.rules.combat.runtime_core import (
    combat_seed,
    current_actor_id,
    default_target_for_actor,
    deterministic_roll,
    living_actor_ids,
    living_enemy_ids,
    living_party_ids,
    participant,
)
from app.apps.rpg.rules.combat.runtime_turns import next_turn
from app.apps.rpg.rules.combat.tactics import foe_target, member_role, member_target
from app.apps.rpg.rules.combat import distance, lost_turns, nerve
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.blows import strike
from app.apps.rpg.rules.combat.fighters import ALLY, PERSON_NUMBERS, calling_numbers


# A creature acting as its kind does (encounters.md): one that flees when hurt tries once, below this share of its
# health; one that calls allies does so once, below this share, and is answered on a seeded even chance.
FLEE_SHARE, CALL_SHARE, CALL_CHANCE = 0.30, 0.50, 50
SCAVENGER_FLEE_SHARE = 0.5  # a scavenger tries to flee below half its health (enemies.md, 3)


def advance(combat: dict[str, Any], *, lost: bool = False) -> None:
    """The turn under way is over, taken or ``lost``: what ends with it ends, and the next in the order begins theirs."""
    actor_id = current_actor_id(combat)
    if not lost:
        lost_turns.taken(combat, actor_id)
    if actor_id == "player":
        lost_turns.hero_turn_resolved(combat)
        held_abilities.hero_turn_over(combat)
    combat.update(next_turn(combat))  # the turn order, the round, and start-of-turn conditions, on the section alone


def flee_below(actor: Mapping[str, Any]) -> float | None:
    """Below what share of its health a creature tries to flee (enemies.md, 3 and 8), or ``None`` when it never
    does: what it is doing comes first (defending, never; scavenging, below half), then its behaviour."""
    context = _s(actor.get("context"))
    if context == "defending":
        return None
    if context == "scavenging":
        return SCAVENGER_FLEE_SHARE
    # Its rank moves only when it flees (young, normal, elder); an alpha, a champion or a boss never does.
    return flee_share(rank_of(actor)) if _s(actor.get("behaviour")) == "flees_when_hurt" else None


def _behaves(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str) -> dict[str, Any] | None:
    """A creature acting as its kind does on its turn instead of striking (encounters.md): trying once to flee when
    badly hurt (the hero's own rule to break away), or calling an ally once; ``None`` when it simply fights."""
    actor = participant(combat, actor_id)
    behaviour = _s(actor.get("behaviour"))
    hp, most = int(actor.get("hp") or 0), max(1, int(actor.get("max_hp") or 1))
    entry: dict[str, Any] | None = None
    share = flee_below(actor)
    if share is not None and hp < most * share and not actor.get("tried_to_flee"):
        actor["tried_to_flee"] = True
        roll = rolls.d20(combat_seed(combat, "flee", actor_id)).natural
        bar = 10 + 2 * max([int(participant(combat, ally).get("initiative_bonus") or 0)
                            for ally in living_party_ids(combat)] or [0])
        escaped = roll + int(actor.get("initiative_bonus") or 0) >= bar
        if escaped:
            actor["status"] = "fled"
        entry = {"kind": "foe_flee", "actor_id": actor_id, "roll": roll, "needed": bar, "escaped": escaped}
    elif ((behaviour == "calls_allies" or "rallying" in _l(actor.get("affixes")))
          and hp < most * CALL_SHARE and not actor.get("called")):
        actor["called"] = True
        entry = {"kind": "foe_call", "actor_id": actor_id,
                 "answered": deterministic_roll(combat_seed(combat, "call", actor_id), 1, 100) <= CALL_CHANCE}
        kin = sum(1 for row in _d(combat.get("participants")).values()
                  if _s(_d(row).get("definition_id")) == _s(actor.get("definition_id")))
        ally = instantiate_campaign_creature(simulation, _s(actor.get("definition_id")), instance_index=kin + 1)
        if entry["answered"] and ally is not None:
            ally_id = _s(ally["actor_id"])
            combat["participants"][ally_id] = {**ally, "called": True, "status_effects": []}  # the ally calls no one
            order = _l(combat.get("initiative_order"))
            order.insert(int(combat.get("turn_index") or 0) + 1, {"actor_id": ally_id, "initiative": 0, "roll": 0,
                                                                   "bonus": 0})
            combat["initiative_order"] = order
            entry["ally_id"] = ally_id
    if entry is not None:
        combat.setdefault("combat_log", []).append({"round": int(combat.get("round") or 1), **entry})
    return entry


def settle(combat: dict[str, Any]) -> str:
    """Whether the fight is over: '' while both sides stand. No foe still fighting: a victory if one fell or
    yielded (combat.md, 2: experience only for the creatures down), else the foes fled."""
    if not living_enemy_ids(combat):
        foes = [_d(row) for row in _d(combat.get("participants")).values() if _s(_d(row).get("side")) == "enemy"]
        if not any(int(row.get("hp") or 0) <= 0 or _s(row.get("status")) == "yielded" for row in foes):
            combat.update(active=False, ended_reason="enemy_fled")
            return "foe_fled"
        combat.update(active=False, ended_reason="enemy_side_defeated")
        return "victory"
    if not living_party_ids(combat):
        combat.update(active=False, ended_reason="party_side_defeated")
        return "defeat"
    return ""


def until_hero(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]]) -> tuple[list[dict[str, Any]], str]:
    """Everyone whose turn comes before the hero's acts, each striking the first foe standing. A turn the hero has
    lost (stunned) is lost here, as it comes up: the pass goes on to the hero's turn to act, however many join on the
    way, so the player is never asked for an action that would be thrown away."""
    blows: list[dict[str, Any]] = []
    while True:  # it ends: the hero's turn comes round, and no one loses two turns running
        actor_id = current_actor_id(combat)
        if combat.get("active") is not True or not actor_id:
            return blows, ""
        missed = lost_turns.lose(combat, actor_id)
        if actor_id == "player":
            if missed is None:
                return blows, ""
            held_abilities.lose_hold(combat, "stunned")
            blows.append(missed)
            advance(combat, lost=True)
            continue
        actor = participant(combat, actor_id)
        stunned = missed is not None
        standing = _s(actor.get("status") or "active") == "active" and int(actor.get("hp") or 0) > 0
        role = _role(simulation, actor_id) if standing and _s(actor.get("side")) == "party" else ""
        if _s(actor.get("side")) == "party":  # a member by their role, after their orders (combat.md, part 1)
            actor.pop("guarding", None)
            target_id = member_target(combat, actor_id, role) if standing else ""
            if role == "keeps_back" and target_id and not distance.engaged(combat, actor_id, target_id):
                target_id = ""  # they strike only a foe beside them (combat.md, part 3)
        else:
            target_id = target_of(combat, actor_id)
            if standing and target_id and _s(actor.get("aim")) != target_id:
                if _s(actor.get("side")) == "enemy" and (actor.get("aim") or target_id != "player"):
                    turned = {"kind": "target", "round": int(combat.get("round") or 1), "actor_id": actor_id,
                              "target_id": target_id}  # "the wolves turn on Ines" (combat.md, the narrator)
                    combat.setdefault("combat_log", []).append(turned)
                    if not stunned:
                        blows.append(turned)
                actor["aim"] = target_id
        if standing and missed is not None:
            blows.append(missed)
        if standing and not stunned and actor.get("breaking"):  # its nerve broke: it tries to flee (combat.md, 2)
            blows.append(nerve.flee(combat, actor_id, unengaged=not distance.engaged_with(combat, actor_id)))
            blows.extend(nerve.tested(combat))
            ended = settle(combat)
            if ended:
                return blows, ended
        elif standing and not stunned and target_id:
            acted = _behaves(simulation, combat, actor_id) if _s(actor.get("side")) == "enemy" else None
            shoots = role == "ranged" if role else _s(actor.get("side")) == "enemy" and distance.ranged_foe(actor)
            if acted is None and not shoots and not distance.engaged(combat, actor_id, target_id):
                # Reaching its target takes the turn; a foe leaves any other engagement (combat.md, part 3).
                blows.append(distance.engage(combat, actor_id, target_id, only=_s(actor.get("side")) == "enemy"))
            else:
                blows.append(acted or strike(simulation, combat, conditions, actor_id, target_id, ranged=shoots))
                blows.extend(nerve.tested(combat))  # right after the blow, before the next one acts
                ended = settle(combat)
                if ended:
                    return blows, ended
        hindered = _d(actor.get("hindered"))
        if hindered:  # an ability's hindrance wears off with the turns it lasts
            left = int(hindered.get("turns") or 0) - 1
            if left > 0:
                actor["hindered"] = {**hindered, "turns": left}
            else:
                actor.pop("hindered", None)
        advance(combat, lost=stunned)


def target_of(combat: dict[str, Any], actor_id: str) -> str:
    """Whom an actor strikes: the first foe standing; a foe beside others turns every other one of them on those
    fighting beside the hero (a caravan's guards are struck too, not the hero alone)."""
    if _s(participant(combat, actor_id).get("side")) == "enemy":
        allies = living_actor_ids(combat, ALLY)
        foes = living_actor_ids(combat, "enemy")
        if allies and actor_id in foes and foes.index(actor_id) % 2 == 1:
            return allies[0]
        return foe_target(combat, actor_id)  # by its tactics, chosen at each of its turns (combat.md, part 1)
    aimed = _s(participant(combat, actor_id).get("strike_at"))
    if aimed and aimed in living_enemy_ids(combat):  # the foe the hero named for this one's blow (party.md, 3)
        return aimed
    return default_target_for_actor(combat, actor_id)


def _role(simulation: Mapping[str, Any], npc_id: str) -> str:
    """A member's role this turn (combat.md, part 1): from their calling and the weapon they hold. Holding a heal
    (support) waits for abilities on the companion path."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment
    from app.apps.rpg.rules.party.members import member

    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    numbers = calling_numbers(person)
    rank = next(name for name, row in PERSON_NUMBERS.items() if row is numbers)
    inventory = _d(_d(member(simulation, npc_id)).get("inventory"))
    held = {_s(_d(item).get("item_id")): _d(item) for item in _l(inventory.get("items"))}
    weapon = held.get(_s(_d(inventory.get("equipment")).get("weapon")), {})
    tags = {*map(_s, _l(weapon.get("tags"))), *map(_s, _l(item_equipment(weapon).get("tags")))} if weapon else set()
    ranged = "ranged" in tags or bool(set(_s(weapon.get("name")).casefold().split()) & {"bow", "crossbow", "sling"})
    return member_role({**person, "role": person.get("role") or ""}, ranged=ranged, heals=False, numbers_rank=rank)


__all__ = ["CALL_CHANCE", "CALL_SHARE", "FLEE_SHARE", "SCAVENGER_FLEE_SHARE", "advance", "flee_below", "settle", "target_of", "until_hero"]
