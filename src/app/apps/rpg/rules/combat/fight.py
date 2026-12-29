"""A fight, as the turn pipeline plays it (RQ-2.6; docs/rpg/design/combat.md, action-points.md): one pure rule, from
the campaign to the changes.

It has two doors. ``open_fight`` begins a fight that comes to the hero or that a rule put together (an ``Opening``:
``opening.py``); ``act`` plays one command of the hero's (a ``Command``), in the fight under way or going for somebody.
Both read the campaign (never write it) and return the same ``FightTurn``: the combat section as the command leaves it,
the party's health and wounds, and at the end what the fight earned (the creatures' experience and drops, from the
world's bestiary) or cost (the setback of a lost fight, stakes.md). The hero's turn is several commands, each paid for
in points: what each does is ``hero_acts.py`` and ``ways_out.py``; here the turn ends (when the hero says so, when an
action takes all of it, or when they can afford nothing more) and everyone else acts (``others.py``). The blows are
seeded, so the same campaign and commands fight the same way.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from copy import deepcopy
from dataclasses import replace
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    CombatAdvanced,
    CompanionHpChanged,
    CompanionOrdered,
    ConditionsChanged,
    EcologyAdvanced,
    HpChanged,
    GuardSet,
    PhaseEntered,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import held_abilities, routines
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.crime.acts import fight_offences
from app.apps.rpg.rules.noticing import deciders
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.combat.exchange_lines import each, exchange, fighter_name, summed
from app.apps.rpg.rules.combat.spoils import beaten, learned, spoils
from app.apps.rpg.rules.powers import harm as harms
from app.apps.rpg.rules.fight_core import current_actor_id, living_enemy_ids, participant
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.combat import (
    companion_powers, distance, fight_perks, foe_powers, going_nowhere, habits, hero_acts, hero_leaves,
    hero_turn, leftovers, quickened, shots, ways_out, yielded,
)
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.aftermath import (
    MINUTES_PER_TURN,
    closed,
    come_round,
    defeat,
    downed,
    lasting,
    sickened,
    taken_in,
)
from app.apps.rpg.rules.combat.blows import WEAKNESS_DAMAGE
from app.apps.rpg.rules.combat.command import Action, Command, FightTurn, Opening, refused
from app.apps.rpg.rules.combat.fighters import (
    blow_price,
    companions,
    conditions_of,
    hero_hp,
    hero_parts,
    power_mends,
    rearmed,
    skills_of,
    stances,
)
from app.apps.rpg.rules.combat.hero_acts import Scene
from app.apps.rpg.rules.combat.opening import ATTACKED_REGARD, GOING_FOR, WITNESS_REGARD, Begun, initiative_dice, opened
from app.apps.rpg.rules.combat.others import advance, placed_as, until_hero
from app.apps.rpg.rules.nature import winning
from app.apps.rpg.rules.nature.in_fight import as_it_stands, came_of_it
from app.apps.rpg.rules.settings import end_turn
from app.apps.rpg.rules.wording import weakness_told

FOUGHT_BESIDE_REGARD = 2  # a fight won together: each companion still standing trusts the hero more
_ONLY_IN_A_FIGHT = {"flee": "flee from", "fall_back": "fall back from", "step_clear": "step clear of",
                    "step": "move in", "defend": "guard against", "end_turn": "guard against", "sneak": "guard against",
                    "parley": "guard against", "pass": "act in"}

BLOW_PRACTICE = 5  # a blow landed is practice in its skill, once a turn; a turn held back, in defense (ability-trees.md)
_CONFRONT = Command("confront")  # a foe comes at the hero: the fight stands at the hero's turn
Costs = Callable[[Mapping[str, Any]], Sequence[int]]  # what else the hero could do in a campaign, in points


# -- the fight as the command finds it ----------------------------------------------------------------------------------


def _under_way(simulation: Mapping[str, Any], existing: Mapping[str, Any], *, rearms: bool) -> Begun:
    combat = _party_as_it_stands(simulation, deepcopy(dict(existing)))
    stances(simulation, _d(combat.get("participants")), encounter=_s(combat.get("encounter_id")),
            on_grid=distance.on_the_grid(combat))
    if rearms:
        rearmed(simulation, combat)
    return Begun(combat, under_way=True, log_start=len(_l(existing.get("combat_log"))))


def _party_as_it_stands(simulation: Mapping[str, Any], combat: dict[str, Any]) -> dict[str, Any]:
    """The party's health is the party's: what healed or hurt them between blows (a potion) holds in the fight. A
    member who left the party since the last blow (a deed they would not stand, their bond, heartbreak) is out of
    it: they fight no more, for the hero or anyone."""
    hero = participant(combat, "player")
    if hero:
        hero["hp"] = min(int(hero.get("max_hp") or 0) or hero_hp(simulation)[1], hero_hp(simulation)[0])
        if hero["hp"] > 0 and _s(hero.get("status")) == "defeated":  # healed since they fell: on their feet
            hero["status"] = "active"
    travelling = {_s(row.get("npc_id")) for row in companions(simulation)}
    for actor_id, row in _d(combat.get("participants")).items():
        if _d(row).get("member") is True and actor_id not in travelling and _s(_d(row).get("status")) == "active":
            row["status"] = "left"
    for companion in companions(simulation):
        row = participant(combat, _s(companion.get("npc_id")))
        if row and companion.get("hp") is not None:
            row["hp"] = min(int(row.get("max_hp") or companion["hp"]), int(companion["hp"]))
    as_it_stands(simulation, _d(combat.get("participants")))
    return combat


# -- the command -------------------------------------------------------------------------------------------------------


def open_fight(simulation: Mapping[str, Any], opening: Opening, *, turn_key: str,
               command: Command = _CONFRONT) -> FightTurn | None:
    """A fight begins as ``opening`` says, and the hero's turn in it is next, or their first ``command`` played; ``None``
    when it names neither a creature the world knows nor a person present."""
    return _played(simulation, command, opening, turn_key=turn_key)


def act(simulation: Mapping[str, Any], command: Command, *, turn_key: str, field: Any = None, costs: Costs | None = None
        ) -> FightTurn | None:
    """One command of the hero's, in the fight under way or opening one; ``None`` when its target is neither a creature
    the world knows nor a person present.

    ``field`` is the hero's map (``world/tactical_field.TacticalField``) when the fight is on one. ``costs``: what else
    the hero could do, in points, as the session knows it: asked once the command is done, of the campaign as it leaves
    it, so that a turn with nothing left in it ends by itself."""
    return _played(simulation, command, Opening(), turn_key=turn_key, field=field, costs=costs)


def _played(simulation: Mapping[str, Any], command: Command, opening: Opening, *, turn_key: str, field: Any = None,
            costs: Costs | None = None) -> FightTurn | None:
    existing = _d(_sections.combat_state_of(simulation))
    refusal = _not_now(simulation, existing, command)
    if refusal:
        return refused(refusal)
    if existing.get("active") is True:
        begun: Begun | FightTurn | None = _under_way(simulation, existing, rearms=command.rearms)
    else:
        command = replace(command, action="attack") if command.action in GOING_FOR else command
        begun = opened(simulation, opening, command, turn_key=turn_key)
    if not isinstance(begun, Begun):
        return begun
    scene = _scene(simulation, begun, command, turn_key=turn_key, field=field)
    combat, conditions = scene.combat, scene.conditions
    hero = participant(combat, "player")
    if current_actor_id(combat) != "player" or not hero_turn.record(combat) or not distance.in_the_fight(hero):
        # those who act before the hero's turn, and over a hero who is down everyone, to the fight's end
        before, scene.ended = until_hero(simulation, combat, conditions, ground=scene.ground if scene.on_map else None)
        scene.report["earlier_turns"] += before
        _reactions(scene, before)
        _carried(scene)
        _settled(scene)
    if not scene.ended:
        going_nowhere.began(combat)
        if command.action == "keep_striking" and hero_acts.none_left(scene, command.target_ref):
            command = replace(command, action="end_turn")  # and only that: they never strike and then lose the turn (Q-1083)
            scene.said.append("You have no points left for another blow, so your turn ends.")
        refusal = _acts(scene, command)
        if refusal:
            return FightTurn([], [refusal], refused=True, minutes=0, asks=scene.asks, catching=scene.catching)
    if not scene.ended and command.action != "confront" and not scene.over:  # brought down as they walked, the hero's turn is over
        scene.over = not distance.in_the_fight(participant(combat, "player")) or _ends_by_itself(scene, costs)
    still_open = not scene.ended and not scene.over
    if not still_open and not scene.ended:
        _joined(scene, leaving=True)
    kept = _l(hero_turn.record(combat).get("told"))
    turn = {} if still_open else hero_turn.end(combat)
    if still_open:
        scene.read()  # whoever fell gives up their square
    word = "" if still_open else _everyone_else(scene)
    if scene.ended == "fled":  # broken away from, or carried off: a boss is kept as it was left
        ways_out.left_behind(combat, living_enemy_ids(combat))
    if scene.ended:
        closed(simulation, combat, turn_key)
    told = _told(scene, begun, command.action, turn, kept, still_open=still_open)
    told = replace(told, word=word) if word else told
    return told if begun.under_way else _with_the_last_ones_let_go(simulation, told, opening, begun)


def _scene(simulation: Mapping[str, Any], begun: Begun, command: Command, *, turn_key: str, field: Any) -> Scene:
    """The command's scene: the fight as it finds it, on its ground, with everyone in it given a square."""
    combat = begun.combat
    undone: list[dict[str, Any]] = []
    left: list[str] = []
    if field is None and distance.on_the_grid(combat):
        left = leftovers.left_behind(combat)
        distance.leave_the_grid(combat)  # the map can't be had: from here on it is fought in text
        undone = foe_powers.scattered(combat)
    scene = Scene(simulation=simulation, combat=combat, conditions=conditions_of(simulation), turn_key=turn_key, ground=field,
                  opening=not begun.under_way, confirmed=tuple(command.confirmed), said=[*left, *command.said], report={
                      "earlier_turns": undone, "other_turns": [], "parting_blows": [], "foe_ids": [],
                      **({} if begun.under_way else {"reason": "combat_started"})},
                  # The hero's rolls, as their dice show them (dice.md): initiative as the fight begins, then the action's.
                  rolls=[] if begun.under_way else initiative_dice(simulation, combat))
    _joined(scene)
    held_abilities.enter(simulation, combat, used=command.ability_name if command.action == "ability" else "")
    quickened.enter(simulation, combat, taken=command.quickens)
    fight_perks.enter(simulation, combat)
    return scene


