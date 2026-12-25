"""How fast a hero grows, for four ways of spending points (docs/rpg/design/perks-and-styles.md, 3.1;
docs/rpg/improvements-after-vesper-9.md, section 4).

A simulated player plays whole campaigns, each until level 9 or ``--turns`` turns: ``rpg_balance_sim``'s ordinary one,
or (``--player fights``) one that goes looking for fights with its path's own weapon (``rpg_pacing_fighter``). Points go

- ``today``: where that player puts them (a waiting skill, then strength or dexterity, then an ability);
- ``skills``: a skill whose bar is full, then an ability, then an attribute;
- ``evenly``: a skill, an ability and an attribute in turn, a kind with nothing to buy passing;
- ``abilities``: an ability, then the skill the next one asks for, then any other skill, then an attribute.

Within a kind the opening path's weapon skill comes before other skills, that path's abilities before others by level
and id, and strength and dexterity take turns. When it is an ability's turn and only points are missing, they are
saved. For each way it reports when each skill's bar filled and how long the rank waited for its point, the practice
lost, where the points went, when the skill the hero fought with most reached rank 4 (Q-1056), and whether at level 9
the opening path's last ability was open and could be paid for. The target: that skill reaches rank 4 by level 8 in 8
of 10 campaigns in which a blow landed with it in at least one turn in five. The opening path's own weapon
skill is what the points go to first, but a hero may never hold its weapon: Vesper-9's opens on firearms with a knife
in hand.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_pacing_measure.py --world vesper-9 --campaigns 20 --out pacing.json

The database is only where the campaign is launched; it is played in memory, with no model call.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "scripts", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import rpg_balance_sim as sim  # noqa: E402
import rpg_pacing_fighter as fighter  # noqa: E402

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s  # noqa: E402

WORLDS = ("aurelia", "vesper-9", "starter")
WAYS = ("today", "skills", "evenly", "abilities")
PLAYERS = ("ordinary", "fights")
WANTED_LEVEL, LAST_LEVEL, WANTED_RANK = 8, 9, 4
LANDED, MEASURED, MEETS = 0.20, 10, 0.80  # turns that land a blow; campaigns for a way to count; how many must meet it
OLD_TURNS = 500  # figures kept only to compare with older ones


class _Reached(Exception):
    """The campaign came to the level it was played for."""


class Spender:
    """One campaign's order of buying."""

    def __init__(self, way: str) -> None:
        self.way, self.bought = way, (0, 0, 0)
        self.turn = 0  # evenly: whose turn it is among skill, ability, attribute

    def line(self, session: Mapping[str, Any]) -> str:
        """The line that spends a point now, or "" to keep it."""
        from app.apps.rpg.rules.player import progression

        player = sim._player(session)
        if int(player.get("unspent_points") or 0) <= 0:
            return ""
        bought = progression.growth_of(player)["bought"]
        counts = (sum(bought["skills"].values()), len(bought["abilities"]), sum(bought["attributes"].values()))
        if self.way == "evenly" and counts != self.bought:
            self.turn = (next(at for at in range(3) if counts[at] != self.bought[at]) + 1) % 3
        self.bought = counts
        kinds = {"skills": ("skill", "ability", "attribute"), "abilities": ("ability", "wanted", "skill", "attribute"),
                 "evenly": tuple(("skill", "ability", "attribute")[(self.turn + step) % 3] for step in range(3))}
        for kind in kinds[self.way]:
            line = {"skill": self._skill, "wanted": self._wanted, "ability": self._ability,
                    "attribute": self._attribute}[kind](session)
            if line is not None:
                return line
        return ""

    def _skill(self, session: Mapping[str, Any]) -> str | None:
        from app.apps.rpg.rules.player import progression

        player, main = sim._player(session), main_skill(session)
        ready = [skill for skill in sorted(_d(player.get("skills")), key=lambda skill: (skill != main, skill))
                 if not progression.skill_needs(player, skill)]
        return _put_in(player, ready[0]) if ready else None

    def _wanted(self, session: Mapping[str, Any]) -> str | None:
        """The skill the next ability asks for, when its next rank can be bought."""
        from app.apps.rpg.rules.player import progression

        player = sim._player(session)
        for ability, needs in _abilities(session):
            wanted = _s(_d(ability.get("requires_skill")).get("skill_id"))
            if wanted and any(need == "rank" for need, _ in needs):
                return _put_in(player, wanted) if not progression.skill_needs(player, wanted) else None
        return None

    def _ability(self, session: Mapping[str, Any]) -> str | None:
        for ability, needs in _abilities(session):
            if not needs:
                return f"learn {_s(ability.get('name'))}"
            if {need for need, _ in needs} == {"point"}:
                return ""  # only points are missing: they are saved for it
        return None

    def _attribute(self, session: Mapping[str, Any]) -> str | None:
        from app.apps.rpg.rules.player import progression

        player = sim._player(session)
        raised = progression.growth_of(player)["bought"]["attributes"]
        for name in sorted(("strength", "dexterity"), key=lambda name: (raised.get(name, 0), name != "strength")):
            if not progression.attribute_needs(player, name):
                return f"raise my {name}"
        return None


