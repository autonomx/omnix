"""What companions bring to a fight (docs/rpg/design/party.md, 5; combat.md): the gate of their blows.

A hero of level 5 to 25 fights one creature at the middle of their level's band, plain or a boss, alone and with one to
three companions one level behind: fighters, the hardy or townsfolk; bare-handed or with a weapon of their level; close up
or with bows; with powers and without; with every pick of harder blows they may have, or none. The fight is the pipeline's
own (``rules/combat/fight``), every roll seeded by the fight, and nothing touches a database.

    python scripts/rpg_companions_sim.py [seeds] [--jobs N] [--alone] [--spread] [--json FILE]

``--alone`` plays only the hero without companions and prints a digest of every blow, to hold one state of the code
against another. ``--spread`` varies a boss fight around a middling party: its level, gear, powers and tactics.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import statistics
import sys
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rpg_points_sim import FOE, document  # noqa: E402

from app.apps.rpg.foundation.state import reduce  # noqa: E402
from app.apps.rpg.rules import ability_use, creature_kinds, ranks  # noqa: E402
from app.apps.rpg.rules.combat.fighters import member_health, member_level  # noqa: E402
from app.apps.rpg.rules.interactions import gear, gear_items  # noqa: E402
from app.apps.rpg.rules.party.member_powers import open_to  # noqa: E402
from app.apps.rpg.rules.player.progression import level_growth  # noqa: E402
from tests.support.rpg_fights import fight  # noqa: E402

Row = dict[str, Any]
LEVELS = (5, 10, 13, 16, 19, 25)
CALLINGS = {"fighter": "soldier", "hardy": "smith", "townsfolk": "merchant"}
MIDDLING = ("soldier", "smith", "scholar")  # a company of one of each, as the fixed set of boss fights has it
MARKS = (3, 5, 7, 9, 12, 15, 18, 21, 24, 27)  # party.md, 5; a state of the code with fewer reads no more than it knows
HARDER_MOST = 3
MOST_ROUNDS = 60
BUNDLES = ROOT / "resources/examples/rpg/world-bundles"
TREES = ("the-market-road", "aurelia-echoes-beyond-the-gate")
HERO_KIT = ("champion", "second_wind", "cleave", "power_strike")  # rpg_tactics_sim.KIT, the warrior's path
ROUNDS = {0: (8, 12), 1: (6, 10), 2: (6, 10), 3: (5, 8)}  # a boss, by how many are with the hero (Q-1147)
OUTER = (3, 20)  # the spread's limits: no boss falls sooner to a party at its level, and none takes longer
# A creature as an author writes one of the fifth level, in the middle of its band; ``numbers_at`` takes it to any other.
CREATURE = {"level": 5, "hp": 28, "damage_min": 3, "damage_max": 8, "defense": 13, "accuracy_bonus": 3, "armor": 1}


@dataclass(frozen=True)
class Party:
    """One make-up of a fight, and how it is played."""

    level: int
    size: int = 0
    calling: str = "fighter"  # or "one of each"
    armed: bool = True
    far: bool = False
    powers: bool = False
    harder: bool = False
    boss: bool = True
    foe_level: int = 0  # the creature's own; the hero's when 0
    hero_gear: str = "level"  # "behind": four levels old; "level": common, of their level; "best": legendary
    tactics: str = "plain"  # "plain": strike; "well": the weak point, step back when hurt, a companion guarding


def _trees() -> list[Row]:
    return [json.loads((BUNDLES / name / "progression-tree.json").read_text(encoding="utf-8")) for name in TREES]


def _piece(simulation: Mapping[str, Any], kind: str, level: int, rarity: str = "common") -> Row:
    """A thing made at ``level`` as the game makes one: its snapshot carries its numbers."""
    snapshot = gear.snapshot(gear.Made(f"def:{kind}", kind, rarity, level=level), gear_items.band_of(simulation))
    slot = gear.kind_of(kind).slot
    return {"item_id": f"item:{kind}", "definition_id": f"def:{kind}", "name": kind.title(), "qty": 1,
            "tags": ["ranged"] if "ranged" in gear.kind_of(kind).handling else [], "equipment": {"slot": slot},
            "gear": snapshot}


def _hero(made: Row, party: Party, trees: Sequence[Row]) -> None:
    """A middling hero of the level, as the balance simulation's campaigns have them: health as a campaign's begins and
    grows, strength 12 at level 3 and 18 at level 9, their weapon's skill at 2 or 3 by level 10, and gear of ``hero_gear``
    (uncommon from level 8)."""
    simulation = made["simulation_state"]
    player, level = simulation["player_state"], party.level
    player["stats"].update(strength=min(20, 9 + level), dexterity=min(16, 10 + level // 3), constitution=12)
    growth = level_growth({"stats": player["stats"], "resources": {"stamina": {"max": 1}}})
    for pool, most in (("hp", 100 + (level - 1) * growth["hp"]), ("stamina", 100 + (level - 1) * growth["stamina"])):
        player["resources"][pool] = {"current": most, "max": most}
    player["hp"] = player["resources"]["hp"]["max"]
    at = max(1, level - 4) if party.hero_gear == "behind" else level
    rarity = "legendary" if party.hero_gear == "best" else "uncommon" if at >= 8 else "common"
    held = _piece(simulation, "bow" if party.far else "blade", at, rarity)
    worn = _piece(simulation, "medium_armour", at, rarity)
    pack = player["inventory_state"]
    pack["items"] = [held, worn, *(row for row in pack["items"] if str(row["item_id"]).startswith("ammo:"))]
    pack["equipment"] = {"main_hand": held["item_id"], "body": worn["item_id"]}
    player["skills"] = {str(row["skill_id"]): {**row, "level": min(5, level // 4), "xp": 0}
                        for row in trees[-1]["skills"] if row.get("role") == "weapon"}


def _powers(simulation: Mapping[str, Any], row: Mapping[str, Any], trees: Iterable[Row]) -> list[Row]:
    """The first two powers of the bundled worlds' trees somebody of this calling and level may learn."""
    found: list[Row] = []
    for tree in trees:
        found += [power for power in open_to(simulation, {**row, "powers": found}, tree)
                  if ability_use.in_fight(power) and len(found) < 2][:2 - len(found)]
    return deepcopy(found[:2])


