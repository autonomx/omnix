"""A campaign's voices (evolution roadmap EV-13): casting picks only castable voices, the same for the same campaign,
keeps the author's castable choice, and gives two people one voice only when the list runs out; text is spoken by
sentence."""
from __future__ import annotations

import json

from app.apps.rpg.session.voice_cast import NARRATOR, auto_cast, speakers
from app.platform.voice.voice_casting import castable_voices, library_voices, split_sentences

VOICES = [{"voice_id": "deep", "name": "Deep", "description": "an old man, gruff and slow", "revision": "r1"},
          {"voice_id": "bright", "name": "Bright", "description": "a young woman, quick and cheerful", "revision": "r2"},
          {"voice_id": "default", "name": "Narrator", "description": "a clear storyteller", "revision": "service"}]
PEOPLE = [{"speaker_id": NARRATOR, "name": "The narrator", "lore": "storyteller narrator", "voice": ""},
          {"speaker_id": "npc:orik", "name": "Orik", "lore": "an old innkeeper, gruff", "voice": ""},
          {"speaker_id": "npc:liora", "name": "Liora", "lore": "a young guide, quick", "voice": ""}]


def test_casting_is_the_campaigns_fits_the_lore_and_shares_no_voice_while_there_are_enough() -> None:
    cast = auto_cast("rpg_1", PEOPLE, VOICES, {})
    assert {speaker: row["voice_id"] for speaker, row in cast.items()} == {
        NARRATOR: "default", "npc:orik": "deep", "npc:liora": "bright"}
    assert auto_cast("rpg_1", PEOPLE, VOICES, {}) == cast  # the same campaign casts the same
    assert auto_cast("rpg_1", PEOPLE, VOICES[:1], {})["npc:liora"]["voice_id"] == "deep"  # one voice: shared


def test_only_castable_voices_are_cast_and_the_authors_castable_choice_is_kept() -> None:
    authored = [*PEOPLE[:2], {**PEOPLE[2], "voice": "deep"}]
    cast = auto_cast("rpg_1", authored, VOICES, {})
    assert cast["npc:liora"] == {"voice_id": "deep", "voice_revision": "r1", "chosen_by": "author"}
    not_castable = [{**PEOPLE[1], "voice": "someone-real"}]
    assert auto_cast("rpg_1", not_castable, VOICES, {})["npc:orik"]["chosen_by"] == "auto"
    assert auto_cast("rpg_1", PEOPLE, [], {}) == {}
    already = {"npc:orik": {"voice_id": "bright", "voice_revision": "r2", "chosen_by": "player"}}
    assert "npc:orik" not in auto_cast("rpg_1", PEOPLE, VOICES, already)  # the player's choice stands


def test_the_castable_list_offers_only_what_it_marks_castable(tmp_path) -> None:
    (tmp_path / "casting.json").write_text(json.dumps({"voices": {
        "kept": {"castable": True, "description": "calm"}, "held": {"castable": False, "description": "a clone"}}}))
    for name in ("kept", "held", "unlisted"):
        (tmp_path / f"{name}.json").write_text(json.dumps({"ref_text": name}))
        (tmp_path / f"{name}.wav").write_bytes(b"RIFF" + name.encode())
    (tmp_path / "unrecorded.json").write_text(json.dumps({"ref_text": "no audio"}))
    assert [row["voice_id"] for row in castable_voices(tmp_path)] == ["kept"]
    # A person choosing by hand sees the whole library (each profile with a recording), the castable voices first;
    # a profile casting.json doesn't list is never castable.
    assert [(row["voice_id"], row["castable"]) for row in library_voices(tmp_path)] == [
        ("kept", True), ("held", False), ("unlisted", False)]


def test_the_library_is_read_again_when_a_voice_is_added_removed_or_recorded_again(tmp_path) -> None:
    (tmp_path / "first.json").write_text(json.dumps({"ref_text": "first"}))
    (tmp_path / "first.wav").write_bytes(b"RIFF one")
    revision = library_voices(tmp_path)[0]["revision"]
    # A clone recorded in a format the library takes appears at once, not when the cache expires.
    (tmp_path / "second.json").write_text(json.dumps({"ref_text": "second"}))
    (tmp_path / "second.m4a").write_bytes(b"m4a audio")
    assert [row["voice_id"] for row in library_voices(tmp_path)] == ["first", "second"]
    # A recording made again gets a new revision, so a cast pinned to the old one is seen to differ.
    (tmp_path / "first.wav").write_bytes(b"RIFF one, recorded again")
    assert library_voices(tmp_path)[0]["revision"] != revision
    (tmp_path / "second.m4a").unlink()
    assert [row["voice_id"] for row in library_voices(tmp_path)] == ["first"]


def test_who_is_cast_and_how_text_is_spoken() -> None:
    document = {"simulation_state": {"world_model": {"npcs": {"npc:orik": {"name": "Orik", "role": "innkeeper"}}},
                                     "dialogue": {"exchanges": {"npc:orik": [{"player": "hi", "npc": "hello"}]}}}}
    assert [row["speaker_id"] for row in speakers(document)] == [NARRATOR, "npc:orik"]
    assert split_sentences('Rain falls. "Stay," she says! Then? Quiet') == [
        "Rain falls.", '"Stay," she says!', "Then?", "Quiet"]


