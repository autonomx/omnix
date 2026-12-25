"""Fight players who differ in one habit each (docs/rpg/design/edge-reactions-and-sustain.md, 7; action-points.md, 8).

``rpg_balance_sim`` plays a whole campaign with a player who strikes, flees and drinks potions; ``rpg_party_balance``
charges every turn. Neither says whether an edge, a weakness struck every turn or a habit of movement pays. Here each
player has one habit, alone and beside companions, against foes of the hero's level, through the pipeline's own rule
(``rules/combat/fight.fight``) under seeded turn keys. It reports the win rate, the fight's length, the health left, the
share of rolls that had an edge (by whose roll and by cause) and how often the foe lost a turn. A cause counts as
measured only when it came up: its count is in the report. Trying a check again is no fight, so it has a table of its own.

    python scripts/rpg_fight_players.py [seeds]
"""
from __future__ import annotations

import statistics
import sys
from collections import Counter
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rpg_party_balance import MATCHED, MIXED_TACTICS, campaign, whole_turn  # noqa: E402

from app.apps.rpg.rules.ability_use import FightEffect  # noqa: E402

MOST_ROUNDS = 60
WEAKNESS = [{"trigger_tag": "fire", "condition": "stunned", "effect": "stun"}]
BOW = {"item_id": "item:bow", "name": "Longbow", "qty": 1, "tags": ["ranged"],
       "equipment": {"slot": "main_hand", "stats": {"damage_min": 2, "damage_max": 8}}}
ARROWS = {"item_id": "ammo:arrow", "name": "Arrows", "qty": 999, "definition_id": "ammo:arrow",  # never out of them
          "gear": {"definition_id": "ammo:arrow", "kind": "ammunition", "ammunition": "arrow"}}
SHARP_BLOW = FightEffect(strikes=True, damage_bonus=2, accuracy_bonus=2, heal=0, hinder=0, hinder_turns=0)
Command = dict[str, Any]
Habit = Callable[[Mapping[str, Any], int], list[Command]]  # the fight as it stands, the hero's turn -> its commands
# After a turn's commands its points go into blows, unless one of them ended it (``rpg_party_balance.whole_turn``).


def _strike(_combat: Mapping[str, Any], _turn: int) -> list[Command]:
    return []


def _strike_once(_combat: Mapping[str, Any], _turn: int) -> list[Command]:
    return [{"action": "attack"}, {"action": "end_turn"}]


def _hold_back(_combat: Mapping[str, Any], turn: int) -> list[Command]:
    return [{"action": "end_turn"}] if turn else []


def _charge(_combat: Mapping[str, Any], _turn: int) -> list[Command]:
    return [{"action": "charge"}]


def _defend_when_hurt(combat: Mapping[str, Any], turn: int) -> list[Command]:
    hero = combat.get("participants", {}).get("player", {})
    hurt = turn and int(hero.get("hp") or 0) < 0.4 * int(hero.get("max_hp") or 1)
    return [{"action": "defend"}] if hurt and turn % 2 else []


def _defend_by_turns(_combat: Mapping[str, Any], turn: int) -> list[Command]:
    return [{"action": "defend"}] if turn and turn % 2 else []


def _use_ability(_combat: Mapping[str, Any], turn: int) -> list[Command]:
    """A sharp blow whenever its cooldown of two turns is over."""
    return [{"action": "ability", "ability": SHARP_BLOW, "ability_name": "Sharp Blow"}] if turn % 3 == 0 else []


def _step_away_and_shoot(_combat: Mapping[str, Any], turn: int) -> list[Command]:
    return [{"action": "fall_back"}] if turn and turn % 2 else []


def _step_away_and_charge(_combat: Mapping[str, Any], turn: int) -> list[Command]:
    return [{"action": "fall_back" if turn % 2 else "charge"}]


def _strike_the_weakness(_combat: Mapping[str, Any], _turn: int) -> list[Command]:
    return [{"action": "attack", "weakness": "fire"}]


HABITS: dict[str, tuple[Habit, dict[str, Any]]] = {  # the habit, and how its campaign is set up
    "strike": (_strike, {}),
    "strike once, hold the rest": (_strike_once, {}),
    "hold back": (_hold_back, {}),
    "charge": (_charge, {}),
    "defend when hurt": (_defend_when_hurt, {}),
    "defend by turns": (_defend_by_turns, {}),
    "use an ability": (_use_ability, {}),
    "shoot, a foe beside": (_strike, {"bow": True}),
    "fall back and shoot": (_step_away_and_shoot, {"bow": True}),
    "fall back and charge": (_step_away_and_charge, {}),
    "one companion flanks": (_strike, {"flank": 1}),
    "every companion flanks": (_strike, {"flank": 3}),
    "strike the weakness": (_strike_the_weakness, {"weak": True}),
    "saw the foe first": (_strike, {"seen_first": True}),
}


def _campaign(level: int, members: int, *, tactics: str, setup: Mapping[str, Any]) -> dict[str, Any]:
    document = campaign(level, members, grown=True, tactics=tactics)
    simulation = document["simulation_state"]
    player = simulation["player_state"]
    if setup.get("bow"):
        player["inventory_state"]["items"] += [dict(BOW), dict(ARROWS)]
        player["inventory_state"]["equipment"]["main_hand"] = BOW["item_id"]
    for row in player["party_state"]["companions"][:int(setup.get("flank") or 0)]:
        row["stance"] = "flank"
    if setup.get("weak"):
        simulation["campaign_mechanics"]["creatures"] = {
            key: {**row, "vulnerabilities": WEAKNESS} for key, row in simulation["campaign_mechanics"]["creatures"].items()}
    return document


