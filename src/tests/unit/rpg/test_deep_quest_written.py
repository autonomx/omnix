"""A quest's next layer written in play: what is played of a draft, and when (docs/rpg/design/deep-quests.md, 5)."""
from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.quest_layers import writing_under
from app.apps.rpg.narration.game_master.layer_call import _quest_so_far
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest import record, writing
from app.apps.rpg.rules.quest.deeper import DAYS_TRIED
from app.apps.rpg.rules.quest.settling import settle, take_up
from app.apps.rpg.rules.quest.story_package import _Refused
from app.apps.rpg.rules.quest.written import check
from tests.unit.rpg.deep_quest_world import (
    CULPRIT,
    GIVER,
    HERE,
    LOCKER,
    QUEST,
    WITNESS,
    done,
    find,
    killed,
    layer,
    layered_quest,
    of,
    play,
    quest_of,
    world,
)


def _open_quest() -> dict[str, Any]:
    """The small quest with its first question only, whose author left it open."""
    quest = layered_quest()
    quest["layers"], quest["open"] = quest["layers"][:1], True
    quest["layers"][0]["clues"][3].pop("also_shows")
    return quest


def _draft() -> dict[str, Any]:
    """Who wanted the ledger, and what for: a forger nobody has met, and a line about a barge."""
    return {
        "question": "Who was the ledger for?", "about": "who wanted the ledger", "scope": "local",
        "answer": "Corvin Hale paid Liora for the ledger so that he could change the line about the sunken barge.",
        "parts": {"A": "Corvin Hale paid for it", "B": "He wanted one line about a barge changed"}, "keeper": "corvin",
        "rests_on": ["quest/who", "seen", "liora-fen/role"],
        "people": [{"key": "corvin", "name": "Corvin Hale", "description": "A copyist with ink on both cuffs.",
                    "role": "copyist", "location_id": HERE,
                    "schedule": [{"from_hour": 0, "to_hour": 24, "location_id": HERE, "activity": "ruling pages"}],
                    "profile": {"bio": "He copied deeds for a harbour office until it closed. He walks to work alone.",
                                "temperament": {"warmth": 2, "caution": 4, "greed": 4, "candour": 2, "temper": 2},
                                "interests": ["old hands"], "values": ["neatness"], "manner": "Finishes your sentences.",
                                "wants": "A quiet room with a north window.", "shields": []}}],
        "spots": [{"key": "desk", "name": "a copyist's desk", "at": HERE, "owner": "corvin", "difficulty": 11}],
        "new_lines": [{"about": WITNESS, "line": "Orik carried a parcel to the copyist nine days ago.", "kind": "did",
                       "days_ago": 9}],
        "clues": [
            {"key": "parcel", "line": "I carried a flat parcel to the copyist. Book-shaped.", "topics": ["parcel"],
             "sources": [{"who": WITNESS, "shares": "freely"}], "shows": {"A": "the copyist got the book"}},
            {"key": "blots", "line": "Blotting sheets, the same line on each: one barge, lost with all salt.",
             "sources": [{"spot": "desk"}], "thing": {"name": "a sheaf of blotting sheets", "description": "Ink, reversed."},
             "proof": True, "shows": {"A": "it is his desk", "B": "he practised the one line"}},
            {"key": "wages", "line": "He pays well and asks for one page only.", "topics": ["copyist", "pay"],
             "sources": [{"who": CULPRIT, "shares": "when_trusted", "trust": 15}],
             "shows": {"A": "she had his money", "B": "it was one page he wanted"}}],
        "endings": [
            {"key": "expose", "label": "Lay the sheets before Brindle", "needs": {"here": [GIVER], "show": ["blots"]},
             "told": "Brindle reads the line twice and sits down.", "changed": "Brindle knows whose hand it was.",
             "effects": [{"regard": {"who": "corvin", "delta": -20}}, {"learns": {
                 "who": GIVER, "line": "The copyist practised a line about a barge.", "topics": ["barge"]}}]},
            {"key": "quiet", "label": "Let the copyist finish his page", "needs": {"here": ["corvin"]},
             "told": "He dries the pen before he thanks you.", "changed": "The book says what he wanted.",
             "serves_giver": False, "pays": "none", "effects": [{"regard": {"who": "corvin", "delta": 15}}]}],
        "let_lie": {"line": "You leave the copyist to his page."},
        "loose_end": {"line": "Nobody forges a loss they didn't profit by.", "about": ["corvin"], "at": [HERE],
                      "because": "the barge never sank"}}


