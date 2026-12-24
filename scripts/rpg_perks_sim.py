"""What the perks are worth (docs/rpg/design/perks-and-styles.md, 11 and 13).

``styles`` plays the standard fights of ``rpg_tactics_sim`` (four rooms, alone and with two companions) at levels 5 and
9, with a hero whose skill never changes: with no perks, with each style's perks before its mastery and with it, and
with each fight perk by itself. The styles are read from the world bundles, so a new one is measured as it is written.
What is asked of it: no style is more than ten points of won fights from another at any level, alone or with companions,
and no perk takes a hero out of the band of 0.55 to 0.90 who is in it without. The hero here holds nothing, so
``keep_hold`` can show no worth.

``early`` plays the same fights at level 2, with a skill of rank 2 and the perks a hero can have by then. What is asked:
no more rounds than without them.

``hours`` lets a skilled hero do one different thing after another for a day, with ``quick_work`` and without, and counts
the checks, the practice and the experience in one hour of the world's time. What is asked: no more than twice as much.

    python scripts/rpg_perks_sim.py [seeds] [styles|early|hours ...]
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
from app.apps.rpg.rules.player import tree  # noqa: E402
from tests.support.rpg_grid import GridFight  # noqa: E402

BUNDLES = ROOT / "resources" / "examples" / "rpg" / "world-bundles"
SKILL = "skill:sim"
FIGHTS = tuple(name for name, kept in perks.KEEPS.items() if kept.needs != perks.CHECK)
HABITS_HERE = ("stand and strike", "let them come", "stand and shoot")
LEVELS, EARLY = (5, 9), 2
PARTIES = (0, 2)
PEOPLE = 24 * 12 + 1  # as many as can be asked in a day
JOBS = 6
APART = 0.10  # how far one style may be from another
BAND = (0.55, 0.90)  # the share of these fights a hero should win
Given = tuple[tuple[str, bool], ...]


# -- who has what --------------------------------------------------------------------------------------------------------
def _perk(keeps: str, stronger: bool) -> Row:
    return {"ability_id": f"sim:{keeps}:{stronger}", "name": keeps, "keeps": keeps, "skill_id": SKILL, "stronger": stronger}


def kits() -> dict[str, Given]:
    """Each set of perks that is measured, by its name: the worlds' fight styles, and each fight perk alone."""
    found: dict[str, Given] = {"no perks": ()}
    for written in sorted(BUNDLES.glob("*/progression-tree.json")):
        styles: dict[str, list[Row]] = {}
        for ability in json.loads(written.read_text(encoding="utf-8"))["abilities"]:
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
def early_kits() -> dict[str, Given]:
    """What a hero of rank 2 can have: no perks, or one of the fight perks of tier 2."""
    return {"no perks": (), **{f"only {keeps}": ((keeps, False),) for keeps in FIGHTS if perks.KEEPS[keeps].tier == 2}}


def fight_in(room: str, level: int, members: int, many: int, seed: int, given: Given, *, shoots: bool) -> GridFight:
    made = document(level, foe_of(level, many, members), weapon(4, shoots=shoots), members=members)
    player = made["simulation_state"]["player_state"]
    player["skills"] = {SKILL: {"level": 2 if level == EARLY else 4, "xp": 0, "attribute": "strength", "role": "weapon", "words": ["sword", "bow"]}}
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


def _early(seeds: int) -> list[tuple[Any, ...]]:
    return [(name, given, habit, room, EARLY, members, many, seeds) for name, given in early_kits().items()
            for members, many in STANDARD for room in ROOMS for habit in HABITS_HERE]


def had_by(given: Given, level: int) -> bool:
    """Whether a hero of this level can have these perks: a tree asks for level 6 at tier 3 and level 9 at tier 4."""
    return all(level >= tree.TIER_LEVEL[4 if stronger else perks.KEEPS[keeps].tier] for keeps, stronger in given)


def _mean(rows: Sequence[Row], key: str) -> float:
    return sum(row[key] for row in rows) / len(rows)


def _show_styles(rows: Sequence[Row]) -> None:
    """Each kit's fights by hand, alone and with companions, beside the hero with no perks, and with a bow."""
    sizes = [(level, party) for level in LEVELS for party in PARTIES]
    print(f"{'':<34}" + "".join(f"  level {level} party {party}  " for level, party in sizes) + "   all    left  rounds   with a bow")
    won_by: dict[str, list[float]] = {}
    for name, given in kits().items():
        mine = [row for row in rows if row["kit"] == name]
        hand, bow = ([row for row in mine if HABITS[row["habit"]][1] is shoots] for shoots in (False, True))
        each = [_mean([row for row in hand if (row["level"], row["members"]) == size], "won") for size in sizes]
        marks = [" " if had_by(given, level) else "*" for level, _ in sizes]
        print(f"{name:<34}" + "".join(f"{won:>18.3f}{mark}" for won, mark in zip(each, marks))
              + f"  {_mean(hand, 'won'):.3f}  {_mean(hand, 'left'):.3f}  {_mean(hand, 'rounds'):.1f}     {_mean(bow, 'won'):.3f}")
        won_by[name] = each
    whole = [each for name, each in won_by.items() if name.endswith(", whole")]
    for at, (level, party) in enumerate(sizes):
        apart, plain = max(each[at] for each in whole) - min(each[at] for each in whole), won_by["no perks"][at]
        left = [f"{name} ({won_by[name][at]:.3f})" for name, given in kits().items()
                if had_by(given, level) and not BAND[0] <= won_by[name][at] <= BAND[1]]
        print(f"level {level} party {party}: styles are {apart:.3f} apart, {'as asked' if apart <= APART else 'TOO FAR'}; "
              + (f"the hero with no perks is out of the band ({plain:.3f})" if not BAND[0] <= plain <= BAND[1]
                 else f"OUT OF THE BAND: {', '.join(left)}" if left else "all in the band"))
    print("* more than a hero of that level can have, and not judged by the band")


def _show_early(rows: Sequence[Row]) -> None:
    """Early fights by hand: how long they last, and how often they are won."""
    print(f"{'':<34}" + "".join(f"  party {party}: won, rounds" for party in PARTIES))
    plain: dict[int, float] = {}
    for name in early_kits():
        cells = ""
        for party in PARTIES:
            hand = [row for row in rows if row["kit"] == name and row["members"] == party and not HABITS[row["habit"]][1]]
            rounds = _mean(hand, "rounds")
            longer = rounds > plain.setdefault(party, rounds)
            cells += f"{_mean(hand, 'won'):>16.3f}, {rounds:.2f}{'+' if longer else ' '}"
        print(f"{name:<34}{cells}")
    print("+ lasts longer than without")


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


TABLES = {"styles": (style_row, _styles, _show_styles), "early": (style_row, _early, _show_early),
          "hours": (hour_row, _hours, _show_hours)}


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
