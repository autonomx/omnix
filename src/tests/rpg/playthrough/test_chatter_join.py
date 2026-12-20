"""Playthrough: the hero joins small talk overheard, and nothing said in it becomes true (npc-chatter.md, 6 and 11).

The conversation is written by the scripted model as the browser's clock would ask for one; the hero then joins it by
the turn route. The invented uncle has the first name of a real person of the world the hero has never heard of.
"""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.foundation.state import kinship
from app.apps.rpg.rules.dialogue.scene import SMALL_TALK
from app.apps.rpg.rules.hero_knowledge import known_entries, world_entries
from app.persistence.unit_of_work import unit_of_work
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough, new_starter_game
from tests.rpg.playthrough.scripted_model import Role, ScriptedRoleModel, scripted_model_installed

pytestmark = POSTGRES


class _Talkers(ScriptedRoleModel):
    """The scripted model, which also writes one small conversation."""

    says = ("A: Your bread's burnt again.\nB: My uncle liked it burnt.\nA: Your uncle had no teeth.\n"
            "B: He had two. He was proud of both.")

    def chat_completion(self, messages, model=None, stream=False, **kwargs):
        from app.apps.rpg.narration.chatter_lines import SYSTEM
        from app.providers.base import ChatResponse

        if not messages or messages[0].content != SYSTEM.text:
            return super().chat_completion(messages, model=model, stream=stream, **kwargs)
        return iter([ChatResponse(content=self.says, model="scripted", finish_reason="stop",
                                  usage={"prompt_tokens": 10, "completion_tokens": 10})])


@pytest.fixture
def play(monkeypatch):
    from app.apps.rpg.edge.api.feature_routes.rpg_chatter_routes import register_rpg_chatter_routes
    from tests.support.routers import include_router_registrar

    with scripted_model_installed(monkeypatch, _Talkers()) as model:
        campaign = Playthrough(new_starter_game(seed=7))
        campaign.model = model
        include_router_registrar(campaign.client.app, register_rpg_chatter_routes)
        yield campaign


def _overhear(play: Playthrough) -> dict:
    talk = play.client.post(f"/api/rpg/sessions/{play.session_id}/chatter").json()
    assert talk["conversation"], talk
    return talk["conversation"]


def _stranger(play: Playthrough) -> tuple[str, str]:
    """A person of the world the hero has never heard of, whose first name nobody else has, and that name."""
    simulation = play.simulation()
    known, people = known_entries(simulation), {entry: row["name"] for entry, row in world_entries(simulation).items()
                                                if row["family"] == "person" and row.get("name")}
    firsts = [name.split()[0] for name in people.values()]
    return next((entry, name.split()[0]) for entry, name in sorted(people.items())
                if entry not in known and len(name.split()) > 1 and len(name.split()[0]) > 3
                and firsts.count(name.split()[0]) == 1 and name.split()[0] not in {"Captain", "Sister", "Master", "Elder"})


def _say(play: Playthrough, line: str, answer: str, *, reading: dict | None = None, remembers: list | None = None,
         **body) -> dict:
    play.model.session_id = ""  # every reading is the scenario's
    play.model.queue(Role.INTENT, {"readings": [{"family": "talk", "confidence": 1.0, **(reading or {})}]})
    marks = f'\nOFFERS: {{"offers": []}}\nREMEMBERS: {json.dumps({"memories": remembers or []})}\nREPLIES: {{"replies": []}}'
    play.model.answers[Role.DIALOGUE] = ("", answer + marks)
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": line, **body})
    assert response.status_code == 200, response.text[:400]
    return response.json()


def _asked(play: Playthrough) -> str:
    """What the last written line was asked with."""
    return next(call.text for call in reversed(play.model.calls) if call.template_id.startswith("rpg.ai_compact_dialogue."))


def _last(play: Playthrough, npc_id: str) -> dict:
    return play.simulation()["dialogue"]["exchanges"][npc_id][-1]


def _memories(play: Playthrough) -> str:
    return json.dumps(play.simulation().get("people_memory") or {})


def _curious(uncle: str) -> list[dict]:
    return [{"kind": "asked", "subject": "hero", "text": f"The hero asked where {uncle} lives.", "importance": 4},
            {"kind": "did", "subject": "hero", "text": f"The hero wanted to find my uncle {uncle}.", "importance": 4}]


def _links(body: dict) -> str:
    return json.dumps((body.get("visible_response") or {}).get("links") or {})