def _on(document: dict[str, Any]) -> dict[str, Any]:
    return play(document, c.SettingsChanged(settings={"written_layers": "on"}))[0]


def _asked() -> dict[str, Any]:
    """The first question's first clues found: the layer under it is asked for."""
    return find(_on(world(_open_quest())), "who", "seen", "note")


def _followed(document: dict[str, Any]) -> tuple[dict[str, Any], list[c.StateChange]]:
    """The first question answered and closed, and what never added up followed."""
    document = done(document, settle(document["simulation_state"], QUEST, "who", "tell", turn_key="1"))[0]
    document, changes, _ = done(document, take_up(document["simulation_state"], QUEST))
    return document, changes


def _folded(document: dict[str, Any], **payload: Any) -> dict[str, Any]:
    folded = writing.fold_layer(document, {"quest_id": QUEST, "under": "who", "draft": _draft(), **payload})
    assert not folded.refused, folded.refused
    return play(document, *folded.changes)[0]


def _kept(document: dict[str, Any]) -> dict[str, Any]:
    return writing_under(quest_of(document), "who")


def test_a_layer_is_asked_for_once_the_first_clue_is_found_and_only_where_it_may_be() -> None:
    before = _on(world(_open_quest()))
    assert writing.jobs_wanted(before["simulation_state"]) == []
    after = find(before, "who", "seen")
    assert [(quest, under) for quest, under, _ in writing.jobs_wanted(after["simulation_state"])] == [(QUEST, "who")]
    assert not of(play(after)[1], c.LayerWriting)  # asked for once
    off = find(world(_open_quest()), "who", "seen")  # the setting is off
    assert writing.jobs_wanted(off["simulation_state"]) == [] and not _kept(off)
    closed = _open_quest()
    closed.pop("open")
    assert writing.jobs_wanted(find(_on(world(closed)), "who", "seen")["simulation_state"]) == []


def test_nothing_is_written_while_stories_are_kept_short() -> None:
    short = play(_on(world(_open_quest())), c.SettingsChanged(settings={"story_depth": "short"}))[0]
    short = find(short, "who", "seen")
    assert writing.jobs_wanted(short["simulation_state"]) == [] and not _kept(short)
    full = play(short, c.SettingsChanged(settings={"story_depth": "full"}))[0]
    assert writing.jobs_wanted(play(full)[0]["simulation_state"]), "and it is once they aren't"


def test_a_false_clue_isnt_something_the_hero_knows() -> None:
    quest = _open_quest()
    quest["layers"][0]["clues"][0]["false"] = True
    document = find(world(quest), "who", "seen", "note")
    known = record.known_facts(document["simulation_state"], quest_of(document))
    assert "note" in known and not any(row["text"] == quest["layers"][0]["clues"][0]["line"] for row in known.values())
    found = _quest_so_far(quest_of(document))["asked"][0]["found"]
    assert [row.get("but_it_is_false") for row in found] == [True, None]


def test_a_draft_waits_told_to_nobody_and_joins_whole_when_its_question_opens() -> None:
    from app.apps.rpg.rules.quest.log import row as log_row

    waiting = _folded(_asked())
    assert _kept(waiting)["draft"]["question"] == "Who was the ledger for?"
    assert "Corvin" not in str(log_row(quest_of(waiting), waiting["simulation_state"]))
    assert not any(row.get("name") == "Corvin Hale" for row in waiting["simulation_state"]["world_model"]["npcs"].values())
    after, changes = _followed(waiting)
    made = layer(after, "w2")
    assert made["question"] == "Who was the ledger for?" and "writing" not in quest_of(after)
    assert len(of(changes, c.LayerAdded)) == 1 and len(of(changes, c.InventionAdded)) == 1
    assert any(spot["name"] == "a copyist's desk" for spot in
               after["simulation_state"]["world_model"]["locations"][HERE]["spots"])
    shown = str(log_row(quest_of(after), after["simulation_state"]))
    assert "Who was the ledger for?" in shown
    for hidden in ("sunken barge", "never sank", "rests_on", "new_lines", "keeper", "practised"):
        assert hidden not in shown


