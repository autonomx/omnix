"""Small talk the hero joined makes nothing true (docs/rpg/design/npc-chatter.md, 6 and 11)."""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.foundation.state.changes import DialogueExchanged, InteractionRecorded, SmallTalkMark
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.dialogue.scene import SMALL_TALK, scene_context
from app.apps.rpg.rules.dialogue.small_talk import forgets, links_of, mark, mentioned, own_topics, shown_to
from app.apps.rpg.rules.people_memory import remembered
from app.apps.rpg.session.scene_telling import scene_so_far

LIORA, ORIK, PORTER, MIRA = "npc:liora", "npc:orik", "npc:porter", "npc:mira"
OVERHEARD = {"id": 1, "speakers": [{"npc_id": ORIK, "name": "Orik Vane"}, {"npc_id": LIORA, "name": "Liora Fen"}],
             "lines": [{"npc_id": ORIK, "name": "Orik Vane", "text": "You plane a board like your uncle."},
                       {"npc_id": LIORA, "name": "Liora Fen", "text": "My uncle couldn't plane butter. Ask Mira."}]}


def _campaign(*, known: tuple[str, ...] = (LIORA, ORIK)) -> dict:
    world = {"npcs": {LIORA: {"name": "Liora Fen", "role": "keeper"}, ORIK: {"name": "Orik Vane", "role": "smith"},
                      PORTER: {"name": "Tomas Reed", "role": "porter"}, MIRA: {"name": "Mira Fen", "role": "weaver"}},
             "locations": {"loc:mill": {"name": "The Mill"}}}
    return {"simulation_state": {
                "tick": 5, "world_model": world, "player_state": {"location_id": "loc:mill"},
                "present_npc_state": {"present_npc_ids": [LIORA, ORIK]},
                "hero_knowledge": {"entries": {entry: {"kind": "met", "tick": 0} for entry in known}}},
            "runtime_state": {"state_revision": 1}}


def _talk(document: dict, speaker: str = LIORA, **more):
    return shown_to(document["simulation_state"], document["runtime_state"], speaker, **more)


def _said(document: dict, player: str, npc: str, *, speaker: str = LIORA, idle: SmallTalkMark | None = None,
          revision: int = 2) -> dict:
    """The exchange, and its interaction, as a turn commits them."""
    document, _ = reduce(document, [
        DialogueExchanged(npc_id=speaker, name="x", player_line=player, npc_line=npc, small_talk=idle,
                          present=(LIORA, ORIK)),
        InteractionRecorded(event={"interaction_id": f"interaction:{revision}", "sequence": revision,
                                   "state_revision": revision, "player_input": player, "speaker_id": speaker,
                                   "visible_response": {"narration": "", "messages": [{"speaker": "x", "text": npc}]},
                                   "narrative_response_id": "r", "witnessed": {"there": [LIORA, ORIK]}, **({"small_talk": {"with": speaker}} if idle else {})})])
    return document


def _uncle(document: dict) -> dict:
    """The hero joined, asked who the uncle is, and was told a name nobody handed the writer."""
    joined = _talk(document, overheard=OVERHEARD)
    answer = '"He is called Tomas. He was a carpenter."'
    return _said(document, '"Who is this uncle?"', answer,
                 idle=mark(document["simulation_state"], joined, answer=answer, told="{}", taken=()))


def test_the_overheard_lines_are_all_the_writer_is_told_to_have_been_said() -> None:
    talk = _talk(_campaign(), overheard=OVERHEARD)
    assert talk.joins and talk.shown and [row.who for row in talk.said] == [ORIK, LIORA]
    assert talk.real == {MIRA} and not talk.named  # a name in a line was in its material: never a chance one
    assert own_topics(talk, (MIRA, PORTER)) == ((MIRA, PORTER), ())


def test_an_answers_chance_name_is_the_talks_and_not_the_porters() -> None:
    document = _uncle(_campaign())
    row = document["simulation_state"]["dialogue"]["exchanges"][LIORA][-1]
    assert row["small_talk"] == {"named": [PORTER], "real": [MIRA], "held": []}
    for speaker in (LIORA, ORIK):  # whoever is asked
        talk = _talk(document, speaker)
        assert own_topics(talk, (PORTER, "work")) == (("work",), (PORTER,))
    assert _talk(document).goes_on and not _talk(document, ORIK).goes_on


def test_a_porter_the_hero_knows_is_the_porter() -> None:
    document = _uncle(_campaign(known=(LIORA, ORIK, PORTER)))
    assert own_topics(_talk(document), (PORTER,)) == ((PORTER,), ())


def test_a_name_the_plan_holds_is_the_worlds() -> None:
    simulation = _campaign()["simulation_state"]
    made = mark(simulation, _talk(_campaign(), overheard=OVERHEARD), answer="Ask Tomas Reed at the gate.",
                told=json.dumps({"common_knowledge": [{"person": "Tomas Reed", "is": "porter"}]}), taken=())
    assert made.held == (PORTER,) and made.named == ()


def test_a_real_sister_can_still_be_asked_after_when_the_talk_goes_on() -> None:
    document = _campaign()
    first = _talk(document, overheard=OVERHEARD)
    document = _said(document, '"Go on."', '"Mira would tell you."',
                     idle=mark(document["simulation_state"], first, answer='"Mira would tell you."', told="{}", taken=()))
    again = _talk(document)
    second = mark(document["simulation_state"], again, answer="Mira, yes.", told="{}", taken=())
    assert second.named == () and second.real == (MIRA,)