def _everyone_else(scene: Scene) -> str:
    """The hero's turn is over: everyone else, each with a turn of their own, until it is the hero's again. That the
    fight is going nowhere, when it is (``going_nowhere.py``)."""
    if not scene.ended:
        begun: list[dict[str, Any]] = []
        scene.ended = advance(scene.simulation, scene.combat, begun, ground=scene.ground if scene.on_map else None)
        if not scene.ended:
            others, scene.ended = until_hero(scene.simulation, scene.combat, scene.conditions,
                                             ground=scene.ground if scene.on_map else None)
            begun += others
        _carried(scene)
        _settled(scene)
        scene.report["other_turns"] = begun
    scene.read()  # whoever fell gives up their square
    if scene.ended:
        return ""
    going_nowhere.began(scene.combat)  # the hero's next turn begins
    return going_nowhere.said(scene.simulation, scene.combat)


def _with_the_last_ones_let_go(simulation: Mapping[str, Any], told: FightTurn, opening: Opening, begun: Begun) -> FightTurn:
    """Whoever yielded in the last fight and is still unsettled is let go as this one opens, since its record is written
    over the last one's (``yielded.left_over``)."""
    let, lines = yielded.left_over(simulation, but=[*opening.settled, *_struck(begun.regard)])
    return replace(told, changes=[*let, *told.changes], lines=[*lines, *told.lines]) if let else told


