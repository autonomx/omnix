"""A world's designed voices (docs/rpg/design/designed-voices.md, Q-153..Q-160): asked for by a button or as people
are met, described by the model from public canon only, made by the design engine, and heard in every campaign of
the world over an automatic or the author's voice but never over the player's own choice."""
from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.apps.rpg.session import voice_cast, world_voices
from app.apps.rpg.session.voice_cast import NARRATOR
from app.platform.voice.contracts import DesignedVoicesUnavailable

WORLD = "world_1"
DOCUMENT = {
    "state": {"world_binding": {"kind": "published", "world_id": WORLD}},
    "simulation_state": {
        "world_model": {"title": "Saltmarsh", "npcs": {
            "npc:orik": {"name": "Orik", "role": "innkeeper", "description": "an old innkeeper, gruff",
                         "secrets": ["Orik hides the smuggler's key"]},
            "npc:liora": {"name": "Liora", "role": "guide", "description": "a young guide, quick"}}},
        "dialogue": {"exchanges": {"npc:orik": [{"player": "hi", "npc": "hello"}]}},
        "present_npc_state": {"present_npc_ids": ["npc:liora"]},
    },
}
OWNER = SimpleNamespace(roles=frozenset({"owner"}), workspace_id="ws")
GUEST = SimpleNamespace(roles=frozenset({"guest"}), workspace_id="ws")


class _Voices:
    """The world's voices as the repository keeps them (migration 0222), in memory."""

    def __init__(self, rows=None, automatic=True) -> None:
        self.rows = {speaker: dict(row) for speaker, row in (rows or {}).items()}
        self.on = automatic
        self.setting = {"title": "Saltmarsh", "description": "A fen town.", "genre": "fantasy", "tone": "grim"}

    def voices(self, context, world_id):
        return {speaker: {"speaker_id": speaker, "status": "ready", "source_id": "", "name": "",
                          "design_description": "", "casting_description": "", "inferred": False, "voice_id": "",
                          "voice_revision": "", "previous_voice_id": "", "error": "", "claim": "", "directions": "",
                          "pending_design_description": "", "pending_casting_description": "",
                          "pending_inferred": False, "previous_design_description": "",
                          "previous_casting_description": "", "previous_inferred": False, **row}
                for speaker, row in self.rows.items()}

    def automatic(self, context, world_id):
        return self.on

    def voices_if_automatic(self, context, world_id):
        return self.voices(context, world_id) if self.on else None

    def ask(self, context, world_id, speakers, *, source_id, again, directions=None):
        queued = []
        for speaker, name in speakers:
            row = self.rows.get(speaker)
            if row is None or (again and row["status"] in {"ready", "failed"}) or (
                    not again and row["status"] == "failed" and row.get("due", True)):
                kept = (row or {}).get("directions", "") if directions is None else directions
                self.rows[speaker] = {**(row or {}), "status": "queued", "name": name,
                                      "source_id": source_id, "error": "", "directions": kept}
                queued.append(speaker)
        return queued

    def asked_at(self, context, world_id):
        return "t1"

    def claim(self, context, world_id, *, step, claim, limit):
        waiting = {"describing": "queued", "designing": "described"}[step]
        taken = [speaker for speaker, row in sorted(self.rows.items())
                 if row["status"] == waiting or (row["status"] == step and row.get("claim") == claim)][:limit]
        for speaker in taken:
            self.rows[speaker].update(status=step, claim=claim)
        everything = self.voices(context, world_id)
        return [everything[speaker] for speaker in taken]

    def described(self, context, world_id, speaker, *, claim, design, casting, inferred):
        self.rows[speaker].update(status="described", pending_design_description=design,
                                  pending_casting_description=casting, pending_inferred=inferred, claim="")
        return True

    def failed(self, context, world_id, speaker, *, claim, error):
        self.rows[speaker].update(status="failed", error=error, claim="")
        return True

    def ready(self, context, world_id, speaker, *, claim, voice_id, revision):
        row = self.rows[speaker]
        if row.get("claim") != claim or row["status"] != "designing":
            return None
        previous = row.get("voice_id", "")
        row.update(status="ready", previous_voice_id=previous, voice_id=voice_id, voice_revision=revision, claim="",
                   previous_casting_description=row.get("casting_description", ""),
                   design_description=row.get("pending_design_description", ""),
                   casting_description=row.get("pending_casting_description", ""))
        return previous

    def waiting(self, context, world_id, status):
        return sum(1 for row in self.rows.values() if row["status"] == status)

    def world(self, context, world_id):
        return dict(self.setting)

    def fail_claimed(self, context, world_id, *, claim, error):
        held = [row for row in self.rows.values() if row.get("claim") == claim]
        for row in held:
            row.update(status="failed", error=error, claim="")
        return len(held)


