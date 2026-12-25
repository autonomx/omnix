"""Bran's story, five ways (docs/rpg/design/life-stories.md, sections 5 and 10, step 2), with no model.

The market road is launched and played in memory by the pipeline's own rules (``rpg_life_stories_runs.Run``). Only the
beginnings are set: the road leaves Bran short of coin on the second day, and in three of the five he begins the plan
the way is about. What comes of a plan, of a talk and of the road is the rules' and the seed's.

    lend   the hero lends him all he needs
    leave  he asks Tomas for what Tomas owes, and the hero leaves it to him
    talk   the hero talks him out of asking
    part   he raises the coin himself, the hero gives him part of it, and the town is too poor for the rest
    road   the bandits' trouble is over, and nobody has said a word to him about coin

    python scripts/rpg_life_stories_bran.py campaign.json --seeds 6 --out stories.md
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from rpg_life_stories_runs import Run, _d  # noqa: E402

BRAN, TOMAS, INN = "npc:bran", "npc:tomas", "location:market-road:rusty-flagon"
DEBT, ROAD_TROUBLE = f"trouble:0:{TOMAS}:0", "pressure:market-road:bandits"
FIRST_QUEST = "cellar-rats"  # it needs him, so nothing of his begins before it is over
SHORT_OF, KNOWS_THEM = 100, 55  # enough that they tell him their troubles, and that Bran takes a loan of him
SHORT_ON, BEGINS_AFTER = 2, 2  # days
WAYS = ("lend", "leave", "talk", "part", "road")
PLANS = {"leave": "collect", "talk": "collect", "part": "raise_coin"}
SAYS = {"lend": "You lend him all he needs.", "leave": "You follow him, and leave it to him.",
        "talk": "You talk him out of asking Tomas.", "part": "You give him part of it, and his own plan fails.",
        "road": "You deal with the bandits, and never speak to him of coin."}


class Bran(Run):
    """One of the five ways, with each chapter as it came."""

    def __init__(self, session: dict[str, Any], *, way: str, seed: int) -> None:
        super().__init__(session, person=BRAN, hero="absent", seed=seed, trust=KNOWS_THEM)
        self.way, self.follows, self.acted, self.plan = way, False, "", ""
        self.chapters: list[dict[str, Any]] = []
        self.notes: list[str] = []
        self.enough = self._cash() // 3
        self.sim["relationship_state"][TOMAS] = {"trust": KNOWS_THEM}
        # what he begins of himself, and when, would be another story: he begins the way's plan and no other for a month
        self.sim.setdefault("undertakings", {}).setdefault("rested", {})[BRAN] = self.first_day + SHORT_ON
        for quest in self.sim["quest_state"]["quests"]:
            if quest["quest_id"].endswith(FIRST_QUEST):
                quest["status"] = "completed"

    # -- what the hero does ------------------------------------------------------------------------------------------

    def _move(self) -> list[Any]:
        from app.apps.rpg.rules.undertakings import giving, moves
        from app.apps.rpg.rules.undertakings.steps import live

        if self.acted or not self.book["open"]:
            return []
        key, made = f"run:{self.seed}:{self.turn_no + 1}", None
        if self.way == "lend":
            made = giving.move(self.sim, "lend_for", trouble_id=self.trouble, target=BRAN, money="all of it", turn_key=key)
        elif self.way == "part" and self.plan:
            step = next((row["step"] for row in _d(live(self.sim).get(self.plan)).get("steps") or []), "")
            made = moves.move(self.sim, "help", undertaking_id=self.plan, step=step, money="40 copper", turn_key=key)
            if made.refused:  # not in it yet: he is asked first
                made = moves.move(self.sim, "ask_in", undertaking_id=self.plan, target=BRAN, turn_key=key)
                if not made.refused:
                    self.notes.append(f"Day {self.day}: {' '.join(made.lines)}")
                return list(made.changes)
        elif self.way == "talk" and self.plan:
            made = moves.move(self.sim, "turn", undertaking_id=self.plan, target=BRAN, turn_key=key)
        if made is None or made.refused:
            return []
        self.acted = " ".join(made.lines)
        self.notes.append(f"Day {self.day}: {self.acted}")
        return list(made.changes)

    def _cash(self) -> int:
        from app.apps.rpg.foundation.state import coin_book
        from app.apps.rpg.rules.crime.law import settlement_of
        from app.apps.rpg.rules.economy import market_trade

        return coin_book.cash_of(market_trade.book_of(self.sim),
                                 coin_book.households_of(settlement_of(self.sim["world_model"], INN)))

    @property
    def trouble(self) -> str:
        return f"trouble:{self.first_day + SHORT_ON}:{BRAN}:road"

    def _visit(self, npc: str) -> None:
        from app.apps.rpg.foundation.state.changes import LocationChanged

        place = self._where(npc)
        self.turn([LocationChanged(location_id=place, location_name=place)], 5)
        self.turn(self._talk(npc), 5)

    # -- what is set ------------------------------------------------------------------------------------------------

    def _short(self) -> None:
        from app.apps.rpg.foundation.state.changes import TroubleBegan

        self.apply([TroubleBegan(trouble={
            "id": self.trouble, "who": BRAN, "kind": "short", "about": "", "sum": SHORT_OF,
            "cause": {"from": "road", "place": INN}, "since": self.day})])

    def _begins(self, kind: str) -> None:
        """He begins the plan the way is about, by its own rule; one he has begun himself is taken as it is, and with
        another in hand, or the trouble already answered, he waits."""
        from importlib import import_module

        from app.apps.rpg.foundation.state.changes import UndertakingBegan
        from app.apps.rpg.rules.crime.law import settlement_of
        from app.apps.rpg.rules.undertakings.steps import live
        from app.apps.rpg.rules.undertakings.troubles import troubles

        mine = [(uid, row) for uid, row in live(self.sim).items()
                if any(one["npc_id"] == BRAN and "left" not in one for one in row["members"])]
        if mine:
            self.plan = next((uid for uid, row in mine if row["kind"] == kind), "")
            return
        module = import_module(f"app.apps.rpg.rules.undertakings.kinds.{kind}")
        trouble = troubles(self.sim).get(DEBT if kind == "collect" else self.trouble) or {}
        if trouble.get("state") != "open":
            return
        settlement = settlement_of(self.sim["world_model"], INN)
        record = module.begun(self.sim, npc_id=BRAN, trouble=trouble, settlement=settlement, day=self.day,
                              trade=module.means(self.sim, BRAN, settlement)[0],
                              undertaking_id=f"undertaking:{self.day}:bran")
        if record is None:  # not today: nobody to ask in, or no hour that both are free
            return
        self.plan = record["id"]
        self.turn([UndertakingBegan(undertaking={**record, "since": self.day})], 0)

    def _poor(self) -> None:
        """The town's households have too little left for a sum to be raised from them (``kinds/venture.saved``)."""
        from app.apps.rpg.foundation.state import coin_book
        from app.apps.rpg.foundation.state.changes import MarketGoodsMoved
        from app.apps.rpg.rules.crime.law import settlement_of

        households = coin_book.households_of(settlement_of(self.sim["world_model"], INN))
        over = self._cash() - self.enough
        if over > 0:
            self.apply([MarketGoodsMoved(transfers=[{"from": households, "to": coin_book.OUTSIDE, "amount": over,
                                                     "why": "bread at the prices of a choked road"}])])

    def _bandits(self) -> None:
        """What the levers do when the hero has beaten the bandits (``rules/pressures.lever_pulls``)."""
        from app.apps.rpg.foundation.state.changes import PressuresMoved
        from app.apps.rpg.world.causal_runtime import pull_levers

        runtime = self.sim["causal_world_runtime"]
        moved, _ = pull_levers(runtime, {ROAD_TROUBLE: -100.0}, cause="hero")
        self.acted = "You beat the bandits on the trade road."
        self.notes.append(f"Day {self.day}: {self.acted}")
        self.turn([PressuresMoved(moves=[], runtime=moved, cause="hero")], 5)

    # -- the days ---------------------------------------------------------------------------------------------------

    def _noted(self, was: dict[str, Any]) -> None:
        """Every chapter is told on the day it comes, as the player would read it."""
        from app.apps.rpg.rules.life_stories import plain

        super()._noted(was)
        story = self.book["open"] or (self.book["over"][-1] if was and self.book["over"] else {})
        rows = story.get("chapters") or ([story["last"]] if story.get("last") else [])
        for row in rows:
            if story["npc_id"] == BRAN and row["n"] > len(self.chapters):
                self.chapters.append({**plain.chapter_text(self.sim, story, row), **{
                    key: row.get(key, "") for key in ("n", "day", "kind", "end", "told", "open")}})

    def lived(self, days: int) -> "Bran":
        from app.apps.rpg.rules.life_stories import turns
        from app.apps.rpg.rules.undertakings import need

        self._visit(TOMAS)
        followed = -1
        while self.day - self.first_day < days and not (self.chapters and self.chapters[-1]["end"]):
            if self.day - self.first_day == SHORT_ON and followed < 0:
                self._short()
            if self.way == "part" and self.day - self.first_day >= SHORT_ON:
                self._poor()
            self.a_day()
            if followed < 0 and self.trouble in need.known(self.sim):
                self.apply(turns.follow(self.sim, BRAN).changes)
                followed = self.day
                self.notes.append(f"Day {self.day}: He has told you that he is short of coin. You follow his story.")
            if followed >= 0 and not self.acted and self.day - followed >= BEGINS_AFTER:
                if self.way in PLANS and not self.plan:
                    self._begins(PLANS[self.way])
                elif self.way == "road":
                    self._bandits()
        return self


