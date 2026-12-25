"""Everyone else's turns in a fight (docs/rpg/design/combat.md): the turn passed on, whom each strikes, a creature acting
as its kind does, and when the fight is over."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import held_abilities, rolls
from app.apps.rpg.rules.ranks import flee_share, rank_of
from app.apps.rpg.rules.combat.campaign_mechanics import one_like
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
from app.apps.rpg.rules.combat.tactics import foe_target, member_role, member_target, ordered_back, prey
from app.apps.rpg.rules.combat import (
    afflictions,
    companion_powers,
    distance,
    fight_perks,
    foe_casting,
    foe_powers,
    ground_harm,
    ground_turns,
    habit_turns,
    habits,
    hero_turn,
    lost_turns,
    members,
    nerve,
    points,
    quickened,
    shooting,
    summoning,
    walking,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.blows import strike
from app.apps.rpg.rules.powers import leavings
from app.apps.rpg.rules.combat.fighters import (
    companions,
    ALLY,
    PERSON_NUMBERS,
    blow_price,
    calling_numbers,
    in_fight_size,
    member_shoots,
)


# A creature acting as its kind does (encounters.md): one that flees when hurt tries once, below this share of its
# health; one that calls allies does so once, below this share, and is answered on a seeded even chance.
FLEE_SHARE, CALL_SHARE, CALL_CHANCE = 0.30, 0.50, 50
SCAVENGER_FLEE_SHARE = 0.5  # a scavenger tries to flee below half its health (enemies.md, 3)
DOWN_ROUNDS = 20  # how long the party fights on over a fallen hero before it carries them off


def advance(simulation: Mapping[str, Any], combat: dict[str, Any], blows: list[dict[str, Any]], *, lost: bool = False,
            ground: Any = None) -> str:
    """The turn under way is over, taken or ``lost``: what ends with it ends, and the next in the order begins theirs,
    with what their conditions and what burns under them take of them. That is a loss like a blow's: a boss's phase,
    defeat, the others' nerve and the end of the fight come of it (powers.md, 5). How the fight ended, or ""."""
    actor_id = current_actor_id(combat)
    if not lost:
        lost_turns.taken(combat, actor_id)
    if actor_id == "player":
        lost_turns.hero_turn_resolved(combat)
        held_abilities.hero_turn_over(combat)
        quickened.hero_turn_over(combat)
    afflictions.turn_over(participant(combat, actor_id), lost=lost)
    combat.pop("last_condition_tick_result", None)
    # The log is only added to, so it isn't copied for every turn of a long fight.
    passed = next_turn({key: value for key, value in combat.items() if key != "combat_log"},
                       loss=lambda row, amount: ground_harm.as_set(simulation, row, amount))
    if logged := passed.pop("combat_log", None):
        combat.setdefault("combat_log", []).extend(logged)
        blows.extend(entry for entry in logged if entry.get("kind") == "ground_gone")
    combat.update(passed)
    ended = _suffered(simulation, combat, blows)
    actor_id = current_actor_id(combat)
    participant(combat, actor_id).pop("burned", None)  # once from the start of one turn of theirs to the start of the next
    if not ended and ground is not None and ground_harm.burn(simulation, combat, ground, actor_id, blows):
        blows.extend(nerve.tested(combat))
        ended = settle(combat)
    return ended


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
    ground_harm.comes_of(simulation, combat, actor_id, before - after)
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
        struck = walking.as_it_flees(simulation, combat, conditions, actor_id)
        blows.extend(struck)
        if not distance.in_the_fight(actor):  # brought down: it has not fled
            return struck[-1]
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
        ally = one_like(simulation, actor, kin + 1)
        if entry["answered"] and ally is not None:
            ally = habits.recalled(simulation, habits.fitted(foe_powers.joined(simulation, in_fight_size(ally)), later=True))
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
    summoning.dismissed(combat)  # the last foe's servant keeps no fight open (fight-tactics.md, 12)
    if not living_enemy_ids(combat):
        foes = [_d(row) for row in _d(combat.get("participants")).values()
                if _s(_d(row).get("side")) == "enemy" and not _d(row).get("summoned_by")]
        summoning.over(combat)
        if not any(int(row.get("hp") or 0) <= 0 or _s(row.get("status")) == "yielded" for row in foes):
            combat.update(active=False, ended_reason="enemy_fled")
            return "foe_fled"
        combat.update(active=False, ended_reason="enemy_side_defeated")
        return "victory"
    if not living_party_ids(combat):
        summoning.over(combat)
        combat.update(active=False, ended_reason="party_side_defeated")
        return "defeat"
    return ""