def test_the_written_layer_can_be_answered_and_settled() -> None:
    after = find(_followed(_folded(_asked()))[0], "w2", "w2-parcel", "w2-blots")
    assert L.answered(quest_of(after), layer(after, "w2"))
    carried = after["simulation_state"]
    carried["present_npc_state"]["present_npc_ids"].append(layer(after, "w2")["brought"]["people"][0])
    assert L.possible(carried, quest_of(after), layer(after, "w2"), L.endings_of(layer(after, "w2"))[1])
    after, changes, _ = done(after, settle(carried, QUEST, "w2", "quiet", turn_key="2"))
    assert of(changes, c.LayerSettled) or layer(after, "w2")["state"] == "settled"


def test_a_draft_the_world_moved_on_from_is_dropped_and_asked_for_again() -> None:
    waiting = _folded(_asked())
    dead = killed(waiting, WITNESS)[0]
    dead, changes = _followed(dead)
    dropped = [row for row in of(changes, c.LayerWriting) if row.state == "dropped"]
    assert dropped and dropped[0].reason and not of(changes, c.LayerAdded)
    assert "draft" not in _kept(dead)
    assert writing.jobs_wanted(dead["simulation_state"])  # and written again


def test_after_three_days_of_nothing_the_loose_end_leads_nowhere() -> None:
    document = _asked()
    for day in range(DAYS_TRIED):
        document["simulation_state"]["environment"]["absolute_minutes"] = (400 + day) * 1440 + 600
        document = play(document)[0]
        assert len(writing.jobs_wanted(document["simulation_state"])) == 1
        document = _folded(document, draft={}, failed=True, reason="no model")
        assert writing.jobs_wanted(document["simulation_state"]) == []
        assert writing.fold_layer(document, {"quest_id": QUEST, "under": "who", "draft": _draft()}).refused
    document["simulation_state"]["environment"]["absolute_minutes"] = 500 * 1440
    assert writing.jobs_wanted(play(document)[0]["simulation_state"]) == []
    assert not L.leads_down(document["simulation_state"], quest_of(document), layer(document, "who"))


def test_a_draft_no_rule_can_read_is_a_days_failed_try() -> None:
    document = _folded(_asked(), draft={**_draft(), "spots": [{"key": "x", "name": "x", "at": HERE, "difficulty": "ten"}]})
    assert "draft" not in _kept(document) and len(_kept(document)["days"]) == 1


def _with(**changed: Any) -> Callable[[dict[str, Any]], None]:
    return lambda draft: draft.update(changed)


def _clue(at: int, **changed: Any) -> Callable[[dict[str, Any]], None]:
    return lambda draft: draft["clues"][at].update(changed)


def _ending(at: int, **changed: Any) -> Callable[[dict[str, Any]], None]:
    return lambda draft: draft["endings"][at].update(changed)