def _carried(scene: Scene) -> None:
    """The hero stands where the others' blows have pushed them, which is part of their way (fight-tactics.md, 12)."""
    if scene.ground is not None:
        scene.ground = scene.ground.carried()


def _struck(regard: Sequence[StateChange]) -> list[str]:
    """Whom the hero opened this fight on, a person of the world: no one in a fight the other side started."""
    return [change.npc_id for change in regard if isinstance(change, RegardChanged) and change.reason == "attacked"]


def _woken(simulation: Mapping[str, Any], offences: Sequence[StateChange], regard: Sequence[StateChange]
           ) -> list[StateChange]:
    """What those an attack woke think of the hero, where a law made a crime of it: they saw it as anyone awake did
    (``noticing.onlookers``; ``yielded.finish`` does the same for a killing)."""
    people = people_of(simulation)
    told = {change.npc_id for change in regard if isinstance(change, RegardChanged)}
    saw = {npc_id for act in offences if isinstance(act, ActCommitted) and act.kind == "assault" for npc_id in deciders(act)}
    return [RegardChanged(npc_id=npc_id, name=_s(_d(people.get(npc_id)).get("name")) or npc_id, delta=WITNESS_REGARD,
                          reason="saw_an_attack") for npc_id in sorted(saw - told) if npc_id in people]