def until_hero(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], *,
               ground: Any = None) -> tuple[list[dict[str, Any]], str]:
    """Everyone whose turn comes before the hero's acts, each with the points of their own turn (action-points.md, 6).
    A turn the hero has lost (stunned) is lost here, as it comes up: the pass goes on to the hero's turn to act, however
    many join on the way, so the player is never asked for an action that would be thrown away. A hero who is down has
    no turns: the rest of the party fights on to its end (party.md, 4). ``ground``: the hero's map (``TacticalField``),
    over which each walks as their own turn comes, from the squares as they are then (fight-tactics.md, 4)."""
    blows: list[dict[str, Any]] = []
    down = 0
    while True:  # it ends: the hero's turn comes round, no one loses two turns running, and over a fallen hero so many rounds
        actor_id = current_actor_id(combat)
        if combat.get("active") is not True or not actor_id:
            return blows, ""
        actor = participant(combat, actor_id)
        actor.pop("unspent", None)  # what their last turn left them is over, whether this one is taken or lost
        if ground is not None and distance.on_the_grid(combat):
            if distance.waiting(combat, actor_id) and distance.in_the_fight(actor):  # with a square, they have this turn
                ground.enter(combat, role_of=lambda npc_id: placed_as(simulation, npc_id))
            ground.read(combat)
        if actor_id == "player" and not distance.in_the_fight(actor):
            ended = settle(combat)
            if not ended and down >= DOWN_ROUNDS:
                summoning.over(combat)
                combat.update(active=False, ended_reason="party_fled")
                blows.append({"kind": "carried_off", "actor_id": "player"})
                ended = "fled"
            if ended:
                return blows, ended
            down += 1
            ended = advance(simulation, combat, blows, lost=True, ground=ground)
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
            ended = advance(simulation, combat, blows, lost=True, ground=ground)
            if ended:
                return blows, ended
            continue
        ended = _turn_of(simulation, combat, conditions, actor_id, missed, blows, ground)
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
        ended = advance(simulation, combat, blows, lost=missed is not None, ground=ground)
        if ended:
            return blows, ended


def _kept_from_ward(combat: Mapping[str, Any], actor: Mapping[str, Any], actor_id: str, ground: Any) -> bool:
    """Whether they were told to guard somebody they don't stand beside, and it wasn't said yet that they can't."""
    ward = _s(actor.get("guards"))  # (sent at a foe since, they strike and don't guard)
    return bool(actor.get("ordered_guard") and ward and not actor.get("strike_at") and ground is not None and _s(actor.get("no_guard")) != ward
                and distance.in_the_fight(participant(dict(combat), ward))
                and not ground.beside(ground.body(combat, actor_id), ground.body(combat, ward)))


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
    foe, party = _by_its_row(actor), _s(actor.get("side")) == "party"
    if party and _kept_from_ward(combat, actor, actor_id, ground):
        return False  # a guard held away from the one they guard says so, once
    role = role_now(simulation, combat, actor_id) if party else ""
    if role == "keeps_back" and not actor.get("strike_at") or (
            _shoots(combat, actor_id, role) and shooting.seen(combat, ground, actor_id)):
        return False
    if distance.in_hand(combat, actor_id):
        return False
    if party:
        return companion_powers.chosen(simulation, combat, actor_id, role, member_target(combat, actor_id, role),
                                       points.foes(actor, least=blow_price(simulation, actor_id)), ground=ground) is None
    return not foe or not foe_powers.preparing(actor) and not _within_its_powers(combat, ground, actor_id, points.foes(actor))


def _by_its_row(row: Mapping[str, Any]) -> bool:
    """Whether they fight with what their row says, its powers among it: a foe, and a creature somebody called, on
    whichever side (fight-tactics.md, 3), as the hero's animal does."""
    return _s(row.get("side")) == "enemy" or bool(row.get("summoned_by") or row.get("animal"))


