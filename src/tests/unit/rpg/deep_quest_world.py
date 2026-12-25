"""A small deep quest in the starter world, and turns played on it, for the tests of docs/rpg/design/deep-quests.md."""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path
from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest.settling import Settled
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.consequences import turn_consequences

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
QUEST = "quest:quiet-ledger"
HERE = "location:aurelia:arrival-grove"
GIVER, WITNESS, CULPRIT = "npc:brindle-gearwing", "npc:orik-stonewake", "npc:liora-fen"
SHED, LOCKER = "spot:grove:shed", "spot:grove:locker"


def person(npc_id: str, **more: Any) -> dict[str, Any]:
    return {"kind": "person", "id": npc_id, "way": "talk", "shares": "freely", **more}


def spot(spot_id: str) -> dict[str, Any]:
    return {"kind": "spot", "id": spot_id, "way": "search"}


def _note(key: str, name: str) -> dict[str, Any]:
    return {"item_id": f"item:{name.replace(chr(32), chr(45))}", "name": name, "clue": key, "spot": SHED, "qty": 1}


def layered_quest() -> dict[str, Any]:
    """Who took the ledger; why; and who paid for it. The second question has a third under it."""
    return {
        "quest_id": QUEST, "id": QUEST, "title": "The Quiet Ledger", "status": "available", "giver_id": GIVER,
        "objective": "Find out who took the ledger", "rewards": ["40 silver", "60 xp"], "layers": [
            {"id": "who", "question": "Who took the ledger?", "about": "who took it", "answer": "Liora took it at night.",
             "parts": {"A": "It was Liora", "B": "It went at night"}, "scope": "personal",
             "clues": [
                 {"id": "seen", "line": "Orik saw Liora by the press.", "log": "Liora was by the press.",
                  "sources": [person(WITNESS)], "shows": {"A": "she was there"}},
                 {"id": "boots", "line": "Her boot prints are in the shed.", "sources": [spot(SHED)],
                  "first_sight": "Mud has dried on the boards.", "shows": {"A": "they are hers"}, "proof": SHED},
                 {"id": "note", "line": "A note: midnight, the usual.", "sources": [spot(SHED)],
                  "gives": _note("clue:note", "a torn note"), "proof": "clue:note", "shows": {"B": "it says when"}},
                 {"id": "owl", "line": "Orik heard the owl, and the door.", "sources": [person(WITNESS, shares="when_trusted",
                                                                                               trust_needed=30)],
                  "shows": {"B": "owls hunt at night"}, "also_shows": {"why": {"A": "the door was the lender's"}}}],
             "endings": [
                 {"id": "tell", "label": "Tell Brindle", "needs": {"here": [GIVER]}, "pays": "full",
                  "told": "Brindle closes the book.", "sets": [{"fact": "ledger", "value": "told", "told": "Brindle knows."}],
                  "effects": [{"regard": {"npc": CULPRIT, "delta": -15}}]},
                 {"id": "press", "label": "Make Liora give it back", "needs": {"here": [CULPRIT]}, "pays": "experience",
                  "check": {"kind": "persuade", "target": CULPRIT}, "told": "She puts it in your hands.", "served": True,
                  "failure": {"as": "shut", "told": "She laughs at you."}},
                 {"id": "burn", "label": "Burn the note", "needs": {"things": ["clue:note"]}, "gives_up": ["clue:note"],
                  "irreversible": True, "closes_way": True, "pays": "none", "served": False,
                  "told": "It burns quickly.", "sets": [{"fact": "ledger", "value": "burned"}]},
                 {"id": "judge", "label": "Take it to the archon", "needs": {"show": ["note"]}, "pays": "full",
                  "lacking": "And what do you have to put in front of an archon?", "told": "The archon writes it down."}],
             "let_lie": {"line": "You leave the ledger where it is."},
             "loose_end": {"line": "She never reads anything she steals.", "about": [CULPRIT], "at": [HERE]}},
            {"id": "why", "question": "Why did Liora want it?", "about": "why she took it", "answer": "She owes a lender.",
             "parts": {"A": "She owes a lender"}, "scope": "local",
             "clues": [
                 {"id": "debt", "line": "I owe him more than I have.", "sources": [person(CULPRIT)],
                  "shows": {"A": "she says so"}},
                 {"id": "tally", "line": "A tally of what she owes.", "sources": [spot(LOCKER)],
                  "gives": {**_note("clue:tally", "a tally"), "spot": LOCKER}, "proof": "clue:tally",
                  "shows": {"A": "it is her debt"}}],
             "endings": [
                 {"id": "pay", "label": "Let her keep it", "needs": {"here": [CULPRIT]}, "pays": "experience",
                  "served": False, "told": "She breathes out.", "rules_out": [["who", "tell"]]},
                 {"id": "sell", "label": "Give the lender away", "needs": {"things": ["clue:tally"]}, "pays": "experience",
                  "told": "They come for him.", "served": True}],
             "let_lie": {"line": "You leave her debts to her."},
             "loose_end": {"line": "Nobody lends that much here.", "about": [CULPRIT], "at": [HERE]}},
        ]}


