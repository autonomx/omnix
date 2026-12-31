"""What the hero does with a turn in a fight, action by action (docs/rpg/design/action-points.md, 3 and 4;
edge-reactions-and-sustain.md, 3.3 to 3.6): striking, closing in, walking, charging, getting clear.

Each is given the ``Scene`` of one command, applies itself to the fight's own section and takes its points; it returns
why it can't be done, in the game's words, or "". Ending the turn and everyone else's are the fight's (``fight.py``).
On the hero's map the ground (``world/tactical_field.TacticalField``) answers for ways, sight and cover; without one
the fight is a text fight, and distance is who stands beside whom.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.combat import (
    afflictions, areas, distance, fight_perks, foe_powers, ground_harm, hero_turn, laying, lost_turns, nerve, shots,
)
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.blows import WEAKNESS_DAMAGE, strike, weakness_of
from app.apps.rpg.rules.combat.exchange_lines import fighter_name
from app.apps.rpg.rules.combat.fighters import ALLY, blow_price, power_dice, power_terms, rearmed, weapon_skill
from app.apps.rpg.rules.combat.others import settle
from app.apps.rpg.rules.combat.tactics import guard_of
from app.apps.rpg.rules.combat.walking import goes, strikes_early
from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment
from app.apps.rpg.rules.interactions.gear import kind_of
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.powers import harm, risk
from app.apps.rpg.rules.powers.blow import WEAKNESS, PowerBlow
from app.apps.rpg.rules.powers.contract import Power
from app.apps.rpg.rules.fight_core import default_target_for_actor, living_actor_ids, living_enemy_ids, living_party_ids, participant
from app.apps.rpg.rules.wording import weakness_told

WHOLE_TURN = "That takes your whole turn, and you have already used some of it: do something smaller, or end your turn."
PINNED = "You are pinned where you stand, and can't move until this turn is over."
SILENCED = "You are silenced, and can't use a power until this turn is over."


@dataclass
class Scene:
    """One command of the hero's in a fight, and what has come of it so far."""

    simulation: Mapping[str, Any]
    combat: dict[str, Any]
    conditions: dict[str, list[dict[str, Any]]]
    turn_key: str = ""
    ground: Any = None  # the hero's map (TacticalField); None for a fight in text
    opening: bool = False  # the command opens the fight: its blow gets there
    confirmed: tuple[str, ...] = ()  # the foes the player was told would strike, or those of their own side it would catch
    report: dict[str, Any] = field(default_factory=dict)
    rolls: list[dict[str, Any]] = field(default_factory=list)
    said: list[str] = field(default_factory=list)  # lines of the action's own, before the exchange's
    changes: list[StateChange] = field(default_factory=list)
    used: list[StateChange] = field(default_factory=list)  # the shots fired: gone from ``simulation``, and first of all
    noted: list[str] = field(default_factory=list)  # what is said after the exchange (the last arrow)
    guards: list[StateChange] = field(default_factory=list)  # whom the hero stands guard over from here on
    ended: str = ""  # how the fight ended, once it has
    over: bool = False  # the hero's turn ends with this
    struck: bool = False  # a blow of the hero's was struck
    asks: tuple[str, ...] = ()  # the foes that would strike as the hero leaves them: asked first
    catching: tuple[str, ...] = ()  # those of the hero's own side an area of theirs would catch: asked first too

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


def ally_named(combat: Mapping[str, Any], target_ref: str, *, beside: bool = False) -> str:
    """The companion standing in the fight that ``target_ref`` names (by id or name), or with ``beside`` anyone who
    fights beside the hero ("I use Triage on Marit", of the ferry hand the hero had joined); "" for none."""
    wanted = target_ref.casefold().strip()
    if not wanted:
        return ""
    standing = [*living_party_ids(dict(combat)), *(living_actor_ids(dict(combat), ALLY) if beside else [])]
    return next((actor for actor in standing if actor != "player"
                 and wanted in {actor.casefold(), _s(participant(dict(combat), actor).get("name")).casefold()}), "")


def held_fast(scene: Scene) -> bool:
    """The hero is ``pinned``: they walk nowhere, close in on nobody and get away from nobody (powers.md, 5)."""
    return afflictions.has(participant(scene.combat, "player"), "pinned")


def called(combat: Mapping[str, Any], actor_id: str, *, subject: bool = False) -> str:
    return fighter_name(dict(combat), actor_id, subject=subject)


def _them(combat: Mapping[str, Any], actor_id: str) -> str:
    """A foe in a word: "them" for a person, "it" for a creature."""
    return "them" if _s(participant(dict(combat), actor_id).get("kind")) == "person" else "it"


