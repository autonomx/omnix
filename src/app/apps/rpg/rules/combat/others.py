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
from app.apps.rpg.rules.combat import (
    afflictions,
    companion_powers,
    distance,
    foe_casting,
    foe_powers,
    hero_turn,
    lost_turns,
    nerve,
    points,
    quickened,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.blows import phase_entered, strike
from app.apps.rpg.rules.combat.fighters import ALLY, PERSON_NUMBERS, blow_price, calling_numbers, in_fight_size


# A creature acting as its kind does (encounters.md): one that flees when hurt tries once, below this share of its
# health; one that calls allies does so once, below this share, and is answered on a seeded even chance.
FLEE_SHARE, CALL_SHARE, CALL_CHANCE = 0.30, 0.50, 50
SCAVENGER_FLEE_SHARE = 0.5  # a scavenger tries to flee below half its health (enemies.md, 3)
DOWN_ROUNDS = 20  # how long the party fights on over a fallen hero before it carries them off


def advance(simulation: Mapping[str, Any], combat: dict[str, Any], blows: list[dict[str, Any]], *, lost: bool = False) -> str:
    """The turn under way is over, taken or ``lost``: what ends with it ends, and the next in the order begins theirs,
    with what their conditions take of them. That is a loss like a blow's: a boss's phase, defeat, the others' nerve
    and the end of the fight come of it (powers.md, 5). How the fight ended, or ""."""
    actor_id = current_actor_id(combat)
    if not lost:
        lost_turns.taken(combat, actor_id)
    if actor_id == "player":
        lost_turns.hero_turn_resolved(combat)
        held_abilities.hero_turn_over(combat)
        quickened.hero_turn_over(combat)
    afflictions.turn_over(participant(combat, actor_id), lost=lost)
    combat.pop("last_condition_tick_result", None)
    combat.update(next_turn(combat, loss=lambda row, amount: _loss(simulation, row, amount)))
    return _suffered(simulation, combat, blows)


def _loss(simulation: Mapping[str, Any], row: Mapping[str, Any], amount: int) -> int:
    """What a loss to conditions comes to: for the party, as the campaign has its damage taken (settings.md)."""
    if _s(row.get("side")) != "party":
        return amount
    from app.apps.rpg.rules.settings import percent_of

    return percent_of(simulation, "damage_taken", amount)


def _suffered(simulation: Mapping[str, Any], combat: dict[str, Any], blows: list[dict[str, Any]]) -> str:
    """What the turn's beginning took of the one whose turn it is, and what comes of it."""
    ticked = _d(combat.get("last_condition_tick_result"))
    actor_id = _s(ticked.get("actor_id"))
    before, after = int(ticked.get("hp_before") or 0), int(ticked.get("hp_after") or 0)
    if not actor_id or after >= before:
        return ""
    entry = {"kind": "condition_harm", "round": int(combat.get("round") or 1), "actor_id": actor_id,
             "conditions": [_s(_d(row).get("kind")) for row in _l(ticked.get("effects_ticked")) if _d(row).get("damage")],
             "damage_applied": before - after, "target_hp_after": after, "defeated": after <= 0}
    combat.setdefault("combat_log", []).append(entry)
    blows.append(entry)
    actor = participant(combat, actor_id)
    if after <= 0:
        actor["status"] = "defeated"
        if actor_id == "player":
            held_abilities.lose_hold(combat, "downed")
    elif _s(actor.get("side")) == "enemy":
        foe_powers.hurt(combat, actor_id, before - after)
        phase_entered(simulation, combat, actor_id)
    blows.extend(nerve.tested(combat))
    return settle(combat)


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


def _behaves(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
             actor_id: str, blows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """A creature acting as its kind does on its turn instead of striking (encounters.md): trying once to flee when
    badly hurt (the hero's own rule to break away, and the hero may strike it first), or calling an ally once. What it
    did is added to ``blows``; ``None`` when it simply fights."""
    actor = participant(combat, actor_id)
    behaviour = _s(actor.get("behaviour"))
    hp, most = int(actor.get("hp") or 0), max(1, int(actor.get("max_hp") or 1))
    entry: dict[str, Any] | None = None
    share = flee_below(actor)
    if (share is not None and hp < most * share and not actor.get("tried_to_flee")
            and not afflictions.has(actor, "pinned")):  # one that can't move tries once it can
        actor["tried_to_flee"] = True
        struck = hero_reacts(simulation, combat, conditions, actor_id)
        if struck:
            blows.append(struck)
            if not distance.in_the_fight(actor):  # brought down: it has not fled
                return struck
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
            ally = foe_powers.joined(simulation, in_fight_size(ally))
            ally_id = _s(ally["actor_id"])
            combat["participants"][ally_id] = {**ally, "called": True, "status_effects": []}  # the ally calls no one
            order = _l(combat.get("initiative_order"))
            order.insert(int(combat.get("turn_index") or 0) + 1, {"actor_id": ally_id, "initiative": 0, "roll": 0,
                                                                   "bonus": 0})
            combat["initiative_order"] = order
            entry["ally_id"] = ally_id
    if entry is not None:
        combat.setdefault("combat_log", []).append({"round": int(combat.get("round") or 1), **entry})
        blows.append(entry)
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


def until_hero(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], *,
               walks: Mapping[str, Any] | None = None, ground: Any = None) -> tuple[list[dict[str, Any]], str]:
    """Everyone whose turn comes before the hero's acts, each with the points of their own turn (action-points.md, 6).
    A turn the hero has lost (stunned) is lost here, as it comes up: the pass goes on to the hero's turn to act, however
    many join on the way, so the player is never asked for an action that would be thrown away. A hero who is down has
    no turns: the rest of the party fights on to its end (party.md, 4). ``walks``: where each
    foe would go on the hero's map (``TacticalField.walks``), made as the hero's turn ended; each is used once.
    ``ground``: that map, by whose squares a foe's power reaches the hero (powers.md, 7)."""
    blows: list[dict[str, Any]] = []
    going = dict(walks or {})
    down = 0
    while True:  # it ends: the hero's turn comes round, no one loses two turns running, and over a fallen hero so many rounds
        actor_id = current_actor_id(combat)
        if combat.get("active") is not True or not actor_id:
            return blows, ""
        actor = participant(combat, actor_id)
        actor.pop("unspent", None)  # what their last turn left them is over, whether this one is taken or lost
        if actor_id == "player" and not distance.in_the_fight(actor):
            ended = settle(combat)
            if not ended and down >= DOWN_ROUNDS:
                combat.update(active=False, ended_reason="party_fled")
                blows.append({"kind": "carried_off", "actor_id": "player"})
                ended = "fled"
            if ended:
                return blows, ended
            down += 1
            ended = advance(simulation, combat, blows, lost=True)
            if ended:
                return blows, ended
            continue
        if actor_id != "player" and _nothing_to_do(simulation, combat, actor_id, ground):
            lost_turns.denied(combat, actor_id)
        missed = lost_turns.lose(combat, actor_id)
        if actor_id == "player":
            if missed is None:
                hero_turn.begin(simulation, combat)
                return blows, ""
            actor.pop("charging", None)
            held_abilities.lose_hold(combat, "stunned")
            blows.append(missed)
            ended = advance(simulation, combat, blows, lost=True)
            if ended:
                return blows, ended
            continue
        ended = _turn_of(simulation, combat, conditions, actor_id, missed, going, blows, ground)
        if ended:
            return blows, ended
        foe_powers.turn_over(actor)
        hindered = _d(actor.get("hindered"))
        if hindered:  # an ability's hindrance wears off with the turns it lasts
            left = int(hindered.get("turns") or 0) - 1
            if left > 0:
                actor["hindered"] = {**hindered, "turns": left}
            else:
                actor.pop("hindered", None)
        ended = advance(simulation, combat, blows, lost=missed is not None)
        if ended:
            return blows, ended


def _nothing_to_do(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str, ground: Any = None) -> bool:
    """Whether conditions leave one whose turn comes up nothing they could do with it: ``pinned``, with nobody in reach
    to strike, nothing that shoots, and no power that is coming or could be used from there. One whose nerve broke has
    only fleeing to do. Anyone without a condition always has something, and so has one who wouldn't have moved either
    way."""
    actor = participant(combat, actor_id)
    if not afflictions.has(actor, "pinned") or not distance.in_the_fight(actor) or distance.waiting(combat, actor_id):
        return False
    if actor.get("breaking"):
        return True
    foe = _s(actor.get("side")) == "enemy"
    role = "" if foe else _role(simulation, actor_id)
    if role == "keeps_back" and not actor.get("strike_at") or (distance.ranged_foe(actor) if foe else role == "ranged"):
        return False
    if distance.engaged_with(combat, actor_id):
        return False
    if _s(actor.get("side")) == "party":
        return companion_powers.chosen(simulation, combat, actor_id, role, member_target(combat, actor_id, role),
                                       points.foes(actor, least=blow_price(simulation, actor_id))) is None
    return not foe or not foe_powers.preparing(actor) and not _within_its_powers(combat, ground, actor_id, points.foes(actor))


def _powered(combat: dict[str, Any], ground: Any, foe_id: str, target_id: str, left: int) -> bool:
    """Whether a foe has a rested power it could use on them, or begin, from where it stands."""
    if participant(combat, foe_id).get("struck_early"):
        return False
    return (foe_powers.begins(combat, ground, foe_id, target_id) is not None
            or foe_powers.first(combat, ground, foe_id, target_id, prepared=False, left=left) is not None)


def _within_its_powers(combat: dict[str, Any], ground: Any, foe_id: str, left: int) -> str:
    """The first, in the party's order, whom a foe's rested powers reach; "" for nobody."""
    return next((one for one in foe_powers.fighting_for_the_hero(combat) if _powered(combat, ground, foe_id, one, left)), "")


def _turn_of(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
             actor_id: str, missed: dict[str, Any] | None, going: dict[str, Any], blows: list[dict[str, Any]],
             ground: Any = None) -> str:
    """One turn of someone other than the hero: a power that was prepared comes (powers.md, 7); else what their
    behaviour asks (fleeing, calling an ally) or a power to prepare, each the whole turn; else a quick power, a
    companion's own first of all (section 8), and they get to their target and strike while they can pay. How the fight
    ended, or ""."""
    actor = participant(combat, actor_id)
    early = actor.pop("struck_early", False) is True  # its blows of this turn are spent, also when the turn is lost
    if not distance.in_the_fight(actor):
        return ""
    foe = _s(actor.get("side")) == "enemy"
    role = _role(simulation, actor_id) if _s(actor.get("side")) == "party" else ""
    target_id = _aimed(combat, actor_id, role, quiet=missed is not None, blows=blows)
    pinned = afflictions.has(actor, "pinned")
    if missed is not None:
        blows.append(missed)
        return ""
    actor.pop("reacted", None)
    if distance.waiting(combat, actor_id):  # the field has no square for it yet
        return ""
    if actor.get("breaking") and not pinned:  # its nerve broke: it tries to flee (combat.md, 2)
        struck = hero_reacts(simulation, combat, conditions, actor_id)
        if struck:
            blows.append(struck)
        if distance.in_the_fight(actor):
            blows.append(nerve.flee(combat, actor_id, unengaged=not distance.engaged_with(combat, actor_id)))
        blows.extend(nerve.tested(combat))
        return settle(combat)

    def after() -> str:
        blows.extend(nerve.tested(combat))
        return settle(combat)

    most = left = points.foes(actor, least=None if foe else blow_price(simulation, actor_id))
    used = stays = False  # whether it has used a power, and whether that felled the one it went for: it walks no more
    if foe and foe_powers.preparing(actor):
        left, ended = foe_casting.comes(simulation, combat, conditions, ground, actor_id, left, blows, after)
        used = True
        if ended or not distance.in_the_fight(actor):
            return ended
        if not distance.in_the_fight(participant(combat, target_id)):
            target_id, stays = target_of(combat, actor_id), True
    if role:
        left, used, ended = companion_powers.act(simulation, combat, conditions, actor_id, role, target_id, left, blows, after)
        if ended:
            return ended
        if target_id and not distance.in_the_fight(participant(combat, target_id)):
            target_id, stays = _aimed(combat, actor_id, role, quiet=True, blows=blows), True
    if not target_id:
        actor["unspent"] = points.unspent(left, most)  # every point held back
        return ""
    if foe and not used:
        acted = _behaves(simulation, combat, conditions, actor_id, blows)
        if acted is not None:
            blows.extend(nerve.tested(combat))
            return settle(combat)
    shoots = role == "ranged" if role else foe and distance.ranged_foe(actor)
    casts = foe and not used and not early and bool(foe_powers.powers_of(actor))
    if pinned and not shoots and not distance.engaged(combat, actor_id, target_id) and not (
            casts and _powered(combat, ground, actor_id, target_id, left)):  # whoever is in reach, or no one
        reached = distance.engaged_with(combat, actor_id)
        target_id = next((one for one in foe_powers.fighting_for_the_hero(combat) if one in reached or casts and
                          _powered(combat, ground, actor_id, one, left)), "") if foe else next(iter(reached), "")
        if not target_id:
            return ""
    if casts:
        begun = foe_powers.begins(combat, ground, actor_id, target_id)
        if begun is not None:
            foe_powers.begin(combat, ground, actor_id, target_id, begun)
            return ""  # the whole of its turn: nothing is paid, and nothing counts as held back
    for walked in (False, True):
        if walked and not (shoots or pinned or stays or distance.engaged(combat, actor_id, target_id)):
            left, ended = _closes(simulation, combat, conditions, actor_id, target_id, left, going, blows, ground=ground,
                                  used=used)
            if ended:
                return ended
            if not distance.engaged(combat, actor_id, target_id):
                break
        if not casts or used:
            continue
        paid, ended = foe_casting.quick(simulation, combat, conditions, ground, actor_id, target_id, left, blows, after)
        if paid is None:
            continue
        left, used = paid, True
        if ended or not distance.in_the_fight(actor):
            return ended
        if not distance.in_the_fight(participant(combat, target_id)):
            target_id, stays = target_of(combat, actor_id), True
            if not target_id:
                return ""
    if not early and left > 0 and (shoots or distance.engaged(combat, actor_id, target_id)):
        left, ended = _strikes(simulation, combat, conditions, actor_id, target_id, role, left, shoots, blows)
        if ended:
            return ended
    if distance.in_the_fight(actor) and points.unspent(left, most):
        actor["unspent"] = points.unspent(left, most)
    return ""


def _aimed(combat: dict[str, Any], actor_id: str, role: str, *, quiet: bool, blows: list[dict[str, Any]]) -> str:
    """Whom they go for this turn: a member by their role, after their orders (combat.md, part 1), a foe by its
    tactics, which may turn it on someone new."""
    actor = participant(combat, actor_id)
    if _s(actor.get("side")) == "party":
        target_id = member_target(combat, actor_id, role)
        # One who keeps back strikes only a foe beside them (combat.md, part 3), unless told to strike this one.
        holds = role == "keeps_back" and target_id != _s(actor.get("strike_at"))
        return "" if holds and target_id and not distance.engaged(combat, actor_id, target_id) else target_id
    target_id = target_of(combat, actor_id)
    if target_id and _s(actor.get("aim")) != target_id:
        if _s(actor.get("side")) == "enemy" and (actor.get("aim") or target_id != "player"):
            turned = {"kind": "target", "round": int(combat.get("round") or 1), "actor_id": actor_id,
                      "target_id": target_id}  # "the wolves turn on Ines" (combat.md, the narrator)
            combat.setdefault("combat_log", []).append(turned)
            if not quiet:
                blows.append(turned)
        actor["aim"] = target_id
    return target_id


def _closes(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            actor_id: str, target_id: str, left: int, going: dict[str, Any], blows: list[dict[str, Any]], *,
            ground: Any = None, used: bool = False) -> tuple[int, str]:
    """Getting to their target (action-points.md, 6): on the hero's map a foe goes by the walk worked out for it, and
    strikes with the points left, or runs; else closing costs its points. One that makes up for a lost turn pays
    nothing for the way. After a power (``used``) it closes only as far as what is left pays for, and a walk that
    counted on another turn than it has is worked out again (powers.md, 7). The points left, and how the fight ended."""
    actor = participant(combat, actor_id)
    foe = _s(actor.get("side")) == "enemy"
    if foe and target_id == "player" and distance.on_the_grid(combat):
        walk = going.pop(actor_id, None)
        if walk is None or distance.cut_off(combat, actor_id):
            return 0, ""  # no way to them, or a second turn in one pass: it holds, with nothing to show for it
        if ground is not None and foe_powers.powers_of(actor):
            walk = ground.walk_again(combat, actor_id, walk, left, used=used,
                                     promised=[one.cell for one in going.values()])
            if walk is None:
                return 0, ""
        actor["cell"] = [walk.cell[0], walk.cell[1]]
        if walk.arrives:
            blows.append({**distance.engage(combat, actor_id, "player", only=True, path=walk.path),
                          **({"after": True} if actor.get("owed_a_turn") else {})})
        else:
            blows.append(distance.comes_nearer(combat, actor_id, walk.path))
        return (left - walk.cost if walk.strikes else 0), ""
    if foe and not distance.on_the_grid(combat) and "player" in distance.engaged_with(combat, actor_id):
        struck = hero_reacts(simulation, combat, conditions, actor_id)  # it leaves the hero to turn on someone else
        if struck:
            blows.append(struck)
            blows.extend(nerve.tested(combat))
            ended = settle(combat)
            if ended or not distance.in_the_fight(actor):
                return 0, ended
    owed = foe and bool(actor.get("owed_a_turn"))
    if used and not owed and left < points.CLOSE_IN:
        return left, ""
    blows.append({**distance.engage(combat, actor_id, target_id, only=foe), **({"after": True} if owed else {})})
    return (left if owed else max(0, left - points.CLOSE_IN)), ""


def _strikes(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
             actor_id: str, target_id: str, role: str, left: int, shoots: bool,
             blows: list[dict[str, Any]]) -> tuple[int, str]:
    """As many blows as their points pay for: a creature's attacks in its author's order (one that names none has one
    blow, which uses up all it has left), a companion's with their weapon. One whose target falls turns on another
    within reach; no one walks again after striking. The points left, and how the fight ended."""
    actor = participant(combat, actor_id)
    foe = _s(actor.get("side")) == "enemy"
    named = points.attacks_of(actor)
    cost = 0 if foe else blow_price(simulation, actor_id)
    planned: list[dict[str, Any]] = points.attacks_used(actor, left) if foe else [{} for _ in range(left // cost)]
    once = int(actor.get("once_a_turn") or 0)
    for number, attack in enumerate(planned, 1):
        if not distance.in_the_fight(participant(combat, target_id)):
            target_id = target_of(combat, actor_id) if foe or not role else member_target(combat, actor_id, role)
            if not target_id or not (shoots or distance.engaged(combat, actor_id, target_id)):
                break
        left = (left - points.attack_price(attack) if named else 0) if foe else left - cost
        struck = strike(simulation, combat, conditions, actor_id, target_id, ranged=shoots, attack=attack, number=number,
                        once=once if named else 0)
        once = 0 if struck["hit"] else once
        blows.append(struck)
        blows.extend(nerve.tested(combat))  # right after the blow, before the next one acts
        ended = settle(combat)
        if ended:
            return left, ended
        if not distance.in_the_fight(actor):  # its own side's nerve took it out of the fight
            break
    return left, ""


def strikes_early(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
                  actor_id: str) -> list[dict[str, Any]]:
    """A foe the hero walks away from makes the blows of its next turn at once (action-points.md, 6): each its whole
    points would pay for, at full strength, and a shot without the disadvantage of shooting someone so close. It
    makes none when that turn comes. They stop if the hero falls."""
    if not distance.can_react(combat, actor_id) or distance.waiting(combat, actor_id):
        return []
    actor = participant(combat, actor_id)
    actor["reacted"] = actor["struck_early"] = True
    named, once = points.attacks_of(actor), int(actor.get("once_a_turn") or 0)
    made: list[dict[str, Any]] = []
    for number, attack in enumerate(points.attacks_used(actor, points.foes(actor)), 1):
        struck = strike(simulation, combat, conditions, actor_id, "player", kind="early_blow", attack=attack, number=number,
                        ranged=distance.ranged_foe(actor), once=once if named else 0)
        once = 0 if struck["hit"] else once
        made.append({**struck, "early": True})
        if int(participant(combat, "player").get("hp") or 0) <= 0:
            break
    return made


def hero_reacts(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
                foe_id: str) -> dict[str, Any] | None:
    """The hero's free blow at a foe in reach of what they hold as it goes (edge-reactions-and-sustain.md, 3.1), once
    between their turns; ``None`` when they have none to give."""
    if not distance.in_reach(combat, foe_id) or not distance.can_react(combat, "player"):
        return None
    if not distance.strikes_by_hand(simulation):
        return None
    participant(combat, "player")["reacted"] = True
    return strike(simulation, combat, conditions, "player", foe_id, kind="reaction")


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
    """A member's role this turn (combat.md, part 1): from their calling and the weapon they hold. One with a power that
    mends uses it before their role is asked (``companion_powers``), and acts by their weapon's role otherwise."""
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


__all__ = ["CALL_CHANCE", "CALL_SHARE", "DOWN_ROUNDS", "FLEE_SHARE", "SCAVENGER_FLEE_SHARE", "advance", "flee_below",
           "hero_reacts", "settle", "strikes_early", "target_of", "until_hero"]
