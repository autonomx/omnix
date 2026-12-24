"""Is it a better fight? The figures of docs/rpg/design/fight-tactics.md, 14: standard fights in rooms, with companions.

``rpg_points_sim`` measures what a point is worth, mostly by one hero on open ground. Here the standard fights are played
in four rooms (open ground, a doorway, a corridor, scattered cover), at levels 1, 5 and 9, alone and with two companions,
by players who differ in one habit each. The scripts have no rules of their own: every fight goes through the game's own
rule, so a table says how the game plays as it is today. ``rpg_tactics_baseline.json`` holds what the game before that
plan gave; ``bands`` shows each fight beside it, by the habit that did best.

``habits`` puts each way foes have of moving (section 6) before each player, ``worth`` asks what a size, a reach and a
pace are worth, and ``called`` what a creature is that the hero calls (section 12), beside a power that strikes.

    python scripts/rpg_tactics_sim.py [seeds] [table ...]     # tables: bands habits worth called
    python scripts/rpg_tactics_sim.py [seeds] --write-baseline
"""
from __future__ import annotations

import json
import sys
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rpg_points_sim import (  # noqa: E402
    FOE,
    Row,
    _blows,
    _standing,
    _step_clear_by_turns,
    _strike_and_run,
    _walk_away,
    document,
    grid_fight,
    map_fight_by,
    summary,
    text_fight,
    weapon,
)

from app.apps.rpg.foundation.state import reduce  # noqa: E402
from app.apps.rpg.rules import ability_use  # noqa: E402
from app.apps.rpg.rules.combat import summoning  # noqa: E402
from app.apps.rpg.rules.combat.fight import fight  # noqa: E402
from tests.support.rpg_grid import GridFight  # noqa: E402

BASELINE = Path(__file__).with_name("rpg_tactics_baseline.json")
JOBS = 12
LEVELS = (1, 5, 9)
BAND = 0.05  # how far a standard fight may move from the game before the plan (section 14)


# -- the rooms -----------------------------------------------------------------------------------------------------------
def _room(width: int, height: int, *, walls: Sequence[tuple[int, int]] = (), cover: Sequence[tuple[int, int]] = ()) -> list[str]:
    marks = {**dict.fromkeys(cover, "c"), **dict.fromkeys(walls, "#")}
    return ["".join("#" if x in (0, width - 1) or y in (0, height - 1) else marks.get((x, y), ".") for x in range(width))
            for y in range(height)]


CRATES = ((8, 4), (8, 5), (11, 9), (12, 9), (13, 3), (14, 6), (14, 7), (10, 6), (17, 5), (17, 9), (6, 8))
ROOMS: dict[str, list[str]] = {
    "open": _room(24, 13),
    "doorway": _room(24, 13, walls=[(12, y) for y in range(1, 12) if y != 6]),
    "corridor": _room(24, 13, walls=[(x, y) for x in range(9, 16) for y in range(1, 12) if y not in (6, 7)]),
    "cover": _room(24, 13, cover=CRATES),
}
HERO_AT = (6, 6)
FOES_AT = ((17, 6), (18, 7), (17, 8), (19, 5), (18, 3), (20, 8))