# -- whom a blow gets to -------------------------------------------------------------------------------------------------
def gets_there(scene: Scene, target: str, *, ranged: bool, squares: int = 0) -> tuple[str, int]:
    """Why a blow can't get to a foe from where the hero stands, and what its cover adds to its defence: by hand, one
    within reach; a shot or an ability of so many ``squares``, one in sight and no farther than that."""
    combat, name = scene.combat, called(scene.combat, target, subject=True)
    them = _them(combat, target)
    if distance.waiting(combat, target):
        return f"{name} has found no room to come at you yet.", 0
    if not ranged and not (squares and scene.on_map) and not distance.in_reach(combat, target):
        return f"{name} is not within your reach: close in on {them}, or charge {them}.", 0
    if not scene.on_map:
        return "", 0
    aim = scene.ground.aim(combat, target)
    if aim is None or not aim.seen:
        return f"You can't see {called(combat, target)} from where you stand.", 0
    if squares and aim.squares > squares:
        return f"{name} is {aim.squares} squares off, and that reaches {squares}: get nearer first, or close in.", 0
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
    if effect and effect.power and effect.power.own:  # a power with no weapon in it goes as far as its author wrote
        return Manner(effect.power.ranged, effect.power.squares)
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
    power = effect.power if effect and effect.power and effect.power.own else None

    def gets(foe: str) -> bool:
        how = manner(scene, foe, effect, held=held)
        if power and not power.area and not touches(combat, foe, power):
            return False
        return not how.refused and not gets_there(scene, foe, ranged=how.ranged, squares=how.squares)[0]

    wanted = meant(combat, target_ref)
    if wanted:  # of several the words could mean, one the blow gets to
        return next((foe for foe in wanted if gets(foe)), wanted[0])
    afar = manner(scene, "", effect, held=held)
    far = afar.ranged or bool(afar.squares) or bool(afar.refused)
    if scene.opening and not power and (far or not distance.engaged_with(combat, "player")):
        return default_target_for_actor(combat, "player")
    foes = living_enemy_ids(combat)
    either = held.empty or held.thrown
    order = foes if far and not either else [*distance.engaged_with(combat, "player"), *foes]
    if scene.opening and power:  # the first blow gets there: only what the power can't touch is passed over
        return next((foe for foe in foes if touches(combat, foe, power)), foes[0] if foes else "")
    return next((foe for foe in order if gets(foe)), foes[0] if far and foes else "")


def touches(combat: Mapping[str, Any], foe: str, power: Power) -> bool:
    """Whether a power aimed at one foe can do anything to whoever would take it (powers.md, 4)."""
    return harm.stance(participant(dict(combat), guard_of(combat, foe) or foe), power.harm) != "untouched"


THROWN_SQUARES = kind_of("thrown").range  # how far a hand throws
NONE_IN_REACH = "No foe stands within your reach: close in on one, charge it, or use something you carry."


def shot_range(simulation: Mapping[str, Any]) -> int:
    """How many squares the weapon in hand shoots; 0 for one that names no range."""
    raw = _d(item_equipment(dict(distance.hero_weapon(simulation))).get("stats")).get("range")
    return int(raw) if isinstance(raw, int) and not isinstance(raw, bool) and raw > 1 else 0


# -- blows -----------------------------------------------------------------------------------------------------------------
def _blow(scene: Scene, target: str, *, how: Manner, price: int, cover: int = 0, sharper: int = 0, once: int = 0,
          bomb: Mapping[str, Any] | None = None, power: PowerBlow | None = None, pushes: int = 0) -> dict[str, Any]:
    """One blow of the hero's, paid for and struck, and the shot it used gone from the pack before anything else the
    fight works out. A ``bomb`` does its own damage, with no weapon, and is practice in nothing. A ``power`` here is one
    the weapon carries; ``pushes``: the squares it sends whoever it hits back (fight-tactics.md, 12)."""
    combat = scene.combat
    wielding = shots.bare(scene.simulation) if how.bare or bomb else scene.simulation
    if how.bare and not hero_turn.times(combat, "struck_empty"):
        hero_turn.count(combat, "struck_empty")
        scene.said.append(f"Your {shots.in_hand(scene.simulation, combat).name} is empty: you strike with it.")
    hero_turn.pay(combat, price)
    blow = strike(wielding, combat, scene.conditions, "player", target, cover=cover, sharper=sharper, once=once,
                  ranged=how.ranged, price=points.FULL if bomb else price, number=hero_turn.blow(combat), attack=bomb,
                  power=power)
    scene.rolls.extend(blow.pop("dice", ()))
    if not bomb:
        blow.update(fight_perks.press_on(wielding, combat, blow))
    scene.struck = True
    scene.report.update(blow)
    held = shots.in_hand(scene.simulation, combat)
    # A blow told as what it was: a shot, never a swing. A thrown weapon and a bomb are neither.
    scene.did({**blow, "shot": True} if how.ranged and not bomb and held.shoots and not held.thrown else blow)
    _sends_back(scene, [blow], pushes)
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


