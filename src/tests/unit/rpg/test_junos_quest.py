"""Juno Rask's quest as it ships (docs/rpg/design/deep-quests.md, sections 3 and 9), walked at random and by name: after
every step the document is saved and loaded, and section 2's table is held against what is there."""
from __future__ import annotations

import json
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, quest_layers as rows
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.consequences import moved_people
from app.apps.rpg.rules.player.requests import manage_quest
from app.apps.rpg.rules.quest import layers as L, searching, spots
from app.apps.rpg.rules.quest.layer_steps import clue_fact
from app.apps.rpg.rules.quest.settling import NOBODY_KNOWS_MORE, closed_by_world, let_lie, settle, take_up

from .deep_quest_world import HERE, of, play, quest_of, world
from .test_deep_quest_minding import AWAY, hero_at, later, put

BUNDLE = Path(__file__).resolve().parents[4] / "resources/examples/rpg/world-bundles/vesper-9-city-of-borrowed-minds"
QUEST, TIDEBREAK = "ent:quests:a-shift-nobody-worked", "ent:places:tidebreak-docks"
JUNO, LOMAX, TARROW, SEFA, IMRE, ODA, KADE = PEOPLE = tuple(
    f"ent:actors:{name}" for name in ("juno-rask", "dell-lomax", "wil-tarrow", "sefa-hask", "imre", "oda-brandt",
                                      "selene-kade"))
CAB, BOX, SHED, LOCKER, CASE = (f"spot:tidebreak:{name}" for name in
                                ("crane-four-cab", "crane-four-control-box", "union-shed", "juno-locker", "imre-case"))
MITTEN = "item:childs-red-mitten"
# How often each act of ``Walk.anything`` comes, for a hero who does anything, one who digs, and one who kills first.
WEIGHTS = {"any": (6, 1, 9, 2, 3, 2, 1, 1, 1, 8, 4, 5, 1, 2, 0.2, 0.2, 0.3),
           "patient": (9, 2, 14, 3, 2, 0.3, 0.1, 0.1, 1, 3, 2, 7, 0.3, 2, 0.1, 0, 0.2),
           "violent": (3, 1, 3, 1, 3, 4, 6, 3, 0.5, 2, 2, 3, 1, 2, 0.1, 0.1, 5)}
HEROS_OWN = {"take_up", "again"}  # the acts that may put a quest that finished, or was set aside, under way again


def junos_world(rewritten: Callable[[list[dict[str, Any]]], list[dict[str, Any]]] = lambda layers: layers) -> dict[str, Any]:
    """The starter world with Juno's quest under way, her people and the docks' spots where the hero stands.
    ``rewritten`` changes the quest's layers first."""
    additions = json.loads((BUNDLE / "lore-additions.json").read_text(encoding="utf-8").replace(TIDEBREAK, HERE))
    written = next(row for row in additions["topics"]["quests"]["entities"] if row["id"] == QUEST)
    place = next(row for row in additions["amend"]["places"]["entities"] if row["id"] == HERE)
    document = world({"quest_id": QUEST, "id": QUEST, "title": written["name"], "status": "available", "giver_id": JUNO,
                      "rewards": written["rewards"], "layers": rewritten(written["layers"])}, taken=False)
    simulation = document["simulation_state"]
    model = simulation["world_model"]
    model["locations"][HERE]["spots"] = [{k: v for k, v in spot.items() if k != "things"} for spot in place["spots"]]
    simulation["world_items"]["by_location"][HERE] = [{**thing, "spot": spot["id"]} for spot in place["spots"]
                                                      for thing in spot.get("things") or []]
    pattern = next(iter(model["npcs"].values()))
    for npc in PEOPLE:
        name = npc.rsplit(":", 1)[1].replace("-", " ").title()
        model["npcs"][npc] = {**pattern, "npc_id": npc, "id": npc, "name": name, "location_id": HERE, "home_location_id": HERE}
        simulation["npc_index"][npc] = {"location_id": HERE}
    simulation["present_npc_state"] = {"location_id": HERE, "present_npc_ids": list(PEOPLE)}
    return play(document, c.QuestStatusChanged(quest_id=QUEST, status="active"))[0]


