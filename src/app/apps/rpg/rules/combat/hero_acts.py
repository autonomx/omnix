"""What the hero does with a turn in a fight, action by action (docs/rpg/design/action-points.md, 3 and 4;
edge-reactions-and-sustain.md, 3.3 to 3.6): striking, closing in, walking, charging, getting clear.

Each is given the ``Scene`` of one command, applies itself to the fight's own section and takes its points; it returns
why it can't be done, in the game's words, or "". Ending the turn and everyone else's are the fight's (``fight.py``).
On the hero's map the ground (``world/tactical_field.TacticalField``) answers for ways, sight and cover; without one
the fight is a text fight, and distance is who stands beside whom.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.combat import distance, hero_turn, lost_turns, nerve, points, shots
from app.apps.rpg.rules.combat.blows import WEAKNESS_DAMAGE, strike, weakness_of
from app.apps.rpg.rules.combat.fighters import blow_price, rearmed, weapon_skill
from app.apps.rpg.rules.combat.others import settle, strikes_early
from app.apps.rpg.rules.interactions.gear import kind_of
from app.apps.rpg.rules.combat.runtime_core import default_target_for_actor, living_enemy_ids, participant

WHOLE_TURN = "That takes your whole turn, and you have already used some of it: do something smaller, or end your turn."


@dataclass
class Scene:
    """One command of the hero's in a fight, and what has come of it so far."""

    simulation: Mapping[str, Any]
    combat: dict[str, Any]
    conditions: dict[str, list[dict[str, Any]]]
    turn_key: str = ""
    ground: Any = None  # the hero's map (TacticalField); None for a fight in text
    opening: bool = False  # the command opens the fight: its blow gets there
    confirmed: tuple[str, ...] = ()  # the foes the player was told would strike as the hero leaves them
    report: dict[str, Any] = field(default_factory=dict)
    rolls: list[dict[str, Any]] = field(default_factory=list)
    said: list[str] = field(default_factory=list)  # lines of the action's own, before the exchange's
    changes: list[StateChange] = field(default_factory=list)
    used: list[StateChange] = field(default_factory=list)  # the shots fired: gone from ``simulation``, and first of all
    noted: list[str] = field(default_factory=list)  # what is said after the exchange (the last arrow)
    ended: str = ""  # how the fight ended, once it has
    over: bool = False  # the hero's turn ends with this
    struck: bool = False  # a blow of the hero's was struck
    asks: tuple[str, ...] = ()  # the foes that would strike as the hero leaves them: asked first

    def did(self, entry: dict[str, Any]) -> None:
        self.report.setdefault("hero_did", []).append(entry)

    @property
    def on_map(self) -> bool:
        return self.ground is not None and distance.on_the_grid(self.combat)

    def read(self) -> None:
        """What the squares say now, written on the fight."""
        if self.on_map:
            self.ground.read(self.combat, reach=distance.melee_reach(distance.hero_weapon(self.simulation)))


def shoots(simulation: Mapping[str, Any], ability: FightEffect | None = None) -> bool:
    """Whether the hero's blow is ranged (combat.md, part 3): an ability's own reach, else the weapon in hand's."""
    if ability is not None and ability.reach:
        return ability.reach == "ranged"
    return distance.ranged_item(distance.hero_weapon(simulation))


def meant(combat: Mapping[str, Any], target_ref: str) -> list[str]:
    """The foes standing that the player's words mean, or the one an id or a whole name does."""
    wanted = target_ref.casefold().removeprefix("the ").strip()
    if not wanted:
        return []
    names = {foe: _s(participant(dict(combat), foe).get("name")).casefold() for foe in living_enemy_ids(dict(combat))}
    if wanted in (ids := {foe.casefold(): foe for foe in names}):
        return [ids[wanted]]
    return ([foe for foe, name in names.items() if wanted in {name, _s(participant(dict(combat), foe).get("definition_id")).casefold()}]
            or [foe for foe, name in names.items() if name in wanted or wanted in name])