def _sends_back(scene: Scene, blows: Sequence[Mapping[str, Any]], squares: int, *, middle: tuple[int, int] | None = None
                ) -> None:
    """Whoever was hit goes back, and burns in what lies there; nobody does before the fight has its squares."""
    entries: list[dict[str, Any]] = []
    ground_harm.pushed(scene.simulation, scene.combat, scene.ground, "player", blows, squares, entries, middle=middle)
    for entry in entries:
        scene.did(entry)


def leaves_there(scene: Scene, effect: FightEffect, name: str, cells: Iterable[tuple[int, int]]) -> None:
    """What an ability leaves lies there, told with the rest of the turn (fight-tactics.md, 12)."""
    entries: list[dict[str, Any]] = []
    if not scene.ended:
        laying.lays(scene.simulation, scene.combat, scene.ground, "player", effect.leaves,
                    effect.power.ability_id if effect.power else name, name, cells, entries)
    for entry in entries:
        scene.did(entry)


def asks_first(scene: Scene, ours: Sequence[str]) -> str:
    """The question put to the hero before something of theirs takes their own side; "" when they have been asked."""
    if set(ours) <= set(scene.confirmed):
        return ""
    scene.catching = tuple(ours)
    return f"{standing_in_it(scene.combat, ours)}. Use it anyway?"


def under_ours(scene: Scene, cells: Iterable[tuple[int, int]]) -> tuple[str, ...]:
    """The hero's own side, themselves among them, that stands on any of the squares."""
    squares = set(cells)
    bodies = scene.ground.bodies(scene.combat) if squares else {}
    return tuple(one for one in distance.for_the_hero(scene.combat) if not squares.isdisjoint(bodies.get(one, ())))


def settles(scene: Scene) -> None:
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
    named = weakness_told(used, weakness or tag)
    if not blow["hit"]:  # what the player tried is told, so that the narrator can tell it too
        scene.said.append(f"You try for its weakness, {named}, and it comes to nothing.")
        return
    scene.report["weakness_struck"] = tag  # learned, whether or not it fell (13b)
    struck = participant(combat, target)
    if int(struck.get("hp") or 0) <= 0:
        scene.said.append(f"You use its weakness as you strike: {named}.")
        return
    effect = _s(used.get("effect")) or "stun"
    if effect == "morale" and not struck.get("boss"):
        struck["status"] = "fled"  # its nerve breaks: it flees the field
    elif not lost_turns.reel(combat, target) and effect == "stun":
        effect = "held"  # it lost a turn to it and has taken none since: not again (Q-638)
    combat.setdefault("combat_log", []).append({"kind": "weakness", "round": int(combat.get("round") or 1),
                                                "actor_id": "player", "target_id": target, "weakness": tag,
                                                "effect": effect})
    scene.report["weakness"] = {"name": _s(struck.get("name")), "effect": effect, "weakness": named}


def _standing(scene: Scene, target: str) -> bool:
    return distance.in_the_fight(participant(scene.combat, target))


def attack(scene: Scene, target_ref: str, *, weakness: str = "", keep: bool = False, blows: int = 0) -> str:
    """A blow or a shot with what is in hand; ``keep``: as many as the points pay for, each as if asked for alone,
    until the foe falls, flees, can't be reached any more or (a boss) enters a new phase (Q-665), and no more than
    ``blows`` when the hero said how many."""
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
    struck = 0
    while True:
        phase = participant(combat, target).get("phase")
        used, once = _weakness(scene, target, weakness)
        blow = _blow(scene, target, how=how, price=price, cover=cover, once=once)
        if used:
            _weakened(scene, target, used, weakness, blow)
        settles(scene)
        struck += 1
        if (not keep or struck == blows or scene.ended or not _standing(scene, target) or hero_turn.left(combat) < price
                or participant(combat, target).get("phase") != phase
                or manner(scene, target) != how  # the last shot is gone, or the weapon wants reloading
                or gets_there(scene, target, ranged=how.ranged, squares=how.squares)[0]):
            break
        weakness = ""  # asked for once
    scene.report["reason"] = scene.report.get("reason") or (
        "combat_defeat_resolved" if blow["defeated"] else "combat_attack_resolved")
    return ""