class _Cast:
    RANK = {"player": 4, "world": 3, "author": 2, "auto": 1}

    def __init__(self, rows=None) -> None:
        self.rows = {speaker: dict(row) for speaker, row in (rows or {}).items()}
        self.forgotten: list[str] = []

    def cast(self, context, campaign_id):
        return {speaker: dict(row) for speaker, row in self.rows.items()}

    def put(self, context, campaign_id, speaker, *, voice_id, voice_revision, chosen_by, replace=None):
        old = self.rows.get(speaker)
        if old is None or (replace and old == replace) or self.RANK[chosen_by] >= self.RANK[old["chosen_by"]]:
            self.rows[speaker] = {"voice_id": voice_id, "voice_revision": voice_revision, "chosen_by": chosen_by}

    def forget_choices(self, context, campaign_id, speaker_ids):
        self.forgotten.extend(speaker_ids)
        for speaker in speaker_ids:
            if self.rows.get(speaker, {}).get("chosen_by") == "player":
                del self.rows[speaker]


@pytest.fixture
def work(monkeypatch):
    store = SimpleNamespace(rpg_world_voices=_Voices(), rpg_voice_cast=_Cast())

    @contextmanager
    def unit(database=None):
        yield SimpleNamespace(**vars(store), commit=lambda: None, rollback=lambda: None)

    monkeypatch.setattr(world_voices, "_work", unit)
    monkeypatch.setattr(world_voices, "_tenant", lambda: OWNER)
    enqueued: list[tuple[str, str, str]] = []
    monkeypatch.setattr(world_voices, "_enqueue", lambda job, world, key, store=None: enqueued.append((job, world, key)))
    store.enqueued = enqueued
    return store


LIBRARY = [
    {"voice_id": "default", "name": "Narrator", "description": "a clear storyteller", "revision": "service",
     "castable": True},
    {"voice_id": "deep", "name": "Deep", "description": "an old man, gruff and slow", "revision": "r1", "castable": True},
    {"voice_id": "orik-own", "name": "Orik (Saltmarsh)", "description": "an old man, gravelly", "revision": "o1",
     "castable": True},
    {"voice_id": "my-clone", "name": "my-clone", "description": "", "revision": "c1", "castable": False},
]


def _library(monkeypatch, rows=LIBRARY):
    from app.platform.voice import voice_casting

    monkeypatch.setattr(voice_casting, "library_voices", lambda root=None: [dict(row) for row in rows])


def _cast(work, context=OWNER):
    return {row["speaker_id"]: row for row in voice_cast.cast_for(work, context, "rpg_1", DOCUMENT)}


def test_the_worlds_voice_is_heard_over_an_automatic_or_authors_one_never_over_the_players(work, monkeypatch) -> None:
    _library(monkeypatch)
    work.rpg_world_voices.rows["npc:orik"] = {"status": "ready", "voice_id": "orik-own", "voice_revision": "o1"}
    work.rpg_voice_cast.rows["npc:orik"] = {"voice_id": "deep", "voice_revision": "r1", "chosen_by": "auto"}
    assert _cast(work)["npc:orik"]["voice_id"] == "orik-own"
    assert work.rpg_voice_cast.rows["npc:orik"]["chosen_by"] == "world"
    # No one else of the world is given Orik's voice automatically, though it is castable.
    assert {row["voice_id"] for speaker, row in _cast(work).items() if speaker != "npc:orik"} <= {"default", "deep"}
    # The player's own choice in another campaign stands (Q-158), and a guest hears the world's voice: it is castable.
    work.rpg_voice_cast.rows["npc:orik"] = {"voice_id": "my-clone", "voice_revision": "c1", "chosen_by": "player"}
    assert _cast(work)["npc:orik"]["voice_id"] == "my-clone"
    work.rpg_voice_cast.rows.pop("npc:orik")
    assert _cast(work, GUEST)["npc:orik"]["voice_id"] == "orik-own"


