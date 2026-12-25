"""The runs of life-stories.md, step 1: how much happens to somebody the hero follows.

Plays a launched campaign in memory with no model, a day at a time, by the pipeline's own rules: the hero spends the day
where one person is, talks with them, hears what is said near them, and helps, meddles or only looks on.

A helping hero gives half of what is needed, once a trouble: one who pays everybody's debts the day they hear of them
ends each story before it is one. Between two at odds they speak for one to the other, name an hour and are there for
it; a meddling hero passes on what was said and takes the other's side. For a wish they name somebody or ask them.

    python scripts/rpg_life_stories_runs.py campaign.json [...] --days 100 --seeds 2 --jobs 4 --out runs.json
    python scripts/rpg_life_stories_runs.py --read runs.json

``campaign.json`` is a whole launched session document. See docs/rpg/design/life-stories.md, section 10.
"""
from __future__ import annotations

import argparse
import copy
import json
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

HEROES = ("helping", "meddling", "absent")
WAKES, SLEEPS, ROUND = 8 * 60, 23 * 60, 90
DAY = 1440
HELPS = ("gift", "help", "answer_need", "lend_for", "answer", "bring_together", "speak_for", "carry", "name_one", "ask_in")
MEDDLES = ("spoil", "turn", "threaten", "warn", "inform", "pass_on", "take_side")
PURSE = 2000
TRUST = 25  # nobody follows a stranger: they know the hero a little when the run begins
FEW_DAYS, FEW = 30, 2  # the measure: two turning points in the first 30 days