def mendable(ground: Any, combat: Mapping[str, Any], ward: str, effect: FightEffect) -> str:
    """Why an ability that mends doesn't get to one of the hero's side on the map (fight-tactics.md, 8): ``far``,
    ``unseen``, ``guard`` for one who takes no mending, or "" when it does."""
    if ward != "player" and participant(dict(combat), ward).get("side") != "party":
        return "guard"
    return str(ground.in_range(combat, "player", ward, effect.mends_to))


def ability(scene: Scene, target_ref: str, effect: FightEffect, *, name: str, price: int,
            to: tuple[int, int] | None = None) -> str:
    """One of the hero's abilities: one that strikes a turn, and each once (action-points.md, 3). A power aimed at a foe
    is that one, whether or not it does harm (powers.md, 4); ``to``: the square a burst is centred on."""
    combat = scene.combat
    if effect.power and afflictions.has(participant(combat, "player"), "silenced"):
        return SILENCED
    plain = bool(effect.power and effect.power.plain)  # like a weapon's blow: not the turn's one ability that strikes
    if (effect.strikes or effect.aimed) and not plain and hero_turn.times(combat, "striking_ability"):
        return "One ability that strikes is all a turn holds: strike, or use another kind."
    if effect.aimed and effect.power and effect.power.own:
        return _own_power(scene, target_ref, effect, effect.power, name=name, price=price, to=to)
    mended = ally_named(combat, target_ref, beside=True) if effect.heal or effect.clears else ""
    if (effect.heal and target_ref not in {"", "player"} and not mended and not effect.strikes and not effect.aimed
            and not effect.hinder and not meant(combat, target_ref)):
        # Meant for someone it can't mend: never spent on the hero instead. A foe is only the one a fight's card names
        # with every ability, so the hero mends.
        return f"{name} mends only you and those who fight beside you."
    target = target_for(scene, "" if mended else target_ref, effect)
    how = manner(scene, target, effect) if effect.strikes else Manner()
    if hero_turn.times(combat, f"ability:{name}") >= max(1, effect.a_turn):
        return f"You have used {name} already this turn."
    refusal, cover = how.refused, 0
    if effect.strikes and not scene.opening and not refusal:
        refusal, cover = (gets_there(scene, target, ranged=how.ranged, squares=how.squares) if target
                          else (NONE_IN_REACH, 0))
    if mended and not refusal and scene.on_map:  # fight-tactics.md, 8
        refusal = {"far": f"{called(combat, mended, subject=True)} is too far away for {name}.",
                   "unseen": f"You can't see {called(combat, mended)} from here."}.get(
            mendable(scene.ground, combat, mended, effect), "")
    refusal = refusal or hero_turn.refusal(combat, price)
    lies = frozenset() if refusal else _lies_with_it(scene, effect, target, to)
    refusal = refusal or asks_first(scene, under_ours(scene, lies))
    if refusal:
        return refusal
    begun(scene, effect, name, mended=mended)
    if effect.hinder and target and not effect.aimed:  # an adopted tree's own rule: it needs no hit
        _hindered(scene, target, effect)
    if effect.strikes and target:
        hero_turn.count(combat, "striking_ability")
        if effect.power:  # the weapon's blow, and what the power adds to it
            taker = guard_of(combat, target) or target
            used, weak = _kind_weakness(scene, taker, effect.power)
            blow = _blow(scene, target, how=how, price=price, cover=cover, sharper=effect.accuracy_bonus,
                         power=PowerBlow(effect.power, weakness=weak), pushes=effect.pushes)
            _landed(scene, taker, effect, blow, used)
            _turned(scene, effect.power, blow)
        else:
            _blow(scene, target, how=how, price=price, cover=cover, sharper=effect.accuracy_bonus, once=effect.damage_bonus,
                  pushes=effect.pushes)
    else:
        hero_turn.pay(combat, price)
    scene.report["reason"] = "combat_ability"
    scene.report["aimed_at"] = target
    settles(scene)
    leaves_there(scene, effect, name, lies)
    return ""


def _lies_with_it(scene: Scene, effect: FightEffect, target: str, to: tuple[int, int] | None) -> frozenset[tuple[int, int]]:
    """Where the fire lies of an ability that does something else as well: under the one it strikes. One that strikes
    nobody leaves it on the square ``to``, or under the foe it was meant for, in range and sight; else it leaves none."""
    power, ground = effect.power, scene.ground
    if effect.leaves is None or power is None or not scene.on_map:
        return frozenset()
    if not effect.strikes:
        if to is not None:
            return laying.squares_on(scene.combat, ground, "player", effect.leaves, "", to=to) if ground.reaches(to, power.squares) else frozenset()
        if not target or gets_there(scene, target, ranged=power.ranged, squares=power.squares)[0]:
            return frozenset()
    return laying.squares_on(scene.combat, ground, "player", effect.leaves, target)