def _not_now(simulation: Mapping[str, Any], existing: Mapping[str, Any], command: Command) -> str:
    """Why a command is out of place as things stand, before anyone moves; "" when it isn't."""
    action = command.action
    if existing.get("active") is not True:
        if action == "pay":
            return "No one here asks a toll."
        if action in {"go_quietly", "bribe", "ask_hearing"}:
            return "There is no arrest here."
        if action == "handle":
            return "There is no beast here to win over."
        if action == "reload":
            return "What you carry is loaded: you see to that between fights."
        return f"There is no fight to {_ONLY_IN_A_FIGHT[action]}." if action in _ONLY_IN_A_FIGHT else ""
    if action in {"sneak", "parley", "pay"} and ways_out.blooded(existing):
        return ("Blows have been traded: there is no slipping away or talking now. Strike, break away, or use something "
                "you carry.")
    if action == "handle" and ways_out.blooded(existing):
        return "Blows have been traded: it will take nothing from your hand now."
    if action == "pay":
        return ways_out.can_pay(simulation, existing)
    if action in {"go_quietly", "bribe", "ask_hearing"} and not _s(existing.get("law")):
        return "There is no arrest here."
    whole = action in {"sneak", "parley", "go_quietly", "bribe", "ask_hearing", "handle"} or (
        action == "defend" and bool(hero_acts.ally_named(existing, command.target_ref)))
    return hero_acts.WHOLE_TURN if whole and hero_turn.acted(existing) else ""