class Walk:
    """A campaign played a step at a time. Every step is saved and loaded, and held to the table."""

    def __init__(self, seed: int = 0, document: dict[str, Any] | None = None):
        self.random = random.Random(seed)
        self.mood = ("any", "patient", "violent")[seed % 3]
        self.document = document or junos_world()
        self.said: list[c.StateChange] = []
        self.done: list[str] = []
        self.lines: list[str] = []
        self.been: set[str] = set()

    @property
    def simulation(self) -> dict[str, Any]:
        return self.document["simulation_state"]

    @property
    def quest(self) -> dict[str, Any]:
        return quest_of(self.document, QUEST)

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
        moved = [row for row in of(changes, c.QuestStatusChanged) if row.quest_id == QUEST]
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
        ended = [row for row in of(self.said, c.QuestStatusChanged) if row.quest_id == QUEST and row.status == "completed"]
        assert len(ended) <= 1 and bool(ended) is bool(quest.get("finished")), f"finished {len(ended)} times: {trail}"
        assert len(of(self.said, c.QuestPaid)) <= 1, f"paid twice: {trail}"
        assert len(of(self.said, c.QuestBottomReached)) <= 1, f"the bottom twice: {trail}"
        if quest.get("bottom"):
            assert quest["status"] == "completed" and not L.left_to_follow(simulation, quest), f"not the bottom: {trail}"
        elif quest["status"] == "completed":
            assert L.left_to_follow(simulation, quest), f"the bottom went by: {trail}"

    # -- what the hero and the world do --

    def search(self, spot: str, band: str = "success") -> list[c.StateChange]:
        return self.step(f"search {spot.rsplit(':', 1)[1]} {band}", searching.search_spot(self.simulation, spot, band)[0])

    def notice(self, band: str = "success") -> list[c.StateChange]:
        return self.step("notice", searching.look_around(self.simulation, HERE, band, noticing=True)[0])

    def told(self, npc: str, at: int, clue: str) -> list[c.StateChange]:
        fact = clue_fact(QUEST, self.layer(at)["id"], clue)
        return self.step(f"{npc.rsplit(':', 1)[1]} tells {clue}", [c.KnowledgeShared(npc_id=npc, fact_id=fact)])

    def look(self) -> list[c.StateChange] | None:
        row = next((row for _, row in [("", row) for row in spots.carried(self.simulation)]
                    + spots.within_reach(self.simulation) if row.get("clue") == "thing:red-mitten"), None)
        return None if row is None else self.step(
            "look at the mitten", (searching.look_closely(self.simulation, row["item_id"]) or ([], []))[0])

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
        outcome = settle(self.simulation, QUEST, self.layer(at)["id"], ending, turn_key=f"t{len(self.done)}")
        return outcome if outcome.refused else self.step(f"settle {ending}", outcome.changes)

    def lie(self, at: int) -> Any:
        """Lets one lie; a question that can still be settled, or found out, is never let lie."""
        layer, quest = self.layer(at), self.quest
        outcome = let_lie(self.simulation, QUEST, layer["id"])
        if outcome.refused:
            return outcome
        assert layer["state"] == "lost" or not L.settleable(quest, layer) or not any(
            L.missing_for(self.simulation, quest, layer, ending) != "never" for ending in layer["endings"]), self.done
        return self.step(f"let {layer['id']} lie", outcome.changes)

    def follow(self, at: int) -> Any:
        outcome = take_up(self.simulation, QUEST, self.layer(at)["id"])
        return outcome if outcome.refused or not outcome.changes else self.step("take_up", outcome.changes)

    def log(self, action: str) -> Any:
        outcome = manage_quest(self.simulation, QUEST, action)
        return outcome if outcome.refused else self.step({"active": "again"}.get(action, action), outcome.changes)

    def closes(self) -> list[c.StateChange]:
        return self.step("the world closes it", closed_by_world(self.quest))

    def taken_down(self, spot: str) -> None:
        """A spot that is no more, however that came about: the next step judges it."""
        for row in self.simulation["world_model"]["locations"][HERE]["spots"]:
            if row["id"] == spot:
                row["gone"] = True
        self.step(f"{spot.rsplit(':', 1)[1]} taken down", [])

    def answer(self, at: int) -> None:
        """Finds out one question by its plainest clues."""
        for clue in {0: [(LOMAX, "his-account"), CAB], 1: [(LOMAX, "lift-by-lift"), SHED],
                     2: [SHED, BOX, (ODA, "old-guard"), (JUNO, "juno-tells")]}[at]:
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
        alive = [npc for npc in PEOPLE if not L.out_of_world(self.simulation, npc)]
        act = self.random.choices(
            ("search", "notice", "told", "look", "take", "part", "kill", "dies", "regard", "settle", "lie", "follow",
             "aside", "again", "closes", "abandon", "taken down"),
            WEIGHTS[self.mood])[0]
        things = ("thing:red-mitten", "thing:day-receipt", "thing:cut-end", "thing:claims-page", "thing:recorder-strip")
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
            self.take(pick(things))
        elif act == "part":
            self.part_with(pick(things), pick(("drop", "sold", "gave", "used", "destroyed", "taken")))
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
            self.taken_down(pick((CAB, BOX, SHED, LOCKER, CASE)))
        elif act == "closes" and quest["status"] in {*L.RUNNING, "completed"}:
            self.closes()