def begun(scene: Scene, effect: FightEffect, name: str, *, mended: str = "") -> None:
    """An ability let off: counted, logged, and what it does for the hero, or the companion ``mended``, done
    (powers.md, 6)."""
    combat = scene.combat
    hero_turn.count(combat, f"ability:{name}")
    scene.report.update(ability=name, opening=scene.opening)
    combat.setdefault("combat_log", []).append({"kind": "ability", "round": int(combat.get("round") or 1),
                                                "actor_id": "player", "ability": name})
    if effect.heal:
        row = participant(combat, mended or "player")
        before = int(row.get("hp") or 0)
        row["hp"] = min(int(row.get("max_hp") or before), before + effect.heal)
        scene.report["healed"] = int(row["hp"]) - before
    if effect.clears:
        scene.report["cleared"] = afflictions.end(combat, mended or "player", effect.clears)
    if mended:
        scene.report["mended_id"] = mended


def _hindered(scene: Scene, target: str, effect: FightEffect) -> None:
    participant(scene.combat, target)["hindered"] = {"accuracy": effect.hinder, "turns": effect.hinder_turns}
    scene.report.setdefault("hindered_id", target)
    scene.report.setdefault("hindered_ids", []).append(target)


def _landed(scene: Scene, target: str, effect: FightEffect, blow: Mapping[str, Any], used: dict[str, Any] | None) -> None:
    """What a power leaves on whoever it hit (powers.md, 4): nothing on a miss, and nothing on what it can't touch."""
    if used:
        _weakened(scene, target, used, "", blow)
    if effect.hinder and blow["hit"] and not blow.get("harm_untouched") and _standing(scene, target):
        _hindered(scene, target, effect)


def _turned(scene: Scene, power: Power, blow: Mapping[str, Any], *, low: int = 0, high: int = 0, price: int = 0) -> None:
    """What the hero's power does to them when it turns (powers.md, 9), told with the rest, with its own die."""
    row = risk.backlash(scene.simulation, scene.combat, "player", power, blow, low=low, high=high, price=price)
    if row is None:
        return
    scene.did(row)
    if row.get("drained"):  # its price once more, taken by whoever keeps the pools (session/turn/fighting)
        scene.report["drained_again"] = True
    elif "rolled" in row:
        scene.rolls.append(die(f"{power.name} turns on you", int(row["rolled"]), low=low, high=max(low, high)))


def _kind_weakness(scene: Scene, target: str, power: Power) -> tuple[dict[str, Any] | None, int]:
    """The weakness to its kind of harm a power sets off in the one it is aimed at, and what that adds: the turn's one
    try, blows and powers together."""
    row = harm.weakness_row(participant(scene.combat, target), power.harm)
    if not row or hero_turn.times(scene.combat, "weakness"):
        return None, 0
    hero_turn.count(scene.combat, "weakness")
    return row, WEAKNESS if row["effect"] == "damage" else 0


def _own_power(scene: Scene, target_ref: str, effect: FightEffect, power: Power, *, name: str, price: int,
               to: tuple[int, int] | None) -> str:
    """A power with no weapon in it, let off at a foe or over an area: refused before anything is spent, then paid for
    once, and rolled for each it catches by itself (powers.md, 4)."""
    combat = scene.combat
    if hero_turn.times(combat, f"ability:{name}") >= max(1, effect.a_turn):
        return f"You have used {name} already this turn."
    if power.shape != "burst":
        to = None  # only a burst is put on a square: what another leaves lies under whoever it strikes
    aim = aimed(scene, target_ref, effect, to=to)
    refusal = aim.refused or hero_turn.refusal(combat, price)
    if refusal:
        return refusal
    lies = laying.squares_on(combat, scene.ground if scene.on_map else None, "player", effect.leaves, aim.struck[0], to=to)
    ours = tuple(dict.fromkeys((*aim.ours, *under_ours(scene, lies))))  # who of their own stands in it (fight-tactics.md, 11)
    asked = asks_first(scene, ours)
    if asked:
        return asked
    hero_turn.pay(combat, price)
    if not power.plain:
        hero_turn.count(combat, "striking_ability")
    begun(scene, effect, name)
    low, high, adds = power_dice(scene.simulation, power.rolls_with)
    terms = power_terms(scene.simulation, power.rolls_with,
                        held_abilities.blow_help(scene.simulation, combat, ranged=power.ranged))
    used, weak = _kind_weakness(scene, aim.aimed, power) if aim.aimed else (None, 0)
    seen_first = ("saw_first",) if combat.get("party_saw_first") else ()  # one attack, however many it catches
    first: dict[str, Any] = {}
    blows: list[dict[str, Any]] = []
    for foe in aim.struck:
        whole = foe == aim.aimed
        blow = strike(scene.simulation, combat, scene.conditions, "player", foe, kind="power",
                      causes=seen_first if first else (), cover=aim.cover.get(foe, 0), sharper=effect.accuracy_bonus,
                      ranged=power.ranged, price=price, number=hero_turn.blow(combat),
                      power=PowerBlow(power, low, high, adds, terms, weakness=weak if whole else 0, aside=not whole))
        scene.rolls.extend(blow.pop("dice", ()))
        scene.did(blow)
        blows.append(blow)
        _landed(scene, foe, effect, blow, used if whole else None)
        if not first:
            _turned(scene, power, blow, low=low + adds, high=high + adds, price=price)
        first = first or blow
        if power.plain and blow["hit"]:
            hero_turn.landed(combat, power.rolls_with)
    _sends_back(scene, blows, effect.pushes, middle=aim.middle)
    scene.struck = True
    scene.report.update(first)
    scene.report["reason"] = "combat_ability"
    scene.report["aimed_at"] = aim.struck[0]
    settles(scene)
    leaves_there(scene, effect, name, lies)
    return ""