def _companions(made: Row, party: Party, trees: Sequence[Row]) -> None:
    simulation = made["simulation_state"]
    level, roles = member_level(party.level), [CALLINGS[party.calling]] * 3 if party.calling in CALLINGS else MIDDLING
    for role, row in zip(roles, simulation["player_state"]["party_state"]["companions"], strict=False):
        simulation["world_model"]["npcs"][row["npc_id"]]["role"] = role
        most = member_health({"role": role}, level)
        powers = _powers(simulation, {**row, "role": role, "level": level}, trees) if party.powers else []
        marks = [mark for mark in MARKS if mark <= level]
        picks = [f"power:{power['ability_id']}" for power in powers]
        picks += ["harder"] * (HARDER_MOST if party.harder else 0)
        picks = (picks + ["hit"] * len(marks))[:len(marks)]
        held = [_piece(simulation, "bow" if party.far else "blade", level)] if party.armed else []
        row.update(role=role, level=level, hp=most, max_hp=most, powers=powers,
                   picks=[{"level": mark, "pick": pick} for mark, pick in zip(marks, picks, strict=True)],
                   inventory={"items": held, "equipment": {"weapon": held[0]["item_id"]} if held else {}},
                   stance="guard" if party.tactics == "well" and row["npc_id"] == "npc:m0" else "follow")


def made_of(party: Party, trees: Sequence[Row]) -> Row:
    level = party.foe_level or party.level
    foe = {**CREATURE, **creature_kinds.numbers_at(CREATURE, level)}
    if party.boss:
        foe = {**foe, **ranks.ranked(foe, "boss")}
    if party.tactics == "well":
        foe["vulnerabilities"] = [{"trigger_tag": "fire", "condition": "stunned", "effect": "stun"}]
    made = document(party.level, foe, {"item_id": "item:sim", "name": "Bow" if party.far else "Blade", "qty": 1,
                                       "tags": ["ranged"] if party.far else []}, members=party.size)
    _hero(made, party, trees)
    _companions(made, party, trees)
    known = [row for row in trees[0]["abilities"] if party.powers and row["ability_id"] in HERO_KIT
             and int(row.get("level_required") or 1) <= party.level]
    made["state"].update(ability_tree={"abilities": known}, ability_state={"unlocked": [row["ability_id"] for row in known]})
    return made


BLOWS: tuple[Row, ...] = ({"action": "keep_striking"}, {"action": "charge"}, {"action": "close_in"},
                          {"action": "keep_striking"}, {"action": "end_turn"})


