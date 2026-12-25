"""What a turn of action points is worth (docs/rpg/design/action-points.md, 10): the tables its gates are read from.

``rpg_fight_players`` plays habits in text fights; here the same rule is played with what action points bring: weapons of
every price, heroes of every number of points, strength against dexterity, two once-a-turn things in one turn, and, over a
drawn map, walking away, stepping clear, charging and shooting on the move. Everything is seeded, and nothing touches a
database.

    python scripts/rpg_points_sim.py [seeds] [table ...]      # tables: prices points build abilities drugs held stamina hindrance bombs potions loading map ring order
"""
from __future__ import annotations

import itertools
import statistics
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rpg_fight_players import ARROWS  # noqa: E402
from rpg_party_balance import KEEP_STRIKING, MATCHED, campaign, foes  # noqa: E402

from app.apps.rpg.foundation.state import reduce  # noqa: E402
from app.apps.rpg.foundation.state.changes import EffectGained, HpChanged  # noqa: E402
from app.apps.rpg.rules import ability_use  # noqa: E402
from app.apps.rpg.rules.ability_use import FightEffect  # noqa: E402
from app.apps.rpg.rules.combat import hero_turn, quickened, shots
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fight import FightTurn  # noqa: E402
from tests.support.rpg_fights import fight  # noqa: E402
from app.apps.rpg.rules.interactions import ammunition, gear_uses  # noqa: E402
from tests.support.rpg_grid import GridFight  # noqa: E402

MOST_ROUNDS = 60
FOE = "creature:sim"
SHARP_BLOW = FightEffect(strikes=True, damage_bonus=2, accuracy_bonus=2, heal=0, hinder=0, hinder_turns=0)
STUNNED_BY_FIRE = [{"trigger_tag": "fire", "condition": "stunned", "effect": "stun"}]
Row = dict[str, Any]


def weapon(price: int, *, shoots: bool = False, damage: tuple[int, int] = (2, 8)) -> Row:
    """A weapon of any price: a sword's numbers, or a bow's."""
    stats = {"damage_min": damage[0], "damage_max": damage[1], **({"range": 8} if shoots else {})}
    kind = "bow" if shoots else "blade"
    return {"item_id": "item:sim", "name": "Bow" if shoots else "Sword", "qty": 1, "tags": ["ranged"] if shoots else [],
            "equipment": {"slot": "main_hand", "stats": stats},
            "gear": {"definition_id": "def:sim", "kind": kind, "slot": "main_hand", "points": price,
                     "handling": ["two_handed", "ranged"] if shoots else [],
                     "table": [{"from": 1, "to": 20, "stats": stats}]}}


def document(level: int, foe: Mapping[str, Any], held: Row, *, members: int = 0, stats: Mapping[str, int] | None = None,
             hp: int = 0) -> Row:
    """The hero of ``level`` on the road with ``held`` in hand, and ``foe`` as the one creature there is."""
    made = campaign(level, members, grown=True)
    simulation = made["simulation_state"]
    player = simulation["player_state"]
    player["inventory_state"]["items"] = [deepcopy(held), *player["inventory_state"]["items"][1:],
                                          *([deepcopy(ARROWS)] if "ranged" in held.get("tags", ()) else [])]
    player["inventory_state"]["equipment"]["main_hand"] = held["item_id"]
    player["stats"].update(stats or {})
    if hp:
        player["hp"] = hp
        player["resources"]["hp"] = {"current": hp, "max": hp}
    simulation["campaign_mechanics"]["creatures"] = {FOE: {**deepcopy(dict(foe)), "definition_id": FOE, "name": "Foe"}}
    return made


def foe_like(key: str, **changed: Any) -> Row:
    return {**foes()[key], **changed}


def three_blows(foe: Mapping[str, Any], blows: int = 3) -> Row:
    """The same foe with its one blow's damage in ``blows`` of them."""
    most = points.FOE_MOST if 3 * blows > points.FOE_MOST else max(points.BASE, 3 * blows)
    return {**foe, "points": most, "attacks": [{"name": "Claw", "points": most // blows,
                                                "damage_min": max(1, round(int(foe.get("damage_min") or 1) / blows)),
                                                "damage_max": max(1, round(int(foe.get("damage_max") or 2) / blows))}]}


@contextmanager
def hero_of(most: int) -> Iterator[None]:
    """A hero of exactly so many points, whatever their dexterity: what a point is worth, apart from what else
    dexterity gives."""
    was = hero_turn.parts
    if most:
        hero_turn.parts = lambda *_: [("base", most)]  # type: ignore[assignment]
    try:
        yield
    finally:
        hero_turn.parts = was


