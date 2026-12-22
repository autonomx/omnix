"""Fights of a hero who lives by powers against one who lives by weapons (docs/rpg/design/powers.md, 14).

``rpg_fight_players`` gives one hero one habit. Here two heroes of one world's tree, a warrior and a mage by its paths,
have the same level, points and common gear, and play the same seeds: each uses what its path taught it whenever it is
ready and paid for, and strikes with what it has in hand for the rest of its turn. It reports the win rates, their
difference with the margin of the matched pairs, and what the wins cost.

    python scripts/rpg_power_fights.py [seeds]
"""
from __future__ import annotations

import json
import math
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rpg_party_balance import KEEP_STRIKING, STATS, campaign  # noqa: E402

from app.apps.rpg.foundation.state.changes import TurnPlayed  # noqa: E402
from app.apps.rpg.foundation.state.reducer import reduce  # noqa: E402
from app.apps.rpg.rules import ability_use, creature_kinds  # noqa: E402
from app.apps.rpg.rules.combat.fight import fight  # noqa: E402
from app.apps.rpg.rules.player import growth, progression  # noqa: E402
from app.apps.rpg.rules.player import tree as growth_tree  # noqa: E402

WORLD = ROOT / "resources/examples/rpg/world-bundles/the-market-road/progression-tree.json"
LEVELS = (1, 3, 6, 9)
MOST_TURNS = 40
POOL = 40  # what a hero's stamina and mana begin at
FOE = "creature:even-foe"
# How much more health and harm than the level curve's foe has, so that a hero with weapons wins about two fights in three.
HARD = {level: (1.5, 2.5) for level in LEVELS}
PACK = {level: (0.7, 1.5) for level in LEVELS}
# A path's own attribute and what it buys, the first it can afford each time; the rest goes into the attribute.
PATHS: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "warrior": ("strength", ("ability:cleave", "skill:swordsmanship", "skill:defense", "ability:champion"),
                ("cleave", "power_strike")),
    "mage": ("intelligence", ("ability:fireball", "ability:frost_ward", "skill:arcana", "ability:archmage"),
             ("archmage", "fireball", "frost_ward", "magic_missile", "arcane_dart", "arcane_dart")),
}


def hero(path_id: str, level: int) -> dict[str, Any]:
    """A campaign whose hero grew along ``path_id`` to ``level``."""
    tree = growth_tree.normalized_tree(json.loads(WORLD.read_text(encoding="utf-8")), source="world")
    attribute, wanted, _ = PATHS[path_id]
    document = campaign(level, 0, grown=True)
    player = document["simulation_state"]["player_state"]
    player["stats"] = {**STATS, attribute: 14}
    gains = progression.level_growth({**player, "resources": {name: {"max": POOL} for name in ("hp", "stamina", "mana")}})
    for name in ("stamina", "mana"):
        most = POOL + (level - 1) * gains[name]
        player["resources"][name] = {"current": most, "max": most}
    document["state"]["player"] = player
    document["state"] = growth.seat_state(document["state"], tree, path=path_id)
    document["simulation_state"]["player_state"] = document["state"]["player"]
    for row in player_of(document)["skills"].values():
        row["practiced"] = level  # practice keeps pace with the levels
    left = True
    while left:
        left = False
        for choice in (*wanted, f"attribute:{attribute}", "attribute:constitution"):
            spent = progression.spend(document, choice)
            if not spent.refused:
                document, _ = reduce(document, spent.changes)
                left = True
                break
    return document


