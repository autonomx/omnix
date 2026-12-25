"""Who was there in a turn and who missed something in it, and what a later prompt may hold of it
(docs/rpg/design/conduct-and-character.md, step 1b). Whole turns are played in ``playthrough/test_conduct.py``."""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    ActNoticed,
    BribeTaken,
    CheckResolved,
    CombatAdvanced,
    DialogueExchanged,
    HeroPartChanged,
    LieExposed,
    OtherActCommitted,
    StateChange,
    StepTaken,
    ThreatAnswered,
    WordMade,
    WordTransmitted,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.witnesses import WITNESSED
from app.apps.rpg.rules import noticing
from app.apps.rpg.rules.dialogue.scene import scene_context
from app.apps.rpg.rules.word.deeds import deeds, presence, witnesses
from app.apps.rpg.session.scene_telling import scene_so_far

BRAN, MIRA, OLD, LIO, ZOE = "npc:bran", "npc:mira", "npc:old-tom", "npc:lio", "npc:zoe"  # Lio keeps the hero company
INN, YARD = "loc:inn", "loc:yard"
NAMES = {BRAN: "Bran", MIRA: "Mira", OLD: "Old Tom", LIO: "Lio", ZOE: "Zoe"}


class Scene:
    """A campaign's document, moved on a turn at a time: ``turn`` keeps of it what the turn's pipeline keeps, and
    ``prompt`` is what the writer of a person's line is given of the turns behind."""

    def __init__(self, *, here: tuple[str, ...] = (BRAN, MIRA), asleep: tuple[str, ...] = (), hour: int = 12) -> None:
        people = {npc_id: {"name": name, "location_id": INN if npc_id in here or npc_id == LIO else YARD}
                  for npc_id, name in NAMES.items()}
        # their day has them abed until six in the evening
        abed = [{"npc_id": npc_id, "schedule": [
            {"from_hour": 0, "to_hour": 18, "location_id": INN, "state": "asleep"},
            {"from_hour": 18, "to_hour": 24, "location_id": INN, "state": "awake"}]} for npc_id in asleep]
        self.simulation = {
            "tick": 10, "environment": {"absolute_minutes": 5 * 1440 + hour * 60},
            "player_state": {"location_id": INN, "level": 1, "party_state": {
                "companions": [{"npc_id": LIO, "name": "Lio", "status": "active"}], "max_size": 3}},
            "present_npc_state": {"location_id": INN, "present_npc_ids": [*here, LIO]},
            "world_model": {"npcs": people, "locations": {INN: {"name": "Inn"}, YARD: {"name": "Yard"}}, "items": [],
                            "routines": abed},
            "quest_state": {"quests": []}}
        self.runtime = {"recent_interactions": [], "player_journal": {"entries": [{"happened": []}]}}
        self.kept: dict = {}

    def turn(self, *changes: StateChange, told: str) -> dict:
        seen = presence(self.simulation)
        self.kept = noticing.kept(self.simulation, list(changes), seen)
        for change in changes:
            if isinstance(change, DialogueExchanged):
                after, _ = reduce({"simulation_state": self.simulation, "runtime_state": self.runtime},
                                  [change.model_copy(update={"present": tuple(self.kept["there"])})])
                self.simulation, self.runtime = after["simulation_state"], after["runtime_state"]
        self.runtime["recent_interactions"].append(
            {"interaction_id": f"i{len(self.runtime['recent_interactions'])}", WITNESSED: self.kept,
             "narrative_response_id": "r", "visible_response": {"narration": told}})
        self.runtime["player_journal"]["entries"][-1]["happened"].append(
            {"place": INN, "text": told, WITNESSED: self.kept})
        self.simulation["tick"] += 1
        return self.kept

    def comes(self, *npc_ids: str) -> None:
        for npc_id in npc_ids:
            self.simulation["world_model"]["npcs"][npc_id]["location_id"] = INN
            self.simulation["present_npc_state"]["present_npc_ids"].append(npc_id)

    def prompt(self, speaker: str, also: str = "") -> str:
        return json.dumps([scene_context(self.simulation, self.runtime, speaker, also),
                           scene_so_far({"runtime_state": self.runtime}, "", [speaker, also])])

    def narrator(self) -> str:
        return json.dumps(scene_so_far({"runtime_state": self.runtime}, "",
                                       noticing.here_now(self.simulation)["awake"]))


