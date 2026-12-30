"""How the balance simulation counts its fights (docs/rpg/improvements-after-vesper-9.md, section 2; Q-1078).

An *encounter* is every hostile one that opened. It is resolved favourably when its foes are beaten, give up or flee, or
are talked down, paid or slipped past; the hero running away, being taken in or losing isn't favourable. A *fight* is an
encounter in which a blow was struck, and ends one way of ``ENDINGS``. Each foe is counted by their own state; "killed"
only where the campaign records a death. Foes who are only passing by and are let pass are no encounter.

``Book`` follows one campaign, looking at the fight after every turn on the rules, so one that opens and ends within a
single line of the player's is counted too (``fights_started`` misses those). A campaign hands over its list; the shares
are worked out from the joined list of all of them, never from medians: one campaign has 6 to 9 fights in a hundred turns.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from typing import Any, Callable, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

# A fight's ending by the word the fight itself ends with.
_ENDED = {"enemy_side_defeated": "foes_beaten", "enemy_fled": "foes_fled", "party_fled": "hero_got_away",
          "party_side_defeated": "hero_lost", "went_quietly": "went_quietly",
          "asked_hearing": "asked_hearing", "bribed": "bribed"}
ENDINGS = ("foes_beaten", "foes_fled", "hero_got_away", "hero_lost", "went_quietly", "asked_hearing", "bribed", "other",
           "going_on")
_FAVOURABLE = frozenset({"enemy_side_defeated", "enemy_fled", "talked_down", "paid_toll", "evaded"})
TO_THE_END = frozenset({"foes_beaten", "hero_lost"})  # one side was defeated

# After 100 turns and after 500 alike (first values, but for the rounds and potions, which are EV-2's).
TARGETS = {"ordinary_rounds": (3, 5), "past_10_share": (0.0, 0.10), "past_20_share": (0.0, 0.01),
           "boss_potion_share": (0.0, 0.25)}
# The simulated hero never leaves the regions nearest the start, whose creatures stay at level 1 to 4 in Aurelia however
# high the hero rises: by turn 500 they are outgrown at level 10 or 11, and one that falls in two rounds is no fault.
OUTGROWN_FROM, OUTGROWN_ROUNDS = 500, (2, 5)
MEASURED_FROM = 20  # fewer boss fights fought to the end than this are "not measured", which isn't a pass
BOSS_SET = 4  # the bosses each campaign's hero is set against alone: half of them break off, and a median needs the rest
COMPANY_SET = 2  # and with each size of company, whose fights are nearly all fought to the end
# How many rounds a boss takes, by how many companions are with the hero (after-hollowmere-plan.md, 4e; Q-1147).
COMPANY_ROUNDS = {0: (8, 12), 1: (6, 10), 2: (6, 10), 3: (5, 8)}
COMPANY = ("soldier", "smith", "scholar")  # a fighter, a hardy one, and one who is neither (fighters.calling_rank)
_ORDINARY = ("ordinary_rounds", "past_10_share", "past_20_share")


def _combat(document: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(document.get("simulation_state")).get("combat_state"))


def _enemies(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [row for row in map(_d, _d(combat.get("participants")).values()) if _s(row.get("side")) == "enemy"]


def _foes(document: Mapping[str, Any], combat: Mapping[str, Any]) -> dict[str, int]:
    """Each foe by their own state."""
    people = _d(_d(_d(document.get("simulation_state")).get("world_model")).get("npcs"))
    states: Counter[str] = Counter()
    for row in _enemies(combat):
        status = _s(row.get("status"))
        if _d(people.get(_s(row.get("npc_id")))).get("dead") is True:
            states["killed"] += 1
        elif status == "yielded":
            states["gave_up"] += 1
        elif int(row.get("hp") or 0) <= 0:
            states["beaten"] += 1
        else:
            states["fled" if status == "fled" else "standing"] += 1
    return dict(states)


def _ending(combat: Mapping[str, Any]) -> str:
    if combat.get("active") is True:
        return "going_on"
    ending = _ENDED.get(_s(combat.get("ended_reason")), "other")
    hero = _d(_d(combat.get("participants")).get("player"))
    if ending == "hero_got_away" and int(hero.get("hp") or 0) <= 0:
        return "hero_lost"  # carried off by the others
    return ending


class Book:
    """One campaign's encounters, in the order they opened."""

    def __init__(self, document: Mapping[str, Any]) -> None:
        self._rows: dict[str, dict[str, Any]] = {}
        combat = _combat(document)
        self._before = {_s(combat.get("encounter_id"))} if combat.get("active") is not True else set()

    def see(self, document: Mapping[str, Any], *, drank: bool = False) -> None:
        """The campaign after a turn on the rules; ``drank``: the hero drank a potion in it."""
        from app.apps.rpg.rules.combat.afflictions import is_boss
        from app.apps.rpg.rules.combat.ways_out import blooded

        combat = _combat(document)
        key = _s(combat.get("encounter_id"))
        if not key or key in self._before:
            return
        row = self._rows.setdefault(key, {"foe": _s(_d((_enemies(combat) or [{}])[0]).get("name")) or "?",
                                          "potion_rounds": set()})
        if row.get("over"):  # its record stays until the next one opens
            return
        now = int(combat.get("round") or 1)
        if drank:
            row["potion_rounds"].add(now)
        row.update(struck=bool(row.get("struck")) or blooded(combat), reason=_s(combat.get("ended_reason")),
                   ending=_ending(combat), rounds=now, over=combat.get("active") is not True,
                   boss=any(map(is_boss, _enemies(combat))), foes=_foes(document, combat))

    def rows(self) -> list[dict[str, Any]]:
        """The list a campaign hands over, as it stands now."""
        return [{**deepcopy(row), "potion_rounds": len(row["potion_rounds"])}
                for row in self._rows.values() if row["reason"] != "let_pass"]