# -- text fights ---------------------------------------------------------------------------------------------------------
Plays = Callable[[Mapping[str, Any], int], Sequence[Row]]


def _unloaded(made: Row) -> bool:
    simulation = made["simulation_state"]
    return shots.in_hand(simulation, simulation.get("combat_state")).unloaded


RELOADING = ({"action": "reload"}, {"action": "keep_striking"}) * 3


def text_fight(made: Row, seed: int, plays: Plays = lambda _combat, _turn: (), *, reloads: list[int] | None = None) -> Row:
    """One fight to its end: each turn the commands a habit gives, then blows while the points last; ``reloads``: an
    empty weapon is loaded again, and counted there."""
    last: FightTurn | None = None
    for count in range(MOST_ROUNDS):
        combat = made["simulation_state"].get("combat_state") or {}
        for number, command in enumerate((*plays(combat, count), *(RELOADING if reloads is not None else ()), *KEEP_STRIKING)):
            command = dict(command)
            if command["action"] == "reload" and not _unloaded(made):
                continue
            spent = command.pop("spent", ())  # what it used up or began before the fight's part of it, as the session does
            before, made = made, reduce(made, spent)[0] if spent else made
            turn = fight(made["simulation_state"], target_ref=FOE, turn_key=f"{seed}:{count}:{number}", **command)
            assert turn is not None
            if turn.refused:
                made = before
                continue
            made, _ = reduce(made, turn.changes)
            last = turn
            if reloads is not None and command["action"] == "reload":
                reloads[0] += 1
            if not turn.open:
                break
        if last is not None and last.ended:
            break
    return _account(made, last.ended if last else "")


def _account(made: Row, ended: str) -> Row:
    combat = made["simulation_state"]["combat_state"]
    rows, log = combat["participants"], combat.get("combat_log") or []
    hero, rounds = rows["player"], max(1, int(combat.get("round") or 1))
    foe_ids = {key for key, row in rows.items() if row.get("side") == "enemy"}
    dealt = sum(int(entry.get("damage_applied") or 0) for entry in log if entry.get("actor_id") == "player" and entry.get("hit"))
    taken = sum(int(entry.get("damage_applied") or 0) for entry in log if entry.get("target_id") == "player" and entry.get("hit"))
    return {"won": ended in {"victory", "foe_fled"}, "rounds": rounds, "dealt": dealt / rounds, "taken": taken / rounds,
            "left": max(0, int(hero.get("hp") or 0)) / max(1, int(hero.get("max_hp") or 1)) if ended != "defeat" else 0.0,
            "lost": taken / max(1, int(hero.get("max_hp") or 1)),
            "foe_blows": sum(1 for entry in log if entry.get("actor_id") in foe_ids and "hit" in entry),
            "lost_turns": sum(1 for entry in log if entry.get("kind") == "lost_turn")}


def summary(runs: Sequence[Row]) -> Row:
    out = {key: round(sum(run[key] for run in runs) / len(runs), 3) for key in ("won", "left", "lost", "dealt", "taken",
                                                                                "foe_blows", "lost_turns")}
    return {**out, "rounds": statistics.median(run["rounds"] for run in runs), "n": len(runs)}


def _matched(seeds: int) -> list[tuple[str, int, int]]:
    return [(key, level, seed) for key, level in MATCHED for seed in range(seeds)]


def price_row(asked: tuple[int, int, int, int]) -> Row:
    """A weapon of ``price`` in the hand of a hero of ``most`` points, against armour added to the foe's own."""
    price, most, armour, seeds = asked
    with hero_of(most):
        runs = [text_fight(document(level, foe_like(key, armor=armour), weapon(price)), seed) for key, level, seed in _matched(seeds)]
    return {"price": price, "points": most, "armour": armour, **summary(runs)}


def build_row(asked: tuple[str, int, bool, int]) -> Row:
    """A strong hero or a quick one, with a weapon of each price."""
    build, price, shoots, seeds = asked
    stats = {"strong": {"strength": 16, "dexterity": 10}, "middling": {"strength": 13, "dexterity": 13},
             "quick": {"strength": 10, "dexterity": 16}}[build]
    runs = [text_fight(document(level, foe_like(key), weapon(price, shoots=shoots), stats=stats), seed)
            for key, level, seed in _matched(seeds)]
    return {"build": build, "price": price, "shoots": shoots, **summary(runs)}


