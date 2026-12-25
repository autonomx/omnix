"""The party balance simulation (docs/rpg/design/party.md, "Balance simulation"; step 4).

A hero of level L, with a sword and mail, fights one of Aurelia's creatures of level L (its author's bestiary: the
deeper the place, the stronger what lives there) beside a party of 0 to 3 members, each "grown" (the hero's level less
one, every path pick a hit, mail handed over) or not (level 1, their calling's numbers alone). The fight is the
pipeline's own rule (``rules/combat/fight.fight``), the hero striking as often as each turn's points pay for (charging
a foe not beside them, combat.md part 3), played to its end under seeded turn keys; nothing touches a database. The foe fights by each of
``MIXED_TACTICS`` in turn (combat.md part 4: a run of mixed tactics). It reports, for each make-up: the median rounds
(EV-2's ordinary fight is 3 to 5), the win rate, the share of the party's lost health each member took, the share of
the foe's blows aimed at its main target, and how often a member is brought down, the foe yields or flees. Member
deaths wait for "Companions can die" (party.md, step 7); a member brought down is counted instead.

    python scripts/rpg_party_balance.py            # the table
"""
from __future__ import annotations

import json
import statistics
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.apps.rpg.foundation.state import reduce  # noqa: E402
from app.apps.rpg.rules.combat.fight import FightTurn  # noqa: E402
from tests.support.rpg_fights import fight  # noqa: E402
from app.apps.rpg.rules.combat.fighters import member_health, member_level  # noqa: E402
from app.apps.rpg.rules.player.progression import level_growth  # noqa: E402

BESTIARY = ROOT / "resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate/play-sections.json"
MATCHED = (("creature:sky-manta", 4), ("creature:glass-wight", 5), ("creature:rootbound-knight", 6))
ROLES = ("soldier", "scout", "scholar")  # front, front and keeps_back (combat.md, part 1); no protector, who takes the
# blows aimed at the hero by design
STATS = {"strength": 12, "dexterity": 12, "constitution": 12, "intelligence": 10, "wisdom": 10, "charisma": 10}
HERO_BASE_HP = 30
MOST_ROUNDS = 60
ORDINARY_ROUNDS = (3, 5)  # EV-2's pacing target for an ordinary fight's median
MIXED_TACTICS = ("nearest", "weakest", "avenge", "caster")  # a run's foes, one tactics each in turn
SWORD = {"item_id": "item:longsword", "name": "Longsword", "qty": 1,
         "equipment": {"slot": "main_hand", "stats": {"damage_min": 2, "damage_max": 8}}}
MAIL = {"item_id": "item:mail", "name": "Mail", "qty": 1, "equipment": {"slot": "body", "stats": {"armor": 2}}}


def foes() -> dict[str, dict[str, Any]]:
    rows = json.loads(BESTIARY.read_text(encoding="utf-8"))["bestiary"]
    return {row["id"]: {"definition_id": row["id"], "name": row["id"].split(":")[1].replace("-", " ").title(),
                        **row["stats"]} for row in rows if "stats" in row}


def campaign(level: int, members: int, *, grown: bool, tactics: str = "") -> dict[str, Any]:
    """A campaign on the road: the hero at ``level`` and ``members`` companions, grown or not; its creatures fight by
    ``tactics`` when given."""
    hp = HERO_BASE_HP + (level - 1) * level_growth({"stats": STATS})["hp"]
    player: dict[str, Any] = {
        "location_id": "loc:road", "rest_point": "loc:inn", "level": level, "xp": 0, "xp_to_next": 100,
        "stats": dict(STATS), "hp": hp, "resources": {"hp": {"current": hp, "max": hp}},
        "inventory_state": {"items": [dict(SWORD), dict(MAIL)], "currency": {"gold": 1},
                            "equipment": {"main_hand": SWORD["item_id"], "body": MAIL["item_id"]}}}
    npcs: dict[str, dict[str, Any]] = {}
    rows = []
    for index in range(members):
        npc_id, role = f"npc:m{index}", ROLES[index]
        npcs[npc_id] = {"name": f"M{index}", "role": role}
        at = member_level(level) if grown else 1
        most = member_health(npcs[npc_id], at)
        row: dict[str, Any] = {"npc_id": npc_id, "name": f"M{index}", "role": role, "hp": most, "max_hp": most,
                               "status": "active", "kind": "companion", "stance": "follow", "orders": "follow",
                               "level": at}
        if grown:
            row["picks"] = [{"level": mark, "pick": "hit"} for mark in (3, 5, 7, 9) if mark <= at]
            row["inventory"] = {"items": [{**MAIL, "owner": "hero"}], "equipment": {"armour": MAIL["item_id"]}}
        rows.append(row)
    player["party_state"] = {"companions": rows}
    return {"state": {"turn_count": 3, "player": {"level": level}}, "manifest": {}, "runtime_state": {},
            "simulation_state": {
                "location_id": "loc:road", "campaign_rules": {"hardcore": False},
                "campaign_mechanics": {"creatures": {key: {**row, **({"tactics": tactics} if tactics else {})}
                                                     for key, row in foes().items()}},
                "world_model": {"items": [], "start_location_id": "loc:inn", "npcs": npcs,
                                "locations": {"loc:road": {"name": "Road", "present_npcs": []},
                                              "loc:inn": {"name": "Inn", "present_npcs": []}}},
                "player_state": player}}