def _d(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


class Run:
    """One campaign, one person followed and one hero."""

    def __init__(self, session: dict[str, Any], *, person: str, hero: str, seed: int, trust: int = TRUST) -> None:
        self.document = copy.deepcopy(session)
        self.document["simulation_state"]["rng_seed"] = seed
        self.document["simulation_state"]["relationship_state"] = {person: {"trust": trust}}
        self.person, self.hero, self.seed = person, hero, seed
        self.turn_no, self.moved_on = 0, -1
        self.asked_on: dict[str, int] = {}
        self.spoke_on, self.follows = -100, True
        self.given: set[str] = set()
        self.events: dict[str, dict[str, Any]] = {}
        self.opened: list[tuple[int, str]] = []
        self.plans: list[dict[str, Any]] = []
        self.troubles: dict[str, dict[str, Any]] = {}
        self.ends: Counter[str] = Counter()
        self.done: Counter[str] = Counter()
        self.kept_out = self.story_days = 0
        self.first_day = self.day

    # -- the campaign as it stands ----------------------------------------------------------------------------------

    @property
    def sim(self) -> dict[str, Any]:
        return self.document["simulation_state"]

    @property
    def minute(self) -> int:
        from app.apps.rpg.rules import routines

        return routines.clock(self.sim)

    @property
    def day(self) -> int:
        return self.minute // DAY

    @property
    def book(self) -> dict[str, Any]:
        from app.apps.rpg.rules.life_stories.turns import book_of

        return book_of(self.sim)

    # -- a turn -----------------------------------------------------------------------------------------------------

    def turn(self, changes: list[Any], minutes: int) -> None:
        from app.apps.rpg.foundation.state.access import state_revision_of
        from app.apps.rpg.foundation.state.changes import UndertakingBegan, UndertakingSettled, TroubleBegan
        from app.apps.rpg.foundation.state.reducer import reduce
        from app.apps.rpg.rules.aspirations.back import moved
        from app.apps.rpg.rules.later import FactPass
        from app.apps.rpg.rules.life_stories import turns
        from app.apps.rpg.rules.undertakings.moves import told
        from app.apps.rpg.session.turn.consequences import _knowledge, _people_changed, turn_consequences
        from app.apps.rpg.session.turn.turn_world import TurnWorld
        from app.apps.rpg.session.turn.world_tick import clock_minute, world_tick

        session, before, was = self.document, self.sim, self.book["open"]
        self.turn_no += 1
        key = f"run:{self.turn_no}"
        facts = FactPass(before)
        document, _ = reduce(session, changes)
        applied = list(changes)
        asked, _lines = told(document["simulation_state"], applied)
        if asked:
            document, _ = reduce(document, asked)
            applied += asked
        facts.note(applied)
        if minutes:
            ticked, _, _ = world_tick(document, minutes=minutes, turn_key=key, facts=facts)
            document, _ = reduce(document, ticked)
            applied += ticked
        back, _ = moved(before, document["simulation_state"])
        if back:
            document, _ = reduce(document, back)
            facts.note(back)
            applied += back
        runtime = _d(document.get("runtime_state"))
        document = {**document, "runtime_state": {**runtime, "state_revision": int(state_revision_of(runtime) or 0) + 1}}
        document, led, _ = turn_consequences(document, applied, start=clock_minute(session), facts=facts, before=before)
        applied += led
        work = TurnWorld(document, facts)
        applied += _knowledge(work, applied, session=session)
        noted, _ = _people_changed(work, session, applied, turn_id=key, facts=facts.first)
        applied += noted
        self.document = work.document
        for change in applied:
            if isinstance(change, TroubleBegan):
                self.troubles[change.trouble["id"]] = {"who": change.trouble["who"], "kind": change.trouble["kind"],
                                                       "day": self.day}
            elif isinstance(change, UndertakingBegan):
                row = change.undertaking
                trouble = str(_d(row.get("why")).get("trouble") or "")
                self.plans.append({"id": row["id"], "kind": row["kind"], "day": self.day, "trouble": trouble,
                                   "who": next(one["npc_id"] for one in row["members"] if one["role"] == "leader"),
                                   "with": [one["npc_id"] for one in row["members"]]})
            elif isinstance(change, UndertakingSettled):
                for plan in self.plans:
                    if plan["id"] == change.undertaking_id:
                        plan["end"] = change.result
        self._noted(was)
        if self.follows and not self.book["open"]:
            self.apply(turns.follow(self.sim, self.person).changes)

    def apply(self, changes: list[Any]) -> None:
        """Changes with nothing else following from them."""
        from app.apps.rpg.foundation.state.reducer import reduce

        was = self.book["open"]
        if changes:
            self.document, _ = reduce(self.document, changes)
            self._noted(was)

    def falls_out(self, other: str) -> None:
        """The one followed and ``other`` have argued once too often, as two of a town may at any meeting
        (``rules/social/together.py``): both stand at -2, and each has the quarrel."""
        from app.apps.rpg.foundation.state.changes import TroubleBegan
        from app.apps.rpg.rules.social import ties, together

        why = together._reason(self.sim, self.person, other) or "trade"
        for npc, them in ((self.person, other), (other, self.person)):
            self.apply([*ties.moved(self.sim, npc, them, 0, f"argued:{why}", self.day, to=-2, quarrel=True),
                        TroubleBegan(trouble={"id": f"trouble:{self.day}:{npc}:quarrel:{them}", "who": npc,
                                              "kind": "quarrel", "about": them,
                                              "cause": {"from": "argued", "why": why}, "since": self.day})])

    def _noted(self, was: dict[str, Any]) -> None:
        now = self.book["open"]
        if now and not was:
            self.opened.append((self.day, now["opened"]["kind"]))
        if was and not now:
            self.ends[self.book["over"][-1]["end"]] += 1
        story = now or (self.book["over"][-1] if was and self.book["over"] else {})
        last = [_d(story.get("last"))] if story and not now else []  # an ended story keeps its last chapter whole
        for event in [*story.get("events", []),
                      *(one for row in [*story.get("chapters", []), *last] for one in row.get("told", []))]:
            if event["kind"] != "fold":
                known = self.events.get(event["id"], {})
                self.events[event["id"]] = {**known, **event}

    # -- the hero's day ----------------------------------------------------------------------------------------------

    def _where(self, npc: str) -> str:
        from app.apps.rpg.rules import routines

        where = routines.whereabouts(self.sim, self.minute).get(npc)
        return where.location_id if where else ""

    def _go(self, whom: str) -> list[Any]:
        """To where ``whom`` is: anywhere for the person followed, and for one who would help; else for anybody else
        only within the same town."""
        from app.apps.rpg.foundation.state.changes import LocationChanged
        from app.apps.rpg.rules import routines
        from app.apps.rpg.rules.crime.law import settlement_of

        here, place, world = routines.hero_location(self.sim), self._where(whom), self.sim["world_model"]
        if not place or place == here or (whom != self.person and self.hero != "helping"
                                          and settlement_of(world, place) != settlement_of(world, here)):
            return []
        name = str(_d(_d(world.get("locations")).get(place)).get("name") or place)
        return [LocationChanged(location_id=place, location_name=name)]

    def _purse(self) -> list[Any]:
        from app.apps.rpg.foundation.state.changes import PurseChanged
        from app.apps.rpg.rules.economy.trade import purse

        short = PURSE - purse(self.sim)
        return [PurseChanged(delta_copper=short, reason="found", counterparty="outside")] if short > 0 else []

    def _talk(self, npc: str) -> list[Any]:
        from app.apps.rpg.foundation.state.changes import DialogueExchanged
        from app.apps.rpg.rules.aspirations.view import told_changes

        said: list[Any] = [DialogueExchanged(npc_id=npc, player_line="How are things with you?")]
        # one who would help asks the others too what they want: somebody among them may be the pupil, or the teacher
        if (npc == self.person or self.hero == "helping") and self.day - self.asked_on.get(npc, -10) >= 10:
            self.asked_on[npc] = self.day
            said += told_changes(self.sim, npc, self.day)[1]
        return [*said, *self._word(npc)]

    def _word(self, npc: str) -> list[Any]:
        """What one who works against them says of a wish they know of: let it go. Once in 30 days."""
        from app.apps.rpg.rules.aspirations import turns
        from app.apps.rpg.rules.aspirations.view import known

        if self.hero != "meddling" or npc != self.person or self.day - self.spoke_on < 30 or not known(self.sim, npc):
            return []
        self.spoke_on = self.day
        self.done[turns.DISCOURAGE] += 1
        return turns.word(self.sim, npc, turns.DISCOURAGE, self.day)[1]

    def _concerns(self, move: str, of: str, to: str) -> bool:
        """Whether a move is about the followed person: their trouble, their wish, a quarrel of theirs, or a plan they
        are in or behind. Nobody working against them takes their side."""
        from app.apps.rpg.rules.aspirations.nature import aspiration_of
        from app.apps.rpg.rules.undertakings.steps import live
        from app.apps.rpg.rules.undertakings.troubles import troubles

        if of.startswith("pair:"):
            return self.person in of.removeprefix("pair:").split("~") and (move, to) != ("take_side", self.person)
        if of == _d(aspiration_of(self.sim, self.person)).get("id"):
            return True
        row = _d(live(self.sim).get(of))
        trouble = _d(troubles(self.sim).get(of if not row else str(_d(row.get("why")).get("trouble") or "")))
        members = [_d(one).get("npc_id") for one in row.get("members") or [] if not isinstance(one, str)]
        return self.person in (trouble.get("who"), *members) or (self.hero == "meddling" and trouble.get("about") == self.person)

    def _move(self) -> list[Any]:
        """At most one a day, on something of theirs that the hero knows of."""
        from app.apps.rpg.rules.economy import currency
        from app.apps.rpg.rules.undertakings import giving, moves

        if self.hero == "absent" or self.moved_on == self.day:
            return []
        order = HELPS if self.hero == "helping" else MEDDLES
        found = []
        for scene, _label in moves.choices(self.sim):
            name, of, to = scene.removeprefix(moves.PREFIX).split("|")
            if name in order and self._concerns(name, of, to):
                found.append((order.index(name), scene, name))
        needed = {row["trouble"]: int(row["needed"]) for row in giving.offers(self.sim)}
        for _, scene, name in sorted(found):
            of = scene.removeprefix(moves.PREFIX).split("|")[1]
            if of in self.given:
                continue
            half = currency.say(self.sim["world_model"], max(1, needed[of] // 2)) if of in needed else "all of it"
            made = moves.chosen(self.sim, scene, turn_key=f"run:{self.turn_no + 1}", money=half)
            if made.changes and not made.refused:
                if of in needed:
                    self.given.add(of)
                self.moved_on = self.day
                self.done[name] += 1
                return list(made.changes)
        return []

    def _meets(self) -> bool:
        """The hour the hero named for two at odds: there before it begins, and until it is over."""
        from app.apps.rpg.foundation.state.changes import LocationChanged
        from app.apps.rpg.rules.undertakings import peace

        meeting = next((meeting for _, pair, meeting in peace.meetings_of(self.sim) if self.person in pair), {})
        if not meeting or not self.minute <= meeting["from"] <= self.minute + ROUND:
            return False
        name = str(_d(_d(self.sim["world_model"].get("locations")).get(meeting["at"])).get("name") or meeting["at"])
        self.turn([LocationChanged(location_id=meeting["at"], location_name=name)], 0)
        self.turn([], meeting["to"] - self.minute)
        return True

    def a_day(self) -> None:
        from app.apps.rpg.rules.life_stories import who

        others = sorted(npc for npc in who.reached(self.sim) if npc != self.person)
        number = 0
        while SLEEPS - self.minute % DAY >= ROUND and self.minute % DAY >= WAKES:
            if self._meets():
                continue
            whom = self.person if number % 3 != 2 or not others else others[(self.day * 3 + number) % len(others)]
            number += 1
            going = self._go(whom)
            self.turn([*self._purse(), *going], 5)
            here = self._where(whom)
            from app.apps.rpg.rules import routines

            if here and here == routines.hero_location(self.sim):
                self.turn([*self._move(), *self._talk(whom)], 5)
            self.turn([], ROUND - 10)
        self.turn([], (WAKES - self.minute) % DAY or DAY)
        if self.book["open"]:
            self.story_days += 1
        self.kept_out += self.person not in who.reached(self.sim)

    # -- what came of it --------------------------------------------------------------------------------------------

    def summary(self) -> dict[str, Any]:
        from app.apps.rpg.rules.life_stories import learning

        start = self.opened[0][0] if self.opened else 0
        points = sorted((event for event in self.events.values() if event["day"] >= start and event["kind"] != "coin"
                         ), key=lambda event: (event["day"], event["id"]))
        rows = [{"id": event["id"], "kind": event["kind"], "how": event["how"], "day": event["day"] - start,
                 "caused": bool(_d(event.get("cause")).get("id") or _d(event.get("cause")).get("kind")),
                 "hero": bool(event.get("hero")), "way": learning.way(event),
                 "learned": _d(event.get("learned")).get("how")} for event in points]
        return {"person": self.person, "hero": self.hero, "seed": self.seed,
                "opened": [[day - self.first_day, kind] for day, kind in self.opened], "points": rows,
                "ends": dict(self.ends), "moves": dict(self.done), "kept_out": self.kept_out,
                "story_days": self.story_days, "watched": self.day - start if self.opened else 0,
                "chapters": [row["chapters_told"] for row in self.book["over"]] + [
                    len(row["chapters"]) for row in (self.book["open"], *self.book["aside"]) if row],
                "plans": [{**plan, "day": plan["day"] - self.first_day,
                           "waited": plan["day"] - self.troubles[plan["trouble"]]["day"]
                           if plan["trouble"] in self.troubles else None} for plan in self.plans],
                "troubles": [{**row, "day": row["day"] - self.first_day} for row in self.troubles.values()]}


def people(session: dict[str, Any]) -> list[str]:
    """Whom a run may follow: everybody ordinary life reaches."""
    from app.apps.rpg.rules.life_stories import who

    return sorted(who.reached(session["simulation_state"]))


def played(path: str, person: str, hero: str, seed: int, days: int, trust: int = TRUST) -> dict[str, Any]:
    began = time.time()
    run = Run(json.loads(Path(path).read_text(encoding="utf-8")), person=person, hero=hero, seed=seed, trust=trust)
    for _ in range(days):
        run.a_day()
    return {"world": Path(path).stem, "days": days, "took": round(time.time() - began), "turns": run.turn_no,
            **run.summary()}


# -- reading the runs -------------------------------------------------------------------------------------------------


def _mean(values: list[float]) -> float:
    return round(statistics.fmean(values), 2) if values else 0.0


def table(runs: list[dict[str, Any]], *, by: tuple[str, ...] = ("world",)) -> list[str]:
    """One line for each group of runs."""
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for run in runs:
        groups.setdefault(tuple(str(run[key]) for key in by), []).append(run)
    out = [f"{'/'.join(by):24} runs open two30  pts30 pts100 gap  uncaused  learned wait could none  plans second "
           "kept_out | others: plans wait"]
    for name, rows in sorted(groups.items()):
        opened = [run for run in rows if run["opened"]]
        # a plan and the trouble it settles on the same day are one; a story the run left too soon isn't judged
        early = [len({point["day"] for point in run["points"] if point["day"] <= FEW_DAYS}) for run in opened
                 if run["watched"] >= FEW_DAYS]
        points = [point for run in opened for point in run["points"]]
        gaps = [later["day"] - sooner["day"] for run in opened for sooner, later in zip(run["points"], run["points"][1:])]
        ways = Counter(point["way"] for point in points)
        total = max(1, len(points))
        own = [[plan for plan in run["plans"] if plan["who"] == run["person"]] for run in rows]
        others = [[plan for plan in run["plans"] if plan["who"] != run["person"]] for run in rows]
        waited = [plan["waited"] for plans in others for plan in plans if plan["waited"] is not None]
        share = [f"{100 * ways[way] // total}%" for way in ("learned", "waiting", "could", "none")]
        out.append(f"{'/'.join(name):24} {len(rows):4} {len(opened):4} "
                   f"{100 * sum(count >= FEW for count in early) // max(1, len(early)):4}%  {_mean(early):5} "
                   f"{_mean([len(run['points']) for run in opened]):6} {_mean(gaps):4} "
                   f"{100 * sum(not point['caused'] for point in points) // total:7}%  "
                   f"{share[0]:>7} {share[1]:>4} {share[2]:>5} {share[3]:>4}  {_mean([len(one) for one in own]):5} "
                   f"{100 * sum(len(one) > 1 for one in own) // len(rows):5}% {_mean([run['kept_out'] for run in rows]):8} | "
                   f"{_mean([len(one) for one in others]):12} {_mean(waited):4}")
    return out


def _report(runs: list[dict[str, Any]]) -> None:
    for by in (("world",), ("hero",), ("world", "person")):
        print("\n".join(table(runs, by=by)), end="\n\n")
    for world in sorted({run["world"] for run in runs}):
        rows = [run for run in runs if run["world"] == world]
        kinds = Counter(f"{point['kind']}:{point['how']}" for run in rows for point in run["points"])
        ends = Counter(plan.get("end", "under way") for run in rows for plan in run["plans"] if plan["who"] == run["person"])
        print(world, "kinds", kinds.most_common(14))
        print(" ", "none", Counter(f"{point['kind']}:{point['how']}" for run in rows for point in run["points"]
                                   if point["way"] == "none").most_common(8))
        print(" ", "their plans", dict(ends), "| story ends", dict(sum((Counter(run["ends"]) for run in rows), Counter())),
              "| moves", dict(sum((Counter(run["moves"]) for run in rows), Counter())))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("campaigns", nargs="*")
    parser.add_argument("--days", type=int, default=100)
    parser.add_argument("--seeds", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--heroes", default=",".join(HEROES))
    parser.add_argument("--people", default="", help="part of the ids to follow, by commas; everybody reached if empty")
    parser.add_argument("--trust", type=int, default=TRUST, help="the followed person's trust in the hero at the start")
    parser.add_argument("--out", default="")
    parser.add_argument("--read", default="")
    args = parser.parse_args()
    if args.read:
        _report([json.loads(line) for line in Path(args.read).read_text(encoding="utf-8").splitlines() if line])
        return 0
    wanted = [one for one in args.people.split(",") if one]
    todo = [(path, person, hero, 1000 + seed, args.days, args.trust) for path in args.campaigns
            for person in people(json.loads(Path(path).read_text(encoding="utf-8")))
            if not wanted or any(one in person for one in wanted)
            for seed in range(args.seeds) for hero in args.heroes.split(",")]
    print(len(todo), "runs", flush=True)
    done = []
    with ProcessPoolExecutor(args.jobs) as pool:
        for future in as_completed([pool.submit(played, *one) for one in todo]):
            run = future.result()
            done.append(run)
            print(len(done), run["world"], run["person"], run["hero"], run["seed"], f"{run['took']}s",
                  "points", len(run["points"]), flush=True)
            if args.out:
                with Path(args.out).open("a", encoding="utf-8") as out:
                    out.write(json.dumps(run) + "\n")
    _report(done)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