ABILITY = {"action": "ability", "ability": SHARP_BLOW, "ability_name": "Sharp Blow", "cost": 4}
WEAKNESS = {"action": "attack", "weakness": "fire"}
HELP = {"action": "ability", "ability": FightEffect(strikes=False, damage_bonus=0, accuracy_bonus=0, heal=6, hinder=0, hinder_turns=0),
        "ability_name": "Second Wind", "cost": 4}
HINDER = {"action": "ability", "ability": FightEffect(strikes=False, damage_bonus=0, accuracy_bonus=0, heal=0, hinder=2, hinder_turns=2),
          "ability_name": "Snare", "cost": 4}
TURNS: dict[str, Plays] = {
    "blows alone": lambda _combat, _turn: (),
    "ability, then blows": lambda _combat, turn: (ABILITY,) if turn % 3 == 0 else (),
    "weakness, then blows": lambda _combat, _turn: (WEAKNESS,),
    "ability and weakness": lambda _combat, turn: (ABILITY, WEAKNESS) if turn % 3 == 0 else (WEAKNESS,),
    "ability and weakness by turns": lambda _combat, turn: (ABILITY,) if turn % 3 == 0 else (WEAKNESS,),
    "heal, then blows": lambda _combat, turn: (HELP,) if turn % 3 == 2 else (),
    "hinder, then blows": lambda _combat, turn: (HINDER,) if turn % 3 == 0 else (),
    "heal and hinder": lambda _combat, turn: (HELP, HINDER) if turn % 3 == 0 else (),
}


def ability_row(asked: tuple[str, int, int]) -> Row:
    habit, price, seeds = asked
    runs = [text_fight(document(level, foe_like(key, vulnerabilities=STUNNED_BY_FIRE), weapon(price)), seed, TURNS[habit])
            for key, level, seed in _matched(seeds)]
    return {"habit": habit, "price": price, **summary(runs)}


def _op(check: str, amount: int, turns: int = 2) -> Row:
    return {"op": "modify_next_check", "check": check, "amount": amount, "duration_turns": turns}


def _health(amount: int, target: str = "target", pool: str = "hp") -> Row:
    return {"op": "resource_delta", "target": target, "resource": pool, "amount": amount}


def _ability(name: str, cost: int, cooldown: int, price: int, *ops: Row) -> Row:
    return {"ability_id": name, "name": name, "resource_cost": {"stamina": cost} if cost else {}, "cooldown_turns": cooldown,
            "points": price, "effect_ops": list(ops)}


# As the bundled worlds write them (edge-abilities-inventory.md), all paid from stamina here.
HELD = {
    "War Cry": _ability("War Cry", 16, 4, 4, _op("enemy_attack", -3), _op("melee_attack", 2)),
    "Gatebearer": _ability("Gatebearer", 28, 6, 5, _health(-32), _op("melee_attack", 3)),
    "Know Their Weakness": _ability("Know Their Weakness", 12, 3, 4, _op("attack", 3)),
    "Adrenal Surge": _ability("Adrenal Surge", 18, 5, 4, _health(18, "self"), _op("melee_attack", 3)),
}
POWER_STRIKE = _ability("Power Strike", 10, 1, 4, _health(-12))
MAKE_CAMP = _ability("Make Camp", 0, 4, 4, _health(12, "self", "stamina"))