def test_a_worlds_voice_recorded_again_or_taken_off_the_list_is_not_heard(work, monkeypatch) -> None:
    work.rpg_world_voices.rows["npc:orik"] = {"status": "ready", "voice_id": "orik-own", "voice_revision": "o0"}
    _library(monkeypatch)
    assert _cast(work)["npc:orik"]["voice_id"] != "orik-own"
    work.rpg_world_voices.rows["npc:orik"]["voice_revision"] = "o1"
    _library(monkeypatch, [row if row["voice_id"] != "orik-own" else {**row, "castable": False} for row in LIBRARY])
    assert _cast(work)["npc:orik"]["chosen_by"] != "world"


def test_a_button_asks_for_the_listed_speakers_and_drops_this_campaigns_own_choices(work) -> None:
    work.rpg_voice_cast.rows["npc:orik"] = {"voice_id": "my-clone", "voice_revision": "c1", "chosen_by": "player"}
    queued = world_voices.ask(work, OWNER, "rpg_1", DOCUMENT, None)
    assert queued == [NARRATOR, "npc:orik", "npc:liora"]  # everyone the Voices panel lists, the narrator included
    assert "npc:orik" not in work.rpg_voice_cast.rows
    assert work.rpg_world_voices.rows["npc:orik"]["source_id"] == "rpg_1"
    # One already on its way is left; one made is made again when asked; someone not in the campaign is ignored.
    assert world_voices.ask(work, OWNER, "rpg_1", DOCUMENT, ["npc:orik", "npc:stranger"]) == []
    work.rpg_world_voices.rows["npc:orik"]["status"] = "ready"
    assert world_voices.ask(work, OWNER, "rpg_1", DOCUMENT, ["npc:orik"]) == ["npc:orik"]


def test_automatic_mode_asks_for_those_met_without_a_voice_when_on_and_allowed(work) -> None:
    work.rpg_world_voices.rows["npc:orik"] = {"status": "ready", "voice_id": "orik-own"}
    assert world_voices.queue_automatic("rpg_1", DOCUMENT) == [NARRATOR, "npc:liora"]
    assert work.enqueued == [(world_voices.DESCRIBE_JOB, WORLD, "t1")]
    assert world_voices.queue_automatic("rpg_1", DOCUMENT) == []  # already on their way
    work.rpg_world_voices.rows.clear()
    work.rpg_world_voices.on = False
    assert world_voices.queue_automatic("rpg_1", DOCUMENT) == []
    work.rpg_world_voices.on = True
    assert world_voices.queue_automatic("rpg_1", DOCUMENT, context=GUEST) == []  # a guest makes no voices
    assert world_voices.queue_automatic("rpg_1", {"simulation_state": {}}) == []  # no world to keep them for


def _writer(answers):
    calls = []

    def write(characters, setting, refused_because):
        calls.append({"characters": characters, "setting": setting, "refused_because": refused_because})
        return answers[len(calls) - 1]

    write.calls = calls
    return write


GOOD = {"design": "An older man with a low, gravelly voice, slow and deliberate, a faint rasp, warm but tired.",
        "casting": "an older man, gravelly, slow and warm"}


def test_the_model_describes_from_public_canon_and_a_refused_answer_is_asked_again(work) -> None:
    world_voices.ask(work, OWNER, "rpg_1", DOCUMENT, None)
    writer = _writer([
        {"voices": [{"key": NARRATOR, **GOOD}, {"key": "npc:orik", **GOOD, "design": GOOD["design"] + " Like Orik."},
                    {"key": "npc:liora", "design": "A young woman, quick and bright.", "casting": "a young woman"}]},
        {"voices": [{"key": "npc:orik", **GOOD}, {"key": "npc:liora", "design": "Quick.", "casting": "a young woman"}]},
    ])
    report = world_voices.describe(WORLD, "job-1", writer=writer, load=lambda campaign: DOCUMENT)
    first = writer.calls[0]
    told = str(first["characters"])
    assert "smuggler" not in told  # no secret is sent
    assert {row["kind"] for row in first["characters"]} == {"narrator", "person"}
    assert first["setting"]["genre"] == "fantasy"
    # Orik's answer named him: asked again alone, with the reason; Liora's was too short and stays refused.
    assert [row["key"] for row in writer.calls[1]["characters"]] == ["npc:liora", "npc:orik"]
    assert "Orik: its description names the character" in writer.calls[1]["refused_because"]
    rows = work.rpg_world_voices.rows
    assert rows["npc:orik"]["status"] == rows[NARRATOR]["status"] == "described"
    assert rows["npc:liora"]["status"] == "failed" and "40 to 500" in rows["npc:liora"]["error"]
    assert report["described"] == 2
    assert work.enqueued == [(world_voices.DESIGN_JOB, WORLD, "job-1:design")]