@pytest.mark.parametrize("batch", range(8))
def test_whatever_is_done_in_whatever_order_the_table_holds(batch: int) -> None:
    for n in range(20):
        walk = Walk(batch * 1000 + n)
        for _ in range(45):
            walk.anything()


def test_the_walks_reach_every_end() -> None:
    """The walk above is worth something only if it goes everywhere the table does."""
    seen: set[str] = set()
    for seed in range(60):
        walk = Walk(seed)
        for _ in range(45):
            walk.anything()
        seen |= walk.been | {f"bottom {walk.quest.get('bottom')}", f"paid {walk.quest.get('paid')}"}
        seen |= {type(change).__name__ for change in walk.said}
    assert {f"{at}:{state}" for at in range(3) for state in ("settled", "closed", "lost", "answered")} - seen == set()
    assert {"completed", "failed", "abandoned", "active", "inactive", "bottom last", "bottom let_lie", "paid full",
            "paid half"} - seen == set()
    assert {"QuestionLost", "EndingShut", "LayerSettled", "LooseEndTaken", "QuestionLetLie", "ClueLost"} - seen == set()


# -- by name -----------------------------------------------------------------------------------------------------------


def coming_down(to: int) -> Walk:
    """The quest dug to the question at ``to``, with nothing settled above it."""
    walk = Walk()
    for at in range(to):
        walk.answer(at)
        walk.follow(at)
    assert walk.layer(to)["state"]
    return walk


@pytest.mark.parametrize(("at", "ending"), [(0, "close"), (1, "run-him-off"), (2, "without-her")])
def test_the_quest_can_stop_at_any_question(at: int, ending: str) -> None:
    walk = coming_down(at)
    walk.answer(at)
    walk.settle(at, ending)
    assert walk.quest["status"] == "completed" and walk.layer(at)["settled_by"] == ending
    assert walk.states()[:at] == ["closed"] * at, "a deeper ending closes what was left unsettled above it"
    assert bool(walk.quest.get("bottom")) is (at == 2)
    assert walk.quest["paid"] == ("experience" if ending == "without-her" else "full")


def test_settled_first_and_taken_up_again_it_is_paid_and_thanked_for_once() -> None:
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "close")
    paid = [row for row in of(walk.said, c.ExperienceGained)]
    walk.follow(0)
    assert walk.quest["status"] == "active" and walk.states() == ["settled", "open", ""]
    walk.answer(1)
    followed = walk.settle(1, "run-him-off")
    assert walk.quest["status"] == "completed" and not of(followed, c.QuestStatusChanged)
    assert of(walk.said, c.ExperienceGained) == paid
    assert walk.settle(0, "close").refused, "what was settled stands"


def test_the_first_question_can_be_settled_while_the_second_is_open() -> None:
    walk = coming_down(1)
    walk.settle(0, "close")
    assert walk.quest["status"] == "completed" and walk.states() == ["settled", "open", ""]
    assert not walk.quest.get("bottom")
    walk.answer(1)  # what they come on while it is finished counts, and the quest stays as they left it
    assert walk.quest["status"] == "completed" and walk.states()[1] == "answered"
    walk.settle(1, "run-him-off")
    assert walk.states()[1] == "settled"


def test_sefas_death_alone_loses_nothing() -> None:
    walk = coming_down(1)
    walk.dies(SEFA)
    assert walk.states()[1] == "open"
    walk.answer(1)


def test_nobody_left_to_say_whose_night_it_was() -> None:
    """Imre and Lomax gone, and the cut end with them: the question is lost, let lie, and what was found out higher up
    can still be acted on."""
    walk = coming_down(1)
    walk.dies(IMRE)
    assert walk.states()[1] == "open", "one death never loses an answer"
    walk.dies(LOMAX)
    assert walk.states()[1] == "lost" and any("nobody and nothing is left" in line for line in walk.lines)
    walk.lie(1)
    assert walk.states()[:2] == ["answered", "closed"] and walk.quest["status"] == "active"
    walk.settle(0, "close")
    assert walk.quest["status"] == "completed" and walk.quest["bottom"] == "let_lie"