def ability_fight(made: Row, seed: int, known: Sequence[Row], *, wants: Callable[[Row, Row], bool] = lambda _made, _row: True,
                  aim: Callable[[Mapping[str, Any], int], str] = lambda _combat, _turn: FOE) -> Row:
    """One fight by the abilities' own rules: each turn every ability that is ready, paid for and wanted is used, in the
    order given, and the points left go into blows. What was spent and given back is counted."""
    made = deepcopy(made)
    made["state"].update(ability_tree={"abilities": list(known)}, ability_state={"unlocked": [row["ability_id"] for row in known]})
    last: FightTurn | None = None
    spent, given, used = 0, 0, 0
    for count in range(MOST_ROUNDS):
        made["state"]["played_turns"] = 10 + count
        combat = made["simulation_state"].get("combat_state") or {}
        for number, (ability, asked) in enumerate([*((row, {}) for row in known), *((None, dict(row)) for row in KEEP_STRIKING)]):
            after, gives = made, None
            if ability is not None:
                if (ability_use.not_ready(made, ability) or ability_use.waits_for_peace(ability) or not wants(made, ability)):
                    continue
                cost = ability_use.spend(made, ability)
                after, _ = reduce(made, cost)
                gives = ability_use.restored(after, ability)
                after = reduce(after, [gives])[0] if gives else after
                asked = {"action": "ability", "ability": ability_use.in_fight(ability), "ability_name": ability["name"],
                         "cost": ability_use.price(ability, 4)}
            turn = fight(after["simulation_state"], target_ref=aim(combat, count), turn_key=f"{seed}:{count}:{number}", **asked)
            assert turn is not None
            if turn.refused:
                continue
            if ability is not None:
                used += 1
                spent += ability_use.costs(ability, made).get("stamina", 0)
                given += gives.stamina if gives else 0
            made, _ = reduce(after, turn.changes)
            last = turn
            if not turn.open:
                break
        if last is not None and last.ended:
            break
    return {**_account(made, last.ended if last else ""), "used": used, "spent": spent, "given": given}


def _means(runs: Sequence[Row]) -> Row:
    return {key: round(sum(run[key] for run in runs) / len(runs), 1) for key in ("used", "spent", "given")}


def _stamina(made: Row, have: int) -> Row:
    made["simulation_state"]["player_state"]["resources"]["stamina"] = {"current": have, "max": 100}
    return made


def held_row(asked: tuple[str, str, int, int]) -> Row:
    """An ability whose help to blows is held, against the same without that help, and against none."""
    name, how, members, seeds = asked
    ability = HELD[name]
    if how == "without its help":
        ability = {**ability, "effect_ops": [op for op in ability["effect_ops"] if not str(op.get("check", "")).endswith("attack")
                                             or op["amount"] < 0]}
    known = [] if how == "not used" or not ability["effect_ops"] else [ability]
    runs = [ability_fight(_stamina(document(level, foe_like(key), weapon(4), members=members), 60), seed, known)
            for key, level, seed in _matched(seeds)]
    return {"ability": name, "how": how, "members": members, **summary(runs), **_means(runs)}


def stamina_row(asked: tuple[str, int, int, int, int]) -> Row:
    """What stamina given back in a fight buys (Q-639), from a pool low, middling and nearly full, against an even foe and
    a stronger one, alone and beside companions."""
    how, have, stronger, members, seeds = asked
    known = [POWER_STRIKE] if how == "none" else [MAKE_CAMP, POWER_STRIKE]

    def wants(made: Row, ability: Row) -> bool:
        pool = made["simulation_state"]["player_state"]["resources"]["stamina"]
        return ability["name"] != "Make Camp" or how == "whenever ready" or pool["current"] < 10

    runs = []
    for key, level, seed in _matched(seeds):
        foe = foe_like(key)
        foe["hp"] = int(foe["hp"]) * (100 + stronger) // 100
        runs.append(ability_fight(_stamina(document(level, foe, weapon(4), members=members), have), seed, known, wants=wants))
    return {"camp": how, "stamina": have, "stronger": stronger, "members": members, **summary(runs), **_means(runs)}