def _share(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def _middle(values: Iterable[int]) -> float | None:
    ordered = sorted(values)
    if not ordered:
        return None
    half = len(ordered) // 2
    return float(ordered[half]) if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def _under(values: Iterable[int], share: float) -> int | None:
    """The length ``share`` of the fights stay within."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, -(-int(share * 100) * len(ordered) // 100) - 1))] if ordered else None


def fights_report(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The figures over the joined list, each with the count it is a share of."""
    met = [dict(row) for row in rows]
    fought = [row for row in met if row["struck"]]
    ended = [row for row in fought if row["over"]]
    ordinary, boss = [row for row in fought if not row["boss"]], [row for row in fought if row["boss"]]
    finished = {name: [row["rounds"] for row in kind if row["ending"] in TO_THE_END]
                for name, kind in (("ordinary", ordinary), ("boss", boss))}
    lengths = [row["rounds"] for row in ordinary]
    states: Counter[str] = Counter()
    for row in met:
        states.update(row["foes"])
    endings = Counter(row["ending"] for row in ended)
    by_foe: dict[str, Counter[str]] = {}
    for row in fought:
        by_foe.setdefault(row["foe"], Counter())[row["ending"]] += 1
    closed = [row for row in met if row["over"]]
    return {
        "encounters": len(met), "fights": len(fought),
        "favourable_share": _share(sum(row["reason"] in _FAVOURABLE for row in met), len(met)),
        "without_a_blow": dict(Counter(row["reason"] for row in closed if not row["struck"])),
        "fights_ended": len(ended), "endings": {key: _share(endings[key], len(ended)) for key in ENDINGS if endings[key]},
        "foes": dict(states), "by_foe": {foe: dict(rows) for foe, rows in sorted(by_foe.items())},
        "ordinary_fights": len(ordinary), "ordinary_to_the_end": len(finished["ordinary"]),
        "ordinary_rounds": _middle(finished["ordinary"]),
        "past_10_share": _share(sum(one > 10 for one in lengths), len(lengths)),
        "past_20": sum(one > 20 for one in lengths),
        "past_20_share": _share(sum(one > 20 for one in lengths), len(lengths)),
        "rounds_95": _under(lengths, 0.95), "longest": max(lengths, default=None),
        **boss_report(boss),
    }


def boss_report(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    fought = [row for row in rows if row["struck"]]
    finished = [row["rounds"] for row in fought if row["ending"] in TO_THE_END]
    return {"boss_fights": len(fought), "boss_to_the_end": len(finished), "boss_rounds": _middle(finished),
            "boss_potion_share": _share(sum(row["potion_rounds"] for row in fought), sum(row["rounds"] for row in fought)),
            "boss_endings": dict(Counter(row["ending"] for row in fought))}


def missed(report: Mapping[str, Any], *, fixed_bosses: Mapping[int, Mapping[str, Any]], turns: int = 100) -> list[str]:
    """The targets the figures after so many ``turns`` miss. Bosses are judged on the fixed set of them, since how long one takes hangs
    on who is with the hero (the ones met in play are only reported); a size of company with too few fought to the end is
    "not measured", which isn't a pass."""
    late = {"ordinary_rounds": OUTGROWN_ROUNDS} if turns >= OUTGROWN_FROM else {}
    found = [_against(report, key, late.get(key)) for key in _ORDINARY]
    for size, rounds in COMPANY_ROUNDS.items():
        bosses, who = _d(fixed_bosses.get(size)), f"with {size} companion{'s' * (size > 1)}" if size else "alone"
        if int(bosses.get("boss_to_the_end") or 0) < MEASURED_FROM:
            found.append(f"boss fights {who} not measured: {int(bosses.get('boss_to_the_end') or 0)} to the end in the "
                         f"fixed set, {MEASURED_FROM} are needed")
            continue
        found += [f"{line} ({who})" if (line := _against(bosses, key, within)) else ""
                  for key, within in (("boss_rounds", rounds), ("boss_potion_share", None))]
    return [line for line in found if line]


def _against(report: Mapping[str, Any], key: str, within: tuple[int, int] | None = None) -> str:
    low, high = within or TARGETS[key]
    value = report.get(key)
    if value is None:
        return f"{key} not measured"
    return "" if low <= value <= high else f"{key} {value} is outside {low}-{high}"


# -- the fixed set of boss fights --------------------------------------------------------------------------------------


def boss_set(document: Mapping[str, Any], number: int) -> dict[int, list[dict[str, Any]]]:
    """One campaign's share of the fixed set, by how many are with the hero: its hero as they stand, alone and with one,
    two and three companions, against each of ``BOSS_SET`` bosses in turn (``COMPANY_SET`` of them with company)."""
    out: dict[int, list[dict[str, Any]]] = {}
    for size in COMPANY_ROUNDS:
        together = with_company(document, size)
        many = COMPANY_SET if size else BOSS_SET
        met = (against_a_boss(together, number * many + one) for one in range(many))
        out[size] = [row for row in met if row is not None]
    return out


def with_company(document: Mapping[str, Any], size: int) -> dict[str, Any]:
    """The campaign with ``size`` middling companions beside the hero and nobody else: a fighter, a hardy one and one of
    neither, in that order, a level behind, their picks taken by themselves, with no more than what they brought."""
    from app.apps.rpg.rules.combat.fighters import member_health, member_level
    from app.apps.rpg.foundation.state.member_path import picks_waiting
    from app.apps.rpg.rules.ecology import hero_level
    from app.apps.rpg.rules.party.paths import their_picks

    ready = deepcopy(dict(document))
    simulation = ready["simulation_state"]
    level, rows = member_level(hero_level(simulation)), []
    for role in COMPANY[:size]:
        person = {"name": role.title(), "role": role}
        row: dict[str, Any] = {"npc_id": f"npc:boss-set-{role}", **person, "status": "active", "kind": "companion",
                               "stance": "follow", "orders": "follow", "level": level}
        simulation["world_model"]["npcs"][row["npc_id"]] = dict(person)
        waiting = picks_waiting(row)
        row["picks"] = [{"level": mark, "pick": pick}
                        for mark, pick in zip(waiting, their_picks(simulation, row, waiting), strict=True)]
        most = member_health(person, level) + 2 * sum(one["pick"] == "health" for one in row["picks"])
        rows.append({**row, "hp": most, "max_hp": most})
    simulation["player_state"]["party_state"] = {**_d(simulation["player_state"].get("party_state")), "companions": rows}
    return ready


def against_a_boss(document: Mapping[str, Any], number: int, *, most_turns: int = 60) -> dict[str, Any] | None:
    """The hero of a campaign as it stands, rested and out of any fight, against a boss of their level: one of the wild
    creatures of their world, raised as a site's last room raises it (enemies.md, 7), where it lives. ``None`` when the
    world holds none that fits."""
    from rpg_balance_sim import _command, _whole_turn

    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.combat.fight import Opening, open_fight
    from app.apps.rpg.rules.ecology import definitions, hero_level, is_unique
    from app.apps.rpg.rules.exploration import _as_boss

    ready = _rested(document)
    simulation = ready["simulation_state"]
    fits = [one for key, row in sorted(definitions(simulation).items()) if not is_unique(row)
            if (one := _as_boss(simulation, key)) is not None]
    if not fits:
        return None
    # A boss is met at the hero's level + 1. A creature of the low country can't be raised so far for a hero who has
    # outgrown it, and no site of theirs would end with it: the set keeps to those nearest that level.
    highest = max(row["level"] for row in fits)
    fits = [row for row in fits if row["level"] >= min(highest, hero_level(simulation))]
    opened = open_fight(simulation, Opening(encounter={"members": [fits[number % len(fits)]], "context": "defending"}),
                        turn_key=f"boss-set:{number}")
    if opened is None or opened.refused:
        return None
    book = Book(ready)
    ready, _ = reduce(ready, opened.changes)
    book.see(ready)
    for turn in range(1, most_turns + 1):
        if _combat(ready).get("active") is not True:
            break
        ready, played = _whole_turn(ready, _command(ready, turn), turn, book)
        if not played:
            break
    rows = book.rows()
    return rows[0] if rows else None


def _rates(rows: Mapping[str, list[int]]) -> dict[str, float]:
    return {key: round(won / fought, 3) for key, (won, fought) in sorted(rows.items()) if fought}


def enemy_measures(tally: Any, turns: int, _median: Callable[[list[Any]], Any]) -> dict[str, Any]:
    """Section 17's measures of the enemies met (the whole encounter's, not each creature's)."""
    return {
        "creatures_per_100": round(len(tally.met) * 100 / turns, 2),
        "at_home_share": round(tally.at_home / tally.creatures_met, 3) if tally.creatures_met else None,
        "ranks_met": dict(sorted(tally.ranks.items())), "group_sizes": dict(sorted(tally.group_sizes.items())),
        "win_rate_by_rank": _rates(tally.by_rank), "win_rate_by_region": _rates(tally.by_region),
        "hp_lost_per_encounter": _median(tally.hp_lost), "leaders_met": dict(sorted(tally.leaders.items())),
        "quiet_share": round(tally.quiet_turns / tally.wild_turns, 3) if tally.wild_turns else None,
        "boss_win_rate": round(tally.boss_won / tally.boss_fought, 3) if tally.boss_fought else None,
        "boss_hp_lost": _median(tally.boss_hp_lost),
    }


def _rested(document: Mapping[str, Any]) -> dict[str, Any]:
    ready = deepcopy(dict(document))
    simulation = ready["simulation_state"]
    simulation["combat_state"] = {}
    player = simulation["player_state"]
    pool = _d(_d(player.get("resources")).get("hp"))
    if pool:
        pool["current"] = pool.get("max")
        player["resources"]["hp"] = pool
        player["hp"] = pool.get("max")
    for row in _l(_d(player.get("party_state")).get("companions")):
        if isinstance(row, dict) and row.get("max_hp"):
            row["hp"] = row["max_hp"]
    return ready


__all__ = ["BOSS_SET", "Book", "COMPANY_ROUNDS", "ENDINGS", "MEASURED_FROM", "TARGETS", "against_a_boss", "boss_report",
           "boss_set", "enemy_measures", "fights_report", "missed", "with_company"]