def test_two_people_of_one_name_are_both_the_talks() -> None:
    document = _campaign()
    document["simulation_state"]["world_model"]["npcs"]["npc:other"] = {"name": "Tomas Vale"}
    assert mentioned(document["simulation_state"], "He is called Tomas.") == {PORTER, "npc:other"}
    assert mentioned(document["simulation_state"], "He is called tomas, at the mill.") == set()


def test_marked_talk_stands_under_its_own_heading() -> None:
    document = _said(_uncle(_campaign()), '"Any work?"', '"There is a fence down."', revision=3)
    rows = scene_context(document["simulation_state"], document["runtime_state"], LIORA)["this_scene"]
    assert [row.get("small_talk") for row in rows] == [SMALL_TALK, None]
    assert scene_context(document["simulation_state"], document["runtime_state"], ORIK)["this_scene"][0]["small_talk"]
    told = scene_so_far(document)
    assert told[0].startswith(f"[{SMALL_TALK}]\n") and SMALL_TALK not in told[1]
    document["simulation_state"]["tick"] = 40  # a later scene: their own talks before it
    earlier = scene_context(document["simulation_state"], document["runtime_state"], LIORA)["earlier_with_them"]
    assert [row.get("small_talk") for row in earlier] == [SMALL_TALK, None]


def test_the_last_turns_told_still_count_when_they_have_walked_away() -> None:
    document = _uncle(_campaign())
    document["simulation_state"]["present_npc_state"]["present_npc_ids"] = [ORIK]
    assert own_topics(_talk(document, ORIK), (PORTER,))[1] == (PORTER,)
    document = _said(document, '"Morning."', '"Morning."', speaker=ORIK, revision=3)
    document = _said(document, '"Busy?"', '"Always."', speaker=ORIK, revision=4)
    assert own_topics(_talk(document, ORIK), (PORTER,)) == ((PORTER,), ())  # no longer shown: the porter again


def _kept(document: dict, memory: dict, *, said: str, answer: str, idle: bool, joined: bool = False,
          speaker: str = LIORA) -> bool:
    talk = _talk(document, speaker, **({"overheard": OVERHEARD} if joined else {}))
    changes = remembered(document["simulation_state"], speaker, [{"subject": "hero", "importance": 3, **memory}],
                         about={"hero": ""}, secrets=(), said=said, revision=3,
                         forgets=forgets(document["simulation_state"], talk, idle=idle, speaker_id=speaker, said=said,
                                         answer=answer, told="{}", hero_name="Kael"))
    return bool(changes)


@pytest.mark.parametrize(("kind", "text", "said", "kept"), [
    ("asked", "The hero asked who my kin are.", '"Who is this uncle of yours, and your kin?"', False),
    ("did", "The hero was curious about my uncle.", '"I am curious. Who is this uncle?"', False),
    ("did", "The hero laughed about Tomas with me.", '"I laugh. What was he like?"', False),
    ("confided", "The hero told me their sister was taken.", '"My sister was taken too."', True),
    ("confided", "The hero told me their uncle raised them.", '"My uncle raised me."', True),
    ("promised", "The hero promised to come back tomorrow.", '"I promise I will come back tomorrow."', True),
    ("confided", "Kael told me the war took everything.", '"The war took everything from me."', True),
])
def test_what_is_remembered_of_small_talk_is_only_the_heros_own(kind: str, text: str, said: str, kept: bool) -> None:
    assert _kept(_campaign(), {"kind": kind, "text": text}, said=said, joined=True, idle=True,
                 answer='"He is called Tomas. He was a carpenter."') is kept


def test_a_later_ordinary_exchange_keeps_no_memory_of_what_was_made_up() -> None:
    document = _uncle(_campaign())
    asked = '"I am looking for Tomas, and for work."'
    for speaker in (LIORA, ORIK):
        assert not _kept(document, {"kind": "asked", "text": "The hero was looking for Tomas."}, said=asked,
                         answer='"Oh?"', idle=False, speaker=speaker)
        assert _kept(document, {"kind": "asked", "text": "The hero was looking for work."}, said=asked,
                     answer='"Oh?"', idle=False, speaker=speaker)


def test_without_small_talk_nothing_is_forgotten() -> None:
    document = _said(_campaign(), '"Who is Tomas?"', '"Tomas Reed, the porter."')
    talk = _talk(document)
    assert forgets(document["simulation_state"], talk, idle=False, speaker_id=LIORA, said="x", answer="y", told="") is None


def test_a_marked_turn_links_what_its_plan_held_and_is_heard_of_by_nobody() -> None:
    document = _uncle(_campaign())
    links = links_of(document, 2)
    assert links.only == frozenset() and not links.hears
    document = _said(document, '"Any work?"', '"Tomas would know."', revision=3)
    links = links_of(document, 3)  # ordinary talk, whose writer was still shown the small talk
    assert links.only is None and links.hears and links.never == {PORTER}
    assert links_of(document, 99).only is None


def test_the_outcome_names_nobody_the_hero_has_not_heard_of() -> None:
    change = DialogueExchanged(npc_id=LIORA, small_talk=SmallTalkMark(named=(PORTER,)))
    assert PORTER not in change.reported().model_dump_json() and change.reported().small_talk is not None