def called(combat: Mapping[str, Any], actor_id: str, *, subject: bool = False) -> str:
    row = participant(dict(combat), actor_id)
    name = _s(row.get("name")) or "your foe"
    name = name if _s(row.get("kind")) == "person" or name.casefold().startswith("the ") else f"the {name}"
    return name[:1].upper() + name[1:] if subject else name


# -- whom a blow gets to -------------------------------------------------------------------------------------------------
def gets_there(scene: Scene, target: str, *, ranged: bool, squares: int = 0) -> tuple[str, int]:
    """Why a blow can't get to a foe from where the hero stands, and what its cover adds to its defence: by hand, one
    within reach; a shot or an ability of so many ``squares``, one in sight and no farther than that."""
    combat, name = scene.combat, called(scene.combat, target, subject=True)
    if distance.waiting(combat, target):
        return f"{name} has found no room to come at you yet.", 0
    if not ranged and not squares and not distance.in_reach(combat, target):
        return f"{name} is not within your reach: close in on it, or charge it.", 0
    if not scene.on_map:
        return "", 0
    aim = scene.ground.aim(combat, target)
    if aim is None or not aim.seen:
        return f"You can't see {called(combat, target)} from where you stand.", 0
    if squares and aim.squares > squares:
        return f"{name} is {aim.squares} squares off, and that reaches {squares}.", 0
    return "", aim.cover


@dataclass(frozen=True)
class Manner:
    """How the hero's next blow at one foe is struck (ammunition.md, 4 and 8)."""

    ranged: bool = False
    squares: int = 0  # how far it goes on the map; 0 for one that names no range
    uses: bool = False  # it uses up a shot, or the weapon thrown
    bare: bool = False  # with an empty weapon, as with bare hands
    refused: str = ""

    def price(self, simulation: Mapping[str, Any]) -> int:
        return points.BARE_HANDS if self.bare else blow_price(simulation)


def manner(scene: Scene, target: str, effect: FightEffect | None = None, *, held: shots.InHand | None = None) -> Manner:
    """With what is in hand, or an ability's own reach: a shot; a throw, or by hand with the same weapon at a foe beside
    the hero; with an empty weapon a blow as with bare hands at one beside them, and at any other none."""
    held = held or shots.in_hand(scene.simulation, scene.combat)
    reach, powered = (effect.reach, effect.powered) if effect else ("", False)
    ranged = reach == "ranged" if reach else held.shoots
    squares = (effect.squares if effect else 0) or (shot_range(scene.simulation) if ranged and not reach else 0)
    if powered or not held.shoots:
        return Manner(ranged, squares)
    beside = bool(target) and not scene.opening and distance.in_reach(scene.combat, target)
    if held.empty and (ranged or reach == "melee"):
        if reach == "ranged" or not reach and not beside:
            return Manner(refused=shots.refusal(held, opening=scene.opening))
        return Manner(squares=effect.squares if effect else 0, bare=True)
    if held.thrown and not reach and beside:
        return Manner()
    if held.thrown and ranged and shots.matters(held.item):
        return Manner(ranged, squares, refused=f"You won't throw your {held.name} away: too much hangs on it. Close in, "
                                               "or draw another weapon.")
    return Manner(ranged, squares, uses=ranged)


def target_for(scene: Scene, target_ref: str, effect: FightEffect | None = None) -> str:
    """The foe a blow goes to: the one named, else for a blow by hand one beside the hero or within reach, and for a
    shot the first they can hit, in the fight's order (edge-reactions-and-sustain.md, 3.3); for a weapon they can do
    either with, one beside them first (ammunition.md, 8)."""
    combat, held = scene.combat, shots.in_hand(scene.simulation, scene.combat)

    def gets(foe: str) -> bool:
        how = manner(scene, foe, effect, held=held)
        return not how.refused and not gets_there(scene, foe, ranged=how.ranged, squares=how.squares)[0]

    wanted = meant(combat, target_ref)
    if wanted:  # of several the words could mean, one the blow gets to
        return next((foe for foe in wanted if gets(foe)), wanted[0])
    afar = manner(scene, "", effect, held=held)
    far = afar.ranged or bool(afar.squares) or bool(afar.refused)
    if scene.opening and (far or not distance.engaged_with(combat, "player")):
        return default_target_for_actor(combat, "player")
    foes = living_enemy_ids(combat)
    either = held.empty or held.thrown
    order = foes if far and not either else [*distance.engaged_with(combat, "player"), *foes]
    return next((foe for foe in order if gets(foe)), foes[0] if far and foes else "")