def standing_in_it(combat: Mapping[str, Any], ours: Sequence[str]) -> str:
    """Who of the hero's own side stands in the squares an area would take."""
    names = [called(combat, one) for one in ours]
    said = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return f"{said[:1].upper()}{said[1:]} {'is' if len(names) == 1 and ours[0] != 'player' else 'are'} standing in it"


def aimed(scene: Scene, target_ref: str, effect: FightEffect, *, to: tuple[int, int] | None = None) -> areas.Caught:
    """Whom a power with no weapon in it would strike from where the hero stands, or why it can't be let off: the choice
    shows it before anything is spent."""
    combat, power = scene.combat, effect.power
    if power is None:
        return areas.Caught(refused="That is no power.")
    ground = scene.ground if scene.on_map else None
    if power.shape == "burst" and to is not None and ground is not None:
        if not scene.opening and not ground.reaches(to, power.squares):
            return areas.Caught(refused="You can't see that square from here, or it lies too far off.")
        return areas.caught(combat, ground, power, "", to=to)
    target = target_for(scene, target_ref, effect)
    if not target:
        return areas.Caught(refused=NONE_IN_REACH)
    refusal, cover = ("", 0) if scene.opening else gets_there(scene, target, ranged=power.ranged, squares=power.squares)
    if refusal:
        return areas.Caught(refused=refusal)
    if power.area:
        return areas.caught(combat, ground, power, target, opening=scene.opening)
    taker = guard_of(combat, target) or target  # who takes a blow aimed at the one they guard is settled first
    if harm.stance(participant(combat, taker), power.harm) == "untouched":
        return areas.Caught(refused=harm.untouched_words(participant(combat, taker), power.harm, called(combat, taker)))
    return areas.Caught(taker, cover={taker: cover})


def throw(scene: Scene, target_ref: str, does: Mapping[str, int], *, name: str, price: int,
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
        key: int(does.get(key) or 1) for key in ("damage_min", "damage_max")})
    settles(scene)
    scene.report["reason"] = scene.report.get("reason") or (
        "combat_defeat_resolved" if blow["defeated"] else "combat_attack_resolved")
    return ""