def _health(document: dict[str, Any]) -> dict[str, int]:
    player = document["simulation_state"]["player_state"]
    rows = player["party_state"]["companions"]
    return {"player": int(player["resources"]["hp"]["current"]), **{row["npc_id"]: int(row["hp"]) for row in rows}}


def _log(document: dict[str, Any]) -> dict[str, Any]:
    """What the fight's log says of the foe's blows, members down, and the foe yielding or fleeing."""
    combat = document["simulation_state"]["combat_state"]
    rows = combat["participants"]
    aimed: dict[str, int] = {}
    for entry in combat.get("combat_log") or ():
        if entry.get("kind") in {"attack", "parting_blow"} and rows.get(entry.get("actor_id"), {}).get("side") == "enemy":
            aimed[entry["target_id"]] = aimed.get(entry["target_id"], 0) + 1
    foe = next(row for row in rows.values() if row.get("side") == "enemy")
    return {"aimed": aimed, "downed": sum(1 for actor, row in rows.items() if actor != "player"
                                          and row.get("side") == "party" and int(row.get("hp") or 0) <= 0),
            "yielded": foe.get("status") == "yielded", "fled": foe.get("status") == "fled"}


KEEP_STRIKING = ({"action": "keep_striking"}, {"action": "charge"}, {"action": "close_in"}, {"action": "keep_striking"},
                 {"action": "end_turn"})


def whole_turn(document: dict[str, Any], foe: str, turn_key: str, commands: Sequence[Mapping[str, Any]] = (),
               **asked: Any) -> tuple[dict[str, Any], FightTurn, int]:
    """The hero's whole turn (action-points.md): the ``commands`` in order, then blows for as long as the points last (a
    foe out of reach is charged or closed in on first), and the turn ended. What is refused is passed over. The document
    after it, the last command's turn, and how many commands were played."""
    done, played = None, 0
    for count, command in enumerate((*commands, *KEEP_STRIKING)):
        turn = fight(document["simulation_state"], target_ref=foe, turn_key=f"{turn_key}:{count}", **asked, **command)
        assert turn is not None
        if turn.refused:
            continue
        document, _ = reduce(document, turn.changes)
        done, played = turn, played + 1
        if not turn.open:
            break
    assert done is not None and not done.open, done
    return document, done, played


def one_fight(level: int, members: int, foe: str, seed: int, *, grown: bool, tactics: str = "") -> dict[str, Any]:
    document = campaign(level, members, grown=grown, tactics=tactics)
    before = _health(document)
    for count in range(MOST_ROUNDS):
        document, turn, _ = whole_turn(document, foe, f"{seed}:{count}")
        if turn.ended:
            after = _health(document)
            return {"rounds": count + 1, "won": turn.ended in {"victory", "foe_fled"}, "ended": turn.ended,
                    "lost": {who: max(0, before[who] - after.get(who, before[who])) for who in before},
                    **_log(document)}
    return {"rounds": MOST_ROUNDS, "won": False, "lost": {}, "aimed": {}, "downed": 0, "yielded": False,
            "fled": False}


def measure(*, seeds: int = 40, sizes: tuple[int, ...] = (0, 1, 2, 3)) -> list[dict[str, Any]]:
    """Each level-matched foe, party size and growth: median rounds, win rate, and the most any one member took of
    the party's lost health."""
    table = []
    for foe, level in MATCHED:
        for members in sizes:
            for grown in (False, True):
                runs = [one_fight(level, members, foe, seed, grown=grown,
                                  tactics=MIXED_TACTICS[seed % len(MIXED_TACTICS)]) for seed in range(seeds)]
                lost: dict[str, int] = {}
                for run in runs:
                    for who, amount in run["lost"].items():
                        lost[who] = lost.get(who, 0) + amount
                total = sum(lost.values())
                aimed: dict[str, int] = {}
                for run in runs:
                    for who, count in run["aimed"].items():
                        aimed[who] = aimed.get(who, 0) + count
                table.append({"foe": foe, "level": level, "members": members, "grown": grown,
                              "median_rounds": statistics.median(run["rounds"] for run in runs),
                              "win_rate": round(sum(run["won"] for run in runs) / len(runs), 3),
                              "most_taken_share": round(max(lost.values()) / total, 3) if total else 0.0,
                              "main_target_share": round(max(aimed.values()) / sum(aimed.values()), 3) if aimed else 0.0,
                              "downed_rate": round(sum(run["downed"] for run in runs) / len(runs), 3),
                              "yield_rate": round(sum(run["yielded"] for run in runs) / len(runs), 3),
                              "flee_rate": round(sum(run["fled"] for run in runs) / len(runs), 3)})
    return table


if __name__ == "__main__":
    for row in measure():
        print(f"{row['foe']:<28} L{row['level']} party {row['members']} {'grown ' if row['grown'] else 'level1'}"
              f"  rounds {row['median_rounds']:>4}  win {row['win_rate']:.2f}  most taken {row['most_taken_share']:.2f}"
              f"  main target {row['main_target_share']:.2f}  downed {row['downed_rate']:.2f}"
              f"  fled {row['flee_rate']:.2f}")