THROWN_SQUARES = kind_of("thrown").range  # how far a hand throws
NONE_IN_REACH = "No foe stands within your reach: close in on one, charge it, or use something you carry."


def shot_range(simulation: Mapping[str, Any]) -> int:
    """How many squares the weapon in hand shoots; 0 for one that names no range."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment

    raw = _d(item_equipment(dict(distance.hero_weapon(simulation))).get("stats")).get("range")
    return int(raw) if isinstance(raw, int) and not isinstance(raw, bool) and raw > 1 else 0


# -- blows -----------------------------------------------------------------------------------------------------------------
def _blow(scene: Scene, target: str, *, how: Manner, price: int, cover: int = 0, sharper: int = 0, once: int = 0,
          bomb: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """One blow of the hero's, paid for and struck, and the shot it used gone from the pack before anything else the
    fight works out. A ``bomb`` does its own damage, with no weapon, and is practice in nothing."""
    combat = scene.combat
    wielding = shots.bare(scene.simulation) if how.bare or bomb else scene.simulation
    if how.bare and not hero_turn.times(combat, "struck_empty"):
        hero_turn.count(combat, "struck_empty")
        scene.said.append(f"Your {shots.in_hand(scene.simulation, combat).name} is empty: you strike with it.")
    hero_turn.pay(combat, price)
    blow = strike(wielding, combat, scene.conditions, "player", target, cover=cover, sharper=sharper, once=once,
                  ranged=how.ranged, price=points.FULL if bomb else price, number=hero_turn.blow(combat), attack=bomb)
    scene.rolls.extend(blow.pop("dice", ()))
    scene.struck = True
    scene.report.update(blow)
    scene.did(blow)
    if blow["hit"] and not bomb:
        hero_turn.landed(combat, weapon_skill(wielding))
    if how.uses:
        gone, said = shots.used(scene.simulation, combat, shots.in_hand(scene.simulation, combat))
        scene.noted = said  # as it stands after the last shot of several
        if gone:
            scene.used.extend(gone)
            scene.simulation = shots.tried(scene.simulation, gone)
            if not distance.hero_weapon(scene.simulation):  # the last one thrown: the hand is empty
                rearmed(scene.simulation, combat)
    return blow


def _after(scene: Scene) -> None:
    for entry in nerve.tested(scene.combat):  # the blow may have tested the foes' nerve (combat.md, 2)
        scene.did(entry)
    scene.ended = settle(scene.combat)


def _weakness(scene: Scene, target: str, weakness: str) -> tuple[dict[str, Any] | None, int]:
    """The weakness a blow tries, and what it adds to the damage. One a turn, hit or miss (action-points.md, 3)."""
    used = weakness_of(scene.combat, target, weakness)
    if not used:
        return None, 0
    if hero_turn.times(scene.combat, "weakness"):
        scene.said.append("You have tried for a weakness already this turn: this is an ordinary blow.")
        return None, 0
    hero_turn.count(scene.combat, "weakness")
    return used, WEAKNESS_DAMAGE if (_s(used.get("effect")) or "stun") == "damage" else 0


def _weakened(scene: Scene, target: str, used: dict[str, Any], weakness: str, blow: Mapping[str, Any]) -> None:
    """What a weakness struck does, beyond the damage."""
    combat, tag = scene.combat, _s(used.get("trigger_tag"))
    if not blow["hit"]:
        return
    scene.report["weakness_struck"] = tag  # learned, whether or not it fell (13b)
    struck = participant(combat, target)
    if int(struck.get("hp") or 0) <= 0:
        return
    effect = _s(used.get("effect")) or "stun"
    if effect == "morale" and not struck.get("boss"):
        struck["status"] = "fled"  # its nerve breaks: it flees the field
    elif not lost_turns.reel(combat, target) and effect == "stun":
        effect = "held"  # it lost a turn to it and has taken none since: not again (Q-638)
    combat.setdefault("combat_log", []).append({"kind": "weakness", "round": int(combat.get("round") or 1),
                                                "actor_id": "player", "target_id": target, "weakness": tag,
                                                "effect": effect})
    scene.report["weakness"] = {"name": _s(struck.get("name")), "effect": effect, "weakness": weakness or tag}


def _standing(scene: Scene, target: str) -> bool:
    return distance.in_the_fight(participant(scene.combat, target))


def attack(scene: Scene, target_ref: str, *, weakness: str = "", keep: bool = False) -> str:
    """A blow or a shot with what is in hand; ``keep``: as many as the points pay for, each as if asked for alone,
    until the foe falls, flees, can't be reached any more or (a boss) enters a new phase (Q-665)."""
    combat, target = scene.combat, target_for(scene, target_ref)
    if not target:
        return NONE_IN_REACH
    how = manner(scene, target)
    refusal, cover = (how.refused, 0) if scene.opening or how.refused else gets_there(
        scene, target, ranged=how.ranged, squares=how.squares)
    price = how.price(scene.simulation)
    refusal = refusal or hero_turn.refusal(combat, price)
    if refusal:
        return refusal
    while True:
        phase = participant(combat, target).get("phase")
        used, once = _weakness(scene, target, weakness)
        blow = _blow(scene, target, how=how, price=price, cover=cover, once=once)
        if used:
            _weakened(scene, target, used, weakness, blow)
        _after(scene)
        if (not keep or scene.ended or not _standing(scene, target) or hero_turn.left(combat) < price
                or participant(combat, target).get("phase") != phase
                or manner(scene, target) != how  # the last shot is gone, or the weapon wants reloading
                or gets_there(scene, target, ranged=how.ranged, squares=how.squares)[0]):
            break
        weakness = ""  # asked for once
    scene.report["reason"] = scene.report.get("reason") or (
        "combat_defeat_resolved" if blow["defeated"] else "combat_attack_resolved")
    return ""


