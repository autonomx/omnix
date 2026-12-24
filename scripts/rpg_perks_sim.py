"""What the perks are worth (docs/rpg/design/perks-and-styles.md, 11 and 13).

``styles`` plays the standard fights of ``rpg_tactics_sim`` (four rooms, alone and with two companions) at levels 5 and
9, with a hero whose skill never changes: with no perks, with each style's perks before its mastery and with it, and
with each fight perk by itself. The styles are read from the world bundles, so a new one is measured as it is written.
What is asked of it: no style is more than ten points of won fights from another.

``hours`` lets a skilled hero do one different thing after another for a day, with ``quick_work`` and without, and counts
the checks, the practice and the experience in one hour of the world's time. What is asked: no more than twice as much.

    python scripts/rpg_perks_sim.py [seeds] [styles|hours ...]
"""
from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rpg_points_sim import Row, document, grid_fight, map_fight_by, summary, weapon  # noqa: E402
from rpg_tactics_sim import FOES_AT, HABITS, HERO_AT, ROOMS, STANDARD, foe_of  # noqa: E402

from app.apps.rpg.foundation.state import changes as c, reduce  # noqa: E402
from app.apps.rpg.rules import checks, perks  # noqa: E402
from tests.support.rpg_grid import GridFight  # noqa: E402

BUNDLES = ROOT / "resources" / "examples" / "rpg" / "world-bundles"
SKILL = "skill:sim"
FIGHTS = tuple(name for name, kept in perks.KEEPS.items() if kept.needs != perks.CHECK)
HABITS_HERE = ("stand and strike", "let them come", "stand and shoot")
LEVELS = (5, 9)
PEOPLE = 24 * 12 + 1  # as many as can be asked in a day
JOBS = 6
APART = 0.10  # how far one style may be from another
Given = tuple[tuple[str, bool], ...]


# -- who has what --------------------------------------------------------------------------------------------------------
def _perk(keeps: str, stronger: bool) -> Row:
    return {"ability_id": f"sim:{keeps}:{stronger}", "name": keeps, "keeps": keeps, "skill_id": SKILL, "stronger": stronger}


def kits() -> dict[str, Given]:
    """Each set of perks that is measured, by its name: the worlds' fight styles, and each fight perk alone."""
    found: dict[str, Given] = {"no perks": ()}
    for tree in sorted(BUNDLES.glob("*/progression-tree.json")):
        styles: dict[str, list[Row]] = {}
        for ability in json.loads(tree.read_text(encoding="utf-8"))["abilities"]:
            if ability.get("style") and ability.get("keeps") in FIGHTS:
                styles.setdefault(ability["style"], []).append(ability)
        for style, rows in sorted(styles.items()):
            rows.sort(key=lambda row: row["tier"])
            found[f"{style}, before mastery"] = tuple((row["keeps"], bool(row.get("stronger"))) for row in rows[:-1])
            found[f"{style}, whole"] = tuple((row["keeps"], bool(row.get("stronger"))) for row in rows)
    for keeps in FIGHTS:
        for stronger in (False, True) if perks.KEEPS[keeps].stronger else (False,):
            found[f"only {keeps}{' (stronger)' if stronger else ''}"] = ((keeps, stronger),)
    return found


# -- the fights ----------------------------------------------------------------------------------------------------------
def fight_in(room: str, level: int, members: int, many: int, seed: int, given: Given, *, shoots: bool) -> GridFight:
    made = document(level, foe_of(level, many, members), weapon(4, shoots=shoots), members=members)
    player = made["simulation_state"]["player_state"]
    player["skills"] = {SKILL: {"level": 4, "xp": 0, "attribute": "strength", "role": "weapon", "words": ["sword", "bow"]}}
    player["growth"] = {"perks": [_perk(*one) for one in given]}
    return grid_fight(made, seed, FOES_AT[:many], rows=ROOMS[room], hero=HERO_AT)


def style_row(asked: tuple[str, Given, str, str, int, int, int, int]) -> Row:
    name, given, habit, room, level, members, many, seeds = asked
    plays, shoots = HABITS[habit]
    runs = [map_fight_by(fight_in(room, level, members, many, seed, given, shoots=shoots), plays) for seed in range(seeds)]
    return {"kit": name, "habit": habit, "room": room, "level": level, "members": members, "foes": many, **summary(runs)}


def _styles(seeds: int) -> list[tuple[Any, ...]]:
    return [(name, given, habit, room, level, members, many, seeds) for name, given in kits().items()
            for level in LEVELS for members, many in STANDARD for room in ROOMS for habit in HABITS_HERE]


def _mean(rows: Sequence[Row], key: str) -> float:
    return sum(row[key] for row in rows) / len(rows)