class _RacingCast:
    """The campaign's voice cast as the repository keeps it (a choice replaces one of its rank or below, or the
    stale row named by ``replace`` while it is still stored), where the player's choice for Orik commits just after
    the cast was first read."""

    RANK = {"player": 4, "world": 3, "author": 2, "auto": 1}

    CHOICE = {"voice_id": "my-clone", "voice_revision": "c1", "chosen_by": "player"}

    def __init__(self, rows: dict[str, dict[str, str]] | None = None, choice: dict[str, str] | None = None) -> None:
        self.rows: dict[str, dict[str, str]] = dict(rows or {})
        self.choice = choice or self.CHOICE
        self.reads = 0

    def cast(self, context, campaign_id):
        self.reads += 1
        seen = {speaker: dict(row) for speaker, row in self.rows.items()}
        if self.reads == 1:  # the player chooses while this read's casting is under way
            self.rows["npc:orik"] = dict(self.choice)
        return seen

    def put(self, context, campaign_id, speaker, *, voice_id, voice_revision, chosen_by, replace=None):
        old = self.rows.get(speaker)
        if old is None or (replace and old == replace) or self.RANK[chosen_by] >= self.RANK[old["chosen_by"]]:
            self.rows[speaker] = {"voice_id": voice_id, "voice_revision": voice_revision, "chosen_by": chosen_by}


def test_a_choice_made_while_the_cast_is_read_is_kept_and_returned(monkeypatch) -> None:
    from types import SimpleNamespace

    from app.apps.rpg.session import voice_cast
    from app.platform.voice import voice_casting

    library = [{**row, "castable": True} for row in VOICES] + [
        {"voice_id": "my-clone", "name": "my-clone", "description": "", "revision": "c1", "castable": False}]
    monkeypatch.setattr(voice_casting, "library_voices", lambda root=None: [dict(row) for row in library])
    store = _RacingCast()
    document = {"simulation_state": {"world_model": {"npcs": {"npc:orik": {"name": "Orik", "role": "innkeeper"}}},
                                     "dialogue": {"exchanges": {"npc:orik": [{"player": "hi", "npc": "hello"}]}}}}
    member = SimpleNamespace(roles=frozenset({"member"}))
    cast = voice_cast.cast_for(SimpleNamespace(rpg_voice_cast=store), member, "rpg_1", document)
    assert store.rows["npc:orik"]["chosen_by"] == "player"
    assert {row["speaker_id"]: row for row in cast}["npc:orik"]["voice_id"] == "my-clone"
    assert store.rows[NARRATOR]["chosen_by"] == "auto"  # no one chose for the narrator: cast automatically

    # Orik's old choice went stale (its voice recorded again) and the player chooses anew as it is recast: the new
    # choice stands, and is what is returned.
    library[-1]["revision"] = "c2"
    store = _RacingCast({"npc:orik": {"voice_id": "my-clone", "voice_revision": "c1", "chosen_by": "player"}},
                        choice={"voice_id": "deep", "voice_revision": "r1", "chosen_by": "player"})
    cast = voice_cast.cast_for(SimpleNamespace(rpg_voice_cast=store), member, "rpg_1", document)
    assert store.rows["npc:orik"] == {"voice_id": "deep", "voice_revision": "r1", "chosen_by": "player"}
    assert {row["speaker_id"]: row for row in cast}["npc:orik"] == {
        "speaker_id": "npc:orik", "name": "Orik", **store.rows["npc:orik"]}


def test_a_guest_is_offered_only_the_castable_voices_never_the_librarys_clones(monkeypatch) -> None:
    from types import SimpleNamespace

    from app.apps.rpg.session import voice_cast
    from app.platform.voice import voice_casting

    library = [{**row, "castable": True} for row in VOICES] + [
        {"voice_id": "my-clone", "name": "my-clone", "description": "", "revision": "c1", "castable": False}]
    monkeypatch.setattr(voice_casting, "library_voices", lambda root=None: [dict(row) for row in library])
    guest = SimpleNamespace(roles=frozenset({"guest"}))
    member = SimpleNamespace(roles=frozenset({"member"}))
    assert "my-clone" not in {row["voice_id"] for row in voice_cast.offered_voices(guest)}
    assert "my-clone" in {row["voice_id"] for row in voice_cast.offered_voices(member)}
    document = {"simulation_state": {"world_model": {"npcs": {"npc:orik": {"name": "Orik", "role": "innkeeper"}}},
                                     "dialogue": {"exchanges": {"npc:orik": [{"player": "hi", "npc": "hello"}]}}}}
    store = _RacingCast(choice={"voice_id": "deep", "voice_revision": "r1", "chosen_by": "auto"})
    work = SimpleNamespace(rpg_voice_cast=store)
    assert voice_cast.choose(work, guest, "rpg_1", "npc:orik", "my-clone", document) is None
    # A clone chosen by a member is not spoken for a guest reading the same campaign's cast, and stays chosen.
    store.rows["npc:orik"] = {"voice_id": "my-clone", "voice_revision": "c1", "chosen_by": "player"}
    store.reads = 1
    cast = {row["speaker_id"]: row for row in voice_cast.cast_for(work, guest, "rpg_1", document)}
    assert cast["npc:orik"]["voice_id"] != "my-clone"
    assert store.rows["npc:orik"] == {"voice_id": "my-clone", "voice_revision": "c1", "chosen_by": "player"}
    member_cast = {row["speaker_id"]: row for row in voice_cast.cast_for(work, member, "rpg_1", document)}
    assert member_cast["npc:orik"]["voice_id"] == "my-clone"