def ability(scene: Scene, target_ref: str, effect: FightEffect, *, name: str, price: int) -> str:
    """One of the hero's abilities: one that strikes a turn, and each once (action-points.md, 3)."""
    combat, target = scene.combat, target_for(scene, target_ref, effect)
    how = manner(scene, target, effect) if effect.strikes else Manner()
    if effect.strikes and hero_turn.times(combat, "striking_ability"):
        return "One ability that strikes is all a turn holds: strike, or use another kind."
    if hero_turn.times(combat, f"ability:{name}") >= max(1, effect.a_turn):
        return f"You have used {name} already this turn."
    refusal, cover = how.refused, 0
    if effect.strikes and not scene.opening and not refusal:
        refusal, cover = (gets_there(scene, target, ranged=how.ranged, squares=how.squares) if target
                          else (NONE_IN_REACH, 0))
    refusal = refusal or hero_turn.refusal(combat, price)
    if refusal:
        return refusal
    hero_turn.count(combat, f"ability:{name}")
    scene.report.update(ability=name, opening=scene.opening)
    combat.setdefault("combat_log", []).append({"kind": "ability", "round": int(combat.get("round") or 1),
                                                "actor_id": "player", "ability": name})
    if effect.heal:
        hero = participant(combat, "player")
        before = int(hero.get("hp") or 0)
        hero["hp"] = min(int(hero.get("max_hp") or before), before + effect.heal)
        scene.report["healed"] = int(hero["hp"]) - before
    if effect.hinder and target:
        participant(combat, target)["hindered"] = {"accuracy": effect.hinder, "turns": effect.hinder_turns}
        scene.report["hindered_id"] = target
    if effect.strikes and target:
        hero_turn.count(combat, "striking_ability")
        _blow(scene, target, how=how, price=price, cover=cover, sharper=effect.accuracy_bonus, once=effect.damage_bonus)
    else:
        hero_turn.pay(combat, price)
    scene.report["reason"] = "combat_ability"
    scene.report["aimed_at"] = target
    _after(scene)
    return ""


