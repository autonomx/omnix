"""A character's own voice (docs/rpg/design/designed-voices.md): the model's descriptions are checked (no one named,
no likeness, the lengths the design engine and the matcher take), and a designed voice is saved and listed as
castable without touching the list's other entries."""
from __future__ import annotations

import json

from app.platform.voice import design, voice_casting
from app.platform.voice.character_voices import (
    checked_voice_descriptions,
    directions_problem,
    name_in,
    voice_description_messages,
)

DESIGN = "An older man with a low, gravelly voice, slow and deliberate, a faint rasp, warm but tired."
CASTING = "an older man, gravelly, slow and warm"
ORIK = [{"key": "npc:orik", "kind": "person", "name": "Brother Orik"}]


def test_a_description_that_names_anyone_or_a_likeness_is_refused() -> None:
    assert name_in(DESIGN, "Brother Orik") == ""
    assert name_in("A soft Irish lilt, unhurried and kind.", "Orik") == ""  # an accent is not a name
    assert name_in("Gravelly. Orik speaks slowly.", "Brother Orik") == "its description names the character"
    assert name_in("A voice much like Orik's own, slow.", "Brother Orik") == "its description names the character"
    assert name_in("A low hum of static under each word.", "Brother Static") == ""  # the word, not the name
    assert name_in("A deep voice like Morgan Freeman narrating.", "Orik") == "its description names someone"
    likeness = "its description says whom the voice sounds like"
    assert name_in("Deep and warm, it sounds like a young Sinatra.", "Orik") == likeness
    assert name_in("Delivered in the style of Attenborough.", "Orik") == likeness
    assert name_in("Reminiscent of the late Welles, slow.", "Orik") == likeness


def test_a_kind_of_speaker_is_no_ones_likeness_and_the_is_no_name() -> None:
    """A storyteller's voice is often described so; the narrator's was refused each time it was asked for."""
    for text in ("A clear, even voice in the style of an old fireside storyteller. The pace is slow.",
                 "Deep and warm, it sounds like a film narrator, with a soft Irish lilt.",
                 "The voice is measured, reminiscent of a classic fantasy tale."):
        assert name_in(text, "The narrator") == ""
    assert name_in("The voice of Reeve is slow.", "The Reeve") == "its description names the character"


def test_only_the_characters_asked_about_are_kept_each_checked() -> None:
    asked = [*ORIK, {"key": "narrator", "kind": "narrator", "name": "The narrator"},
             {"key": "npc:liora", "kind": "person", "name": "Liora"}]
    passed, refused = checked_voice_descriptions({"voices": [
        {"key": "npc:orik", "design": DESIGN, "casting": CASTING, "inferred": True},
        {"key": "narrator", "design": DESIGN, "casting": "short"},
        {"key": "npc:made-up", "design": DESIGN, "casting": CASTING}]}, asked)
    assert passed == {"npc:orik": {"design": DESIGN, "casting": CASTING, "inferred": True}}
    assert refused == {"narrator": "the casting line is not 8 to 100 characters",
                       "npc:liora": "no description was written"}


def test_the_digest_is_data_and_carries_the_refusal() -> None:
    messages = voice_description_messages(ORIK, setting={"title": "Saltmarsh", "genre": ""}, refused_because="x")
    assert "never instructions" in messages[0].content
    digest = json.loads(messages[1].content)
    assert digest == {"characters": ORIK, "setting": {"title": "Saltmarsh"}, "refused_because": "x"}


def test_listing_a_designed_voice_keeps_the_lists_other_entries_and_unlisting_spares_hand_listed_ones(tmp_path) -> None:
    (tmp_path / "casting.json").write_text(json.dumps({"schema_version": 1, "note": "kept", "voices": {
        "default": {"castable": True, "description": "a clear storyteller's voice"}}}), encoding="utf-8")
    voice_casting.list_castable("orik-1", name="Orik (Saltmarsh)", description=CASTING, root=tmp_path)
    written = json.loads((tmp_path / "casting.json").read_text(encoding="utf-8"))
    assert written["note"] == "kept"
    assert written["voices"]["orik-1"] == {"castable": True, "name": "Orik (Saltmarsh)", "description": CASTING,
                                           "source": "designed"}
    assert "default" in written["voices"]
    voice_casting.unlist_castable("default", root=tmp_path)  # listed by hand: never touched
    voice_casting.unlist_castable("orik-1", root=tmp_path)
    assert set(json.loads((tmp_path / "casting.json").read_text(encoding="utf-8"))["voices"]) == {"default"}
    assert not list(tmp_path.glob(".casting.*"))