def _asked(made: Row, party: Party) -> list[tuple[Row | None, Row]]:
    """What the hero does with a turn: a power that is ready (one that mends only when half their health is gone), the
    weak point when they play well, and blows for as long as the points last."""
    pool = made["simulation_state"]["player_state"]["resources"]["hp"]
    hurt = pool["current"] * 2 < pool["max"]
    known = {row["ability_id"]: row for row in made["state"]["ability_tree"]["abilities"]}
    powers = [known[name] for name in HERO_KIT if name in known and (hurt or name in {"cleave", "power_strike"})]
    first = [{"action": "attack", "weakness": "fire"}] if party.tactics == "well" else []
    return [*((row, {}) for row in powers), *((None, dict(row)) for row in (*first, *BLOWS))]


def one_fight(party: Party, seed: int, trees: Sequence[Row]) -> Row:
    made, last = made_of(party, trees), None
    for count in range(MOST_ROUNDS):
        made["state"]["played_turns"] = 10 + count
        for number, (power, asked) in enumerate(_asked(made, party)):
            after = made
            if power is not None:
                if ability_use.not_ready(made, power) or ability_use.waits_for_peace(power):
                    continue
                after, _ = reduce(made, ability_use.spend(made, power))
                asked = {"action": "ability", "ability": ability_use.in_fight(power), "ability_name": power["name"],
                         "cost": ability_use.price(power, 4)}
            turn = fight(after["simulation_state"], target_ref=FOE, turn_key=f"{seed}:{count}:{number}", **asked)
            assert turn is not None
            if turn.refused:
                continue
            made, _ = reduce(after, turn.changes)
            last = turn
            if not turn.open:
                break
        if last is not None and last.ended:
            break
    combat = made["simulation_state"]["combat_state"]
    log, sides = combat.get("combat_log") or [], {key: row.get("side") for key, row in combat["participants"].items()}
    dealt = {"player": 0}
    for entry in log:
        who = str(entry.get("actor_id") or "")
        if sides.get(who) == "party" and entry.get("hit"):
            dealt[who] = dealt.get(who, 0) + int(entry.get("damage_applied") or 0)
    blows = [[entry.get(key) for key in ("actor_id", "target_id", "roll", "hit", "damage_applied")] for entry in log]
    ended = last.ended if last else ""
    return {"won": ended in {"victory", "foe_fled"}, "ended": ended or "no end", "dealt": dealt, "rounds": int(combat.get("round") or 1),
            "blows": hashlib.sha256(json.dumps(blows).encode()).hexdigest()[:16]}


def row_of(asked: tuple[Party, int]) -> Row:
    party, seeds = asked
    trees = _trees()
    runs = [one_fight(party, seed, trees) for seed in range(seeds)]
    whole = [run["rounds"] for run in runs if run["ended"] == "victory"]
    total = sum(sum(run["dealt"].values()) for run in runs) or 1
    return {**asdict(party), "won": sum(run["won"] for run in runs) / len(runs),
            "rounds": statistics.median(run["rounds"] for run in runs),
            "whole": statistics.median(whole) if whole else 0, "soonest": min(whole, default=0), "longest": max(whole, default=0),
            "hero_share": sum(run["dealt"]["player"] for run in runs) / total,
            "blows": hashlib.sha256("".join(run["blows"] for run in runs).encode()).hexdigest()[:16]}


def everything(levels: Iterable[int] = LEVELS) -> list[Party]:
    """Every make-up the gate asks for."""
    out = []
    for level, boss, far, powers in itertools.product(levels, (True, False), (False, True), (False, True)):
        alone = Party(level, boss=boss, far=far, powers=powers)
        out.append(alone)
        out += [replace(alone, size=size, calling=calling, armed=armed, harder=harder) for size, calling, armed, harder
                in itertools.product((1, 2, 3), CALLINGS, (False, True), (False, True))]
    return out


SPREAD: dict[str, dict[str, Row]] = {  # a middling party, and one thing at a time changed about it (4e)
    "level": {"two above it": {"by": -2}, "its own": {}, "two below it": {"by": 2}},
    "gear": {"four levels behind": {"hero_gear": "behind", "armed": False}, "of the level": {}, "the best": {"hero_gear": "best"}},
    "powers": {"none": {"powers": False}, "whenever they help": {}},
    "tactics": {"strike": {}, "from a distance": {"far": True}, "weak point, a guard": {"tactics": "well"}},
}


