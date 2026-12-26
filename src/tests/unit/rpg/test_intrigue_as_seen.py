"""What a turn's changes are to those who haven't shown they know the hero (stealth-and-intrigue.md, section 7): whose
trust moves, whom a memory is of, finding out, and letting it be seen."""
from __future__ import annotations

import ast
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.presentation.outcome_facts import outcome_facts
from app.apps.rpg.rules import people_memory as P
from app.apps.rpg.rules.intrigue import as_seen as A
from app.apps.rpg.rules.intrigue import esteem as E
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.reading import THE_HERO, Taken, read, went
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.session.turn.consequences import turn_consequences
from app.apps.rpg.session.turn.seen import first_seen

from .test_crime_reach import SQUARE, TOMAS, _at, _sim
from .test_intrigue_law import LOOK, OTHER, _hooded
from app.apps.rpg.foundation.state.bond import held_back, own_trust, shown_trust

RPG = Path(__file__).resolve().parents[4] / "src" / "app" / "apps" / "rpg"
# Every reason a rule gives a regard, as the code writes it (section 7, "What the writers write").
REASONS = {
    A.SEEN_NOW: {"REASON", "reason", "'saw_an_attack'", "'attacked'", "'crime:bribe_refused'", "f'crime:{kind}'",
                 "f'crime:{change.kind}'", "'crime:cheat'", "GAME", "RETURNED",
                 "'crime:warned_off'", "'crime:returned'", "'coin_given'", "'talked_down'",
                 "f'gift:{_id(item)}'",
                 "'stood_aside'", "'helped'", "'found_hiding'", "'followed'", "'told_story'", "RESCUED", "TOOK",
                 "f\"minds:{ids['quest_id']}\"", "f'minds:{L.quest_id_of(quest)}'"},
    A.HEROS_OWN: {"'fought_beside'", "'a debt seized'", "'a debt unpaid'", "'collectors sent'", "'marriage_left'",
                  "'funeral'", "'child_taken_in'", "f'kin_{event}'", "'kin_word'", "'in_law'", "SEEN_THROUGH",
                  "FOUND_OUT", "JOINED", "BREAKING_DEED", "TURN_CAP", "DEED", "DEED_BOND", "STEP", "END", "'unpaid'",
                  "'going_without'", "LEFT_WAITING", "'politics:bribe_refused'", "'politics:favour'",
                  "LEFT_THERE", "cause"},
    A.QUESTS_END: {"f'completed:{quest_id}'", "f'{why}:{quest_id}'"},
}


def _doc(seen: str = B.FOOLED) -> dict:
    return _hooded(_at(SQUARE, 10 * 60, (TOMAS,)), seen=seen, who=(TOMAS,))


def _marked(doc: dict, *changes: c.StateChange) -> list:
    made, _ = first_seen(doc, list(changes))
    assert made is not None
    return made


def _regard(delta: int = -10, reason: str = "attacked") -> c.RegardChanged:
    return c.RegardChanged(npc_id=TOMAS, name="Tomas", delta=delta, reason=reason)


def _memory(text: str = "The hero attacked me.", event: str = "attacked") -> c.MemoryNoted:
    return c.MemoryNoted(npc_id=TOMAS, memory_id=f"m:{event}", kind="saw", subject="hero", event=event, text=text)


def test_every_reason_of_a_regard_is_in_one_of_three_groups() -> None:
    found = set()
    for path in RPG.rglob("*.py"):
        text = path.read_text("utf-8")
        for node in ast.walk(ast.parse(text)) if "RegardChanged(" in text else ():
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "RegardChanged":
                found.add(next(ast.unparse(word.value) for word in node.keywords if word.arg == "reason"))
    assert found == set().union(*REASONS.values()), "say whether it is of whom they saw, or of the hero (section 7)"
    from app.apps.rpg.rules import leisure
    from app.apps.rpg.rules.belief.judging import REASON
    from app.apps.rpg.rules.party import deeds, stories, upkeep

    said = {"REASON": REASON, "reason": "persuade", "JOINED": deeds.JOINED, "BREAKING_DEED": deeds.BREAKING_DEED,
            "TURN_CAP": deeds.TURN_CAP, "DEED": deeds.DEED, "DEED_BOND": deeds.DEED, "STEP": stories.STEP,
            "END": stories.END, "LEFT_WAITING": upkeep.LEFT_WAITING, "SEEN_THROUGH": A.SEEN_THROUGH,
            "GAME": leisure.GAME, "RETURNED": leisure.RETURNED, "LEFT_THERE": "left_captive", "FOUND_OUT": A.FOUND_OUT, "cause": "ending:q:layer:e", "f'{why}:{quest_id}'": "abandoned:q"}
    for group, reasons in REASONS.items():
        for reason in reasons:
            spoken = said.get(reason) or reason.removeprefix("f").strip("'").replace("{", "").replace("}", "")
            assert A.basis(spoken) == group, reason