def none_left(scene: Scene, target_ref: str) -> bool:
    """Whether the points left pay for no other blow at a foe, nor for what has to come before one: an empty weapon
    loaded, or a way to a foe out of reach. Whoever keeps fighting then has ended their turn (Q-1083)."""
    combat, left, target = scene.combat, hero_turn.left(scene.combat), target_for(scene, target_ref)
    held = shots.in_hand(scene.simulation, combat)
    how = manner(scene, target, held=held) if target else Manner()
    if how.refused:
        return left < (blow_price(scene.simulation) if shots.can_reload(held) else shots.reload_price(scene.simulation, held))
    if target and not gets_there(scene, target, ranged=how.ranged, squares=how.squares)[0]:
        return left < how.price(scene.simulation)
    if scene.on_map:
        return left < blow_price(scene.simulation) and len(scene.ground.heros_ways(combat, most=left)) < 2
    return left < (blow_price(scene.simulation) if held_fast(scene) else points.CLOSE_IN)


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
    and that is asked first; ``clear``: none does. A hero brought down falls on the last square before they left, or on
    the burning one that did it (fight-tactics.md, 12)."""
    combat, path = scene.combat, tuple(path)
    leaves = [()] * (len(path) - 1) if clear else scene.ground.leaves(combat, path)
    strikers = tuple(dict.fromkeys(foe for left in leaves for foe in left if distance.can_react(combat, foe)))
    if strikers and not set(strikers) <= set(scene.confirmed):
        scene.asks = strikers
        names = [called(combat, foe) for foe in strikers]
        who = " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
        return f"{who[:1].upper()}{who[1:]} will strike as you go. Go anyway?"
    burns: list[dict[str, Any]] = []
    for step, left in enumerate(leaves, start=1):
        for foe in left:
            for blow in strikes_early(scene.simulation, combat, scene.conditions, foe):
                scene.did(blow)
        if _down(scene):
            path = path[:step]
            break
        if ground_harm.burn(scene.simulation, combat, scene.ground, "player", burns, at=(path[step],)):
            scene.did(burns[-1])
            if _down(scene):
                path = path[:step + 1]
                break
    scene.ground = scene.ground.moved(path)
    scene.read()
    for entry in nerve.tested(combat) if strikers or burns else ():
        scene.did(entry)
    scene.ended = settle(combat)
    return ""


def _down(scene: Scene) -> bool:
    """Whether the hero was brought down on the way: what they set out to do is over, and the blow's line says why."""
    return not distance.in_the_fight(participant(scene.combat, "player"))


def step(scene: Scene, to: tuple[int, int] | None) -> str:
    """A walk over the hero's map, a point for each square and two onto difficult ground, less what a perk makes free."""
    if not scene.on_map or to is None:
        return "There is no room to fight this out on the map: say what you do."
    if held_fast(scene):
        return PINNED
    way = scene.ground.way_to(scene.combat, to)
    if way is None:
        there = next((actor for actor, cell in scene.ground.standing(scene.combat).items() if cell == to), None)
        return f"{participant(scene.combat, there).get('name') or 'Somebody'} stands there." if there else "There is no way there."
    price = fight_perks.step_price(scene.simulation, scene.combat, way.cost)
    refusal = hero_turn.refusal(scene.combat, price) or _walks(scene, way.path)
    if refusal:
        return refusal
    fight_perks.pay_steps(scene.simulation, scene.combat, way.cost)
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


def _walkable(scene: Scene) -> int:
    """How many points of ordinary movement the hero can still go: what is left, and what a perk makes free."""
    return hero_turn.left(scene.combat) + fight_perks.free_steps(scene.simulation, scene.combat)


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
        return f"You can reach {called(combat, target)} from here: strike {_them(combat, target)}."
    if held_fast(scene):
        return PINNED
    if not scene.on_map:
        refusal = hero_turn.refusal(combat, fight_perks.step_price(scene.simulation, combat, points.CLOSE_IN))
        if refusal:
            return refusal
        fight_perks.pay_steps(scene.simulation, combat, points.CLOSE_IN)
        scene.did(distance.engage(combat, "player", target))
    else:
        way = scene.ground.approach(combat, target, reach=_reach(scene))
        if way is None:
            return f"There is no way to {called(combat, target)}."
        part = scene.ground.as_far_as(combat, way, _walkable(scene))
        if len(part.path) < 2:
            return hero_turn.refusal(combat, fight_perks.step_price(scene.simulation, combat, way.cost)) or "You can't get any nearer this turn."
        refusal = _walks(scene, part.path)
        if refusal:
            return refusal
        fight_perks.pay_steps(scene.simulation, combat, part.cost)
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
    if held_fast(scene):
        return PINNED
    if hero_turn.acted(combat):
        return WHOLE_TURN
    if scene.on_map:
        way = scene.ground.approach(combat, target, reach=_reach(scene))
        if way is None:
            return f"There is no way to {called(combat, target)}."
        if way.cost > points.CHARGE_SQUARES:
            return f"{called(combat, target, subject=True)} is too far off to charge: close in on {_them(combat, target)} first."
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
            settles(scene)
            if scene.ended or not _standing(scene, target):
                break
    hero_turn.pay_whole(combat)
    scene.over = True
    return ""