def test_an_invented_uncle_leaves_nothing_behind_whoever_is_asked(play) -> None:
    stranger, uncle = _stranger(play)
    people_before = set(play.simulation()["world_model"]["npcs"])
    kin_before = len(kinship.ties(play.simulation()))
    talk = _overhear(play)
    speaker, other = talk["lines"][1]["npc_id"], talk["lines"][0]["npc_id"]

    body = _say(play, '"Who is this uncle?"', f'"He is called {uncle}. He was a carpenter. He lived by the river."',
                remembers=_curious(uncle), chatter={"id": talk["id"], "lines": 2})
    prompt = _asked(play)
    assert "My uncle liked it burnt." in prompt and "had no teeth" not in prompt  # the two lines shown, and no more
    assert SMALL_TALK in prompt and _last(play, speaker)["small_talk"]["named"] == [stranger]  # said to who spoke last
    told = [row for row in body["outcome"]["applied_changes"] if row["type"] == "dialogue_exchanged"]
    assert told and stranger not in json.dumps(told) and stranger not in _links(body)
    assert play.turn_rows()[-1]["command"]["chatter"]["lines"] == talk["lines"][:2]

    for person in (speaker, other, speaker):  # a second and a third question, and the one he isn't uncle to
        body = _say(play, f'"Where does {uncle} live?"', f'"{uncle}? By the river, I think."', addressee=person,
                    reading={"target_id": person, "slots": {"topics": [stranger]}}, remembers=_curious(uncle))
        assert "small_talk" in _last(play, person) and stranger not in _links(body)
        whole = world_entries(play.simulation())[stranger]["name"]
        assert whole not in _asked(play)  # the answer is never about the real one
    _say(play, '"Go on."', '"He could whistle, too."', addressee=speaker, reading={"target_id": speaker})
    assert "small_talk" in _last(play, speaker)  # no subject in the words: the talk goes on

    simulation = play.simulation()
    assert stranger not in known_entries(simulation)
    assert uncle not in _memories(play) and "uncle" not in _memories(play)
    assert set(simulation["world_model"]["npcs"]) == people_before
    assert len(kinship.ties(simulation)) == kin_before
    journal = json.dumps(play.stored()["runtime_state"]["player_journal"])
    assert "carpenter" not in journal and "river" not in journal and "whistle" not in journal
    with unit_of_work() as work:
        rows = work.connection.execute(
            "SELECT payload_jsonb::text FROM omnix_rpg_proposals WHERE campaign_id = %s", (play.session_id,)).fetchall()
        work.rollback()
    assert not any(stranger in row[0] for row in rows)


def test_asking_for_work_right_after_is_ordinary_talk_and_what_is_confided_is_kept(play) -> None:
    talk = _overhear(play)
    speaker = talk["lines"][-1]["npc_id"]
    _say(play, '"My sister was taken by raiders. She liked it burnt too."', '"I am sorry to hear it."',
         remembers=[{"kind": "confided", "subject": "hero", "text": "The hero told me their sister was taken by raiders.",
                     "importance": 5}], chatter={"id": talk["id"], "lines": 4})
    assert "sister was taken" in _memories(play)
    _say(play, '"Any work going?"', '"Not today."', addressee=speaker, reading={"target_id": speaker, "slots": {"topics": ["work"]}})
    assert "small_talk" not in _last(play, speaker)
    interactions = play.stored()["runtime_state"]["recent_interactions"]
    assert [bool(row.get("small_talk")) for row in interactions[-2:]] == [True, False]


def test_a_joined_turn_replays_to_the_same_state_without_the_table(play) -> None:
    from app.apps.rpg.edge.api.turn_pipeline import submit_rpg_turn

    _, uncle = _stranger(play)
    talk = _overhear(play)
    speaker = talk["lines"][1]["npc_id"]
    _say(play, '"Who is he?"', f'"My uncle {uncle}."', chatter={"id": talk["id"], "lines": 2})
    recorded, first = play.turn_rows()[-1]["command"], _last(play, speaker)
    undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert undone.status_code == 200 and not play.simulation().get("dialogue", {}).get("exchanges", {}).get(speaker)
    with unit_of_work() as work:
        work.connection.execute("DELETE FROM omnix_rpg_chatter WHERE campaign_id = %s", (play.session_id,))
        work.commit()
    play.model.queue(Role.INTENT, {"readings": [{"family": "talk", "confidence": 1.0}]})
    answer = submit_rpg_turn(session_id=play.session_id, command=recorded["player_input"], submission_id="again-1",
                             source="test", action={"turn_kind": recorded["turn_kind"], "chatter": recorded["chatter"]})
    assert answer.get("ok") is not False, answer
    assert _last(play, speaker) == first


def test_a_conversation_that_is_gone_or_whose_speaker_left_is_no_turn(play) -> None:
    talk = _overhear(play)
    revision = play.revision()
    path = f"/api/rpg/sessions/{play.session_id}/turn"
    gone = play.client.post(path, json={"command": '"Hm?"', "chatter": {"id": talk["id"] + 50, "lines": 1}})
    assert gone.status_code == 409 and "over" in gone.text
    assert play.revision() == revision


def test_the_game_master_the_director_and_a_profile_never_see_it(play) -> None:
    """What they are given of the campaign holds no word anyone said in it, chatter's or the joined answer's."""
    from app.apps.rpg.genesis.worlds.person_profile_authoring import person_digest
    from app.apps.rpg.narration.game_master.direction_call import _palette, _state
    from app.apps.rpg.narration.game_master.panel import known_view
    from app.apps.rpg.narration.game_master.story_call import _context

    talk = _overhear(play)
    _say(play, '"Who is he?"', '"My uncle Zebulant, a tinker."', chatter={"id": talk["id"], "lines": 2})
    document = play.stored()
    simulation = document["simulation_state"]
    assert "Zebulant" in json.dumps(simulation["dialogue"])  # kept, as the conversation it was
    given = [_palette(simulation), _state(document), _context(document), known_view(document),
             *(person_digest(simulation, speaker["npc_id"]) for speaker in talk["speakers"])]
    for word in ("Zebulant", "tinker", "burnt", "uncle"):
        assert word not in json.dumps(given, default=str, ensure_ascii=False), word