@pytest.mark.parametrize(("change", "why"), [
    (_with(rests_on=[]), "rests on nothing"),
    (_with(rests_on=["liora-fen/hates-barges"]), "no fact you were given"),
    (_with(rests_on=[{"id": "liora-fen/happened-9", "text": "Liora sank a barge."}]), "no fact you were given"),
    (_with(scope="regional"), "reaches too far"),
    (_with(question="Who took the ledger?"), "asks the question above it again"),
    (_with(about="what Elyra Moonroot wanted"), "whom it wasn't given"),
    (_with(keeper="npc:elyra-moonroot"), "weren't given"),
    (_with(loose_end={"line": "Corvin Hale paid Liora for the ledger so he could change the line about the sunken barge.",
                      "about": ["corvin"], "at": [HERE]}), "before the answer is known"),
    (_with(new_lines=[{"about": WITNESS, "line": "Orik is Liora's brother.", "kind": "tie", "other": CULPRIT,
                       "tie": "brother"}]), "family"),
    (_with(new_lines=[{"about": WITNESS, "line": "Orik was seen there.", "kind": "was_at", "place": HERE}]), "how many days ago"),
    (_with(new_lines=[{"about": WITNESS, "line": "One.", "kind": "is"}, {"about": WITNESS, "line": "Two.", "kind": "is"}]),
     "one row for each person"),
    (_clue(1, shows={"A": "it is his desk"}), r"\bB\b"),  # B then hangs on Liora alone
    (_clue(0, line="Orik saw Liora by the press."), "knows this already"),
    (_clue(0, topics=[]), "topics"),
    (_clue(0, proof=True, sources=[{"place": HERE}]), "can't be put in front"),
    (_clue(0, sources=[{"known": "seen-not"}]), "nothing the hero has learned"),
    (_clue(2, sources=[{"who": CULPRIT, "shares": "for_price", "price": 9000}]), "price"),
    (_ending(1, effects=[]), "changes nothing"),
    (_ending(1, changed=""), "what has changed"),
    (_ending(1, effects=[{"regard": {"who": "corvin", "delta": 90}}]), "moves regard"),
    (_ending(1, effects=[{"standing": {"group": "group:none", "delta": 5}}]), "no group"),
    (_with(minds={"npc": "corvin", "aside": "He stops writing.", "moves": [{"do": "destroy", "line": "Ash."}]}), "may warn"),
])
def test_what_a_draft_may_not_do(change: Callable[[dict[str, Any]], None], why: str) -> None:
    document, draft = _asked(), _draft()
    check(document, quest_of(document), draft)
    change(draft)
    with pytest.raises(_Refused, match=why):
        check(document, quest_of(document), draft)


def test_an_answer_names_nobody_with_a_secret_its_writer_wasnt_told() -> None:
    document = _asked()
    document["simulation_state"]["world_model"]["npcs"][CULPRIT]["secret"] = "Liora sold the gatewardens' lamp oil."
    with pytest.raises(_Refused, match="weren't told"):
        check(document, quest_of(document), _draft())
    quest = {**quest_of(document), "may_use": [CULPRIT]}  # her author let this quest use hers
    check(document, quest, _draft())


def test_a_writer_is_told_all_that_was_wrong_at_once_and_where() -> None:
    document, draft = _asked(), _draft()
    draft["clues"][0]["topics"], draft["clues"][2]["sources"] = [], [{"who": CULPRIT, "shares": "for_price"}]
    with pytest.raises(_Refused, match="clue parcel: .*; clue wages: a price"):
        check(document, quest_of(document), draft)
    told = _draft()["answer"]
    draft = {**_draft(), "about": "what Elyra Moonroot wanted", "question": told}
    with pytest.raises(_Refused, match=f"tells it: '{told}'; it names Elyra Moonroot"):
        check(document, quest_of(document), draft)


def test_a_loose_end_is_left_about_nobody_with_a_secret_its_writer_wasnt_told() -> None:
    document, end = _asked(), {"at": [HERE], "because": "she was at the press"}
    document["simulation_state"]["world_model"]["npcs"][WITNESS]["secret"] = "Orik drinks the gatewardens' lamp oil."
    check(document, quest_of(document), _draft())
    for loose in ({"line": "Nobody asked the carrier.", "about": [WITNESS]},
                  {"line": "Orik was paid twice for one parcel.", "about": ["corvin"]}):
        with pytest.raises(_Refused, match="loose end is about Orik"):
            check(document, quest_of(document), {**_draft(), "loose_end": {**loose, **end}})


def test_a_person_isnt_a_fact_to_rest_on_and_a_price_is_read_by_either_name() -> None:
    document, draft = _asked(), _draft()
    draft["rests_on"] = [CULPRIT, "seen"]
    draft["clues"][2]["sources"] = [{"who": CULPRIT, "shares": "for_price", "price": 1}]
    _, made = check(document, quest_of(document), draft)
    assert [row["id"] for row in made["rests_on"]] == ["seen"]
    assert made["clues"][2]["sources"][0]["price"] == {"silver": 1}
    with pytest.raises(_Refused, match="rests on nothing"):
        check(document, quest_of(document), {**draft, "rests_on": [CULPRIT]})