def hindrance_row(asked: tuple[str, int, int]) -> Row:
    """The trial of hindrances held (Q-635): today's two turns and several at once, against one held ten turns at a time."""
    how, many, seeds = asked
    short = [_ability("Snare", 10, 3, 4, _op("enemy_attack", -2)), _ability("Frost Ward", 12, 3, 4, _op("enemy_attack", -3))]
    known = {"none": [], "today": short,
             "held": [_ability("Frost Ward", 12, 10, 4, _op("enemy_attack", -3, 10))]}[how]
    runs = []
    for key, level, seed in _matched(seeds):
        foe = foe_like(key)
        if many > 1:
            foe.update(hp=max(2, int(foe["hp"]) // many), damage_min=1, damage_max=max(2, round(1.5 * int(foe["damage_max"]) / many)))
        made = _stamina(document(level, foe, weapon(4)), 100)
        met = fight(made["simulation_state"], action="confront", target_ref=FOE, turn_key=f"{seed}")
        assert met is not None
        made, _ = reduce(made, met.changes)
        combat = made["simulation_state"]["combat_state"]
        first = next(key for key, row in combat["participants"].items() if row.get("side") == "enemy")
        for index in range(2, many + 1):
            name = f"{first.rsplit(':', 1)[0]}:{index}"
            combat["participants"][name] = {**deepcopy(combat["participants"][first]), "actor_id": name}
            combat["initiative_order"].append({"actor_id": name, "initiative": -index, "roll": 1, "bonus": 0})
        runs.append(ability_fight(made, seed, known, aim=_first_standing))
    return {"hindrance": how, "foes": many, **summary(runs), **_means(runs)}


def _first_standing(combat: Mapping[str, Any], _turn: int) -> str:
    return next((key for key, row in combat["participants"].items() if row.get("side") == "enemy"
                 and int(row.get("hp") or 0) > 0 and (row.get("status") or "active") == "active"), FOE)


def _drug(amount: int, price: int, every: int) -> Plays:
    """A drug that quickens by ``amount`` at the fight's start, and again every so many turns (0: the one)."""
    take = {"action": "pass", "cost": price, "quickens": True,
            "spent": (EffectGained(kind=quickened.KIND, expires_at=10_000, amount=amount),)}
    return lambda _combat, turn: (take,) if turn == 0 or every and turn % every == 0 else ()


def drug_row(asked: tuple[int, int, int, int, int]) -> Row:
    """A hero of 8 points who takes a drug of ``amount`` in the first turn, and again as each ends; or had it before."""
    amount, price, every, weapon_price, seeds = asked
    runs = []
    for key, level, seed in _matched(seeds):
        made = document(level, foe_like(key), weapon(weapon_price), stats={"dexterity": 10})
        if amount and not price:  # taken before the fight
            made, _ = reduce(made, [EffectGained(kind=quickened.KIND, expires_at=10_000, amount=amount)])
        runs.append(text_fight(made, seed, _drug(amount, price, every) if price else (lambda _combat, _turn: ())))
    return {"amount": amount, "price": price or ("before" if amount else "none"), "every": every, "weapon": weapon_price, **summary(runs)}


# -- things used up (ammunition.md, 8; action-points.md, 10) -------------------------------------------------------------
def bomb_row(asked: tuple[int, int, int, int, int]) -> Row:
    """A hero with so many bombs of a rarity and a price, thrown as fast as ``limit`` a turn lets them; and the share of
    a foe's health one takes that hits."""
    tier, price, have, limit, seeds = asked
    low, high = (points.item_share(points.for_a_foe(amount), price) for amount in gear_uses.THROW_DAMAGE[tier])
    command = {"action": "throw", "harm": {"damage_min": low, "damage_max": high}, "thing": "Bomb", "cost": price}
    runs, shares = [], []
    for key, level, seed in _matched(seeds):
        thrown = [0]

        def plays(combat: Mapping[str, Any], _turn: int, thrown: list[int] = thrown) -> Sequence[Row]:
            now = min(limit, have - thrown[0], (hero_turn.left(combat) or points.BASE) // price)
            thrown[0] += now
            return [command] * now

        runs.append(text_fight(document(level, foe_like(key), weapon(4)), seed, plays))
        shares.append((low + high) / 2 / max(1, int(foe_like(key)["hp"]) * points.FOE_HEALTH))
    return {"rarity": tier, "price": price, "bombs": have, "a turn": limit, "share": round(statistics.mean(shares), 3),
            **summary(runs)}


def potion_row(asked: tuple[int, int, int, int]) -> Row:
    """A hero with so many healing potions of a price, drunk below half health, as many in a turn as ``limit``."""
    price, have, limit, seeds = asked
    runs = []
    for key, level, seed in _matched(seeds):
        left = [have]

        def plays(combat: Mapping[str, Any], _turn: int, left: list[int] = left) -> Sequence[Row]:
            hero = combat.get("participants", {}).get("player", {})
            hp, most = int(hero.get("hp") or 0), int(hero.get("max_hp") or 1)
            heals, out = points.item_share(max(10, most * gear_uses.HEAL_SHARE[0] // 100), price), []
            while combat.get("active") and left[0] and len(out) < limit and hp < most / 2:
                left[0], hp = left[0] - 1, min(most, hp + heals)
                out.append({"action": "pass", "cost": price, "thing": "item:Potion", "spent": (HpChanged(delta=heals),)})
            return out

        runs.append(text_fight(document(level, foe_like(key), weapon(4)), seed, plays))
    return {"price": price, "potions": have, "a turn": limit, **summary(runs)}


def loading_row(asked: tuple[str, int, int, int]) -> Row:
    """A pistol or a rifle that holds so many shots, reloaded for so many points as it runs empty; 0: never loaded."""
    kind, holds, price, seeds = asked
    stats = {"damage_min": 2, "damage_max": 8, "range": 8}
    held = {"item_id": "item:sim", "name": kind.title(), "qty": 1, "tags": ["ranged"], "definition_id": "def:sim",
            "equipment": {"slot": "main_hand", "stats": stats}, "gear": {
                "definition_id": "def:sim", "kind": kind, "slot": "main_hand", "points": points.KIND_PRICES[kind],
                "handling": ["ranged"], "table": [{"from": 1, "to": 20, "stats": stats}]}}
    runs, loads = [], 0
    for key, level, seed in _matched(seeds):
        made = document(level, foe_like(key), held)
        type_id = ammunition.ENGINE["light_round" if kind == "pistol" else "heavy_round"].id
        made["simulation_state"]["player_state"]["inventory_state"]["items"].append(
            {**deepcopy(ARROWS), "item_id": f"ammo:{type_id}", "definition_id": f"ammo:{type_id}",
             "gear": {"definition_id": f"ammo:{type_id}", "kind": "ammunition", "ammunition": type_id}})
        world = made["simulation_state"].setdefault("world_model", {})
        world["items"] = [*(world.get("items") or []), {"id": "def:sim", "name": kind.title(), "type": "weapon", "kind": kind,
                                                        "holds": holds, "reload": price, "gear": held["gear"]}]
        tally = [0]
        runs.append(text_fight(made, seed, lambda _combat, _turn: (), reloads=tally))
        loads += tally[0]
    return {"weapon": kind, "holds": holds, "reload": price, "reloads a fight": round(loads / len(runs), 2), **summary(runs)}


# -- over a map ----------------------------------------------------------------------------------------------------------
OPEN = ["." * 40 for _ in range(21)]
ROUGH = ["".join("~" if (x * 7 + y * 3) % 5 == 0 and (x, y) != (20, 10) else "." for x in range(40)) for y in range(21)]
HERO_AT = (20, 10)


def grid_fight(made: Row, seed: int, cells: Sequence[tuple[int, int]], *, rows: Sequence[str] = tuple(OPEN),
               hero: tuple[int, int] = HERO_AT, of: type[GridFight] = GridFight) -> GridFight:
    """A fight met on a map: so many foes of the one kind, each on its square, the hero in the middle or where told."""
    met = fight(made["simulation_state"], action="confront", target_ref=FOE, turn_key=f"{seed}")
    assert met is not None
    made, _ = reduce(made, met.changes)
    combat = made["simulation_state"]["combat_state"]
    first = next(key for key, row in combat["participants"].items() if row.get("side") == "enemy")
    names = [first]
    for index in range(2, len(cells) + 1):
        name = f"{first.rsplit(':', 1)[0]}:{index}"
        combat["participants"][name] = {**deepcopy(combat["participants"][first]), "actor_id": name}
        combat["initiative_order"].append({"actor_id": name, "initiative": -index, "roll": 1, "bonus": 0})
        names.append(name)
    return of(made, list(rows), hero, dict(zip(names, cells, strict=True)), key=f"{seed}:")


def _standing(play: GridFight) -> list[str]:
    return [key for key, row in play.combat["participants"].items() if row.get("side") == "enemy"
            and int(row.get("hp") or 0) > 0 and (row.get("status") or "active") == "active"]


def _walk_away(play: GridFight, keep: int = 0) -> bool:
    """As far from every foe as what is left pays for, paying for the blows it draws."""
    at = [tuple(play.who(foe)["cell"]) for foe in _standing(play) if play.who(foe).get("cell")]
    found = play.field.heros_ways(play.combat, most=play.left - keep)
    best = max((cell for cell in found if cell != play.field.hero), default=None,
               key=lambda cell: (min(max(abs(cell[0] - x), abs(cell[1] - y)) for x, y in at), -found.cost(cell), cell)) if at else None
    return best is not None and not play.do("step", to=best, confirmed=tuple(_standing(play))).refused


def _blows(play: GridFight, most: int = 99) -> None:
    """Blows at the nearest foe, gone to first when none is in reach, for as long as this turn lasts."""
    this_round = play.combat["round"]
    for _ in range(most):
        if not play.active or play.combat["round"] != this_round:
            return
        if play.do("attack").refused and (play.do("close_in").refused or not play.going):
            return


def _stand(play: GridFight, _turn: int) -> None:
    _blows(play)


def _strike_and_run(play: GridFight, _turn: int) -> None:
    _blows(play, 1)
    if play.going and play.left >= 8:  # a second blow, and still four squares to walk
        _blows(play, 1)
    if play.going:
        _walk_away(play)


def _step_clear_by_turns(play: GridFight, turn: int) -> None:
    if turn % 2 and not play.do("step_clear").refused:
        return
    _blows(play)


def _charge_and_clear(play: GridFight, turn: int) -> None:
    if turn % 2 and not play.do("step_clear").refused:
        return
    if play.do("charge").refused:
        _blows(play)


def _weakness_and_run(play: GridFight, _turn: int) -> None:
    if play.do("attack", weakness="fire").refused and not play.do("close_in").refused and play.going:
        play.do("attack", weakness="fire")
    if play.going:
        _walk_away(play)


def _clear_every_turn(play: GridFight, _turn: int) -> None:
    if play.do("step_clear").refused:
        _blows(play)


WALKS: dict[str, tuple[Callable[[GridFight, int], None], bool]] = {  # the habit, and whether it shoots
    "stand and strike": (_stand, False), "strike and run": (_strike_and_run, False),
    "step clear every other turn": (_step_clear_by_turns, False), "charge and step clear in turn": (_charge_and_clear, False),
    "step clear every turn": (_clear_every_turn, False), "weakness, then run": (_weakness_and_run, False),
    "stand and shoot": (_stand, True), "shoot and walk away": (_strike_and_run, True),
    "weakness shot, then walk": (_weakness_and_run, True),
}


def map_fight(play: GridFight, habit: str) -> Row:
    return map_fight_by(play, WALKS[habit][0])


def map_fight_by(play: GridFight, plays: Callable[[GridFight, int], None]) -> Row:
    """One fight on a map to its end, by one habit of the player's."""
    for turn in range(MOST_ROUNDS):
        if not play.active:
            break
        round_before = play.combat["round"]
        plays(play, turn)
        if play.active and play.combat["round"] == round_before:  # nobody waits for ever behind their own companions
            play.do("end_turn" if play.going else "defend")
    return _account(play.document, {"enemy_side_defeated": "victory", "enemy_fled": "foe_fled", "party_side_defeated": "defeat"}
                    .get(str(play.combat.get("ended_reason") or ""), ""))


def map_row(asked: tuple[str, str, int, int, bool, int]) -> Row:
    """A habit of movement, with a hero of ``most`` points, against a foe of one blow or several, that may lose turns."""
    habit, foe_kind, blows, most, weak, seeds = asked
    runs = []
    with hero_of(most):
        for key, level, seed in _matched(seeds):
            foe = foe_like(key, **({"vulnerabilities": STUNNED_BY_FIRE} if weak else {}))
            if foe_kind == "slow":
                foe["points"] = points.FOE_LEAST
            made = document(level, three_blows(foe, blows) if blows > 1 else foe, weapon(4, shoots=WALKS[habit][1]))
            runs.append(map_fight(grid_fight(made, seed, [(24, 10)]), habit))
    return {"habit": habit, "foe": foe_kind, "blows": blows, "points": most, "weak": weak, **summary(runs)}


def ring_row(asked: tuple[str, int, int, int]) -> Row:
    """In a ring of foes, each weaker the more there are: standing in it, walking out, stepping clear first."""
    habit, many, blows, seeds = asked
    around = [(21, 10), (19, 10), (20, 9), (20, 11)][:many]
    runs = []
    for key, level, seed in _matched(seeds):
        foe = foe_like(key)
        foe.update(hp=max(2, int(foe["hp"]) // many), damage_max=max(2, int(foe["damage_max"]) // many + 1))
        made = document(level, three_blows(foe, blows) if blows > 1 else foe, weapon(4))
        runs.append(map_fight(grid_fight(made, seed, around), habit))
    return {"habit": habit, "ring": many, "blows": blows, **summary(runs)}


def order_row(asked: tuple[int, bool, int]) -> Row:
    """The fight with everything in it: one that closes in, one that shoots, one at the companion, over rough ground, in
    one order of acting; the hero strikes a weakness and gets away, or stands."""
    number, gets_away, seeds = asked
    runs, owed = [], 0
    for key, level, seed in _matched(seeds):
        foe = foe_like(key, vulnerabilities=STUNNED_BY_FIRE)
        foe.update(hp=max(2, int(foe["hp"]) // 3), damage_max=max(2, int(foe["damage_max"]) // 2))
        with hero_of(points.MOST):
            play = grid_fight(document(level, foe, weapon(4), members=1), seed, [(24, 10), (28, 12), (18, 8)], rows=ROUGH)
            rows = play.combat["participants"]
            closer, shooter, other = _standing(play)
            rows[shooter].update(ranged=True, range=10)
            member = next(name for name, row in rows.items() if row.get("member"))
            rows[other]["engaged"] = [member]
            order = list(itertools.permutations((closer, shooter, other, member)))[number]
            places = {name: place for place, name in enumerate(order)}
            play.combat["initiative_order"].sort(key=lambda row: places.get(row["actor_id"], -1))
            run = map_fight(play, "weakness, then run" if gets_away else "stand and strike")
        runs.append(run)
        owed = max(owed, run["foe_blows"])
    return {"order": number, "gets away": gets_away, **summary(runs)}


# -- the tables ----------------------------------------------------------------------------------------------------------
def tables(seeds: int) -> dict[str, tuple[Callable[[Any], Row], list[tuple[Any, ...]]]]:
    return {
        "prices": (price_row, [(price, most, armour, seeds) for armour in (0, 2, 4) for price in range(2, 9) for most in range(8, 13)]),
        "points": (price_row, [(price, most, 0, seeds) for price in (3, 4, 5, 8) for most in range(8, 15)]),
        "build": (build_row, [(build, price, shoots, seeds) for shoots in (False, True) for price in (3, 4, 5, 8)
                              for build in ("strong", "middling", "quick")]),
        "abilities": (ability_row, [(habit, price, seeds) for price in (2, 4, 8) for habit in TURNS]),
        "drugs": (drug_row, [(amount, price, every, held, seeds) for held in (3, 4, 5) for amount, price, every in
                             ((0, 0, 0), (1, 4, 0), (2, 4, 0), (2, 2, 0), (2, 4, 4), (1, 0, 0), (2, 0, 0))]),
        "held": (held_row, [(name, how, members, seeds) for members in (0, 2) for name in HELD
                            for how in ("held", "without its help", "not used")]),
        "stamina": (stamina_row, [(how, have, stronger, members, seeds) for members in (0, 2) for stronger in (0, 30)
                                  for have in (8, 40, 90) for how in ("none", "when short", "whenever ready")]),
        "hindrance": (hindrance_row, [(how, many, seeds) for many in (1, 3, 5) for how in ("none", "today", "held")]),
        "bombs": (bomb_row, [(0, 4, 0, 1, seeds), *((tier, price, 1, 1, seeds) for tier in (0, 2, 4) for price in (2, 4, 8)),
                             *((0, price, 3, limit, seeds) for price in (2, 4, 8) for limit in (1, 2, 3))]),
        "potions": (potion_row, [(4, 0, 1, seeds), *((price, have, limit, seeds) for price in (2, 4) for have in (1, 3)
                                                     for limit in (1, 2))]),
        "loading": (loading_row, [(kind, holds, price, seeds) for kind, full in (("pistol", (0, 4, 6, 8)), ("rifle", (0, 2, 4, 6)))
                                  for holds in full for price in ((4,) if not holds else (2, 3, 4))]),
        "map": (map_row, [*((habit, kind, blows, most, False, seeds) for kind, most in (("plain", 8), ("slow", 12))
                            for blows in (1, 2, 3, 4) for habit in WALKS if "weakness" not in habit),
                          *((habit, "plain", blows, most, True, seeds) for most in (8, 12) for blows in (1, 3)
                            for habit in ("stand and strike", "weakness, then run", "weakness shot, then walk", "stand and shoot"))]),
        "ring": (ring_row, [(habit, many, blows, seeds) for many in (2, 3, 4) for blows in (1, 3)
                            for habit in ("stand and strike", "strike and run", "step clear every other turn")]),
        "order": (order_row, [(number, away, seeds) for number in range(24) for away in (False, True)]),
    }


def measure(name: str, *, seeds: int = 40, jobs: int = 1) -> list[Row]:
    row, asked = tables(seeds)[name]
    if jobs <= 1:
        return [row(one) for one in asked]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(row, asked))


if __name__ == "__main__":
    given = sys.argv[1:]
    many = int(given.pop(0)) if given and given[0].isdigit() else 40
    for table in given or list(tables(1)):
        print(f"-- {table}")
        for line in measure(table, seeds=many, jobs=8):
            print("  ".join(f"{key} {value}" for key, value in line.items() if key not in {"n"}))