def throw(scene: Scene, target_ref: str, harm: Mapping[str, int], *, name: str, price: int,
          a_turn: int = 0) -> str:
    """A bomb at one foe in sight (ammunition.md, 8): its own damage (``items.bomb_of``), with no weapon's help; gone whether it hits or not. A turn holds as many as its points pay for, unless
    the bomb's author says ``a_turn``."""
    combat, how = scene.combat, Manner(ranged=True, squares=THROWN_SQUARES)
    if a_turn and hero_turn.times(combat, f"item:{name}") >= a_turn:
        return "A turn holds no more of that: do something else, or end your turn."

    def gets(foe: str) -> bool:
        return scene.opening or not gets_there(scene, foe, ranged=True, squares=how.squares)[0]

    foes = meant(combat, target_ref) or living_enemy_ids(combat)
    target = next((foe for foe in foes if gets(foe)), next(iter(foes), ""))
    if not target:
        return "There is no one here to throw it at."
    refusal, cover = ("", 0) if scene.opening else gets_there(scene, target, ranged=True, squares=how.squares)
    refusal = refusal or hero_turn.refusal(combat, price)
    if refusal:
        return refusal
    hero_turn.count(combat, f"item:{name}")
    scene.said.append(f"You throw your {name} at {called(combat, target)}.")
    blow = _blow(scene, target, how=how, price=price, cover=cover, bomb={
        key: int(harm.get(key) or 1) for key in ("damage_min", "damage_max")})
    _after(scene)
    scene.report["reason"] = scene.report.get("reason") or (
        "combat_defeat_resolved" if blow["defeated"] else "combat_attack_resolved")
    return ""


def reload(scene: Scene) -> str:
    """The weapon in hand loaded again from the pack (ammunition.md, 3)."""
    held = shots.in_hand(scene.simulation, scene.combat)
    price = shots.reload_price(scene.simulation, held)
    refusal = shots.can_reload(held) or hero_turn.refusal(scene.combat, price)
    if refusal:
        return refusal
    hero_turn.pay(scene.combat, price)
    scene.said.append(shots.reloaded(scene.combat, held))
    scene.report["reason"] = scene.report.get("reason") or "combat_reloaded"
    return ""


# -- walking ---------------------------------------------------------------------------------------------------------------
def _walks(scene: Scene, path: Sequence[tuple[int, int]], *, clear: bool = False) -> str:
    """The hero goes along ``path``. A foe whose reach they leave strikes as they go (its next turn's blows, at once),
    and that is asked first; ``clear``: none does. A hero brought down falls on the last square before they left."""
    combat, path = scene.combat, tuple(path)
    leaves = [()] * (len(path) - 1) if clear else scene.ground.leaves(combat, path)
    strikers = tuple(dict.fromkeys(foe for left in leaves for foe in left if distance.can_react(combat, foe)))
    if strikers and not set(strikers) <= set(scene.confirmed):
        scene.asks = strikers
        names = [called(combat, foe) for foe in strikers]
        who = " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
        return f"{who[:1].upper()}{who[1:]} will strike as you go. Go anyway?"
    for step, left in enumerate(leaves, start=1):
        for foe in left:
            for blow in strikes_early(scene.simulation, combat, scene.conditions, foe):
                scene.did(blow)
        if int(participant(combat, "player").get("hp") or 0) <= 0:
            path = path[:step]
            break
    scene.ground = scene.ground.moved(path)
    scene.read()
    for entry in nerve.tested(combat) if strikers else ():
        scene.did(entry)
    scene.ended = settle(combat)
    return ""


def _down(scene: Scene) -> bool:
    """Whether the hero was brought down on the way: what they set out to do is over, and the blow's line says why."""
    return not distance.in_the_fight(participant(scene.combat, "player"))