def _put_in(player: Mapping[str, Any], skill: str) -> str:
    return f"put a point in {_s(_d(_d(player.get('skills')).get(skill)).get('name')) or skill}"


def _tree(session: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(session.get("state")).get("ability_tree"))


def _path(session: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.player import progression

    return progression.growth_of(sim._player(session))["path_id"]


def _abilities(session: Mapping[str, Any]) -> list[tuple[dict[str, Any], list[tuple[str, str]]]]:
    """The abilities the hero doesn't have, the opening path's first, by level and id, each with what it needs."""
    from app.apps.rpg.rules.player import progression
    from app.apps.rpg.rules.player import tree as growth_tree

    own = _path(session)
    rows = sorted(growth_tree.abilities(_tree(session)).values(),
                  key=lambda row: (_s(row.get("path_id")) != own, int(row.get("level_required") or 1),
                                   _s(row["ability_id"])))
    found = [(row, progression.ability_needs(session, _s(row["ability_id"]))) for row in rows]
    return [(row, needs) for row, needs in found if not any(need == "owned" for need, _ in needs)
            and not progression.closed_by(session, _s(row["ability_id"]))]


def main_skill(session: Mapping[str, Any]) -> str:
    """The weapon skill of the opening path, else the hero's best weapon skill."""
    from app.apps.rpg.rules.player import tree as growth_tree

    own = _path(session)
    held = _d(sim._player(session).get("skills"))
    on_path = [skill for skill, row in sorted(growth_tree.skills(_tree(session)).items())
               if _s(row.get("path_id")) == own and _s(row.get("role")) == "weapon" and skill in held]
    return on_path[0] if on_path else growth_tree.weapon_skill(held, set())


class Watch:
    """What one campaign shows as it is played."""

    def __init__(self, session: Mapping[str, Any]) -> None:
        self.main = main_skill(session)
        self.turn = 0
        self.levels: dict[int, int] = {}
        self.ranks: dict[str, dict[int, dict[str, int]]] = {}  # skill -> rank -> the turn it was earned, bought, level
        self.offered: dict[str, int] = {}
        self.kept: dict[str, int] = {}
        self.blows: dict[str, int] = {}  # weapon skill -> turns in which a blow landed with it
        self.waits: dict[str, int] = {}  # turns in which a rank waited for its point
        self.at_500: dict[str, Any] = {}
        self.document: Mapping[str, Any] = session
        self.landed: set[str] = set()  # this turn's

    def practised(self, skill: str, amount: int, row: Mapping[str, Any], changes: list[Any]) -> None:
        self.offered[skill] = self.offered.get(skill, 0) + amount
        if changes:
            after = {"practiced": changes[0].practiced, "xp": changes[0].xp}
            self.kept[skill] = self.kept.get(skill, 0) + min(amount, max(0, _earned(after) - _earned(row)))

    def seen(self, document: Mapping[str, Any]) -> None:
        """The state after a turn."""
        from app.apps.rpg.rules.player import progression

        self.turn += 1
        self.document = document
        for skill in self.landed:
            self.blows[skill] = self.blows.get(skill, 0) + 1
        self.landed = set()
        player = sim._player(document)
        level = int(player.get("level") or 1)
        self.levels.setdefault(level, self.turn)
        for skill, row in _d(player.get("skills")).items():
            bought, earned = int(_d(row).get("level") or 0), progression.practiced_to(_d(row))
            self.waits[skill] = self.waits.get(skill, 0) + (earned > bought)
            for rank in range(1, earned + 1):
                record = self.ranks.setdefault(skill, {}).setdefault(rank, {"earned": self.turn})
                if rank <= bought and "bought" not in record:
                    record.update(bought=self.turn, level=level)
        if self.turn == OLD_TURNS:
            main = _d(_d(player.get("skills")).get(self.used()))
            self.at_500 = {"level": level, "main_rank": int(main.get("level") or 0),
                           "lost_share": self.lost(), "bought": self._bought(player)}

    def used(self) -> str:
        """The skill most of the hero's blows landed with."""
        return max(sorted(self.blows), key=lambda skill: self.blows[skill], default=self.main)

    def lost(self) -> float:
        offered = sum(self.offered.values())
        return round(1 - sum(self.kept.values()) / offered, 3) if offered else 0.0

    def _bought(self, player: Mapping[str, Any]) -> dict[str, int]:
        from app.apps.rpg.rules.player import progression

        bought = progression.growth_of(player)["bought"]
        return {"skills": sum(bought["skills"].values()), "abilities": len(bought["abilities"]),
                "attributes": sum(bought["attributes"].values()), "waiting": int(player.get("unspent_points") or 0)}

    def report(self) -> dict[str, Any]:
        from app.apps.rpg.rules.player import progression

        player = sim._player(self.document)
        level = int(player.get("level") or 1)
        own = _path(self.document)
        from app.apps.rpg.rules.player import tree as growth_tree

        path = [row for row in growth_tree.abilities(_tree(self.document)).values() if _s(row.get("path_id")) == own]
        last = max(path, key=lambda row: (int(row.get("level_required") or 1), _s(row["ability_id"])), default={})
        wanted = progression.ability_needs(self.document, _s(last.get("ability_id"))) if last else []
        needs = [need for need, _ in wanted]
        used = self.used()
        fourth = _d(_d(self.ranks.get(used)).get(WANTED_RANK))
        return {
            "turns": self.turn, "level": level, "levels": self.levels, "path_skill": self.main,
            "used": used, "landed": round(self.blows.get(used, 0) / max(1, self.turn), 3),
            "lost_share": self.lost(), "offered": self.offered,
            "kept": self.kept, "waits": self.waits, "ranks": self.ranks, "bought": self._bought(player),
            "fourth_earned": fourth.get("earned"), "fourth_bought": fourth.get("bought"),
            "fourth_level": fourth.get("level"),
            "last_ability": _s(last.get("name")), "last_needs": needs if level >= LAST_LEVEL else None,
            "last_open": (set(needs) <= {"point", "owned"}) if level >= LAST_LEVEL else None,
            "last_paid": (set(needs) <= {"owned"}) if level >= LAST_LEVEL else None, "at_500": self.at_500}


def _earned(row: Mapping[str, Any]) -> int:
    """All the practice a skill's row holds: the bars it filled, and the one it is filling."""
    from app.apps.rpg.rules.player import tree as growth_tree

    filled = int(row.get("practiced") if row.get("practiced") is not None else row.get("level") or 0)
    return sum(growth_tree.practice_needed(rank) for rank in range(filled)) + int(row.get("xp") or 0)


def play(asked: tuple[dict[str, Any], str, int, int, str]) -> dict[str, Any]:
    """One campaign, spent in one way by one player, watched to its end."""
    session, way, number, turns, player = asked
    from app.apps.rpg.rules.combat import fight
    from app.apps.rpg.rules.player import progression

    state = _d(session.get("state"))
    session = {**session, "state": {**state, "turn_count": int(state.get("turn_count") or 0) + 1_000 * number}}
    if player == "fights":
        session = fighter.armed(session, main_skill(session))
    watch, spender = Watch(session), Spender(way)
    kept = (sim._point_to_spend, sim._whole_turn, progression.practice, fight._practice)

    def practice(simulation: Mapping[str, Any], skill: str, amount: int) -> Any:
        changes, lines = kept[2](simulation, skill, amount)
        held = _d(sim._player({"simulation_state": simulation}).get("skills"))
        if skill in held:
            watch.practised(skill, amount, _d(held.get(skill)), changes)
        return changes, lines

    def blows(simulation: Mapping[str, Any], turn: Mapping[str, Any]) -> Any:
        watch.landed |= {_s(skill) for skill in _l(turn.get("landed"))}
        return kept[3](simulation, turn)

    def whole_turn(document: dict[str, Any], text: str, turn: int, book: Any = None) -> tuple[dict[str, Any], bool]:
        after, played = kept[1](document, text, turn, book)
        watch.seen(after)
        if int(sim._player(after).get("level") or 1) >= LAST_LEVEL:
            raise _Reached
        return after, played

    sim._whole_turn, progression.practice, fight._practice = whole_turn, practice, blows
    if way != "today":
        sim._point_to_spend = spender.line
    ways = fighter.looking_for_fights(session, watch.main) if player == "fights" else nullcontext()
    try:
        with ways:
            sim.simulate(session, turns=turns, checkpoints=())
    except _Reached:
        pass
    finally:
        sim._point_to_spend, sim._whole_turn, progression.practice, fight._practice = kept
    return watch.report()


def judged(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """One way's campaigns together: its medians, and whether it meets the target for rank 4."""
    def middle(key: str) -> float | None:
        return sim._median([row[key] for row in rows if row.get(key) is not None])

    struck = [row for row in rows if row["landed"] >= LANDED]
    # One that stopped short of the level is not measured either way, or only those that had the rank would be counted.
    reached = [row for row in struck if any(level >= WANTED_LEVEL for level in row["levels"])]
    meets = [row for row in reached if row["fourth_level"] and row["fourth_level"] <= WANTED_LEVEL]
    ended = [row for row in rows if row["last_open"] is not None]
    offered = sum(sum(row["offered"].values()) for row in rows)
    skills = sorted({skill for row in rows for skill in row["offered"]})
    levels = {level: sim._median([row["levels"][level] for row in rows if level in row["levels"]])
              for level in range(2, 10)}
    gaps = [record["bought"] - record["earned"] for row in rows for ranks in row["ranks"].values()
            for record in ranks.values() if "bought" in record and record["bought"] > 1]
    return {
        "campaigns": len(rows), "used": sorted({row["used"] for row in rows}), "turns": middle("turns"),
        "level": middle("level"), "landed": middle("landed"), "levels_at_turn": levels,
        "lost_share": round(1 - sum(sum(row["kept"].values()) for row in rows) / max(1, offered), 3),
        "waited_for_a_point": sim._median(gaps),
        "bought": {key: sim._median([row["bought"][key] for row in rows])
                   for key in ("skills", "abilities", "attributes", "waiting")},
        "practice_by_skill": {skill: sim._median([row["kept"].get(skill, 0) for row in rows]) for skill in skills},
        "fourth_earned_turn": middle("fourth_earned"), "fourth_bought_turn": middle("fourth_bought"),
        "fourth_level": middle("fourth_level"), "measured": len(reached),
        "met": None if len(reached) < MEASURED else round(len(meets) / len(reached), 2),
        "meets_target": None if len(reached) < MEASURED else len(meets) >= MEETS * len(reached),
        "reached_level_9": len(ended), "last_open": sum(bool(row["last_open"]) for row in ended),
        "last_paid": sum(bool(row["last_paid"]) for row in ended),
        "at_500": {key: sim._median([row["at_500"][key] for row in rows if row["at_500"]])
                   for key in ("level", "main_rank", "lost_share")}}


def measure(session: Mapping[str, Any], *, ways: tuple[str, ...] = WAYS, campaigns: int = 20, turns: int = 2_500,
            jobs: int = 8, player: str = "ordinary") -> dict[str, dict[str, Any]]:
    """Every way's campaigns from one start."""
    asked = [(dict(session), way, number, turns, player) for way in ways for number in range(campaigns)]
    if jobs <= 1:
        rows = [play(one) for one in asked]
    else:
        with ProcessPoolExecutor(min(jobs, len(asked))) as pool:
            rows = list(pool.map(play, asked))
    return {way: judged(rows[at * campaigns:(at + 1) * campaigns]) for at, way in enumerate(ways)}


def main() -> None:
    from tests.rehearsal.rpg import worlds

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", action="append", choices=WORLDS)
    parser.add_argument("--start", action="append", metavar="WORLD=FILE",
                        help="a launched campaign saved as JSON, in place of launching the world")
    parser.add_argument("--player", choices=PLAYERS, default="ordinary")
    parser.add_argument("--way", action="append", choices=WAYS)
    parser.add_argument("--campaigns", type=int, default=20)
    parser.add_argument("--turns", type=int, default=2_500)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path)
    asked = parser.parse_args()
    starts = {}
    for start in asked.start or ():
        world, _, path = start.partition("=")
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        starts[world] = document.get("session", document)
    if not starts:
        worlds.require_disposable_database()
        worlds.bootstrap()
        worlds.install_scripted_model()  # for the launches alone
        starts = {world: worlds.load(worlds.launch(world)) for world in asked.world or WORLDS}
    found = {}
    for world, document in starts.items():
        found[world] = measure(document, ways=tuple(asked.way or WAYS), campaigns=asked.campaigns, turns=asked.turns,
                               jobs=asked.jobs, player=asked.player)
        for way, row in found[world].items():
            print(world, way, json.dumps(row), flush=True)
    if asked.out:
        asked.out.write_text(json.dumps(found, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