def _theft(*noticed: str, kind: str = "pickpocket", present: tuple[str, ...] = (BRAN, MIRA)) -> ActCommitted:
    return ActCommitted(act_id="act:2:0", law_id="law:a", kind=kind, place_id=INN, victim_id=BRAN, present=list(present),
                        companions=[LIO], taken=[{"item_id": "item:ledger", "quantity": 1}], value=4,
                        decisions=[{"npc_id": npc_id, "decision": "call"} for npc_id in noticed])


def _check(kind: str, target: str = "", band: str = "success") -> CheckResolved:
    return CheckResolved(kind=kind, target_id=target, natural=15, band=band, location_id=INN)


def _said(npc_id: str, player: str, answer: str) -> DialogueExchanged:
    return DialogueExchanged(npc_id=npc_id, name=NAMES[npc_id], player_line=player, npc_line=answer)


# -- 1. a theft -----------------------------------------------------------------------------------------------------


def test_a_theft_nobody_noticed_is_kept_from_all_but_the_companions() -> None:
    scene = Scene()
    scene.turn(_said(BRAN, "The cellar floods?", "Every spring."), told="Bran speaks of the cellar.")
    assert scene.turn(_theft(), told="You lift the red ledger.") == {
        "there": [BRAN, LIO, MIRA], "missed": [BRAN, MIRA], "hidden": ["deed"]}
    scene.comes(ZOE)
    for npc_id in (BRAN, MIRA, ZOE):
        assert "ledger" not in scene.prompt(npc_id), npc_id
    assert "cellar" in scene.prompt(BRAN) and "cellar" in scene.prompt(MIRA)  # what was said before them is theirs still
    assert "cellar" not in scene.prompt(ZOE)
    assert "ledger" in scene.prompt(LIO)
    assert "ledger" not in scene.narrator()


def test_whoever_noticed_a_theft_has_it_and_the_rest_do_not() -> None:
    scene = Scene()
    scene.turn(_theft(MIRA), told="You lift the red ledger.")
    assert "ledger" in scene.prompt(MIRA) and "ledger" not in scene.prompt(BRAN)
    # one call that writes both their lines gets only what both may have
    assert "ledger" not in scene.prompt(MIRA, BRAN) and "ledger" in scene.prompt(MIRA, LIO)


def test_an_act_come_on_in_the_same_turn_was_noticed_and_one_done_in_the_open_was_seen_by_all() -> None:
    scene = Scene()
    act = _theft(kind="trespass")
    found = ActNoticed(act_id=act.act_id, npc_id=MIRA, decision="warn")
    assert scene.turn(act, found, told="In the back room.")["missed"] == [BRAN]
    assert "missed" not in scene.turn(_theft(kind="assault"), told="You strike Bran.")
    assert "strike" in scene.prompt(MIRA)


@pytest.mark.parametrize("kind", ["sneak", "pick_lock"])
def test_a_quiet_check_that_passed_was_missed_and_one_that_failed_was_not(kind: str) -> None:
    scene = Scene()
    assert scene.turn(_check(kind), told="Unseen.")["missed"] == [BRAN, MIRA]
    assert "missed" not in scene.turn(_check(kind, band="failure"), told="A board creaks.")


def test_word_of_a_theft_has_only_those_who_noticed_it_as_witnesses() -> None:
    def witnesses(act: ActCommitted) -> list[str]:
        simulation = Scene().simulation
        return [list(change.word["witnesses"]) for change in deeds(simulation, [act], seen=presence(simulation), revision=2)[0]
                if isinstance(change, WordMade)][0]

    assert witnesses(_theft()) == [] and witnesses(_theft(MIRA)) == [MIRA]
    assert {BRAN, MIRA} <= set(witnesses(_theft(kind="assault")))


def test_another_persons_crime_is_missed_by_all_but_its_doers_and_those_who_saw_it() -> None:
    scene = Scene(here=(BRAN, MIRA, OLD))
    act = OtherActCommitted(act={"id": "act:o", "place_id": INN, "doers": [OLD], "seen": [{"npc_id": MIRA}]})
    assert scene.turn(act, told="Old Tom empties the till.")["missed"] == [BRAN]
    assert "till" in scene.prompt(OLD) and "till" in scene.prompt(MIRA) and "till" not in scene.prompt(BRAN)


# -- 2. what is said before another walks in ------------------------------------------------------------------------