def test_a_mask_s_blow_moves_the_mask_s_trust_and_not_the_hero_s() -> None:
    doc = _doc()
    made = _marked(doc, _regard(), _memory())
    after = reduce(doc, made)[0]
    sim = _sim(after)
    assert own_trust(sim, TOMAS) == 0 and S.taken(sim, TOMAS)["trust"] == -10 == E.trust_met(sim, TOMAS)
    [row] = P.memories_kept(sim, TOMAS)
    assert row["guise"]["look"] == LOOK and row["subject"] == LOOK and "hero" not in row["text"] and "knew" not in row
    assert P.memories_shown(sim, TOMAS) == []


def test_somebody_who_knows_and_is_quiet_keeps_both_back() -> None:
    doc = _doc(B.KNOWS)
    after = reduce(doc, _marked(doc, _regard(), _memory()))[0]
    sim = _sim(after)
    assert held_back(sim, TOMAS) == -10 and shown_trust(sim, TOMAS) == 0 and own_trust(sim, TOMAS) == -10
    [row] = P.memories_kept(sim, TOMAS)
    assert row["knew"] is True and row["text"].startswith("The hero, ") and P.memories_shown(sim, TOMAS) == []


def test_what_the_player_is_told_says_the_same_of_both() -> None:
    told = []
    for seen in (B.FOOLED, B.KNOWS):
        doc = _doc(seen)
        made = _marked(doc, _regard(), _memory())
        after = reduce(doc, made)[0]
        sent = reported(made, before=doc, after=after)
        assert not any(isinstance(change, c.MemoryNoted) for change in sent)
        [regard] = [change for change in sent if isinstance(change, c.RegardChanged)]
        assert not regard.held and "look" not in regard.guise
        told.append([fact.text for fact in outcome_facts(sent, after)])
    assert told[0] == told[1] and any("Tomas thinks less of the " in text for text in told[0])


def test_two_looks_of_one_act_are_two_memories() -> None:
    doc = _doc()
    one = _memory().model_copy(update={"subject": "npc:x", "guise": {"look": LOOK, "name": ""}})
    two = one.model_copy(update={"memory_id": "m:2", "guise": {"look": OTHER, "name": ""}})
    after = reduce(doc, [one, two, one.model_copy(update={"memory_id": "m:3"})])[0]
    assert [row["memory_id"] for row in P.memories_kept(_sim(after), TOMAS)] == ["m:2", "m:3"]


def test_finding_out_openly_costs_the_hero_and_ends_the_guise_s_trust() -> None:
    doc = reduce(_doc(), _marked(_doc(), _regard(-10)))[0]
    look = c.GuiseLooked(npc_id=TOMAS, look=LOOK, seen="knows", day=1, told=True)
    made = _marked(doc, look, c.TakenFor(npc_id=TOMAS, gone=True))
    sim = _sim(reduce(doc, made)[0])
    assert shown_trust(sim, TOMAS) == -A.LOSS and not S.taken(sim, TOMAS)
    [row] = P.memories_kept(sim, TOMAS)
    assert row["event"] == A.FOUND_OUT and row["text"].endswith("was the hero.") and "guise" not in row
    # and the same said by the hero costs less
    owned = _marked(doc, look.model_copy(update={"owned": True}), c.TakenFor(npc_id=TOMAS, gone=True))
    assert shown_trust(_sim(reduce(doc, owned)[0]), TOMAS) == -A.LOSS_TOLD


def test_finding_out_a_look_they_never_dealt_with_costs_nothing() -> None:
    doc = _at(SQUARE, 10 * 60, (TOMAS,))
    doc = _hooded(doc, seen=B.FOOLED, who=())
    made = _marked(doc, c.GuiseLooked(npc_id=TOMAS, look=LOOK, seen="knows", day=1, told=True))
    assert [change.type for change in made] == ["guise_looked"]


def test_what_was_kept_back_comes_out_when_they_deal_with_the_hero() -> None:
    doc = reduce(_doc(), _marked(_doc(), _regard(10, "helped")))[0]
    quiet = _marked(doc, c.GuiseLooked(npc_id=TOMAS, look=LOOK, seen="knows", day=1), c.TakenFor(npc_id=TOMAS, gone=True))
    doc = reduce(doc, quiet)[0]
    sim = _sim(doc)
    assert held_back(sim, TOMAS) == -A.LOSS_HELPED and shown_trust(sim, TOMAS) == 0 and A.keeps_quiet(sim, TOMAS)
    assert not any(isinstance(change, c.RegardChanged) for change in reported(quiet, before=doc, after=doc))
    bare = reduce(doc, [c.GuiseDropped(look=LOOK)])[0]
    said = c.DialogueExchanged(npc_id=TOMAS, name="Tomas", player_line="Hello.", npc_line="You.")
    made = _marked(bare, said)
    sim = _sim(reduce(bare, made)[0])
    assert held_back(sim, TOMAS) == 0 and shown_trust(sim, TOMAS) == -A.LOSS_HELPED and not A.keeps_quiet(sim, TOMAS)
    assert [row["event"] for row in P.memories_shown(sim, TOMAS)] == [A.FOUND_OUT]
    assert _marked(reduce(bare, made)[0], said) == [said]  # once