# -- who fights ----------------------------------------------------------------------------------------------------------
def foe_of(level: int, many: int, members: int) -> Row:
    """One of ``many`` foes that are together what stands against a hero of ``level`` with ``members`` companions."""
    step = level - 1
    share = (1 + 0.8 * members) / many
    return {"level": level, "hp": max(3, round((18 + 4.5 * step) * share)), "defense": 11 + step // 2,
            "damage_min": max(1, round((2 + 0.4 * step) * min(1.0, share))),
            "damage_max": max(2, round((7 + 0.8 * step) * min(1.0, share ** 0.8))), "accuracy_bonus": 1 + step // 2, "xp_value": 10}


STANDARD = ((0, 1), (0, 3), (2, 2), (2, 4))  # companions, and foes against them


def _hold_and_strike(play: GridFight, turn: int) -> None:
    """Lets them come: the first two turns go by without a step."""
    if turn < 2 and play.do("defend").refused is False:
        return
    _blows(play)


def _shoot_from_afar(play: GridFight, _turn: int) -> None:
    """Shoots, and walks away from whoever stands beside, paying for the blow it draws."""
    if any(max(abs(play.who(foe)["cell"][0] - play.field.hero[0]), abs(play.who(foe)["cell"][1] - play.field.hero[1])) <= 1
           for foe in _standing(play) if play.who(foe).get("cell")):
        _walk_away(play, keep=4)
    if play.active:
        _blows(play)


def _narrowest(play: GridFight) -> tuple[int, int]:
    """Of the squares within three turns' walk, the one that can be stepped to from the fewest others; the nearest of those."""
    field = play.field

    def beside(cell: tuple[int, int]) -> int:
        around = ((cell[0] + dx, cell[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
        return sum(field.open(one) and field.touches(cell, one) for one in around)

    found = field.heros_ways(play.combat, most=30)
    return min(found, key=lambda cell: (beside(cell), found.cost(cell), cell))


def _keep_the_narrowest(play: GridFight, turn: int) -> None:
    """Goes to the narrowest place near, stays in it, and strikes or shoots whoever can be got at from there."""
    if turn == 0:
        play.place = _narrowest(play)  # type: ignore[attr-defined]
    place = play.place  # type: ignore[attr-defined]
    this_round = play.combat["round"]
    while play.active and play.combat["round"] == this_round and play.field.hero != place:
        way = play.field.way_to(play.combat, place)
        if way is None:
            break
        part = play.field.as_far_as(play.combat, way, play.left)
        if len(part.path) < 2 or play.do("step", to=part.path[-1], confirmed=tuple(_standing(play))).refused:
            break
    struck = False
    while play.active and play.combat["round"] == this_round and not play.do("attack").refused:
        struck = True
    if not struck and play.active and play.combat["round"] == this_round and not play.going:
        play.do("defend")


HABITS: dict[str, tuple[Callable[[GridFight, int], None], bool]] = {  # the habit, and whether it shoots
    "stand and strike": (lambda play, _turn: _blows(play), False),
    "let them come": (_hold_and_strike, False),
    "strike and run": (_strike_and_run, False),
    "step clear every other turn": (_step_clear_by_turns, False),
    "stand and shoot": (lambda play, _turn: _blows(play), True),
    "shoot from afar": (_shoot_from_afar, True),
}
OF_THE_GROUND: dict[str, tuple[Callable[[GridFight, int], None], bool]] = {  # asked only of the habits: the baseline has none
    "keep the narrowest place": (_keep_the_narrowest, False),
    "shoot from the narrowest place": (_keep_the_narrowest, True),
}
PLAYERS = {**HABITS, **OF_THE_GROUND}


def fight_in(room: str, level: int, members: int, many: int, seed: int, *, shoots: bool, foe: Mapping[str, Any] | None = None) -> GridFight:
    row = {**foe_of(level, many, members), **(foe or {})}
    return grid_fight(document(level, row, weapon(4, shoots=shoots), members=members), seed, FOES_AT[:many],
                      rows=ROOMS[room], hero=HERO_AT)


def band_row(asked: tuple[str, str, int, int, int, int]) -> Row:
    """One standard fight by one habit."""
    habit, room, level, members, many, seeds = asked
    plays, shoots = HABITS[habit]
    runs = [map_fight_by(fight_in(room, level, members, many, seed, shoots=shoots), plays) for seed in range(seeds)]
    return {"habit": habit, "room": room, "level": level, "members": members, "foes": many, **summary(runs),
            "longest": max(run["rounds"] for run in runs)}


def _bands(seeds: int) -> list[tuple[Any, ...]]:
    return [(habit, room, level, members, many, seeds) for room in ROOMS for level in LEVELS for members, many in STANDARD
            for habit in HABITS]


def _bow(level: int, many: int, members: int) -> Row:
    """The same foe's blow, shot: it loses nothing else, so a table of habits shows what the habit is worth."""
    foe = foe_of(level, many, members)
    return {"attacks": [{"name": "bow", "points": 5, "damage_min": foe["damage_min"], "damage_max": foe["damage_max"], "mode": "shot"}]}


MOVES = ("press", "surround", "hold", "keep_away", "press, with a bow")


def habit_row(asked: tuple[str, str, str, int, int, int]) -> Row:
    """One fight at level 5 against foes of one habit, by one player."""
    moves, habit, room, members, many, seeds = asked
    plays, shoots = PLAYERS[habit]
    foe = {"moves": moves.split(",")[0], **(_bow(5, many, members) if moves in ("keep_away", "press, with a bow") else {})}
    runs = [map_fight_by(fight_in(room, 5, members, many, seed, shoots=shoots, foe=foe), plays) for seed in range(seeds)]
    return {"moves": moves, "habit": habit, "room": room, "members": members, "foes": many, **summary(runs),
            "longest": max(run["rounds"] for run in runs)}


def _habits(seeds: int) -> list[tuple[Any, ...]]:
    return [(moves, habit, room, members, many, seeds) for moves in MOVES for members, many in ((0, 3), (2, 3))
            for room in ("open", "doorway") for habit in PLAYERS]


def _by_habit(rows: Sequence[Row]) -> None:
    """How each player does against each habit, over the rooms and the sizes of fight: does each have an answer, and do
    the answers differ (section 14)?"""
    for moves in MOVES:
        of = [row for row in rows if row["moves"] == moves]
        print(moves)
        for habit in PLAYERS:
            mine = [row for row in of if row["habit"] == habit]
            won, left, rounds = (sum(row[key] for row in mine) / len(mine) for key in ("won", "left", "rounds"))
            print(f"    {habit:<28} win {won:.2f}  left {left:.2f}  rounds {rounds:.1f}  longest {max(row['longest'] for row in mine)}"
                  f"   {'  '.join(f'''{row['won']:.2f}/{row['left']:.2f}''' for row in mine)}")


WORTH: dict[str, tuple[Row, float]] = {  # what one is, and how much more health it has than the plain one
    "plain": ({}, 1.0), "tenth more health": ({}, 1.1), "quarter more health": ({}, 1.25), "half more health": ({}, 1.5),
    "reach 2": ({"reach": 2}, 1.0), "quick": ({"pace": "quick"}, 1.0), "slow": ({"pace": "slow"}, 1.0),
    "size 2": ({"size": 2}, 1.0), "size 2, reach 2": ({"size": 2, "reach": 2}, 1.0)}


def worth_row(asked: tuple[str, str, str, int, int, int, int]) -> Row:
    """One fight against foes of a size, a reach or a pace, or with so much more health: what each is worth in health."""
    name, habit, room, level, members, many, seeds = asked
    plays, shoots = HABITS[habit]
    more, health = WORTH[name]
    foe = {**more, "hp": round(foe_of(level, many, members)["hp"] * health)}
    runs = [map_fight_by(fight_in(room, level, members, many, seed, shoots=shoots, foe=foe), plays) for seed in range(seeds)]
    return {"moves": name, "habit": habit, "room": room, "members": members, "foes": many, **summary(runs),
            "longest": max(run["rounds"] for run in runs)}


def _worths(seeds: int) -> list[tuple[Any, ...]]:
    return [(name, habit, room, level, members, many, seeds) for name in WORTH for level in (5, 9) for members, many in ((0, 3), (2, 3))
            for room in ("open", "cover") for habit in HABITS]


def _by_worth(rows: Sequence[Row]) -> None:
    for name in WORTH:
        mine = [row for row in rows if row["moves"] == name]
        won, left, rounds = (sum(row[key] for row in mine) / len(mine) for key in ("won", "left", "rounds"))
        print(f"    {name:<22} win {won:.3f}  left {left:.3f}  rounds {rounds:.1f}  longest {max(row['longest'] for row in mine)}")


# -- a creature the hero calls -------------------------------------------------------------------------------------------
CALLED = "creature:called"
USES = 3  # what a pool pays for in one fight, at the prices the shipped trees ask
# What the shipped trees' powers that strike do at a level (section 13), and how many turns go by until the next.
STRIKES = {1: (-14, 2), 5: (-20, 3), 9: (-32, 6)}
# How much of what stands against a hero of the level the called one is: one of three of a kind, one of two, a match.
CALLS = {"a third": 3, "a half": 2, "a match": 1}
HELPS = ("nothing", "strikes", *CALLS)


def _power(help_: str, level: int) -> Row:
    row = {"ability_id": "power:sim", "name": "Power", "kind": "active", "power": "magic", "cooldown_turns": STRIKES[level][1], "points": 4}
    if help_ == "strikes":
        return {**row, "harm": "heat", "carried_by": "itself", "effect_ops": [
            {"op": "resource_delta", "resource": "hp", "target": "enemy", "amount": STRIKES[level][0]}]}
    return {**row, "effect_ops": [], "leaves": {"kind": "summon", "creature": CALLED}}


def called_row(asked: tuple[str, str, int, int, int, int]) -> Row:
    """One standard fight, on open ground or in text, by a hero who strikes, and first uses their power when it is ready:
    one that strikes, one that calls a creature, or none."""
    help_, where, level, members, many, seeds = asked
    power = _power(help_, level)
    command = {"ability": ability_use.in_fight(power), "ability_name": "Power", "cost": 4}

    def ready(combat: Mapping[str, Any], turn: int, used: list[int]) -> bool:
        return (help_ != "nothing" and len(used) < USES and (not used or turn - used[-1] >= STRIKES[level][1] + 1)
                and (help_ == "strikes" or not summoning.servant_of(combat, "player")))

    def one(seed: int) -> Row:
        used: list[int] = []
        made = document(level, foe_of(level, many, members), weapon(4), members=members)
        made["simulation_state"]["campaign_mechanics"]["creatures"][CALLED] = {
            **foe_of(level, CALLS.get(help_, 1), 0), "definition_id": CALLED, "name": "Called"}
        if where == "map":
            def plays(play: GridFight, turn: int) -> None:
                if ready(play.combat, turn, used):
                    nearest = min(_standing(play), key=lambda foe: max(abs(a - b) for a, b in zip(play.who(foe)["cell"], play.field.hero, strict=True)))
                    if not play.do("ability", nearest if help_ == "strikes" else "", **command).refused:
                        used.append(turn)
                _blows(play)
            return map_fight_by(grid_fight(made, seed, FOES_AT[:many], rows=ROOMS["open"], hero=HERO_AT), plays)

        def says(combat: Mapping[str, Any], turn: int) -> Sequence[Row]:
            if not ready(combat, turn, used):
                return ()
            used.append(turn)
            return ({"action": "ability", **command},)
        return text_fight(_met_in_text(made, seed, many), seed, says)

    runs = [one(seed) for seed in range(seeds)]
    return {"help": help_, "where": where, "level": level, "members": members, "foes": many, **summary(runs)}


def _met_in_text(made: Row, seed: int, many: int) -> Row:
    """A fight without squares that has just begun, against ``many`` of the kind."""
    met = fight(made["simulation_state"], action="confront", target_ref=FOE, turn_key=f"{seed}")
    assert met is not None
    made, _ = reduce(made, met.changes)
    combat = made["simulation_state"]["combat_state"]
    first = next(key for key, row in combat["participants"].items() if row.get("side") == "enemy")
    for index in range(2, many + 1):
        name = f"{first.rsplit(':', 1)[0]}:{index}"
        combat["participants"][name] = {**deepcopy(combat["participants"][first]), "actor_id": name}
        combat["initiative_order"].append({"actor_id": name, "initiative": -index, "roll": 1, "bonus": 0})
    return made


def _called(seeds: int) -> list[tuple[Any, ...]]:
    return [(help_, where, level, members, many, seeds) for help_ in HELPS for where in ("map", "text") for level in LEVELS
            for members, many in STANDARD]


def _by_help(rows: Sequence[Row]) -> None:
    """What each help is worth on the map and in text: fights won, and the hero's health left."""
    for where in ("map", "text"):
        for help_ in HELPS:
            mine = [row for row in rows if (row["where"], row["help"]) == (where, help_)]
            won, left = (sum(row[key] for row in mine) / len(mine) for key in ("won", "left"))
            print(f"    {where:<5} {help_:<9} win {won:.3f}  left {left:.3f}   {'  '.join(f'''{row['won']:.2f}''' for row in mine)}")


def best(rows: Sequence[Row]) -> dict[str, Row]:
    """The habit that won most often in each standard fight, by its name."""
    found: dict[str, Row] = {}
    for row in rows:
        name = f"{row['room']} level {row['level']} party {row['members']} foes {row['foes']}"
        if name not in found or (row["won"], row["left"]) > (found[name]["won"], found[name]["left"]):
            found[name] = row
    return found


TABLES: dict[str, tuple[Callable[[Any], Row], Callable[[int], list[tuple[Any, ...]]]]] = {
    "bands": (band_row, _bands), "habits": (habit_row, _habits), "worth": (worth_row, _worths),
    "called": (called_row, _called)}
SHOWN = {"bands": lambda rows: _against_the_baseline(rows), "habits": _by_habit, "worth": _by_worth, "called": _by_help}


def measure(name: str, *, seeds: int, jobs: int = 1) -> list[Row]:
    row, asked = TABLES[name]
    if jobs <= 1:
        return [row(one) for one in asked(seeds)]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(row, asked(seeds), chunksize=2))


def _against_the_baseline(rows: Sequence[Row]) -> None:
    """Each standard fight now and before the plan: the mean over the rooms, which is what the band is asked of, and then
    what each room gives where it has moved by more than twice the band."""
    before = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    keys = ("won", "left", "rounds")
    means: dict[str, list[tuple[Row, Row]]] = {}
    for name, row in best(rows).items():
        means.setdefault(name.split(" ", 1)[1], []).append((row, {**dict.fromkeys(keys, 0), **before.get(name, {})}))
    for name, pairs in means.items():
        now, then = ([sum(pair[index][key] for pair in pairs) / len(pairs) for key in keys] for index in (0, 1))
        print(f"{name:<24} win {now[0]:.3f} (was {then[0]:.3f})  left {now[1]:.2f} (was {then[1]:.2f})  rounds {now[2]:.1f}"
              f" (was {then[2]:.1f})  longest {max(row['longest'] for row, _ in pairs)}"
              f"  {'in the band' if abs(now[0] - then[0]) <= BAND else 'OUT OF THE BAND'}")
        for row, was in pairs:
            if abs(row["won"] - was["won"]) > 2 * BAND:
                print(f"    {row['room']:<10} win {row['won']:.2f} (was {was['won']:.2f})  by {row['habit']} (was {was.get('habit', '-')})")


if __name__ == "__main__":
    given = sys.argv[1:]
    many_seeds = int(given.pop(0)) if given and given[0].isdigit() else 40
    if "--write-baseline" in given:
        kept = {name: {key: row[key] for key in ("habit", "won", "left", "rounds", "longest")}
                for name, row in best(measure("bands", seeds=many_seeds, jobs=JOBS)).items()}
        BASELINE.write_text(json.dumps(kept, indent=1) + "\n", encoding="utf-8")
    else:
        for table in given or list(TABLES):
            print(f"-- {table}")
            SHOWN[table](measure(table, seeds=many_seeds, jobs=JOBS))