def step(scene: Scene, to: tuple[int, int] | None) -> str:
    """A walk over the hero's map, a point for each square and two onto difficult ground."""
    if not scene.on_map or to is None:
        return "There is no room to fight this out on the map: say what you do."
    way = scene.ground.way_to(scene.combat, to)
    if way is None:
        return "There is no way there."
    refusal = hero_turn.refusal(scene.combat, way.cost) or _walks(scene, way.path)
    if refusal:
        return refusal
    hero_turn.pay(scene.combat, way.cost)
    if not _down(scene):
        scene.did(distance.walked(scene.combat, scene.ground.walked))
    scene.report["reason"] = "combat_stepped"
    return ""


def _nearest(scene: Scene, target_ref: str) -> str:
    """The nearest foe the hero can't yet strike, of those named; with none of them so, the first named."""
    combat = scene.combat
    wanted = meant(combat, target_ref)
    far = [foe for foe in wanted or living_enemy_ids(combat) if not distance.in_reach(combat, foe) and not distance.waiting(combat, foe)]
    if scene.on_map:
        ways = {foe: scene.ground.approach(combat, foe, reach=_reach(scene)) for foe in far}
        far = sorted((foe for foe in far if ways[foe] is not None), key=lambda foe: ways[foe].cost) or far
    return next(iter([*far, *wanted]), "")


def _reach(scene: Scene) -> int:
    return distance.melee_reach(distance.hero_weapon(scene.simulation))


def close_in(scene: Scene, target_ref: str) -> str:
    """Up to a foe: in text its four points; on the map the nearest square they can strike it from, as far along the
    way as the points go."""
    combat = scene.combat
    target = _nearest(scene, target_ref)
    if not target:
        return "You already stand beside every foe here: strike, or use something you carry."
    if distance.waiting(combat, target):
        return gets_there(scene, target, ranged=False)[0]
    if distance.in_reach(combat, target):
        return f"You can reach {called(combat, target)} from here: strike it."
    if not scene.on_map:
        refusal = hero_turn.refusal(combat, points.CLOSE_IN)
        if refusal:
            return refusal
        hero_turn.pay(combat, points.CLOSE_IN)
        scene.did(distance.engage(combat, "player", target))
    else:
        way = scene.ground.approach(combat, target, reach=_reach(scene))
        if way is None:
            return f"There is no way to {called(combat, target)}."
        part = scene.ground.as_far_as(way, hero_turn.left(combat))
        if len(part.path) < 2:
            return hero_turn.refusal(combat, way.cost) or "You can't get any nearer this turn."
        refusal = _walks(scene, part.path)
        if refusal:
            return refusal
        hero_turn.pay(combat, part.cost)
        if not _down(scene):
            scene.did(distance.walked(combat, scene.ground.walked, toward=target, squares_left=len(way.path) - len(part.path)))
    scene.report["reason"] = "combat_closed_in"
    return ""


