"""A shipped quest's layers walked at random (docs/rpg/design/deep-quests.md, section 9): after every step the document is
saved and loaded, and section 2's table is held against what is there."""
from __future__ import annotations

import copy
import json
import random
from typing import Any

from app.apps.rpg.foundation.state import changes as c, quest_layers as rows
from app.apps.rpg.foundation.state.party_book import all_members, member
from app.apps.rpg.rules.player.requests import manage_quest
from app.apps.rpg.rules.quest import layers as L, searching
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.layer_steps import clue_fact
from app.apps.rpg.rules.quest.settling import closed_by_world, let_lie, settle, take_up

from .deep_quest_world import HERE, of, play, quest_of, world

# How often each act of ``Walk.anything`` comes, for a hero who does anything, one who digs, and one who kills first.
WEIGHTS = {"any": (6, 1, 9, 2, 3, 2, 1, 1, 1, 8, 4, 5, 1, 2, 0.2, 0.2, 0.3, 0.6, 0.6, 0.5, 0.5),
           "patient": (9, 2, 14, 3, 2, 0.3, 0.1, 0.1, 1, 3, 2, 7, 0.3, 2, 0.1, 0, 0.2, 0.5, 0.8, 0.5, 0.6),
           "violent": (3, 1, 3, 1, 3, 4, 6, 3, 0.5, 2, 2, 3, 1, 2, 0.1, 0.1, 5, 1, 0.5, 0.4, 0.4)}
HEROS_OWN = {"take_up", "again"}  # the acts that may put a quest that finished, or was set aside, under way again