def minded(*moves: dict[str, Any], **more: Any) -> dict[str, Any]:
    """The same quest with Liora minding its first question; without ``moves``: coin first, then the shed cleared."""
    quest = layered_quest()
    quest["layers"][0]["minds"] = [{"npc": CULPRIT, "moves": list(moves) or [
        {"id": "coin", "do": "offer", "silver": 12, "line": "She holds out a purse and looks at the door."},
        {"id": "clear", "do": "destroy", "takes": SHED, "at": HERE, "line": "The shed is gone. Four post holes."}], **more}]
    return quest


def world(quest: dict[str, Any] | None = None, *, taken: bool = True) -> dict[str, Any]:
    """The starter world with the quest, its two spots, and everybody it needs where the hero stands."""
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    simulation = document["simulation_state"]
    model = simulation["world_model"]
    model["locations"][HERE]["spots"] = [{"id": SHED, "name": "the shed", "check_difficulty": 10},
                                         {"id": LOCKER, "name": "a locker", "owner": CULPRIT, "check_difficulty": 12}]
    model["routines"] = [row for row in model["routines"] if row.get("npc_id") not in {GIVER, WITNESS, CULPRIT}]
    for npc in (GIVER, WITNESS, CULPRIT):
        model["npcs"][npc] = {**model["npcs"][npc], "location_id": HERE, "home_location_id": HERE}
        simulation.setdefault("npc_index", {}).setdefault(npc, {}).update({"location_id": HERE})
    simulation["present_npc_state"] = {"location_id": HERE, "present_npc_ids": [GIVER, WITNESS, CULPRIT]}
    simulation["quest_state"]["quests"].append(copy.deepcopy(quest or layered_quest()))
    if taken:
        document = play(document, c.QuestStatusChanged(quest_id=QUEST, status="active"))[0]
    return document


def play(document: dict[str, Any], *changes: c.StateChange) -> tuple[dict[str, Any], list[c.StateChange], list[str]]:
    """One turn's changes, and everything that follows from them: (the document, what followed, its lines)."""
    after, _ = reduce(document, list(changes))
    return turn_consequences(after, list(changes))


def done(document: dict[str, Any], settled: Settled) -> tuple[dict[str, Any], list[c.StateChange], list[str]]:
    assert not settled.refused, settled.lines
    return play(document, *settled.changes)


def quest_of(document: dict[str, Any], quest_id: str = QUEST) -> dict[str, Any]:
    return L.quest_named(document["simulation_state"], quest_id)


def layer(document: dict[str, Any], layer_id: str) -> dict[str, Any]:
    return L.layer_named(quest_of(document), layer_id)


def find(document: dict[str, Any], layer_id: str, *clue_ids: str) -> dict[str, Any]:
    """The document after a turn that found these clues; one that is a thing is left where it lay."""
    from app.apps.rpg.rules.quest.layer_steps import clue_met

    quest, row = quest_of(document), layer(document, layer_id)
    met = [clue_met(quest, row, clue, at=HERE)[0] for clue in L.clues_of(row) if clue["id"] in clue_ids]
    assert len(met) == len(clue_ids)
    return play(document, *met)[0]


def killed(document: dict[str, Any], npc_id: str) -> tuple[dict[str, Any], list[c.StateChange], list[str]]:
    name = document["simulation_state"]["world_model"]["npcs"][npc_id]["name"]
    return play(document, c.PersonFinished(npc_id=npc_id, name=name))


def of(changes: list[c.StateChange], kind: type) -> list[Any]:
    return [change for change in changes if isinstance(change, kind)]