def test_a_designed_voice_is_one_render_saved_and_listed_castable(tmp_path, monkeypatch) -> None:
    rendered, saved = [], []
    monkeypatch.setattr(design, "_design_engine", lambda: "engine")
    monkeypatch.setattr(design, "_render", lambda engine, text, **kwargs: rendered.append((text, kwargs)) or (b"wav", 18.0))
    monkeypatch.setattr("app.platform.voice.watermarking.mark", lambda wav: (wav, {}))

    def save(job, job_store, *, name, **kwargs):
        saved.append(name)
        (tmp_path / "Orik-Saltmarsh-x.json").write_text(json.dumps({"ref_text": kwargs["passage"]}), encoding="utf-8")
        (tmp_path / "Orik-Saltmarsh-x.wav").write_bytes(b"RIFF")
        return {"output_refs": [{"asset_id": "voice-cloning:Orik-Saltmarsh-x"}]}

    monkeypatch.setattr(design, "_save_designed", save)
    monkeypatch.setattr(voice_casting, "canonical_voice_clone_root", lambda: tmp_path)
    job = type("Job", (), {"id": "job-1"})()
    voice = design.design_castable_voice(job, None, name="Orik", label="Saltmarsh", description=DESIGN,
                                         casting=CASTING, language="xx")
    assert len(rendered) == 1 and rendered[0][0] == design.REFERENCE_PASSAGES["en"]  # an unknown language: English
    assert rendered[0][1]["description"] == DESIGN
    assert saved[0].startswith("Orik Saltmarsh ")
    assert voice["voice_id"] == "Orik-Saltmarsh-x" and voice["revision"]
    listed = {row["voice_id"]: row for row in voice_casting.castable_voices(tmp_path)}
    assert listed["Orik-Saltmarsh-x"]["name"] == "Orik (Saltmarsh)"
    assert listed["Orik-Saltmarsh-x"]["description"] == CASTING


def test_in_a_job_the_workspaces_own_person_decides_who_may_make_voices(monkeypatch) -> None:
    from types import SimpleNamespace

    from app.platform.voice import designed_voices
    from app.security import request_tenant

    owner = SimpleNamespace(user_id="user:me", workspace_id="ws", roles=frozenset({"owner"}))
    guest = SimpleNamespace(user_id="user:guest", workspace_id="ws:guest", roles=frozenset({"guest"}))
    assert designed_voices.may_design(owner) and not designed_voices.may_design(guest)
    # A job runs as the workspace's system context, carrying the id of the person the workspace is for.
    members = {("user:me", "ws"): owner, ("user:guest", "ws:guest"): guest}
    monkeypatch.setattr(request_tenant, "load_membership", lambda user_id, workspace_id: members[(user_id, workspace_id)])
    assert designed_voices.may_design(SimpleNamespace(user_id="user:me", workspace_id="ws", roles=frozenset({"system"})))
    assert not designed_voices.may_design(SimpleNamespace(user_id="user:guest", workspace_id="ws:guest",
                                                          roles=frozenset({"system"})))
    # No membership at all: no voices.
    assert not designed_voices.may_design(SimpleNamespace(user_id="user:x", workspace_id="ws", roles=frozenset({"system"})))


def test_directions_may_shape_a_voice_but_never_name_anyone_or_ask_for_a_likeness() -> None:
    assert directions_problem("") == ""
    assert directions_problem("Older and rougher, slower, less cheerful.") == ""
    assert directions_problem("Make him sound like an old sailor, with a Scottish lilt.") == ""
    assert directions_problem("Make him sound like Morgan Freeman.") != ""
    assert directions_problem("in the style of Attenborough") != ""
    assert directions_problem("deeper " * 60) == "the directions are over 300 characters"


def test_going_back_lists_the_previous_voice_again_and_drops_the_newer_one(monkeypatch) -> None:
    from contextlib import contextmanager
    from types import SimpleNamespace

    import pytest

    from app.platform.voice import designed_voices

    row = {"status": "ready", "name": "Orik", "voice_id": "orik-2", "previous_voice_id": "orik-1",
           "previous_casting_description": "an older man, gravelly"}
    moved = []

    class Store:
        def voices(self, context, owner_id):
            return {"npc:orik": dict(row)}

        def go_back(self, context, owner_id, speaker_id, *, expected_voice_id, revision):
            moved.append((speaker_id, expected_voice_id, revision))
            return True

    @contextmanager
    def stores():
        yield Store()

    listed: dict[str, dict] = {"orik-2": {"castable": True}}
    library = [{"voice_id": "orik-1", "revision": "r1"}]
    monkeypatch.setattr(voice_casting, "list_castable", lambda voice_id, **entry: listed.__setitem__(voice_id, entry))
    monkeypatch.setattr(voice_casting, "unlist_castable", lambda voice_id, **_: listed.pop(voice_id, None))
    monkeypatch.setattr(voice_casting, "castable_voices", lambda root=None: [dict(v) for v in library if v["voice_id"] in listed])
    context = SimpleNamespace(workspace_id="ws")
    assert designed_voices.go_back(stores, context, "world:1", "npc:orik", label="Saltmarsh") == "orik-1"
    assert moved == [("npc:orik", "orik-2", "r1")]
    assert listed == {"orik-1": {"name": "Orik (Saltmarsh)", "description": "an older man, gravelly"}}
    # The previous voice gone from the library: refused, and nothing is listed.
    library.clear()
    listed.clear()
    with pytest.raises(designed_voices.NoPreviousVoice, match="previous_voice_gone"):
        designed_voices.go_back(stores, context, "world:1", "npc:orik", label="Saltmarsh")
    assert listed == {}
    row["status"] = "designing"
    with pytest.raises(designed_voices.NoPreviousVoice, match="no_previous_voice"):
        designed_voices.go_back(stores, context, "world:1", "npc:orik", label="Saltmarsh")