def _show_styles(rows: Sequence[Row]) -> None:
    """Each kit's fights by hand, alone and with companions, beside the hero with no perks, and with a bow."""
    sizes = [(level, party) for level in LEVELS for party in (0, 2)]
    print(f"{'':<34}" + "".join(f"  level {level} party {party}  " for level, party in sizes) + "   all    left  rounds   with a bow")
    whole: dict[str, float] = {}
    for name in kits():
        mine = [row for row in rows if row["kit"] == name]
        hand, bow = ([row for row in mine if HABITS[row["habit"]][1] is shoots] for shoots in (False, True))
        each = [_mean([row for row in hand if (row["level"], row["members"]) == size], "won") for size in sizes]
        print(f"{name:<34}" + "".join(f"{won:>18.3f} " for won in each)
              + f"  {_mean(hand, 'won'):.3f}  {_mean(hand, 'left'):.3f}  {_mean(hand, 'rounds'):.1f}     {_mean(bow, 'won'):.3f}")
        if name.endswith(", whole"):
            whole[name] = _mean(hand, "won")
    apart = max(whole.values()) - min(whole.values())
    print(f"styles are {apart:.3f} apart: {'in the band' if apart <= APART else 'OUT OF THE BAND'}")


# -- the hours -----------------------------------------------------------------------------------------------------------
def _asker(lift: int, quick: bool) -> Row:
    """A hero in a street of people, each of whom can be asked once."""
    made = document(5, foe_of(1, 1, 0), weapon(4))
    simulation = made["simulation_state"]
    simulation["environment"] = {"absolute_minutes": 9 * 60}
    people = {f"npc:p{index}": {"name": f"P{index}"} for index in range(PEOPLE)}
    simulation["world_model"]["npcs"].update(people)
    simulation["world_model"]["locations"]["loc:road"]["present_npcs"] = list(people)
    player = simulation["player_state"]
    player["skills"] = {SKILL: {"level": 4, "xp": 0, "attribute": "charisma", "role": "check", "checks": ["persuade"],
                                "ranks": [{"rank": 1, "effects": [{"effect": "check", "amount": lift}]}]}}
    player["growth"] = {"perks": [_perk("quick_work", False)] if quick else []}
    return made


def hour_row(asked: tuple[int, int, bool, int]) -> Row:
    """A day with ``quick_work`` or without: each try is at somebody new, so none repeats one before."""
    lift, difficulty, quick, seeds = asked
    done = practice = experience = spent = 0
    for seed in range(seeds):
        made, turn, minutes = _asker(lift, quick), 0, 0
        while minutes < 24 * 60:
            simulation = made["simulation_state"]
            simulation["player_state"]["skills"][SKILL].update(level=4, xp=0)  # the hero never grows
            outcome = checks.check(simulation, "persuade", f"npc:p{turn}", turn_key=f"{seed}:{turn}", difficulty=difficulty,
                                   second_chance=True, quick_work=True)
            practice += sum(change.xp for change in outcome.changes if isinstance(change, c.SkillProgressed))
            experience += sum(change.amount for change in outcome.changes if isinstance(change, c.ExperienceGained))
            made, _ = reduce(made, [*outcome.changes, c.TimeAdvanced(ticks=-(-outcome.minutes // 10), minutes=outcome.minutes)])
            made["simulation_state"]["environment"]["absolute_minutes"] = 9 * 60 + minutes + outcome.minutes
            done, turn, minutes = done + 1, turn + 1, minutes + outcome.minutes
        spent += minutes
    hours = spent / 60
    return {"lift": lift, "difficulty": difficulty, "quick": quick, "checks": done / hours, "practice": practice / hours,
            "experience": experience / hours}


def _hours(seeds: int) -> list[tuple[Any, ...]]:
    return [(lift, difficulty, quick, max(1, seeds // 10)) for lift in (2, 6, 10) for difficulty in (10, 13, 16)
            for quick in (False, True)]


def _show_hours(rows: Sequence[Row]) -> None:
    by = {(row["lift"], row["difficulty"], row["quick"]): row for row in rows}
    print("lift  difficulty   checks an hour   practice an hour   experience an hour   times as much practice, experience")
    for (lift, difficulty, quick), row in by.items():
        if quick:
            was = by[lift, difficulty, False]
            pairs = "   ".join(f"{was[key]:>6.2f} -> {row[key]:<6.2f}" for key in ("checks", "practice", "experience"))
            print(f"{lift:>4}  {difficulty:>10}   {pairs}   "
                  + ", ".join(f"{row[key] / was[key]:.2f}" if was[key] else "-" for key in ("practice", "experience")))


TABLES = {"styles": (style_row, _styles, _show_styles), "hours": (hour_row, _hours, _show_hours)}


def measure(name: str, *, seeds: int, jobs: int = 1) -> list[Row]:
    row, asked, _show = TABLES[name]
    if jobs <= 1:
        return [row(one) for one in asked(seeds)]
    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(row, asked(seeds), chunksize=4))


def main(given: list[str]) -> None:
    seeds = int(given.pop(0)) if given and given[0].isdigit() else 40
    for name in given or list(TABLES):
        print(f"-- {name}")
        TABLES[name][2](measure(name, seeds=seeds, jobs=JOBS))


if __name__ == "__main__":
    main(sys.argv[1:])