def charge(scene: Scene, target_ref: str, *, weakness: str = "") -> str:
    """Up to a foe and at it with the whole turn: every point goes into blows, the first of them harder, and the hero
    is easier to hit until their next turn. One they reach already is only struck (action-points.md, 3)."""
    combat = scene.combat
    if shoots(scene.simulation):
        return "You can't charge with a weapon that shoots: close in, or shoot."
    target = _nearest(scene, target_ref)
    if not target or distance.in_reach(combat, target):
        return attack(scene, target or target_ref, weakness=weakness)
    if distance.waiting(combat, target):
        return gets_there(scene, target, ranged=False)[0]
    if hero_turn.acted(combat):
        return WHOLE_TURN
    if scene.on_map:
        way = scene.ground.approach(combat, target, reach=_reach(scene))
        if way is None:
            return f"There is no way to {called(combat, target)}."
        if way.cost > points.CHARGE_SQUARES:
            return f"{called(combat, target, subject=True)} is too far off to charge: close in on it first."
        refusal = _walks(scene, way.path)
        if refusal:
            return refusal
        if not _down(scene):
            scene.did(distance.walked(combat, scene.ground.walked, toward=target, charge=True))
    else:
        scene.did({**distance.engage(combat, "player", target), "charge": True})
    scene.report["reason"] = scene.report.get("reason") or "combat_charged"
    if not scene.ended and not _down(scene):
        participant(combat, "player")["charging"] = True
        price, cover = blow_price(scene.simulation), gets_there(scene, target, ranged=False)[1]
        for number in range(hero_turn.left(combat) // price):
            used, more = _weakness(scene, target, weakness if number == 0 else "")
            blow = _blow(scene, target, how=Manner(), price=price, cover=cover,
                         once=more + (distance.CHARGE_DAMAGE if number == 0 else 0))
            if used:
                _weakened(scene, target, used, weakness, blow)
            _after(scene)
            if scene.ended or not _standing(scene, target):
                break
    hero_turn.pay_whole(combat)
    scene.over = True
    return ""


def get_clear(scene: Scene, *, to: tuple[int, int] | None = None, party: bool = False) -> str:
    """Out of every foe's reach, unstruck, for the whole turn (edge-reactions-and-sustain.md, 3.4): the hero alone, or
    with the ``party``, whose companions are struck as they part. In text the party falls back together, and each foe
    beside one strikes as they go (combat.md, part 3)."""
    combat = scene.combat
    if not distance.parted(combat) if party or not scene.on_map else not distance.engaged_with(combat, "player"):
        return ("No foe stands beside any of you: there is nothing to fall back from." if party or not scene.on_map
                else "No foe stands beside you: there is nothing to step clear of.")
    if hero_turn.acted(combat):
        return WHOLE_TURN
    if scene.on_map:
        if distance.engaged_with(combat, "player"):
            way = scene.ground.clear(combat, hero_turn.left(combat) - points.STEP_CLEAR, to=to)
            if way is None:
                return "You can't get clear of them this turn."
            _walks(scene, way.path, clear=True)
            scene.did(distance.walked(combat, scene.ground.walked, clear=True))
        for foe in living_enemy_ids(combat) if party else ():
            members = [member for member in distance.engaged_with(combat, foe) if member != "player"]
            if members:
                _parting(scene, foe, members[0])
        if party:
            scene.did(distance.fall_back(combat))
            scene.read()
    else:
        for foe, member in distance.parted(combat):
            if int(participant(combat, member).get("hp") or 0) > 0:
                _parting(scene, foe, member)
        scene.did(distance.fall_back(combat))
    scene.report["reason"] = "combat_fell_back" if party or not scene.on_map else "combat_stepped_clear"
    _after(scene)
    hero_turn.pay_whole(combat)
    scene.over = True
    return ""


def _parting(scene: Scene, foe: str, member: str) -> None:
    blow = strike(scene.simulation, scene.combat, scene.conditions, foe, member, kind="parting_blow",
                  causes=("parting_blow",))
    scene.did({**blow, "parting_blow": True})
    scene.report.setdefault("parting_blows", []).append({**blow, "parting_blow": True})


def could_still(scene: Scene, costs: Sequence[int]) -> bool:
    """Whether the hero can afford anything that could be done now (action-points.md, 4): a blow at a foe they can get
    at, a way to one, what else they have (``costs``: abilities, things to use, another weapon), or a free square."""
    combat, left = scene.combat, hero_turn.left(scene.combat)
    if left <= 0:
        return False
    if points.affordable(costs, left):
        return True
    held, foes = shots.in_hand(scene.simulation, combat), living_enemy_ids(combat)
    for foe in foes:
        how = manner(scene, foe, held=held)
        if (not how.refused and how.price(scene.simulation) <= left
                and not gets_there(scene, foe, ranged=how.ranged, squares=how.squares)[0]):
            return True
    if not shots.can_reload(held) and shots.reload_price(scene.simulation, held) <= left:
        return True
    if scene.on_map:
        return len(scene.ground.heros_ways(combat, most=left)) > 1
    return points.CLOSE_IN <= left and any(not distance.in_reach(combat, foe) for foe in foes)


__all__ = ["Manner", "NONE_IN_REACH", "Scene", "THROWN_SQUARES", "WHOLE_TURN", "ability", "attack", "called", "charge",
           "close_in", "could_still", "get_clear", "gets_there", "manner", "meant", "reload", "shoots", "shot_range",
           "step", "target_for", "throw"]