def _acts(scene: Scene, command: Command) -> str:
    """The hero's action, applied and paid for; why it can't be done, or ""."""
    combat, action, ability = scene.combat, command.action, command.ability
    if action == "confront":
        scene.report["reason"] = "combat_confronted"  # the hero's turn is next: fight, break away, slip past, talk
        return ""
    if action in {"attack", "keep_striking"}:
        return hero_acts.attack(scene, command.target_ref, weakness=command.weakness,
                                keep=action == "keep_striking" or command.blows > 1, blows=command.blows)
    if action == "charge":
        return hero_acts.charge(scene, command.target_ref, weakness=command.weakness)
    if action == "throw":
        return hero_acts.throw(scene, command.target_ref, command.harm or {}, name=command.thing, price=command.cost,
                               a_turn=command.a_turn)
    if action == "reload":
        return hero_acts.reload(scene)
    if action == "close_in":
        return hero_acts.close_in(scene, command.target_ref)
    if action == "step":
        return hero_acts.step(scene, command.to)
    if action in {"fall_back", "step_clear"}:
        return hero_acts.get_clear(scene, to=command.to, party=action == "fall_back")
    if action == "ability" and ability and ability.only_leaves:
        return hero_leaves.lays(scene, command.target_ref, ability, name=command.ability_name, price=command.cost,
                                to=command.to, turned=command.turned)
    if action == "ability":
        refusal = hero_acts.ability(scene, command.target_ref, ability or FightEffect(), name=command.ability_name,
                                    price=command.cost, to=command.to)
        foe = participant(combat, _s(scene.report.get("aimed_at")))
        weak = [(_s(_d(row).get("trigger_tag")), weakness_told(_d(row)))
                for row in _l(foe.get("vulnerabilities")) if _s(_d(row).get("trigger_tag"))]
        weak += [(harm, harm) for harm in harms.weaknesses(foe)]
        if not refusal and ability and ability.reveals == "weakness" and weak and _s(foe.get("side")) == "enemy":
            scene.said.append(f"You know this kind of foe: its weakness is {weak[0][1]}.")  # the clue ability (13b)
            scene.changes.append(EcologyAdvanced(bestiary={_s(foe.get("definition_id")): {"learned": weak[0][0]}}))
        return refusal
    if action == "pass":
        if command.thing and command.a_turn and hero_turn.times(combat, command.thing) >= command.a_turn:
            return "A turn holds no more of that: do something else, or end your turn."
        refusal = hero_turn.refusal(combat, command.cost)
        if not refusal:
            hero_turn.pay(combat, command.cost)
            if command.thing:
                hero_turn.count(combat, command.thing)
            scene.report["reason"] = scene.report.get("reason") or "combat_turn_passed"
        return refusal
    if action in {"defend", "end_turn"}:
        ward = hero_acts.ally_named(combat, command.target_ref) if action == "defend" else ""
        hero = participant(combat, "player")
        refusal = hero_acts.goes_beside(scene, ward) if ward and scene.on_map else ""
        if refusal:
            return refusal
        if ward:  # guarding another of the party: the hero takes the blows aimed at them (EV-2), for the whole turn
            hero["guards"] = ward
            if scene.on_map:
                participant(combat, ward)["stays_by"] = True  # their next turn (fight-tactics.md, 7)
            hero_turn.pay_whole(combat)
            scene.report.update(reason="combat_guarded", guarded_id=ward)
            scene.guards.append(GuardSet(guard_id="player", guarded_id=ward))
        else:
            if not hero_turn.acted(combat):
                hero.pop("guards", None)
            held = points.unspent(hero_turn.left(combat), hero_turn.most(combat))
            scene.report["reason"] = {2: "combat_defended", 1: "combat_held_back"}.get(
                held, "combat_guard_too_late" if action == "defend" else "combat_turn_ended")
        scene.over = True
        return ""
    if action == "pay":
        return ways_out.pay(scene)
    if action in {"go_quietly", "ask_hearing"}:
        return ways_out.go_quietly(scene, asked=action == "ask_hearing")
    if action == "bribe":
        return ways_out.bribe(scene)
    if action == "handle":
        return ways_out.handle(scene)
    if action in {"sneak", "parley"} and not ways_out.passing(combat):  # a passing creature is let pass
        return ways_out.avoid(scene, "sneak" if action == "sneak" else command.parley)
    return ways_out.break_away(scene)


def _ends_by_itself(scene: Scene, costs: Costs | None) -> bool:
    """Whether the hero's turn is over without their saying so: nothing they could do now is affordable, or the player
    asked for it ("End my turn for me", action-points.md, 4)."""
    asked = end_turn(scene.simulation) if scene.struck else "no"
    if asked == "after_a_blow" or (asked == "no_more_blows" and hero_turn.left(scene.combat) < blow_price(scene.simulation)):
        return True
    return not hero_acts.could_still(scene, costs({**scene.simulation, "combat_state": scene.combat}) if costs else ())


def _joined(scene: Scene, *, leaving: bool = False) -> None:
    """Whoever of the fight has no square yet given one, as a command of the hero's begins and as their turn ends
    (fight-tactics.md, 3), and what the squares say read. ``leaving``: with no foe on the map and room for none, the
    fight leaves it for good."""
    if not scene.on_map:
        return
    left = leftovers.left_behind(scene.combat) if leaving else []
    scene.ground.enter(scene.combat, role_of=lambda npc_id: placed_as(scene.simulation, npc_id), leaving=leaving)
    if not distance.on_the_grid(scene.combat):
        scene.said.extend(left)
    scene.read()


def _settled(scene: Scene) -> None:
    """What the companions' powers took in the turns just played, now the command's own and gone from the pack."""
    paid = companion_powers.settled(scene.combat)
    if paid:
        scene.used.extend(paid)
        scene.simulation = shots.tried(scene.simulation, paid)