def test_an_exchange_and_a_quest_keep_how_the_hero_went() -> None:
    doc = _doc()
    said = c.DialogueExchanged(npc_id=TOMAS, name="Tomas", player_line="Hello.", npc_line="Who are you?")
    offered = c.QuestOffered(quest_id="quest:x", npc_id=TOMAS, quest={"title": "Bread", "status": "available"})
    after = _sim(reduce(doc, _marked(doc, said, offered))[0])
    assert after["dialogue"]["exchanges"][TOMAS][-1]["look"]["look"] == LOOK == went(after, TOMAS)["look"]
    quest = next(row for row in after["quest_state"]["quests"] if row.get("quest_id") == "quest:x")
    assert quest["look"]["look"] == LOOK


def _with_quest(doc: dict, **look: str) -> dict:
    return reduce(doc, [c.QuestOffered(quest_id="quest:x", npc_id=TOMAS, look=look,
                                       quest={"title": "Bread", "status": "active", "giver_id": TOMAS})])[0]


def test_a_quest_given_to_the_mask_and_ended_elsewhere_is_the_mask_s() -> None:
    from app.apps.rpg.rules.intrigue.reading import Reading

    doc = _with_quest(_doc(), look=LOOK, name="")
    sim = _sim(doc)
    away = Reading(True, frozenset(), {})
    assert A.of_a_quest(sim, TOMAS, "quest:x", away, done=True).look == LOOK
    assert A.of_a_quest(sim, TOMAS, "quest:none", away, done=True) == THE_HERO
    assert A.of_a_quest(sim, TOMAS, "quest:x", read(sim), done=False).look == LOOK
    assert A.of_a_quest(sim, TOMAS, "quest:none", read(sim), done=True).look == LOOK  # they saw the mask bring it
    # the mask is off, and the man it was given to is remembered: only the memory is of him
    bare = reduce(doc, [c.GuiseDropped(look=LOOK), c.TakenFor(npc_id=TOMAS, gone=True),
                        c.TakenFor(npc_id=TOMAS, look="face", name="Tam", day=1)])[0]
    made = A.as_seen(_sim(bare), [_regard(-10, "failed:quest:x")], away)
    sim = _sim(reduce(bare, made)[0])
    assert S.taken(sim, TOMAS)["trust"] == 0 and own_trust(sim, TOMAS) == 0


def test_the_steps_after_the_action_mark_what_they_make() -> None:
    doc = _doc()
    applied = _marked(doc, _regard())
    after = reduce(doc, applied)[0]
    _, made, _ = turn_consequences(after, applied, before=_sim(doc))
    [kept] = [change for change in made if isinstance(change, c.MemoryNoted) and change.event == "attacked"]
    assert kept.guise["look"] == LOOK and "hero" not in kept.text


def test_a_look_named_where_they_live_is_found_out_and_kept() -> None:
    from app.apps.rpg.rules.word.reputation import person_settlement

    doc = _doc()
    home = person_settlement(_sim(doc), TOMAS)
    assert home and A.names_heard(_sim(doc)) == []
    doc = reduce(doc, [c.TakenFor(npc_id=TOMAS, look=LOOK, day=1), c.GuiseTied(look=LOOK, to=home, how="seen", day=1)])[0]
    made = A.names_heard(_sim(doc))
    sim = _sim(reduce(doc, A.as_seen(_sim(doc), made, read(_sim(doc))))[0])
    assert held_back(sim, TOMAS) == -A.LOSS and not S.taken(sim, TOMAS) and A.names_heard(sim) == []


def test_words_say_whom_they_saw() -> None:
    sim = _sim(_doc())
    fooled = A.told_as(sim, "I saw the hero attack Ana, and the hero ran.", Taken(LOOK))
    assert fooled.startswith("I saw a ") and " and the " in fooled and "hero" not in fooled
    assert A.told_as(sim, "The hero gave me bread.", Taken("face", "Tam")) == "Tam gave me bread."
    assert A.told_as(sim, "The hero gave me bread.", Taken("face", "Tam", knew=True)) == "The hero, as Tam, gave me bread."


def test_a_name_never_believed_costs_nothing_when_a_second_is_given() -> None:
    from app.apps.rpg.rules.crime.record import applied
    from tests.unit.rpg.test_intrigue_names import PELL, simulation, told

    sim = simulation(knowing=[PELL])
    for name in ("Tam", "Jory"):
        heard = told(sim, f"Call me {name}.", name)
        made = A.as_seen(sim, heard.changes, read(sim))
        assert not any(isinstance(change, (c.RegardChanged, c.MemoryNoted)) for change in made), name
        sim = applied(sim, made)