class Walk:
    """A campaign played a step at a time. Every step is saved and loaded, and held to the table."""

    QUEST = ""  # the quest it plays, and what the hero and the world can do things to
    PEOPLE: tuple[str, ...] = ()
    SPOTS: tuple[str, ...] = ()
    THINGS: tuple[str, ...] = ()
    LOOKED_AT = ""  # what tells more when it is looked at closely
    ANSWERS: dict[int, list[Any]] = {}  # the plainest clues to each question: a spot, or (who, the clue)

    @classmethod
    def fresh(cls) -> dict[str, Any]:
        """The world with the quest under way."""
        raise NotImplementedError

    def __init__(self, seed: int = 0, document: dict[str, Any] | None = None):
        self.random = random.Random(seed)
        self.mood = ("any", "patient", "violent")[seed % 3]
        self.document = document or self.fresh()
        self.said: list[c.StateChange] = []
        self.done: list[str] = []
        self.lines: list[str] = []
        self.been: set[str] = set()

    @property
    def simulation(self) -> dict[str, Any]:
        return self.document["simulation_state"]

    @property
    def quest(self) -> dict[str, Any]:
        return quest_of(self.document, self.QUEST)

    def layer(self, at: int) -> dict[str, Any]:
        return self.quest["layers"][at]

    def states(self) -> list[str]:
        return [str(row.get("state") or "") for row in self.quest["layers"]]

    def step(self, act: str, changes: list[c.StateChange]) -> list[c.StateChange]:
        before = self.quest
        after, followed, lines = play(self.document, *changes)
        self.document = json.loads(json.dumps(after))
        everything = [*changes, *followed]
        self.said += everything
        self.done.append(act)
        self.lines = lines
        self.held_to_the_table(before, act, everything)
        return everything

    # -- the table --

    def held_to_the_table(self, before: dict[str, Any], act: str, changes: list[c.StateChange]) -> None:
        quest, simulation, trail = self.quest, self.simulation, " > ".join(self.done)
        states = self.states()
        self.been |= {f"{at}:{state}" for at, state in enumerate(states)} | {str(quest["status"])}
        asked = [bool(state) for state in states]
        assert asked == sorted(asked, reverse=True), f"a question under one nobody asked: {trail}"
        for old, new in zip(before["layers"], quest["layers"]):
            assert old.get("state") not in {"settled", "closed"} or new["state"] == old["state"], f"came back: {trail}"
            assert old.get("state") != "answered" or new["state"] in {"answered", "settled", "closed"}, trail
            if old.get("state") == "settled":
                assert new["settled_by"] == old["settled_by"], trail
        for layer in quest["layers"]:
            known = L.answered(quest, layer)
            if layer.get("state") in {"open", "lost"}:
                assert not known, f"{layer['id']} is known and not answered: {trail}"
                assert L.answerable(simulation, quest, layer) is (layer["state"] == "open"), f"{layer['id']}: {trail}"
            if layer.get("state") in {"answered", "settled"}:
                assert known, f"{layer['id']} was never known: {trail}"
        self.what_is_kept_is_there(trail)
        moved = [row for row in of(changes, c.QuestStatusChanged) if row.quest_id == self.QUEST]
        if before["status"] in {"completed", "inactive"} and quest["status"] == "active":
            assert act in HEROS_OWN, f"{act} put it under way: {trail}"
        if before["status"] == "failed":
            assert quest["status"] == "failed", trail
        assert not (quest.get("finished") and any(row.status in {"failed", "abandoned"} for row in moved)), trail
        assert not quest.get("finished") or quest["status"] in {"completed", "active", "inactive"}, trail
        if quest["status"] == "completed" and before["status"] != "completed" and not of(changes, c.LayerSettled):
            assert not rows.standing(quest), f"finished with a question standing: {trail}"
        if quest["status"] in {"failed", "abandoned"}:
            assert not rows.standing(quest), trail
        if quest["status"] in L.RUNNING:
            assert rows.standing(quest), f"nothing left in it, and it goes on: {trail}"
        # once in its life
        ended = [row for row in of(self.said, c.QuestStatusChanged) if row.quest_id == self.QUEST and row.status == "completed"]
        assert len(ended) <= 1 and bool(ended) is bool(quest.get("finished")), f"finished {len(ended)} times: {trail}"
        assert len(of(self.said, c.QuestPaid)) <= 1, f"paid twice: {trail}"
        assert len(of(self.said, c.QuestBottomReached)) <= 1, f"the bottom twice: {trail}"
        if quest.get("bottom"):
            assert quest["status"] == "completed" and not L.left_to_follow(simulation, quest), f"not the bottom: {trail}"
        elif quest["status"] == "completed":
            assert L.left_to_follow(simulation, quest), f"the bottom went by: {trail}"

    def what_is_kept_is_there(self, trail: str) -> None:
        """A thing in the pack, the evidence chest or a friend's keeping is never one that is gone, read from the rows themselves: no
        question is lost that it answers, and no ending is beyond the hero that wants only it."""
        rows_kept = [*spots.carried(self.simulation), *((self.simulation.get("law") or {}).get("held") or ()),
                     *self.lent()]
        kept = {str(row["clue"]) for row in rows_kept if row.get("clue")}
        for layer in self.quest["layers"]:
            told = {part for clue in layer["clues"] if not clue.get("false") and (clue.get("found") is not None or any(
                source["kind"] == "thing" and source["id"] in kept for source in clue["sources"])) for part in clue.get("shows") or ()}
            assert layer.get("state") != "lost" or not set(layer["parts"]) <= told, f"{layer['id']} lost, and in hand: {trail}"
            for ending in layer["endings"]:
                needs = {key: value for key, value in (ending.get("needs") or {}).items() if value}
                if (set(needs) == {"things"} and set(needs["things"]) <= kept and not ending.get("rules_out")
                        and ending["id"] not in (layer.get("shut") or ()) and L.settleable(self.quest, layer)):
                    assert L.missing_for(self.simulation, self.quest, layer, ending) != "never", f"{ending['id']}: {trail}"

    # -- what the hero and the world do --

    def search(self, spot: str, band: str = "success") -> list[c.StateChange]:
        return self.step(f"search {spot.rsplit(':', 1)[1]} {band}", searching.search_spot(self.simulation, spot, band)[0])

    def notice(self, band: str = "success") -> list[c.StateChange]:
        return self.step("notice", searching.look_around(self.simulation, HERE, band, noticing=True)[0])

    def told(self, npc: str, at: int, clue: str) -> list[c.StateChange]:
        fact = clue_fact(self.QUEST, self.layer(at)["id"], clue)
        return self.step(f"{npc.rsplit(':', 1)[1]} tells {clue}", [c.KnowledgeShared(npc_id=npc, fact_id=fact)])

    def look(self) -> list[c.StateChange] | None:
        row = next((row for _, row in [("", row) for row in spots.carried(self.simulation)]
                    + spots.within_reach(self.simulation) if row.get("clue") == self.LOOKED_AT), None)
        return None if row is None else self.step(
            "look closely", (searching.look_closely(self.simulation, row["item_id"]) or ([], []))[0])

    def take(self, key: str) -> list[c.StateChange] | None:
        at, row = next(((at, row) for at, row in spots.within_reach(self.simulation) if row.get("clue") == key), ("", {}))
        return self.step(f"take {key}", [c.ItemPickedUp(item_id=row["item_id"], location_id=HERE)]) if row else None

    def part_with(self, key: str, act: str) -> list[c.StateChange] | None:
        where, row = spots.thing(self.simulation, key)
        if where != "carried":
            return None
        change = (c.ItemDropped(item_id=row["item_id"], location_id=HERE) if act == "drop"
                  else c.ItemRemoved(item_id=row["item_id"], act=act))  # type: ignore[arg-type]
        return self.step(f"{act} {key}", [change])

    def kill(self, npc: str) -> list[c.StateChange]:
        return self.step(f"kill {npc.rsplit(':', 1)[1]}", [c.PersonFinished(npc_id=npc, name=npc.rsplit(":", 1)[1])])

    def dies(self, npc: str) -> list[c.StateChange]:
        return self.step(f"{npc.rsplit(':', 1)[1]} dies", [c.PersonDied(npc_id=npc, cause="illness", day=1)])

    def settle(self, at: int, ending: str) -> Any:
        outcome = settle(self.simulation, self.QUEST, self.layer(at)["id"], ending, turn_key=f"t{len(self.done)}")
        return outcome if outcome.refused else self.step(f"settle {ending}", outcome.changes)

    def lie(self, at: int) -> Any:
        """Lets one lie; a question that can still be settled, or found out, is never let lie."""
        layer, quest = self.layer(at), self.quest
        outcome = let_lie(self.simulation, self.QUEST, layer["id"])
        if outcome.refused:
            return outcome
        assert layer["state"] == "lost" or not L.settleable(quest, layer) or not any(
            L.missing_for(self.simulation, quest, layer, ending) != "never" for ending in layer["endings"]), self.done
        return self.step(f"let {layer['id']} lie", outcome.changes)

    def follow(self, at: int) -> Any:
        outcome = take_up(self.simulation, self.QUEST, self.layer(at)["id"])
        return outcome if outcome.refused or not outcome.changes else self.step("take_up", outcome.changes)

    def log(self, action: str) -> Any:
        outcome = manage_quest(self.simulation, self.QUEST, action)
        return outcome if outcome.refused else self.step({"active": "again"}.get(action, action), outcome.changes)

    def closes(self) -> list[c.StateChange]:
        return self.step("the world closes it", closed_by_world(self.quest))

    def taken_down(self, spot: str) -> None:
        """A spot that is no more, however that came about: the next step judges it."""
        for row in self.simulation["world_model"]["locations"][HERE]["spots"]:
            if row["id"] == spot:
                row["gone"] = True
        self.step(f"{spot.rsplit(':', 1)[1]} taken down", [])

    def held_by_the_law(self, taken: bool) -> None:
        """Everything the hero carries into the evidence chest, or everything in it given back."""
        ids = [row["item_id"] for row in spots.carried(self.simulation) if row.get("clue")]
        if taken and ids:
            self.step("jailed", [c.ItemsHeld(item_ids=ids, law_id="law:watch")])
        elif not taken:
            self.step("let out", [c.HeldReturned(law_id="law:watch")])

    def lent(self) -> list[dict[str, Any]]:
        return [item for row in all_members(self.simulation) for item in (row.get("inventory") or {}).get("items") or ()
                if item.get("owner") == "hero"]

    def lend(self, npc: str, key: str) -> None:
        """One of the quest's things handed to somebody who travels with the hero, who joins for it if need be."""
        row = next((row for row in spots.carried(self.simulation) if row.get("clue") == key), None)
        if row is None:
            return
        joins = [] if member(self.simulation, npc) else [c.CompanionJoined(npc_id=npc, name=npc.rsplit(":", 1)[1])]
        self.step(f"lend {key}", [*joins, c.CompanionEquipped(npc_id=npc, item_id=row["item_id"], slot="trinket")])

    def part_company(self) -> None:
        """Whoever holds something of the hero's gives it back: they are asked for it, or they leave."""
        row = next((row for row in all_members(self.simulation) if (row.get("inventory") or {}).get("equipment")), None)
        if row is not None:
            npc = row["npc_id"]
            self.step("given back", [self.random.choice((c.CompanionGearReturned(npc_id=npc, slot="trinket"),
                                                         c.CompanionLeft(npc_id=npc)))])

    def answer(self, at: int) -> None:
        """Finds out one question by its plainest clues."""
        for clue in self.ANSWERS[at]:
            if isinstance(clue, tuple):
                self.told(clue[0], at, clue[1])
            else:
                self.search(clue)
        assert self.layer(at)["state"] == "answered", self.layer(at)["state"]

    def anything(self) -> None:
        """One act, at random, of those that can be done now."""
        pick, quest = self.random.choice, self.quest
        live = [at for at, row in enumerate(quest["layers"]) if row.get("state")]
        at = pick(live)
        layer = quest["layers"][at]
        alive = [npc for npc in self.PEOPLE if not L.out_of_world(self.simulation, npc)]
        act = self.random.choices(
            ("search", "notice", "told", "look", "take", "part", "kill", "dies", "regard", "settle", "lie", "follow",
             "aside", "again", "closes", "abandon", "taken down", "jailed",
             "let out", "lend", "given back"),
            WEIGHTS[self.mood])[0]
        if act == "search":
            here = [spot["id"] for spot in spots.spots_here(self.simulation)]
            if here:
                self.search(pick(here), pick(("success", "success", "partial", "failure")))
        elif act == "notice":
            self.notice(pick(("success", "failure")))
        elif act == "told":
            tells = [(source["id"], clue["id"]) for clue in layer["clues"] for source in clue["sources"]
                     if source["kind"] == "person" and source["id"] in alive]
            if tells:
                npc, clue = pick(tells)
                self.told(npc, at, clue)
        elif act == "look":
            self.look()
        elif act == "take":
            self.take(pick(self.THINGS))
        elif act == "part":
            self.part_with(pick(self.THINGS), pick(("drop", "sold", "gave", "used", "destroyed", "taken")))
        elif act in {"kill", "dies"} and alive:
            getattr(self, act)(pick(alive))
        elif act == "regard" and alive:
            self.step("regard", [c.RegardChanged(npc_id=pick(alive), delta=pick((60, 30, -60)))])
        elif act == "settle":
            self.settle(at, pick(layer["endings"])["id"])
        elif act == "lie":
            self.lie(at)
        elif act == "follow":
            self.follow(at)
        elif act in {"aside", "again", "abandon"}:
            self.log({"aside": "inactive", "again": "active", "abandon": "abandon"}[act])
        elif act == "taken down":
            self.taken_down(pick(self.SPOTS))
        elif act in {"jailed", "let out"}:
            self.held_by_the_law(act == "jailed")
        elif act == "lend" and alive:
            self.lend(pick(alive), pick(self.THINGS))
        elif act == "given back":
            self.part_company()
        elif act == "closes" and quest["status"] in {*L.RUNNING, "completed"}:
            self.closes()