def one_fight(habit: str, level: int, members: int, foe: str, seed: int) -> dict[str, Any]:
    """One fight to its end: won, its rounds, the share of health left, and what its log says."""
    plays, setup = HABITS[habit]
    document = _campaign(level, members, tactics=MIXED_TACTICS[seed % len(MIXED_TACTICS)], setup=setup)
    turn, commands = None, 0
    for count in range(MOST_ROUNDS):
        combat = document["simulation_state"].get("combat_state") or {}
        document, turn, played = whole_turn(document, foe, f"{seed}:{count}", plays(combat, count),
                                            seen_first=bool(setup.get("seen_first")))
        commands += played
        if turn.ended:
            break
    combat = document["simulation_state"]["combat_state"]
    rows, log = combat["participants"], combat.get("combat_log") or []
    edges: Counter[tuple[str, str]] = Counter()
    blows: Counter[str] = Counter()
    for entry in log:
        if entry.get("kind") not in {"attack", "parting_blow", "reaction"}:
            continue
        actor = entry.get("actor_id")
        who = "hero" if actor == "player" else "foe" if rows.get(actor, {}).get("side") == "enemy" else "companion"
        blows[who] += 1
        if entry.get("edge"):
            edges[(who, entry["edge"])] += 1
    hero = rows["player"]
    ended = turn.ended if turn is not None else ""
    return {"commands": commands / (count + 1), "won": ended in {"victory", "foe_fled"}, "rounds": int(combat.get("round") or 1), "blows": blows, "edges": edges,
            "left": max(0, int(hero.get("hp") or 0)) / max(1, int(hero.get("max_hp") or 1)) if ended != "defeat" else 0.0,
            "weakness": sum(1 for entry in log if entry.get("kind") == "weakness"),
            "lost_turns": sum(1 for entry in log if entry.get("kind") == "lost_turn")}


def _row(habit: str, members: int, seeds: int) -> dict[str, Any]:
    runs = [one_fight(habit, level, members, foe, seed) for foe, level in MATCHED for seed in range(seeds)]
    blows: Counter[str] = Counter()
    edges: Counter[tuple[str, str]] = Counter()
    for run in runs:
        blows.update(run["blows"])
        edges.update(run["edges"])
    return {
        "habit": habit, "members": members, "win_rate": round(sum(run["won"] for run in runs) / len(runs), 3),
        "median_rounds": statistics.median(run["rounds"] for run in runs),
        "left": round(sum(run["left"] for run in runs) / len(runs), 3),
        "foe_blows": round(blows["foe"] / len(runs), 2), "blows": round(blows["hero"] / len(runs), 2),
        "commands": round(sum(run["commands"] for run in runs) / len(runs), 2),
        "weakness": round(sum(run["weakness"] for run in runs) / len(runs), 2),
        "lost_turns": round(sum(run["lost_turns"] for run in runs) / len(runs), 2),
        "edges": {f"{who} {edge}": round(count / max(1, blows[who]), 3) for (who, edge), count in sorted(edges.items())},
    }


def measure(*, seeds: int = 40, sizes: tuple[int, ...] = (0, 2), habits: tuple[str, ...] = tuple(HABITS),
            jobs: int = 1) -> list[dict[str, Any]]:
    """Each habit over the matched foes, for each party size; ``jobs`` processes side by side."""
    asked = [(habit, members, seeds) for members in sizes for habit in habits
             if members or "companion" not in habit]
    if jobs <= 1:
        return [_row(*row) for row in asked]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(_row, *zip(*asked, strict=True)))


def tried_again(*, seeds: int = 400) -> dict[str, dict[str, float]]:
    """The four results of a first try and a second within two hours, over every bonus from 0 to 6 at each difficulty:
    the second as two points harder, and as the lower of two dice."""
    from app.apps.rpg.foundation.core.d20 import DISADVANTAGE, roll_d20
    from app.apps.rpg.rules.checks import DIFFICULTIES, band_of

    counts: dict[str, Counter[str]] = {"first": Counter(), "+2 difficulty": Counter(), "again, disadvantage": Counter()}
    for seed in range(seeds):
        for bonus in range(7):
            for difficulty in DIFFICULTIES.values():
                for name, harder, gives in (("first", 0, ()), ("+2 difficulty", 2, ()), ("again, disadvantage", 0, (DISADVANTAGE,))):
                    natural = roll_d20(f"again|{seed}|{bonus}|{difficulty}", gives=gives).natural
                    counts[name][band_of(natural + bonus - difficulty - harder, natural)] += 1
    return {name: {band: round(row[band] / sum(row.values()), 3) for band in ("strong", "success", "cost", "failure")}
            for name, row in counts.items()}


if __name__ == "__main__":
    for row in measure(seeds=int(sys.argv[1]) if len(sys.argv) > 1 else 40, jobs=8):
        print(f"party {row['members']}  {row['habit']:<24} win {row['win_rate']:.2f}  rounds {row['median_rounds']:>4}"
              f"  left {row['left']:.2f}  commands {row['commands']:.2f}  foe blows {row['foe_blows']:>5}  weakness {row['weakness']:.2f}"
              f"  lost turns {row['lost_turns']:.2f}  edges {row['edges']}")
    for name, bands in tried_again().items():
        print(f"{name:<16} {bands}")
