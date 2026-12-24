"""What an animal at the hero's side is worth in a fight (docs/rpg/design/living-nature.md, 5.5 and 13).

The same fights as ``rpg_party_balance.py``: a hero of level L against one of Aurelia's creatures of level L, alone, with
one grown companion, and with each beast of Aurelia's that may be won, at 70 trust and the level a won one has, told to
guard or not. It prints the win rate, the median rounds, the share of the hero's health a fight takes, the share of the foe's
blows aimed at the animal or the companion, and how often that one is brought down.

    python scripts/rpg_animal_balance.py [seeds]
"""
from __future__ import annotations

import json
import statistics
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rpg_party_balance as party  # noqa: E402

from app.apps.rpg.foundation.state import reduce  # noqa: E402
from app.apps.rpg.foundation.state.changes import AnimalJoined  # noqa: E402
from app.apps.rpg.rules.nature import animals, winning  # noqa: E402


def _beasts() -> list[dict[str, Any]]:
    rows = json.loads(party.BESTIARY.read_text(encoding="utf-8"))["bestiary"]
    made = [{**{key: value for key, value in row.items() if key not in {"id", "stats"}}, **row.get("stats", {}),
             "definition_id": row["id"], "name": row.get("name") or row["id"].split(":")[1].replace("-", " ").title()} for row in rows]
    return [row for row in made if winning.tameable({}, row)]


def _with_animal(document: dict[str, Any], beast: dict[str, Any], *, guards: bool) -> dict[str, Any]:
    document["simulation_state"]["campaign_mechanics"]["creatures"][beast["definition_id"]] = beast
    row = animals.first_row(document["simulation_state"], beast, trust="won", day=0).animal
    return reduce(document, [AnimalJoined(animal={**row, "trust": 70, "guards": guards})])[0]


def fights(make: Callable[[int, str], dict[str, Any]], beside: str, *, seeds: int) -> dict[str, float]:
    won, rounds, lost, aimed, blows, downed, runs = 0, [], 0.0, 0, 0, 0, 0
    for foe, level in party.MATCHED:
        for seed in range(seeds):
            document = make(level, party.MIXED_TACTICS[seed % len(party.MIXED_TACTICS)])
            most = party._health(document)["player"]
            count, turn = 0, None
            for count in range(party.MOST_ROUNDS):
                document, turn, _ = party.whole_turn(document, foe, f"{seed}:{count}")
                if turn.ended:
                    break
            runs += 1
            won += turn is not None and turn.ended in {"victory", "foe_fled"}
            rounds.append(count + 1)
            combat = document["simulation_state"]["combat_state"]
            left = int(combat["participants"]["player"].get("hp") or 0)
            lost += (most - left) / most
            log = party._log(document)
            who = next((one for one in combat["participants"] if one.startswith(beside)), "") if beside else ""
            aimed, blows = aimed + log["aimed"].get(who, 0), blows + sum(log["aimed"].values())
            downed += bool(who) and int(combat["participants"][who].get("hp") or 0) <= 0
    return {"win": won / runs, "rounds": statistics.median(rounds), "lost": lost / runs, "aimed": aimed / max(1, blows),
            "downed": downed / runs}


def table(*, seeds: int) -> Iterator[tuple[str, dict[str, float]]]:
    rows: list[tuple[str, Callable[[int, str], dict[str, Any]], str]] = [
        ("the hero alone", lambda level, tactics: party.campaign(level, 0, grown=False, tactics=tactics), ""),
        ("one grown companion", lambda level, tactics: party.campaign(level, 1, grown=True, tactics=tactics), "npc:")]
    for beast in _beasts():
        for guards in (False, True):
            rows.append((f"{beast['name']}{', guarding' if guards else ''}", lambda level, tactics, beast=beast, guards=guards: _with_animal(
                party.campaign(level, 0, grown=False, tactics=tactics), beast, guards=guards), "animal:"))
    for name, make, beside in rows:
        yield name, fights(make, beside, seeds=seeds)


def main() -> None:
    for name, row in table(seeds=int(sys.argv[1]) if len(sys.argv) > 1 else 40):
        print(f"{name:<34} win {row['win']:.2f}  rounds {row['rounds']:>4}  health lost {row['lost']:.2f}"
              f"  blows aimed at it {row['aimed']:.2f}  brought down {row['downed']:.2f}", flush=True)


if __name__ == "__main__":
    main()