def one_place(quest: dict[str, Any], spots_there: list[dict[str, Any]], people: tuple[str, ...]) -> dict[str, Any]:
    """The starter world with the quest under way, and its people and spots all where the hero stands."""
    document = world({**copy.deepcopy(quest), "quest_id": quest["id"], "status": "available"}, taken=False)
    simulation = document["simulation_state"]
    model = simulation["world_model"]
    model["locations"][HERE]["spots"] = [{k: v for k, v in spot.items() if k != "things"} for spot in spots_there]
    simulation["world_items"]["by_location"][HERE] = [{**thing, "spot": spot["id"]} for spot in spots_there
                                                      for thing in spot.get("things") or []]
    pattern = next(iter(model["npcs"].values()))
    for npc in people:
        name = npc.rsplit(":", 1)[1].replace("-", " ").title()
        model["npcs"][npc] = {**pattern, "npc_id": npc, "id": npc, "name": name, "location_id": HERE, "home_location_id": HERE}
        simulation["npc_index"][npc] = {"location_id": HERE}
    simulation["present_npc_state"] = {"location_id": HERE, "present_npc_ids": list(people)}
    return play(document, c.QuestStatusChanged(quest_id=quest["id"], status="active"))[0]


def everywhere(walk: type[Walk], seeds: int = 60, steps: int = 45) -> set[str]:
    """Every state, end and change the random walks come to."""
    seen: set[str] = set()
    for seed in range(seeds):
        one = walk(seed)
        for _ in range(steps):
            one.anything()
        seen |= one.been | {f"bottom {one.quest.get('bottom')}", f"paid {one.quest.get('paid')}"}
        seen |= {type(change).__name__ for change in one.said}
    return seen