def test_what_someone_confided_is_not_heard_by_who_walks_in_after() -> None:
    scene = Scene(here=(BRAN,))
    scene.turn(_said(BRAN, "I promise you the red ledger.", "I burned the mill, once."), told="Bran speaks of the mill.")
    scene.comes(MIRA)
    assert "mill" in scene.prompt(BRAN) and "mill" in scene.prompt(LIO)
    assert "mill" not in scene.prompt(MIRA) and "ledger" not in scene.prompt(MIRA)
    assert "mill" not in scene.prompt(BRAN, MIRA) and "mill" not in scene.narrator()


def test_an_exchange_from_before_the_field_was_kept_is_the_two_speakers_own() -> None:
    scene = Scene()
    scene.simulation["dialogue"] = {"exchanges": {BRAN: [{"player": "And the mill?", "npc": "Gone.", "tick": 9}]}}
    assert "mill" in scene.prompt(BRAN) and "mill" not in scene.prompt(MIRA)


# -- 3. a bribe and a threat, with only a sleeper there --------------------------------------------------------------


@pytest.mark.parametrize("change", [
    BribeTaken(law_id="law:a", incident_id="inc:1", npc_id=BRAN, coins=5),
    ThreatAnswered(npc_id=BRAN, reaction="ended", day=5),
], ids=["bribe", "threat"])
def test_a_sleeper_and_a_newcomer_know_nothing_of_a_bribe_or_a_threat(change: StateChange) -> None:
    scene = Scene(here=(BRAN, OLD), asleep=(OLD,))
    assert noticing.here_now(scene.simulation)["asleep"] == [OLD]
    assert scene.turn(change, told="Bran takes the purse.") == {"there": [BRAN, LIO]}
    assert "purse" in scene.narrator()  # someone asleep doesn't hold a turn back
    scene.simulation["environment"]["absolute_minutes"] = 5 * 1440 + 19 * 60
    scene.comes(ZOE)
    assert OLD in noticing.here_now(scene.simulation)["awake"]
    assert "purse" in scene.prompt(BRAN)
    assert "purse" not in scene.prompt(OLD) and "purse" not in scene.prompt(ZOE) and "purse" not in scene.narrator()


def test_a_sleeper_saw_no_attack_and_no_killing_of_someone_who_yielded() -> None:
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.people_memory import memories_of, witnessed

    def after(simulation: dict, changes: list[StateChange]) -> dict:
        document = {"simulation_state": simulation, "runtime_state": {}}
        document, _ = reduce(document, changes)
        simulation = document["simulation_state"]
        document, _ = reduce(document, witnessed(simulation, changes, revision=2, seen=presence(simulation)))
        return document["simulation_state"]

    def trust(simulation: dict, npc_id: str) -> int:
        return simulation.get("relationship_state", {}).get(npc_id, {}).get("trust", 0)

    for yielded, event in ((False, "saw_attack"), (True, "saw_killing")):
        scene = Scene(here=(BRAN, MIRA, OLD), asleep=(OLD,))
        if yielded:
            scene.simulation["combat_state"] = {
                "active": False, "ended_reason": "enemy_side_defeated", "encounter_id": "c:1",
                "participants": {BRAN: {"actor_id": BRAN, "npc_id": BRAN, "kind": "person", "side": "enemy", "hp": 0}}}
        turn = fight(scene.simulation, action="attack", target_ref="Bran", turn_key="9")
        assert turn is not None and not turn.refused
        left = after(scene.simulation, turn.changes)
        assert [row["event"] for row in memories_of(left, MIRA)][:1] == [event]
        assert trust(left, MIRA) == -15
        assert memories_of(left, OLD) == [] and trust(left, OLD) == 0


# -- 4. a lie -------------------------------------------------------------------------------------------------------


def test_nobody_but_a_companion_is_told_that_a_lie_that_worked_was_one() -> None:
    scene = Scene()
    kept = scene.turn(_check("deceive", BRAN), told="Bran believes your lie.")
    assert kept == {"there": [BRAN, LIO, MIRA], "missed": [BRAN, MIRA], "fooled": [BRAN, MIRA], "hidden": ["lie"]}
    assert noticing.in_the_dark(scene.simulation, kept) == {"unaware": [], "fooled": [BRAN, MIRA]}
    assert "lie" not in scene.prompt(BRAN) and "lie" not in scene.prompt(MIRA) and "lie" in scene.prompt(LIO)


def test_everyone_there_knows_of_a_lie_seen_through() -> None:
    scene = Scene()
    scene.turn(_check("deceive", BRAN, "failure"), told="Bran sees through your lie.")
    assert "lie" in scene.prompt(BRAN) and "lie" in scene.prompt(MIRA)