def told(session: dict[str, Any], way: str, seed: int, days: int) -> dict[str, Any]:
    run = Bran(session, way=way, seed=seed).lived(days)
    plan = next((row.get("end", "") for row in run.plans if row["id"] == run.plan), "")
    return {"way": way, "seed": seed, "plan": plan, "acted": run.acted, "chapters": run.chapters, "notes": run.notes}


# -- what the note asks of them ---------------------------------------------------------------------------------------


def _events(row: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    found = [one for event in row["told"] for one in (event.get("parts") or [event])]
    return [one for one in found if one["kind"] == kind]


def _of(way: str, event: dict[str, Any]) -> bool:
    return event["cause"].get("kind") == "road" if way == "road" else event.get("what") in ("", PLANS.get(way))


def second(story: dict[str, Any]) -> dict[str, Any]:
    """The chapter in which the way shows: the first that tells the loan, the plan or the road's end."""
    kinds = {"lend": "loan", "road": "trouble_over"}
    found = [row for row in story["chapters"] for one in _events(row, kinds.get(story["way"], "plan"))
             if story["way"] == "lend" or BRAN in one["who"] and _of(story["way"], one)]
    return next(iter(found), {})


def faults(story: dict[str, Any]) -> list[str]:
    """What a story of a way fails to be. A seed in which the dice went another way has another story to tell."""
    way, row, text = story["way"], second(story), " ".join(one["text"] for one in story["chapters"])
    out = []
    if not story["chapters"] or not row:
        return ["no chapter tells it"]
    if way != "leave" and not story["acted"]:
        out.append("the hero never did it")
    said = {"lend": "You lent Bran", "talk": "Because you turned them from it", "part": "You helped, and it wasn't "
            "enough.", "road": "Trade is on the roads again"}.get(way, "had set about")
    if said not in row["text"]:
        out.append(f"it doesn't say: {said}")
    if way == "leave" and any(one["hero"].get("sides") for one in _events(row, "plan")):
        out.append("it gives the hero a part")
    if way == "part":
        if sum("wasn't enough" in one["text"] for one in story["chapters"]) != 1 or \
                any(_events(one, "coin") and one["n"] != row["n"] and not _events(one, "hours")
                    for one in story["chapters"]):  # his counter shutting early may be told between the two (Q-1017)
            out.append("the help and the failure aren't one chapter")
        if _events(row, "trouble_over") or "Bran is still short of coin." not in row["text"]:
            out.append("it doesn't leave him short")
    if way == "road" and any(word in text for word in ("You gave", "You lent", "With your help", "Because you",
                                                        "you helped")):
        out.append("it says that it was done for him")
    return out


def page(stories: list[dict[str, Any]]) -> str:
    lines = ["# Bran's story, five ways", "", "The chapters are in code's plain lines. A model writes them in the next "
             "step, from the same things and nothing else.", ""]
    for story in stories:
        lines += [f"## {SAYS[story['way']]}", "", f"*Seed {story['seed']}.*", ""]
        for row in story["chapters"]:
            lines += [f"**{row['n']}. {row['title']}** (day {row['day']})", "", row["text"], ""]
        lines += ["What the hero did:", "", *(f"- {note}" for note in story["notes"]), ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("campaign")
    parser.add_argument("--ways", default=",".join(WAYS))
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--seeds", type=int, default=6, help="how many to try, from --first on")
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    session = json.loads(Path(args.campaign).read_text(encoding="utf-8"))
    ways, seeds = args.ways.split(","), range(args.first, args.first + args.seeds)
    with ProcessPoolExecutor(args.jobs) as pool:
        waits = {(way, seed): pool.submit(told, session, way, seed, args.days) for seed in seeds for way in ways}
        stories = {key: one.result() for key, one in waits.items()}
    for (way, seed), story in stories.items():
        print(seed, way, story["plan"], len(story["chapters"]), "chapters;", "; ".join(faults(story)) or "as it should be")
    # one seed that tells all of them, so that they begin alike; else the first that tells each
    whole = next((seed for seed in seeds if not any(faults(stories[way, seed]) for way in ways)), None)
    kept = [stories[way, whole] if whole is not None else next(
        (stories[way, seed] for seed in seeds if not faults(stories[way, seed])), None) for way in ways]
    if args.out:
        Path(args.out).write_text(page([story for story in kept if story]), encoding="utf-8")
    return 0 if all(kept) else 1


__all__ = ["BRAN", "WAYS", "Bran", "faults", "page", "second", "told"]

if __name__ == "__main__":
    raise SystemExit(main())