def player_of(document: Mapping[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]["player_state"]


def foes(level: int, count: int, *, resists: str = "") -> dict[str, Any]:
    """``count`` foes for a hero of ``level``: a hard one at their level, or a pack whose members are weaker. The plain
    foe of the level curve loses to anybody, and a fight nobody can lose shows no difference (``HARD``)."""
    numbers = creature_kinds.numbers_at({"definition_id": FOE, "name": "Even Foe", "level": level}, level)
    health, damage = (HARD[level] if count == 1 else PACK[level])
    numbers = {**numbers, "hp": max(4, round(numbers["hp"] * health)),
               **{key: max(1, round(numbers[key] * damage)) for key in ("damage_min", "damage_max")}}
    numbers["max_hp"] = numbers["hp"]
    row = {"definition_id": FOE, "name": "Even Foe", **numbers}
    return {**row, **({"harm": {"resists": [resists]}} if resists else {}), **({"group_size": count} if count > 1 else {})}


def _commands(document: Mapping[str, Any], path_id: str) -> list[dict[str, Any]]:
    """The path's abilities that are ready and paid for, the strongest first."""
    known = {row["ability_id"]: row for row in ability_use.known(document)}
    return [known[name] for name in PATHS[path_id][2] if name in known]


def play(path_id: str, level: int, count: int, seed: int, *, resists: str = "") -> dict[str, Any]:
    """One fight to its end."""
    document = hero(path_id, level)
    simulation = document["simulation_state"]
    row = foes(level, count, resists=resists)
    simulation["campaign_mechanics"]["creatures"] = {FOE: row}
    before = {name: int(pool["current"]) for name, pool in simulation["player_state"]["resources"].items()}
    ended, turns, dealt = "", 0, 0
    band = tuple({**row, "actor_id": f"{FOE}:{index}", "name": f"Even Foe {index + 1}", "side": "enemy", "status": "active",
                  "creature_kind": "beast"} for index in range(count)) if count > 1 else ()
    for turns in range(1, MOST_TURNS + 1):
        order: list[Any] = [*_commands(document, path_id), *KEEP_STRIKING]
        for number, command in enumerate(order):
            simulation, spent, asked = document["simulation_state"], [], command
            if "ability_id" in command:
                if ability_use.not_ready(document, command):
                    continue
                spent = ability_use.spend(document, command)
                asked = {"action": "ability", "ability": ability_use.in_fight(command), "ability_name": command["name"],
                         "cost": ability_use.price(command, 4)}
            paid = reduce(document, spent)[0] if spent else document
            fighting = (simulation.get("combat_state") or {}).get("active")
            opened = {"band": band} if band and not fighting else {}
            done = fight(paid["simulation_state"], target_ref=FOE if not band else "Even Foe", **opened,
                         turn_key=f"{seed}:{turns}:{number}", **asked)
            if done is None or done.refused:
                continue
            document, _ = reduce(paid, done.changes)
            if "ability_id" in command:
                dealt += 1
            ended = done.ended
            if not done.open:
                break
        if ended:
            break
        document, _ = reduce(document, [TurnPlayed(played_turns=turns)])
    after = document["simulation_state"]["player_state"]["resources"]
    share = {name: max(0, int(after[name]["current"])) / max(1, before[name]) for name in before}
    return {"won": ended in {"victory", "foe_fled"}, "turns": turns, "left": share, "used": dealt}


def compare(level: int, count: int, seeds: int, *, resists: str = "") -> dict[str, Any]:
    """Both paths over the same seeds: the difference in points of fights won, and its margin from the pairs."""
    runs = {path_id: [play(path_id, level, count, seed, resists=resists if path_id == "mage" else "") for seed in range(seeds)]
            for path_id in PATHS}
    pairs = [int(mage["won"]) - int(warrior["won"]) for mage, warrior in zip(runs["mage"], runs["warrior"], strict=True)]
    mean = sum(pairs) / seeds
    spread = math.sqrt(sum((pair - mean) ** 2 for pair in pairs) / max(1, seeds - 1) / seeds)
    told = {path_id: {"won": round(100 * sum(run["won"] for run in rows) / seeds, 1),
                      "turns": round(sum(run["turns"] for run in rows) / seeds, 1),
                      "used": round(sum(run["used"] for run in rows) / seeds, 1),
                      "left": {name: round(sum(run["left"][name] for run in rows if run["won"])
                                           / max(1, sum(run["won"] for run in rows)), 2) for name in ("hp", "stamina", "mana")}}
            for path_id, rows in runs.items()}
    return {"level": level, "foes": count, "resists": resists, "difference": round(100 * mean, 1),
            "margin": round(196 * spread, 1), **told}


def _asked(row: tuple[int, int, int, str]) -> dict[str, Any]:
    return compare(row[0], row[1], row[2], resists=row[3])


def measure(seeds: int, *, jobs: int = 1) -> list[dict[str, Any]]:
    asked = [(level, count, seeds, resists) for count, resists in ((1, ""), (3, ""), (1, "blast")) for level in LEVELS]
    if jobs <= 1:
        return [_asked(row) for row in asked]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(_asked, asked))


if __name__ == "__main__":
    for found in measure(int(sys.argv[1]) if len(sys.argv) > 1 else 40, jobs=8):
        print(json.dumps(found))