def spread(levels: Iterable[int]) -> list[tuple[str, str, Party]]:
    out = []
    for level, size, (name, ways) in itertools.product(levels, (0, 1, 2, 3), SPREAD.items()):
        for how, changed in ways.items():
            changed = dict(changed)
            by = changed.pop("by", 0)
            out.append((name, how, replace(Party(level, size=size, calling="one of each", powers=True, foe_level=level + by), **changed)))
    return out


def measure(asked: Sequence[Party], *, seeds: int, jobs: int) -> list[Row]:
    if jobs == 1:
        return [row_of((party, seeds)) for party in asked]
    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(row_of, [(party, seeds) for party in asked], chunksize=8))


def _mean(rows: Sequence[Row], key: str) -> float:
    return sum(row[key] for row in rows) / max(1, len(rows))


def _middle(rows: Sequence[Row]) -> float:
    return statistics.median(row["whole"] for row in rows if row["whole"]) if any(row["whole"] for row in rows) else 0


def show(rows: Sequence[Row]) -> None:
    """By level and company; then what each of the varied things does, over everything else."""
    for boss in (True, False):
        print("A boss of the hero's level" if boss else "\nOne ordinary creature of the hero's level")
        if boss:
            print("  wanted " + "            ".join(f"{low}-{high}" for low, high in ROUNDS.values()))
        print("  hero   with nobody      one              two              three        (rounds to the end, won, the hero's share)")
        for level in sorted({row["level"] for row in rows}):
            cells = []
            for size in range(4):
                mine = [row for row in rows if (row["boss"], row["level"], row["size"]) == (boss, level, size)]
                cells.append(f"{_middle(mine):>4.1f} {_mean(mine, 'won'):.2f} {_mean(mine, 'hero_share'):.2f}" if mine else "")
            print(f"  L{level:<4} " + "   ".join(cells))
    print("\nWith companions, against a boss: rounds with one, two, three (won with two)")
    for key in ("calling", "armed", "far", "powers", "harder"):
        for value in dict.fromkeys(row[key] for row in rows):
            by_size = [[row for row in rows if row["boss"] and row["size"] == size and row[key] == value] for size in (1, 2, 3)]
            if all(by_size):
                print(f"  {key:<8}{value!s:<10} " + "  ".join(f"{_middle(mine):>4.1f}" for mine in by_size)
                      + f"   {_mean(by_size[1], 'won'):.2f}")


def show_spread(asked: Sequence[tuple[str, str, Party]], rows: Sequence[Row]) -> None:
    print("A boss fought by a middling party with one thing changed: rounds (soonest-longest) won, with 0, 1, 2, 3 companions")
    print(f"  wanted: {', '.join(f'{low}-{high}' for low, high in ROUNDS.values())}; never under {OUTER[0]} at its level, nor over {OUTER[1]}")
    for level in sorted({party.level for _, _, party in asked}):
        print(f"  hero of level {level}")
        for name, ways in SPREAD.items():
            for how in ways:
                mine = [row for (one, way, party), row in zip(asked, rows, strict=True) if (one, way, party.level) == (name, how, level)]
                print(f"    {name:<8}{how:<21} " + "   ".join(
                    f"{row['whole']:>4.1f} ({row['soonest']:>2}-{row['longest']:>2}) {row['won']:.2f}" for row in mine))


def main() -> None:
    asks = argparse.ArgumentParser(description=str(__doc__).splitlines()[0])
    asks.add_argument("seeds", nargs="?", type=int, default=6)
    asks.add_argument("--jobs", type=int, default=6)
    asks.add_argument("--levels", type=int, nargs="*", default=list(LEVELS))
    asks.add_argument("--alone", action="store_true")
    asks.add_argument("--spread", action="store_true")
    asks.add_argument("--json", default="")
    args = asks.parse_args()
    if args.spread:
        varied = spread(args.levels)
        rows = measure([party for _, _, party in varied], seeds=args.seeds, jobs=args.jobs)
        show_spread(varied, rows)
    else:
        parties = [party for party in everything(args.levels) if not args.alone or not party.size]
        rows = measure(parties, seeds=args.seeds, jobs=args.jobs)
        if args.alone:
            print("\n".join(f"L{row['level']} {'boss' if row['boss'] else 'one'} {'far' if row['far'] else 'near'} "
                            f"{'powers' if row['powers'] else 'plain'} {row['rounds']} {row['won']:.2f} {row['blows']}" for row in rows))
        else:
            show(rows)
    if args.json:
        Path(args.json).write_text(json.dumps(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