def test_directions_go_to_the_model_with_the_description_the_voice_was_made_from(work) -> None:
    rows = work.rpg_world_voices.rows
    rows["npc:orik"] = {"status": "ready", "voice_id": "orik-1", "casting_description": "an older man",
                        "design_description": "An older man, low and slow, with a tired warmth to every word."}
    world_voices.ask(work, OWNER, "rpg_1", DOCUMENT, ["npc:orik"], directions="rougher, and slower still")
    writer = _writer([{"voices": [{"key": "npc:orik", **GOOD}]}])
    world_voices.describe(WORLD, "job-1", writer=writer, load=lambda campaign: DOCUMENT)
    told = writer.calls[0]["characters"][0]
    assert told["directions"] == "rougher, and slower still" and told["previous_voice"].startswith("An older man")
    # The current voice keeps its description until the new one is ready; the directions are kept for next time.
    assert rows["npc:orik"]["casting_description"] == "an older man"
    assert rows["npc:orik"]["pending_casting_description"] == GOOD["casting"]
    world_voices.ask(work, OWNER, "rpg_1", DOCUMENT, None)
    assert rows["npc:orik"]["directions"] == "rougher, and slower still"


def test_no_model_fails_the_rows_with_the_reason(work) -> None:
    world_voices.ask(work, OWNER, "rpg_1", DOCUMENT, ["npc:orik"])

    def unavailable(characters, setting, refused_because):
        raise DesignedVoicesUnavailable("no model to describe voices: none")

    world_voices.describe(WORLD, "job-1", writer=unavailable, load=lambda campaign: DOCUMENT)
    assert work.rpg_world_voices.rows["npc:orik"]["status"] == "failed"
    assert "no model" in work.rpg_world_voices.rows["npc:orik"]["error"]
    assert work.enqueued == []


def test_the_design_job_makes_each_voice_waits_for_the_engine_and_unlists_one_replaced(work, monkeypatch) -> None:
    from app.platform.voice import voice_casting
    from app.providers.exceptions import TtsEngineNotLoaded

    unlisted: list[str] = []
    monkeypatch.setattr(voice_casting, "unlist_castable", lambda voice_id, root=None: unlisted.append(voice_id))
    rows = work.rpg_world_voices.rows
    rows.update({NARRATOR: {"status": "described", "name": "The narrator", "pending_design_description": "d",
                            "pending_casting_description": "c"},
                 "npc:orik": {"status": "described", "name": "Orik", "pending_design_description": "d",
                              "pending_casting_description": "c", "voice_id": "orik-old"},
                 "npc:liora": {"status": "described", "name": "Liora", "pending_design_description": "d",
                               "pending_casting_description": "c"}})
    job = SimpleNamespace(id="job-2")

    def not_loaded(*args, **kwargs):
        raise TtsEngineNotLoaded("qwen3-tts-voicedesign")

    with pytest.raises(TtsEngineNotLoaded):  # the job waits for the swap, holding its rows
        world_voices.design(job, None, WORLD, make=not_loaded)
    assert {row["status"] for row in rows.values()} == {"designing"}

    def make(job, store, *, name, label, description, casting, language):
        if name == "Liora":
            raise RuntimeError("render failed")
        return {"voice_id": f"{name.lower().replace(' ', '-')}-new", "revision": "n1"}

    report = world_voices.design(job, None, WORLD, make=make)  # run again after the swap: takes its rows back
    assert report["designed"] == 2
    assert rows["npc:orik"]["voice_id"] == "orik-new" and rows["npc:orik"]["status"] == "ready"
    assert rows["npc:liora"]["status"] == "failed" and rows["npc:liora"]["error"] == "render failed"
    assert unlisted == ["orik-old"]


def test_the_panel_says_where_each_voice_stands(work) -> None:
    work.rpg_world_voices.rows["npc:orik"] = {"status": "failed", "error": "no model", "voice_id": "orik-own",
                                              "casting_description": "an older man"}
    panel = world_voices.panel(work, OWNER, DOCUMENT)
    assert panel["available"] and panel["automatic"] and panel["may_design"]
    assert panel["designs"] == [{"speaker_id": "npc:orik", "status": "failed", "description": "an older man",
                                 "inferred": False, "error": "no model", "has_voice": True, "directions": "",
                                 "can_go_back": False}]
    assert world_voices.panel(work, GUEST, {"simulation_state": {}})["available"] is False
    assert world_voices.panel(work, GUEST, DOCUMENT)["may_design"] is False