def test_what_the_hero_knows_already_is_a_clue_word_for_word() -> None:
    document, draft = _asked(), _draft()
    draft["clues"].append({"key": "midnight", "sources": [{"known": "note"}], "line": "Said otherwise", "shows": {"B": "x"}})
    changes, made = check(document, quest_of(document), draft)
    assert made["clues"][-1]["line"] == "A note: midnight, the usual." and made["clues"][-1]["known"] is True
    after = play(_folded(document, draft=draft))[0]
    after = _followed(after)[0]
    assert L.found(next(clue for clue in L.clues_of(layer(after, "w2")) if clue["id"] == "w2-midnight"))


def test_a_searched_spot_holds_nothing_new() -> None:
    document, draft = _asked(), _draft()
    draft["clues"][1]["sources"] = [{"spot": LOCKER}]
    check(document, quest_of(document), copy.deepcopy(draft))
    document = play(document, c.SpotSearched(location_id=HERE, spot_id=LOCKER, name="a locker"))[0]
    with pytest.raises(_Refused, match="searched already"):
        check(document, quest_of(document), draft)


def test_a_source_named_twice_is_sent_back() -> None:
    draft, document = _draft(), _asked()
    draft["clues"][1]["sources"] = [{"spot": "desk"}, {"spot": "desk"}]
    with pytest.raises(_Refused, match="the same source twice"):
        check(document, quest_of(document), draft)


def test_a_person_who_tells_a_clue_on_two_terms_is_sent_back() -> None:
    draft, document = _draft(), _asked()
    draft["clues"][2]["sources"] = [{"who": CULPRIT, "shares": "for_price", "price": 1},
                                    {"who": CULPRIT, "shares": "when_trusted", "trust": 20}]
    with pytest.raises(_Refused, match="the same source twice"):
        check(document, quest_of(document), draft)


# -- the clues of the world's other quests ------------------------------------------------------------------------------


def _beside(line: str) -> dict[str, Any]:
    """The open quest asked for its next question, and beside it another whose clue nobody has found: ``line``."""
    document = _asked()
    # About nobody the draft names.
    other = json.loads(json.dumps(layered_quest()).replace(CULPRIT, "npc:miri-kestrel").replace("Liora", "Miri"))
    other.update(quest_id="quest:other", id="quest:other", title="The Other One")
    other["layers"][0]["clues"][0]["line"] = line
    document["simulation_state"]["quest_state"]["quests"].append(other)
    return document


def test_a_draft_may_use_the_everyday_words_of_another_quests_clue() -> None:
    document = _beside("Key 7 in. No name on it. It stops. A barge. One page.")
    check(document, quest_of(document), _draft())
    draft = _draft()
    draft["clues"][2]["line"] = "He gave no name. He has a key to the back door."
    check(document, quest_of(document), draft)


@pytest.mark.parametrize("line", ["Key 7 in, and nobody saw it.", "They say the lantern oil went down the harbour steps at dawn."])
def test_a_draft_that_tells_another_quests_clue_is_refused(line: str) -> None:
    document, draft = _beside("Key 7 in. The lantern oil went down the harbour steps."), _draft()
    draft["clues"][2]["line"] = line
    with pytest.raises(_Refused, match="secret"):
        check(document, quest_of(document), draft)


def test_a_record_keeps_its_everyday_words_and_not_another_quests_clue() -> None:
    """What the writer is offered of a person: a clue's everyday word takes nothing out of it."""
    document = _beside("Key 7 in. No name on it. The lantern oil went down the harbour steps.")
    npc = document["simulation_state"]["world_model"]["npcs"][WITNESS]
    npc["description"] = "He keeps every key he is given. The lantern oil went down the harbour steps at dawn."
    offered = record.offered(document["simulation_state"], quest_of(document))
    told = " ".join(text for _, text in offered[WITNESS].rows)
    assert "He keeps every key he is given." in told and "lantern oil" not in told