def _powered(combat: dict[str, Any], ground: Any, foe_id: str, target_id: str, left: int) -> bool:
    """Whether a foe has a rested power it could use on them, or begin, from where it stands."""
    if participant(combat, foe_id).get("struck_early"):
        return False
    return (foe_powers.begins(combat, ground, foe_id, target_id) is not None
            or foe_powers.first(combat, ground, foe_id, target_id, prepared=False, left=left) is not None)


def _within_its_powers(combat: dict[str, Any], ground: Any, foe_id: str, left: int) -> str:
    """The first of the other side, in the order of the fight, whom a foe's rested powers reach; "" for nobody."""
    return next((one for one in prey(combat, foe_id) if _powered(combat, ground, foe_id, one, left)), "")


def _shoots(combat: Mapping[str, Any], actor_id: str, role: str) -> bool:
    """Whether they strike from afar where they stand: a member by their role, a foe by its attacks, and on the map a
    guard of the road by theirs (fight-tactics.md, 3 and 10)."""
    if role:
        return role == "ranged"
    row = participant(dict(combat), actor_id)
    side = _s(row.get("side"))
    return (_by_its_row(row) or side == ALLY and distance.on_the_grid(combat)) and distance.shoots_now(combat, actor_id)


def _gets_at(combat: Mapping[str, Any], ground: Any, actor_id: str, target_id: str, shoots: bool) -> bool:
    """Whether somebody's blow or shot gets to the one they go for from where they stand."""
    return bool(target_id) and (shoots and shooting.sees(combat, ground, actor_id, target_id)
                                or distance.gets_to(combat, actor_id, target_id))