def get_clear(scene: Scene, *, to: tuple[int, int] | None = None, party: bool = False) -> str:
    """Out of every foe's reach, unstruck, for the whole turn (edge-reactions-and-sustain.md, 3.4): the hero alone, or
    with the ``party``, whose companions are struck as they part. In text the party falls back together, and each foe
    beside one strikes as they go (combat.md, part 3). Whoever a coming power named is clear of it so."""
    combat = scene.combat
    together = party or not scene.on_map
    near = [foe for foe in living_enemy_ids(combat) if "player" in distance.in_hand(combat, foe)]  # whose reach the hero is in
    # With a power coming they may fall back with nobody beside them, to be clear of it (powers.md, 7).
    if not (distance.parted(combat) or foe_powers.any_prepared(combat)) if together else not near:
        return ("No foe stands beside any of you: there is nothing to fall back from." if together
                else "No foe stands beside you: there is nothing to step clear of.")
    if held_fast(scene) and (scene.on_map or not party):  # in text the party falls back together, and takes them along
        return PINNED
    if hero_turn.acted(combat):
        return WHOLE_TURN
    if scene.on_map:
        if near:
            way = scene.ground.clear(combat, hero_turn.left(combat) - points.STEP_CLEAR, to=to)
            if way is None:
                return "You can't get clear of them this turn."
            _walks(scene, way.path, clear=True)
            scene.did(distance.walked(combat, scene.ground.walked, clear=True))
        if party:
            _party_goes(scene)
            scene.did(distance.fall_back(combat))
            foe_powers.fell_back(combat)
            scene.read()
    else:
        for foe, member in distance.parted(combat):
            if int(participant(combat, member).get("hp") or 0) > 0:
                _parting(scene, foe, member)
        scene.did(distance.fall_back(combat))
        foe_powers.fell_back(combat)
    scene.report["reason"] = "combat_fell_back" if together else "combat_stepped_clear"
    settles(scene)
    hero_turn.pay_whole(combat)
    scene.over = True
    return ""


def _party_goes(scene: Scene) -> None:
    """The hero's companions fall back with them over the map (fight-tactics.md, 8): each as far from the foes as a turn
    takes them, struck by whoever they leave, and that is their turn. Who can't go stays, and has it."""
    combat = scene.combat
    blows: list[dict[str, Any]] = []
    for member in living_party_ids(combat):
        row = participant(combat, member)
        if member == "player" or distance.waiting(combat, member) or afflictions.has(row, "pinned"):
            continue
        most = points.foes(row, least=blow_price(scene.simulation, member))
        way = scene.ground.far_from_foes(combat, member, most, unstruck=False)
        if way is None:
            continue
        path = goes(scene.simulation, combat, scene.conditions, scene.ground, member, way.path, blows)
        row["walked_back"] = True
        if len(path) > 1:
            blows.append(distance.walked(combat, path, actor=member, how="back"))
    for blow in blows:
        scene.did(blow)


def goes_beside(scene: Scene, ward: str) -> str:
    """The hero walks to a square beside one of the party, to stand guard over them (fight-tactics.md, 7); why they
    can't, before anything is paid, or ""."""
    combat = scene.combat
    if distance.waiting(combat, ward):
        return f"There is no room yet for {called(combat, ward)}, nor for you beside them."
    if scene.ground.beside((scene.ground.hero,), scene.ground.body(combat, ward)):
        return ""
    if held_fast(scene):
        return PINNED
    way = scene.ground.to_side(combat, "player", ward, most=_walkable(scene))
    if way is None:
        return f"You can't get to {called(combat, ward)} this turn."
    refusal = _walks(scene, way.path)
    if refusal:
        return refusal
    if len(scene.ground.walked) > 1:
        scene.did(distance.walked(combat, scene.ground.walked))
    return ""


def _parting(scene: Scene, foe: str, member: str) -> None:
    blow = strike(scene.simulation, scene.combat, scene.conditions, foe, member, kind="parting_blow",
                  causes=("parting_blow",))
    scene.did({**blow, "parting_blow": True})
    scene.report.setdefault("parting_blows", []).append({**blow, "parting_blow": True})


def could_still(scene: Scene, costs: Sequence[int]) -> bool:
    """Whether the hero can afford anything that could be done now (action-points.md, 4): a blow at a foe they can get
    at, a way to one, what else they have (``costs``: abilities, things to use, another weapon), or a free square."""
    combat, left, walks = scene.combat, hero_turn.left(scene.combat), _walkable(scene)
    if left <= 0:
        return walks > 0 and scene.on_map and len(scene.ground.heros_ways(combat, most=walks)) > 1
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
        return len(scene.ground.heros_ways(combat, most=walks)) > 1
    return points.CLOSE_IN <= walks and not held_fast(scene) and any(not distance.in_reach(combat, foe) for foe in foes)


__all__ = ["Manner", "NONE_IN_REACH", "PINNED", "SILENCED", "Scene", "THROWN_SQUARES", "WHOLE_TURN", "ability",
           "ally_named", "attack", "called", "charge", "close_in", "could_still", "get_clear", "gets_there", "held_fast", "manner", "meant", "none_left", "reload", "shoots", "shot_range",
           "step", "target_for", "throw"]