# -- 5. informing ---------------------------------------------------------------------------------------------------


def test_the_people_informed_on_learn_of_it_only_if_they_were_there() -> None:
    informed = HeroPartChanged(undertaking_id="und:1", part="none", did={"move": "inform", "with": ZOE, "to": BRAN})
    away, among = Scene(here=(BRAN,)), Scene(here=(BRAN, ZOE))
    for scene in (away, among):
        scene.turn(informed, told="You tell Bran what Zoe plans.")
    away.comes(ZOE)
    assert "plans" not in away.prompt(ZOE) and "plans" not in away.narrator() and "plans" in away.prompt(BRAN)
    assert "plans" in among.prompt(ZOE)


# -- 6. a false word ------------------------------------------------------------------------------------------------


def _false_word(scene: Scene) -> WordMade:
    word = {"id": "tale:1", "true": False, "source": "hero", "kind": "claim"}
    scene.simulation["word"] = {"words": {"tale:1": word}}
    return WordMade(word=word)


def test_a_false_tale_worked_unless_it_was_seen_through() -> None:
    scene = Scene()
    tale = _false_word(scene)
    assert scene.turn(tale, told="You put it about that the mill is cursed, a lie.")["fooled"] == [BRAN, MIRA]
    scene.comes(ZOE)
    for npc_id in (BRAN, MIRA, ZOE):
        assert "cursed" not in scene.prompt(npc_id)
    again = WordTransmitted(word_id="tale:1", transmission={"kind": "retold", "teller": "hero"})  # makes no check
    assert scene.turn(again, told="You tell it again.")["fooled"] == [BRAN, MIRA, ZOE]
    found = LieExposed(lie_id="tale:1", settlement="s", day=5, at_once=True)
    assert "missed" not in scene.turn(again, found, told="Nobody believes it.")


# -- 7. a plan spoiled unseen ----------------------------------------------------------------------------------------


def test_a_step_spoiled_unseen_is_not_told_to_its_person_there() -> None:
    scene = Scene()
    spoiled = StepTaken(undertaking_id="und:1", step_id="s4", state="spoiled", minute=10, by_hero=True)
    assert scene.turn(spoiled, told="You file the key flat.")["missed"] == [BRAN, MIRA]
    assert "key" not in scene.prompt(BRAN) and "key" not in scene.narrator() and "key" in scene.prompt(LIO)
    # one the world spoiled by itself is no deed of the hero's
    assert "missed" not in scene.turn(spoiled.model_copy(update={"by_hero": False}), told="Rust took it.")


# -- the rows -------------------------------------------------------------------------------------------------------


def test_a_turn_that_keeps_nobody_was_seen_by_the_hero_alone() -> None:
    assert noticing.may_have({"text": "x"}, []) and not noticing.may_have({"text": "x"}, [BRAN])


def test_whoever_comes_in_as_the_turn_ends_is_in_the_dark_for_its_own_telling() -> None:
    scene = Scene()
    kept = scene.turn(_theft(BRAN, MIRA), told="They saw you.")
    assert "missed" not in kept and noticing.in_the_dark(scene.simulation, kept) == {"unaware": [], "fooled": []}
    scene.comes(ZOE)
    assert noticing.in_the_dark(scene.simulation, scene.turn(_theft(), told="Unseen."))["unaware"] == [BRAN, MIRA, ZOE]


def test_a_turn_left_out_is_not_made_up_for_by_an_older_one() -> None:
    scene = Scene()
    for told in ("First.", "Second."):
        scene.turn(told=told)
    scene.turn(_theft(), told="Third.")
    assert scene_so_far({"runtime_state": scene.runtime}, "", [BRAN]) == ["Second."]


def test_whoever_is_where_the_hero_wakes_saw_nothing_of_the_fight_they_lost() -> None:
    before = Scene(here=(BRAN,)).simulation
    after = Scene(here=(BRAN,)).simulation
    after["player_state"]["location_id"] = YARD
    after["present_npc_state"] = {"location_id": YARD, "present_npc_ids": [MIRA, OLD, ZOE]}
    lost = CombatAdvanced(combat_state={"active": False, "ended_reason": "defeat", "toll": 12})
    assert witnesses(before, after, [lost])["place"] == INN
    assert BRAN in witnesses(before, after, [lost])["awake"] and MIRA not in witnesses(before, after, [lost])["awake"]
    assert witnesses(before, after, [])["place"] == YARD  # a journey: what is done, is done where they arrive
    assert witnesses(before, before, [lost])["place"] == INN