def _by_their_own(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether they strike with the attacks and prices written on them: a foe, a creature somebody called, and on the map
    a guard who has some. Everyone else strikes with their weapon."""
    row = participant(dict(combat), actor_id)
    side = _s(row.get("side"))
    return _by_its_row(row) or side == ALLY and distance.on_the_grid(combat) and bool(points.attacks_of(row))


def _turn_of(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
             actor_id: str, missed: dict[str, Any] | None, blows: list[dict[str, Any]], ground: Any = None) -> str:
    """One turn of someone other than the hero, with what their habit on the map keeps from one to the next
    (fight-tactics.md, 6). How the fight ended, or ""."""
    if ground is None or not distance.on_the_grid(combat):
        return _acts(simulation, combat, conditions, actor_id, missed, blows, ground)
    if missed is None:
        habit_turns.begins(combat, ground, actor_id, blows)
    before = len(blows)
    ended = _acts(simulation, combat, conditions, actor_id, missed, blows, ground)
    shooter = _s(participant(combat, actor_id).get("side")) == "party" and role_now(simulation, combat, actor_id) == "ranged"
    habit_turns.over(combat, actor_id, blows[before:], missed=missed is not None, shooter=shooter)
    return ended


def _acts(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
          actor_id: str, missed: dict[str, Any] | None, blows: list[dict[str, Any]], ground: Any = None) -> str:
    """One turn of someone other than the hero: a power that was prepared comes (powers.md, 7); else what their
    behaviour asks (fleeing, calling an ally) or a power to prepare, each the whole turn; else a quick power, a
    companion's own first of all (section 8), and they get to their target and strike while they can pay. How the fight
    ended, or ""."""
    actor = participant(combat, actor_id)
    early = actor.pop("struck_early", False) is True  # its blows of this turn are spent, also when the turn is lost
    if not distance.in_the_fight(actor):
        return ""
    # one that was called flees from nobody and calls no one, and neither does the hero's animal
    foe, called = _by_its_row(actor), bool(actor.get("summoned_by") or actor.get("animal"))
    role = role_now(simulation, combat, actor_id) if _s(actor.get("side")) == "party" else ""
    on_map = bool(role) and ground is not None and distance.on_the_grid(combat)
    target_id = "" if on_map else _aimed(combat, actor_id, role, ground, quiet=missed is not None, blows=blows)
    pinned = afflictions.has(actor, "pinned")

    def after() -> str:
        blows.extend(nerve.tested(combat))
        return settle(combat)

    if missed is not None:
        blows.append(missed)
        return ""
    actor.pop("reacted", None)
    actor.pop("struck_by_hand", None)
    if distance.waiting(combat, actor_id):  # the field has no square for it yet
        return ""
    walking.stands_up(combat, ground, actor_id, target_id)
    if on_map:  # whom, where and in what order is their own (fight-tactics.md, 8)
        return members.turn(simulation, combat, conditions, ground, actor_id, role, blows, after,
                            lambda whom, points_left, shoots: _strikes(simulation, combat, conditions, actor_id, whom, role,
                                                                       points_left, shoots, blows, ground))
    if actor.get("breaking") and not pinned:  # its nerve broke: it tries to flee (combat.md, 2)
        blows.extend(walking.as_it_flees(simulation, combat, conditions, actor_id))
        if distance.in_the_fight(actor):
            blows.append(nerve.flee(combat, actor_id, unengaged=not distance.engaged_with(combat, actor_id)))
        blows.extend(nerve.tested(combat))
        return settle(combat)

    most = left = points.foes(actor, least=None if _by_their_own(combat, actor_id) else blow_price(simulation, actor_id))
    used = stays = False  # whether it has used a power, and whether that felled the one it went for: it walks no more
    if foe and foe_powers.preparing(actor):
        left, ended = foe_casting.comes(simulation, combat, conditions, ground, actor_id, left, blows, after)
        used = True
        if ended or not distance.in_the_fight(actor):
            return ended
        if not distance.in_the_fight(participant(combat, target_id)):
            target_id, stays = _another(combat, actor_id, role, ground), True
    if role:
        left, used, ended = companion_powers.act(simulation, combat, conditions, actor_id, role, target_id, left, blows, after)
        if ended:
            return ended
        if target_id and not distance.in_the_fight(participant(combat, target_id)):
            target_id, stays = _another(combat, actor_id, role, ground), True
    if not target_id:
        actor["unspent"] = points.unspent(left, most)  # every point held back
        return ""
    if foe and not used and not called:
        acted = _behaves(simulation, combat, conditions, actor_id, blows)
        if acted is not None:
            blows.extend(nerve.tested(combat))
            return settle(combat)
    shoots = _shoots(combat, actor_id, role)
    casts = foe and not used and not early and bool(foe_powers.powers_of(actor))
    if pinned and not _gets_at(combat, ground, actor_id, target_id, shoots) and not (
            casts and _powered(combat, ground, actor_id, target_id, left)):  # whoever is in reach, or no one
        reached = distance.in_hand(combat, actor_id)
        target_id = next((one for one in prey(combat, actor_id) if one in reached or casts and
                          _powered(combat, ground, actor_id, one, left)), "") if foe else next(iter(reached), "")
        if not target_id:
            return ""
    if casts:
        begun = foe_powers.begins(combat, ground, actor_id, target_id)
        if begun is not None:
            foe_powers.begin(combat, ground, actor_id, target_id, begun)
            return ""  # the whole of its turn: nothing is paid, and nothing counts as held back
    if not role and not stays and distance.on_the_grid(combat):  # what lies on the ground (fight-tactics.md, 12)
        left = ground_turns.steps_out(simulation, combat, conditions, ground, actor_id, target_id, left, shoots, blows)
        shoots = _shoots(combat, actor_id, role)
        if distance.is_foe(combat, actor_id) and not _gets_at(combat, ground, actor_id, target_id, shoots) and not (
                casts and _powered(combat, ground, actor_id, target_id, left)):
            broke = ground_turns.breaks_through(simulation, combat, conditions, ground, actor_id, left, early, blows, after)
            if broke is not None:
                return broke[1]
    for walked in (False, True):
        there = pinned or stays or not walked
        went = None if there or role or not distance.on_the_grid(combat) else habit_turns.walks(habit_turns.Walker(
            simulation, combat, conditions, ground, actor_id, target_id, left, used, early, shoots,
            lambda shot: _least(simulation, combat, actor_id, target_id, used, shoots=shot), blows, lambda: settle(combat)))
        if went is not None or not (there or _gets_at(combat, ground, actor_id, target_id, shoots)):
            if went is not None:
                left, target_id, ended = went.left, went.target, went.ended
            else:
                left, ended = _closes(simulation, combat, conditions, actor_id, target_id, left, blows, ground=ground, used=used)
            if ended:
                return ended
            shot, shoots = shoots, _shoots(combat, actor_id, role)  # one who has both strikes by hand beside somebody
            if not distance.in_the_fight(participant(combat, target_id)) or went is None and shot != shoots:  # it went down or fled
                target_id = _another(combat, actor_id, role, ground)
            if not _gets_at(combat, ground, actor_id, target_id, shoots):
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
            target_id, stays = _another(combat, actor_id, role, ground), True
            if not target_id:
                return ""
    if not early and left > 0 and _gets_at(combat, ground, actor_id, target_id, shoots):
        left, ended = _strikes(simulation, combat, conditions, actor_id, target_id, role, left, shoots, blows, ground)
        if ended:
            return ended
    if distance.in_the_fight(actor) and points.unspent(left, most):
        actor["unspent"] = points.unspent(left, most)
    return ""


def _aimed(combat: dict[str, Any], actor_id: str, role: str, ground: Any, *, quiet: bool, blows: list[dict[str, Any]]) -> str:
    """Whom they go for this turn: a member by their role, after their orders (combat.md, part 1), a foe by its
    tactics, which may turn it on someone new."""
    actor = participant(combat, actor_id)
    if _s(actor.get("side")) == "party":
        target_id = member_target(combat, actor_id, role)
        # One who keeps back strikes only a foe beside them (combat.md, part 3), unless told to strike this one.
        holds = role == "keeps_back" and target_id != _s(actor.get("strike_at"))
        return "" if holds and target_id and not distance.gets_to(combat, actor_id, target_id) else target_id
    target_id = target_of(combat, actor_id, ground)
    if target_id and _s(actor.get("aim")) != target_id and not habit_turns.waits(combat, ground, actor_id):
        if _s(actor.get("side")) == "enemy" and (actor.get("aim") or target_id != "player"):
            turned = {"kind": "target", "round": int(combat.get("round") or 1), "actor_id": actor_id,
                      "target_id": target_id}  # "the wolves turn on Ines" (combat.md, the narrator)
            combat.setdefault("combat_log", []).append(turned)
            if not quiet:
                blows.append(turned)
        actor["aim"] = target_id
    return target_id


def _another(combat: dict[str, Any], actor_id: str, role: str, ground: Any = None) -> str:
    """Whom they turn on when the one they went for is out of the fight, without another walk (fight-tactics.md, 4): on
    the map somebody in their reach, or anybody they see for one who shoots; "" for nobody."""
    if not distance.on_the_grid(combat):
        if not role:
            return target_of(combat, actor_id)
        chosen = member_target(combat, actor_id, role)
        return "" if role == "keeps_back" and not distance.gets_to(combat, actor_id, chosen) else chosen
    shoots, reached = _shoots(combat, actor_id, role), distance.in_hand(combat, actor_id)
    if shoots:
        seen = shooting.seen(combat, ground, actor_id)
        return member_target(combat, actor_id, role, among=seen) if role else (
            foe_target(combat, actor_id, ground=ground, among=seen))
    if role:
        chosen = member_target(combat, actor_id, role)
        return chosen if chosen in reached else "" if role == "keeps_back" else next(iter(reached), "")
    return foe_target(combat, actor_id, ground=ground, among=reached)


def _least(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str, target_id: str, used: bool, *,
           shoots: bool | None = None) -> int:
    """The fewest points somebody does anything with once they get to their target: a blow's or a shot's, or a power's
    beside them. ``shoots``: which of the two, where that isn't theirs from where they stand."""
    actor = participant(combat, actor_id)
    if not _by_their_own(combat, actor_id):
        return blow_price(simulation, actor_id)
    shoots = _shoots(combat, actor_id, "") if shoots is None else shoots
    blow = points.least_blow(actor, shoots=shoots)
    power = 0 if shoots or used or actor.get("struck_early") or not _by_its_row(actor) else (
        foe_powers.cheapest_beside(combat, actor_id, target_id))
    return min(blow, power) if power else blow


def _walks(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
           actor_id: str, target_id: str, left: int, blows: list[dict[str, Any]], ground: Any, used: bool) -> tuple[int, str]:
    """Getting to their target over the map (fight-tactics.md, 4), or for a shot to where they see them (section 10),
    whoever they are: they strike with the points left, or run. One who finds no way holds, with nothing to show for it."""
    actor = participant(combat, actor_id)
    shoots = _shoots(combat, actor_id, "") and not habit_turns.straight(combat, actor_id)
    walk = None if ground is None else ground.walk(combat, actor_id, target_id, left, used=used, shoots=shoots,
                                                   far_side=not shoots and habits.moves_of(actor) == "surround",
                                                   least=_least(simulation, combat, actor_id, target_id, used))
    if walk is None:
        return 0, ""
    path = walking.goes(simulation, combat, conditions, ground, actor_id, walk.path, blows, stoops=walk.stoops)
    ended = settle(combat)
    if ended or not distance.in_the_fight(actor):
        return 0, ended
    if shoots:
        blows.append(distance.walked(combat, path, actor=actor_id, toward=target_id, how="to_see"))
    elif walk.arrives:
        blows.append({**distance.engage(combat, actor_id, target_id, path=path),
                      **({"after": True} if actor.get("owed_a_turn") else {})})
        habit_turns.told(combat, ground, actor_id, target_id, blows)
    else:
        blows.append(distance.comes_nearer(combat, actor_id, path, toward=target_id))
    return (left - walk.cost if walk.strikes else 0), ""


def _closes(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            actor_id: str, target_id: str, left: int, blows: list[dict[str, Any]], *,
            ground: Any = None, used: bool = False) -> tuple[int, str]:
    """Getting to their target (action-points.md, 6): by a walk over the hero's map, and in a text fight for the points
    closing costs. A foe that makes up for a lost turn pays nothing for the way. After a power (``used``) they close
    only as far as what is left pays for. The points left, and how the fight ended."""
    if distance.on_the_grid(combat):
        return _walks(simulation, combat, conditions, actor_id, target_id, left, blows, ground, used)
    actor = participant(combat, actor_id)
    foe = _s(actor.get("side")) == "enemy"
    if foe and "player" in distance.engaged_with(combat, actor_id):
        struck = walking.reacts(simulation, combat, conditions, "player", actor_id)  # it leaves the hero for another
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
             blows: list[dict[str, Any]], ground: Any = None) -> tuple[int, str]:
    """As many blows as their points pay for: a creature's attacks in its author's order (one that names none has one
    blow, which uses up all it has left), a companion's with their weapon. One whose target falls turns on another
    within reach; no one walks again after striking. The points left, and how the fight ended."""
    actor, own = participant(combat, actor_id), _by_their_own(combat, actor_id)
    named = points.attacks_of(actor)
    cost = 0 if own else blow_price(simulation, actor_id)
    planned: list[dict[str, Any]] = points.attacks_used(actor, left, shoots=shoots) if own else (
        [{} for _ in range(left // cost)])
    once, pushes = int(actor.get("once_a_turn") or 0), any(leavings.pushes_of(attack) for attack in planned)
    for number, attack in enumerate(planned, 1):
        if not distance.in_the_fight(participant(combat, target_id)) or pushes and number > 1 and not _gets_at(
                combat, ground, actor_id, target_id, shoots):  # it is down, or was pushed out of their reach
            target_id = _another(combat, actor_id, role, ground)
            if not _gets_at(combat, ground, actor_id, target_id, shoots):
                break
        left = (left - points.attack_price(attack) if named else 0) if own else left - cost
        taken = fight_perks.takes(simulation, combat, actor_id, target_id)  # settled once, so the cover is theirs too
        struck = strike(simulation, combat, conditions, actor_id, target_id, ranged=shoots, attack=attack, number=number,
                        once=once if named else 0, settled=taken,
                        cover=shooting.cover(combat, ground, actor_id, taken.who) if shoots else 0)
        once = 0 if struck["hit"] else once
        blows.append(struck)
        ground_harm.pushed(simulation, combat, ground, actor_id, [struck], leavings.pushes_of(attack), blows)
        blows.extend(nerve.tested(combat))  # right after the blow, before the next one acts
        ended = settle(combat)
        answer = None if ended or shoots else walking.strikes_back(simulation, combat, conditions, actor_id, struck)
        if answer:  # right after the miss, inside its turn: what it brings down strikes no more
            blows.append(answer)
            blows.extend(nerve.tested(combat))
            ended = settle(combat)
        if ended:
            return left, ended
        if not distance.in_the_fight(actor):  # its own side's nerve, or the hero's answer, took it out of the fight
            break
    return left, ""


def target_of(combat: dict[str, Any], actor_id: str, ground: Any = None) -> str:
    """Whom an actor strikes. On the map a foe and a guard of the road alike choose by their tactics from the squares
    (fight-tactics.md, 3). In a text fight: the first foe standing; a foe beside others turns every other one of them on
    those fighting beside the hero (a caravan's guards are struck too, not the hero alone), and every third when it is a
    creature somebody called: at every second it was worth too much (section 14). The hero's animal comes last of them,
    and only for a foe with a reason (living-nature.md, 5.5). One with blows as well as
    shots strikes somebody it stands beside, and one who shoots chooses among those it sees while it sees anyone
    (fight-tactics.md, 10)."""
    row = participant(combat, actor_id)
    shot = _s(row.get("side")) in {"enemy", ALLY} and distance.ranged_foe(row)
    if distance.on_the_grid(combat) and _s(row.get("side")) in {"enemy", ALLY}:
        among = None if not shot else shooting.seen(combat, ground, actor_id) if distance.shoots_now(combat, actor_id) else (
            distance.in_hand(combat, actor_id))
        among = [one for one in prey(combat, actor_id) if one in among] if among else None
        return foe_target(combat, actor_id, ground=ground, among=habit_turns.among(combat, ground, actor_id) or among or None)
    if shot and _s(row.get("side")) == "enemy" and not distance.shoots_now(combat, actor_id):
        return foe_target(combat, actor_id, among=distance.in_hand(combat, actor_id))
    if _by_its_row(row) and _s(row.get("side")) == ALLY:  # beside every foe, it goes by its tactics as they do
        return foe_target(combat, actor_id)
    if _s(participant(combat, actor_id).get("side")) == "enemy":
        angry = set(prey(combat, actor_id))  # the hero's animal among them only for a reason (living-nature.md, 5.5)
        allies = sorted((one for one in living_actor_ids(combat, ALLY) if one in angry),
                        key=lambda one: bool(participant(combat, one).get("animal")))
        foes = living_actor_ids(combat, "enemy")
        first = participant(combat, allies[0]) if allies else {}
        every = 3 if first.get("summoned_by") or first.get("animal") and not first.get("guards_hero") else 2
        turns = int(combat.get("round") or 1) if first.get("animal") else 0  # a lone foe turns on it now and then too
        if allies and actor_id in foes and (foes.index(actor_id) + 1 + turns) % every == 0:
            return allies[0]
        return foe_target(combat, actor_id)  # by its tactics, chosen at each of its turns (combat.md, part 1)
    aimed = _s(participant(combat, actor_id).get("strike_at"))
    if aimed and aimed in living_enemy_ids(combat):  # the foe the hero named for this one's blow (party.md, 3)
        return aimed
    return default_target_for_actor(combat, actor_id)


def member_role_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """A member's role this turn (combat.md, part 1): from their calling and the weapon they hold. One with a power that
    mends uses it before their role is asked (``companion_powers``), and acts by their weapon's role otherwise."""
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    numbers = calling_numbers(person)
    rank = next(name for name, row in PERSON_NUMBERS.items() if row is numbers)
    return member_role({**person, "role": person.get("role") or ""}, ranged=member_shoots(simulation, npc_id), heals=False,
                       numbers_rank=rank)


def role_now(simulation: Mapping[str, Any], combat: Mapping[str, Any], npc_id: str) -> str:
    """How a member fights this turn: one the hero told to hang back keeps back, whatever their own role, and one whose
    calling is no fighter's strikes like any other while they are told to guard or to hold a place."""
    if ordered_back(combat, npc_id):
        return "keeps_back"
    role, row = member_role_of(simulation, npc_id), participant(dict(combat), npc_id)
    return "front" if role == "keeps_back" and (row.get("ordered_guard") or row.get("post")) else role


def placed_as(simulation: Mapping[str, Any], npc_id: str) -> str:
    """As which role a member gets their first square: one told beforehand to hang back starts at the back."""
    told = next((_s(row.get("stance")) for row in companions(simulation) if _s(row.get("npc_id")) == npc_id), "")
    return "keeps_back" if told == "back" else member_role_of(simulation, npc_id)


__all__ = ["CALL_CHANCE", "CALL_SHARE", "DOWN_ROUNDS", "FLEE_SHARE", "SCAVENGER_FLEE_SHARE", "advance", "flee_below",
           "member_role_of", "placed_as", "role_now", "settle", "target_of", "until_hero"]