def test_lost_before_it_was_ever_asked_it_opens_as_lost_and_says_nothing_until_then() -> None:
    walk = Walk()
    walk.answer(0)
    walk.dies(IMRE)
    walk.dies(LOMAX)
    assert walk.states() == ["answered", "", ""] and not walk.lines
    walk.follow(0)
    assert walk.states() == ["answered", "lost", ""]


def test_juno_killed_with_the_first_answer_in_hand_is_the_heros_own_doing() -> None:
    walk = Walk()
    walk.answer(0)
    assert walk.lie(0).refused
    walk.kill(JUNO)
    walk.lie(0)
    assert walk.quest["status"] == "failed" and any("You killed Juno Rask" in line for line in walk.lines)


def test_juno_dead_of_illness_is_nobodys_doing_and_the_work_is_paid_by_half() -> None:
    walk = Walk()
    walk.answer(0)
    walk.dies(JUNO)
    walk.lie(0)
    assert walk.quest["status"] == "completed" and walk.quest["paid"] == "half"


def test_every_spot_searched_on_the_first_day_gives_away_nothing_that_was_not_asked() -> None:
    walk = Walk()
    for spot in (BOX, SHED, LOCKER, CASE):
        walk.search(spot)
        walk.search(spot)
    walk.look()
    walk.search(CAB)
    found = {row.clue_id for row in of(walk.said, c.ClueFound)}
    assert found == {"receipt"} and walk.states() == ["answered", "", ""]


def test_the_mitten_taken_and_looked_at_on_the_first_day_means_something_two_questions_later() -> None:
    walk = Walk()
    walk.search(LOCKER)
    walk.take("thing:red-mitten")
    assert not of(walk.look() or [], c.ClueFound)
    for at in (0, 1):
        walk.answer(at)
        walk.follow(at)
    met = of(walk.look() or [], c.ClueFound)
    assert [row.clue_id for row in met] == ["page-in-the-mitten"] and met[0].gives["clue"] == "thing:claims-page"


def test_the_mitten_sold_before_anyone_asked_leaves_the_question_to_juno() -> None:
    walk = Walk()
    walk.search(LOCKER)
    walk.take("thing:red-mitten")
    walk.part_with("thing:red-mitten", "sold")
    for at in (0, 1):
        walk.answer(at)
        walk.follow(at)
    assert walk.states()[2] == "open"
    walk.kill(JUNO)
    assert walk.states()[2] == "lost", "who pulled it, and for whom, only the page and Juno could say"


@pytest.mark.parametrize("band", ["success", "failure"])
def test_the_strip_traded_away_is_gone_whichever_way_it_falls(band: str, monkeypatch: pytest.MonkeyPatch) -> None:
    walk = coming_down(2)
    walk.answer(2)
    assert walk.settle(2, "trade-it").refused, "the strip lies in the box yet"
    walk.take("thing:recorder-strip")
    monkeypatch.setattr(checks, "_band", lambda margin, natural: band)
    walk.settle(2, "trade-it")
    written = next(row for row in walk.layer(2)["endings"] if row["id"] == "trade-it")
    outcome = written["failure"] if band == "failure" else written
    assert walk.layer(2)["settled_by"] == "trade-it" and bool(walk.layer(2).get("settled_failed")) is (band == "failure")
    assert outcome["told"] in [row.told for row in of(walk.said, c.LayerSettled)]
    assert not spots.thing(walk.simulation, "thing:recorder-strip")[1]


def test_the_second_settled_and_the_third_lost_and_let_lie_is_the_bottom() -> None:
    walk = coming_down(1)
    walk.settle(0, "close")
    walk.answer(1)
    walk.settle(1, "run-him-off")
    walk.kill(JUNO)
    walk.kill(ODA)
    walk.follow(1)
    assert walk.states()[2] == "lost" and walk.quest["status"] == "active"
    walk.lie(2)
    assert walk.quest["status"] == "completed" and walk.quest["bottom"] == "let_lie", "finished before, it stays finished"


def test_a_loose_end_never_taken_up_stays_in_the_log_and_is_no_bottom() -> None:
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "close")
    assert L.loose_ends(walk.quest) and not walk.quest.get("bottom")
    walk.log("inactive")
    assert walk.quest["status"] == "completed", "a finished quest isn't set aside"