def _was_being_won(simulation: Mapping[str, Any], combat: dict[str, Any], log_start: int
                   ) -> tuple[list[StateChange], list[str]]:
    """What a blow of the hero's ends: a beast of that kind being fed here (living-nature.md, 5.2)."""
    if not winning.attempt(simulation):
        return [], []
    for row in map(_d, _l(combat.get("combat_log"))[log_start:]):
        if _s(row.get("actor_id")) == "player" and _s(row.get("kind")) in ways_out.BLOWS_STRUCK:
            creature = _s(participant(combat, _s(row.get("target_id"))).get("definition_id"))
            over, lines = winning.struck(simulation, creature, routines.clock(simulation) // 1440)
            if over:
                return over, lines
    return [], []


def _reactions(scene: Scene, turns: list[dict[str, Any]]) -> None:
    """The hero's blows in the turns of others, as their dice show them (dice.md)."""
    for struck in turns:
        scene.rolls.extend(struck.pop("dice", ()))


def _told(scene: Scene, begun: Begun, action: str, turn: dict[str, Any], kept: list[Any], *, still_open: bool
          ) -> FightTurn:
    """What the command comes to: its changes, what is told of it, and what the fight's end brings."""
    simulation, combat, conditions, report, ended = scene.simulation, scene.combat, scene.conditions, scene.report, scene.ended
    recorded, log_start = begun.recorded, begun.log_start
    offences, charged = fight_offences(simulation, combat, action=action, report=report, turn_key=scene.turn_key,
                                       attacked=next(iter(_struck(begun.regard)), ""), fighting=begun.under_way)
    recorded.extend(offences)
    regard = [*begun.regard, *_woken(simulation, offences, begun.regard)]
    standing = still_open and action == "confront"  # a foe has come: the minute it took is gone, and it is told
    minutes = 0 if still_open and not standing and hero_turn.acted(combat) else MINUTES_PER_TURN
    if report.get("handled"):  # an hour with a beast, sitting still
        minutes = winning.MINUTES
    unfriended, no_more = _was_being_won(simulation, combat, log_start)
    recorded.extend(unfriended)
    beasts, of_beast = came_of_it(simulation, combat, log_start)
    recorded.extend(beasts)
    down = downed(combat) if ended else set()
    after, won, taken_lines, minutes = _at_its_end(scene, recorded, minutes)
    recorded.extend(learned(combat, log_start, report))
    if shown := habits.noticed(simulation, combat):  # how each kind fights, as the hero has seen it (fight-tactics.md, 15)
        recorded.append(EcologyAdvanced(bestiary=shown))
    came_round, mortal = come_round(simulation, combat, conditions, ended, scene.rolls) if ended else ([], [])
    if ended:
        came_round = [*came_round, *lasting(simulation, combat, conditions, ended, down, mortal)]
        sickened(simulation, combat, conditions, mortal)
    let_slip = held_abilities.leave(simulation, combat, over=combat.get("active") is not True)
    worn_off = quickened.leave(simulation, combat, over=combat.get("active") is not True)
    # what ended by coin, words or going quietly, with no blow struck, was no practice at all
    practised, practice_lines = _practice(simulation, turn) if combat.get("active") is True or ways_out.blooded(combat) else ([], [])
    changes: list[StateChange] = [
        *scene.used,  # the shots fired leave the pack first (ammunition.md, 4)
        CombatAdvanced(combat_state=combat),
        *worn_off,
        *let_slip,  # the ability the hero held, when this turn of the fight ended it
        *scene.guards,
        *recorded,
        *(PhaseEntered(actor_id=_s(row.get("actor_id")), phase=int(row.get("phase") or 1), told=_s(row.get("told")))
          for row in _phases(combat, log_start)),
        *_party_after(scene, still_open=still_open),
        *after,
        *mortal,  # after the members' health: one who died leaves the party last
        *regard,
        *scene.changes,
        *practised]
    report["combat_state"] = combat
    scene.rolls.extend(_nerve_dice(combat, log_start))
    _reactions(scene, report["other_turns"])
    report["rolls"] = scene.rolls
    entries: list[Any] = [
        *scene.said, *_first_told(combat, report), *exchange(report, _sections.world_model_of(simulation)),
        *held_abilities.told(let_slip), *([quickened.WEARS_OFF] if worn_off else []), *scene.noted, *came_round,
        *no_more, *of_beast, *won, *practice_lines, *taken_lines, *charged, *_changed(combat, log_start)]
    if standing or not still_open:
        lines = summed([*kept, *entries])
    else:
        hero_turn.keep(combat, entries)
        lines = [*each(entries), hero_turn.left_words(combat)]
    report.update(open=still_open, hero_turn=hero_turn.view(combat))
    return FightTurn(changes, lines, minutes=minutes, ended=ended, report=report, open=still_open and not standing,
                     path=tuple(getattr(scene.ground, "walked", ()) or ()))


def _at_its_end(scene: Scene, recorded: list[StateChange], minutes: int
                ) -> tuple[list[StateChange], list[str], list[str], int]:
    """What the fight's end brings: its changes, what is told of what was won, what is told of a hero taken in, and the
    minutes it all took."""
    simulation, combat, conditions, ended = scene.simulation, scene.combat, scene.conditions, scene.ended
    won: list[str] = []
    after: list[StateChange] = []
    taken_lines: list[str] = []
    if ended == "victory":  # a boss beaten is left no longer
        left = _d(combat.get("left"))
        for row in _d(combat.get("participants")).values():
            left.pop(_s(_d(row).get("definition_id")), None)
            left.pop(_s(_d(row).get("left_key")), None)
        combat["left"] = left
        after, spoiled, drops = spoils(simulation, combat)
        won += spoiled
        recorded.extend(beaten(simulation, combat, drops))
        # Fought beside them and won (the playtest: a whole campaign together, and Liora's regard moved only when a
        # quest ended).
        after = [*after, *(RegardChanged(npc_id=_s(row.get("npc_id")), name=_s(row.get("name")) or _s(row.get("npc_id")),
                                         delta=FOUGHT_BESIDE_REGARD, reason="fought_beside")
                           for row in companions(simulation)
                           if int(participant(combat, _s(row.get("npc_id"))).get("hp") or 0) > 0)]
    elif ended == "defeat" and _s(combat.get("law")):  # beaten by the watch: the cells, never dead (Q-252)
        after, minutes, taken_lines = taken_in(simulation, combat, conditions, recorded)
    elif ended == "defeat":
        after, minutes = defeat(simulation, combat, conditions)
        minutes = minutes or MINUTES_PER_TURN
    if ended in {"victory", "foe_fled"}:  # the hero holds the field: what was shot and thrown, picked up
        back, told = shots.gathered(simulation, combat)
        after, won = [*after, *back], [*won, *told]
    return after, won, taken_lines, minutes


def _party_after(scene: Scene, *, still_open: bool) -> list[StateChange]:
    """What the command leaves the party with: the health of each, the orders now spent, and what they still suffer."""
    simulation, combat = scene.simulation, scene.combat
    changes: list[StateChange] = []
    start_hp, _ = hero_hp(simulation)
    hp_now = int(participant(combat, "player").get("hp") or 0)
    if hp_now != start_hp:
        changes.append(HpChanged(delta=hp_now - start_hp))
    fell_back = scene.report.get("reason") == "combat_fell_back"
    for companion in companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        row = participant(combat, npc_id)
        if row and int(row.get("hp") or 0) != int(raw_hp if (raw_hp := companion.get("hp")) is not None else row.get("max_hp") or 0):
            changes.append(CompanionHpChanged(npc_id=npc_id, hp=max(0, int(row.get("hp") or 0))))
        if _s(companion.get("strike_at")) and not still_open:  # a foe named for their next blow: one turn, now spent (party.md, 3)
            row.pop("strike_at", None) if row else None
            changes.append(CompanionOrdered(npc_id=npc_id, order="strike at", stance="strike"))
        if _d(companion.get("power_order")) and not still_open:  # as is a power they were told to use (powers.md, 8)
            changes.append(_power_order_after(combat, companion, row, lasts=not fell_back))
        if combat.get("active") is not True or fell_back:  # the square they held is given up (fight-tactics.md, 8)
            row.pop("post", None) if row else None
            if _d(companion.get("hold_at")):
                changes.append(CompanionOrdered(npc_id=npc_id, order="hold here", stance="hold"))
    conditions_before = conditions_of(simulation)
    changes.extend(ConditionsChanged(actor_id=actor_id, conditions=tuple(rows))
                   for actor_id, rows in scene.conditions.items() if rows != conditions_before.get(actor_id, []))
    return changes


def _phases(combat: Mapping[str, Any], log_start: int) -> list[dict[str, Any]]:
    """Each boss's change of phase in the command's part of the fight."""
    return [row for row in map(_d, _l(combat.get("combat_log"))[log_start:]) if row.get("kind") == "phase"]


def _changed(combat: dict[str, Any], log_start: int) -> list[str]:
    return [f"{fighter_name(combat, _s(row.get('actor_id')), subject=True)} changes: {_s(row.get('told'))}"
            if _s(row.get("told")) else
            f"{fighter_name(combat, _s(row.get('actor_id')), subject=True)} fights on, more fiercely."
            for row in _phases(combat, log_start)]


def _nerve_dice(combat: dict[str, Any], log_start: int) -> list[dict[str, Any]]:
    """Each nerve test, as its die shows it (dice.md)."""
    return [die(f"Nerve · {_s(participant(combat, _s(entry.get('actor_id'))).get('name')) or 'a foe'}",
                int(entry.get("roll") or 0), bonus=int(entry.get("bonus") or 0),
                against=int(entry.get("needed") or 0), against_label="Needed",
                result="success" if entry.get("held") else "failure")
            for entry in map(_d, _l(combat.get("combat_log"))[log_start:]) if entry.get("kind") == "nerve"]


def _first_told(combat: dict[str, Any], report: Mapping[str, Any]) -> list[str]:
    """What is said before the rest of the exchange: whom the hero stands guard over, and a weakness used."""
    lines = []
    if report.get("guarded_id"):
        lines.append(f"You stand guard over {_s(participant(combat, report['guarded_id']).get('name'))}.")
    if report.get("weakness"):
        used = report["weakness"]
        lines.append(f"The {used['name']} {_WEAKNESS_TOLD[used['effect']]}: {used['weakness']} is its weakness.")
    return lines


def _power_order_after(combat: Mapping[str, Any], companion: Mapping[str, Any], row: dict[str, Any], *,
                       lasts: bool) -> CompanionOrdered:
    """What becomes of a power a companion was told to use, once their turn is over: it was for one turn, but on the
    map one that mends stays until they have come to where it reaches, for the one it was for, unless the party has
    fallen back (``lasts``; fight-tactics.md, 8)."""
    npc_id, told, now = _s(companion.get("npc_id")), _d(companion["power_order"]), _d(row.pop("power_order", None))
    power = _s(told.get("power"))
    if (lasts and combat.get("active") is True and now and distance.on_the_grid(combat) and power_mends(companion, power)
            and power not in _l(row.get("powers_used")) and distance.in_the_fight(row)):
        row["power_order"] = now
        return CompanionOrdered(npc_id=npc_id, order="use a power", stance="power", power=power,
                                target=_s(now.get("target")), encounter=_s(combat.get("encounter_id")),
                                round=int(told.get("round") or 0))
    return CompanionOrdered(npc_id=npc_id, order="use a power", stance="power")


_WEAKNESS_TOLD = {"stun": "reels", "held": "is ready for it this time", "damage": "is hurt deeply", "morale": "loses its nerve"}


def _practice(simulation: Mapping[str, Any], turn: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """What the hero's turn was practice in, as it ends (ability-trees.md, Q-44; action-points.md, 7): each skill a blow
    of it landed with, once; a turn with everything held back, each defense skill they have."""
    skills = [_s(skill) for skill in _l(turn.get("landed"))]
    if turn and not turn.get("acted") and int(turn.get("points_left") or 0) >= int(turn.get("max_points") or 1):
        skills = [skill for skill, row in sorted(skills_of(simulation).items()) if _s(_d(row).get("role")) == "defense"]
    changes: list[StateChange] = []
    lines: list[str] = []
    for skill in skills:
        gained, said = progression.practice(simulation, skill, BLOW_PRACTICE)
        changes, lines = [*changes, *gained], [*lines, *said]
    return changes, lines


__all__ = ["ATTACKED_REGARD", "Action", "Command", "FOUGHT_BESIDE_REGARD", "FightTurn", "MINUTES_PER_TURN", "Opening",
           "WEAKNESS_DAMAGE", "WITNESS_REGARD", "act", "hero_parts", "open_fight"]