def test_a_clue_come_on_while_it_is_set_aside_counts_and_starts_nothing() -> None:
    walk = Walk()
    walk.log("inactive")
    walk.search(CAB)
    assert walk.quest["status"] == "inactive" and walk.states()[0] == "answered"
    walk.log("active")
    assert walk.quest["status"] == "active"


def test_the_world_closing_it_keeps_what_was_settled_and_takes_the_rest() -> None:
    walk = Walk()
    walk.answer(0)
    walk.settle(0, "close")
    walk.closes()
    assert walk.quest["status"] == "completed" and walk.quest["bottom"] == "closed" and not L.loose_ends(walk.quest)


def test_nothing_lies_under_the_last_question() -> None:
    walk = coming_down(2)
    walk.answer(2)
    outcome = walk.follow(2)
    assert not outcome.changes and (outcome.refused or outcome.lines == [NOBODY_KNOWS_MORE])


# -- who minds ---------------------------------------------------------------------------------------------------------


def asks(walk: Walk, at: int, npc: str) -> list[c.StateChange]:
    return walk.step("asks", [c.QuestionHeard(quest_id=QUEST, layer_id=walk.layer(at)["id"], npc_ids=[npc])])


def out_of_sight(walk: Walk, npc: str) -> None:
    """The hero gone from the docks, whoever minds gone from their usual place, and time enough to do something."""
    put(later(walk.document), npc, AWAY)
    hero_at(walk.document, AWAY + ":further")


def moves(walk: Walk) -> list[str]:
    return [row.move_id for row in of(walk.said, c.PushedBack)]


def test_imre_asked_about_folds_his_stool_and_can_still_be_found_of_an_evening() -> None:
    walk = Walk()
    asks(walk, 0, IMRE)
    assert not moves(walk), "not to the hero's face"
    out_of_sight(walk, IMRE)
    walk.step("time goes by", [])
    assert moves(walk) == ["folds-his-stool"] and walk.states()[0] == "open"
    hero_at(walk.document, HERE)
    walk.step("back at the docks", [])
    assert any("folding stool is gone" in line for line in walk.lines)
    effects = json.loads((BUNDLE / "fact-effects.json").read_text(encoding="utf-8"))
    simulation = json.loads(json.dumps(walk.simulation))
    simulation["world_model"]["fact_effects"] = effects["fact_effects"] if isinstance(effects, dict) else effects
    assert moved_people(simulation, 19 * 60)[IMRE][0] == TIDEBREAK
    assert moved_people(simulation, 11 * 60)[IMRE] == ("", "")
    assert not L.out_of_world(simulation, IMRE), "away by day isn't gone"


def test_imre_offers_coin_then_sells_the_end_and_the_question_keeps_an_answer() -> None:
    walk = coming_down(1)
    asks(walk, 1, IMRE)
    assert moves(walk)[-1:] == ["coin-to-stop"] and any("twelve silver" in line for line in walk.lines)
    later(walk.document, 5)
    asks(walk, 1, IMRE)
    out_of_sight(walk, IMRE)
    walk.step("time goes by", [])
    assert moves(walk)[-1:] == ["sells-the-end"] and walk.states()[1] == "open"
    put(hero_at(walk.document, HERE), IMRE, HERE)
    walk.step("back at the docks", [])
    assert any("gap in the reels" in line for line in walk.lines)
    walk.search(CASE)
    assert not spots.thing(walk.simulation, "thing:cut-end")[1]
    walk.answer(1)


def test_juno_offers_coin_then_the_box_goes_for_repair_and_leaves_its_bolt_holes() -> None:
    walk = coming_down(2)
    asks(walk, 2, JUNO)
    assert any("we're square" in line for line in walk.lines)
    later(walk.document, 5)
    asks(walk, 2, JUNO)
    out_of_sight(walk, JUNO)
    walk.step("time goes by", [])
    assert moves(walk)[-1:] == ["off-for-repair"] and walk.states()[2] == "open"
    hero_at(walk.document, HERE)
    walk.step("back at the docks", [])
    assert any("four clean bolt holes" in line for line in walk.lines)
    assert BOX not in {spot["id"] for spot in spots.spots_here(walk.simulation)}


def test_juno_does_nothing_more_once_she_has_told_it_herself() -> None:
    walk = coming_down(2)
    walk.told(JUNO, 2, "juno-tells")
    asks(walk, 2, JUNO)
    out_of_sight(walk, JUNO)
    walk.step("time goes by", [])
    assert not {"leave-it", "off-for-repair"} & set(moves(walk))
