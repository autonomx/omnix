"""What each person is called (docs/rpg/improvements-after-vesper-9.md, 5): stated by whoever made them and never
guessed, and two foes of one name told apart."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state.pronouns import HE, NOT_STATED, SHE, THEY
from app.apps.rpg.genesis.forge.world_forge_profile_graph import _DOSSIER_FIELDS
from app.apps.rpg.genesis.worlds.play_section_checks import kin_findings
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.rules.chatter import _person_told
from app.apps.rpg.rules.combat.alike import told_apart, which_one
from app.apps.rpg.rules.family.hero_kin import hero_kin
from app.apps.rpg.rules.inventions import person_entry
from app.apps.rpg.rules.wayside_cards import _stranger
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from tests.rpg.playthrough.campaigns import VESPER, bundle_bytes
from tests.unit.rpg.test_crime_reach import ALDRIC, SQUARE, TOMAS, _at, _sim

BUNDLES = Path(__file__).resolve().parents[4] / "resources" / "examples" / "rpg" / "world-bundles"


@pytest.mark.parametrize(("line", "called"), [
    ("He counts every coin twice.", HE), ("A tall woman with a burned hand.", SHE), ("Your mother", SHE),
    ("Keeps the bridge. She never sleeps.", ""), ("Lost her son at sea. He never came back.", ""),
    ("Keeps the ferry. His wife ran it before; she drowned.", ""), ("Runs the forge with his sister. She does the books.", ""),
    ("Owes the reeve money. He wants it back.", ""), ("She keeps the bridge. He pays her.", SHE), ("Lost her son at sea.", ""), ("Runs his mother's shop.", ""),
    ("My father ran the forge before me.", ""), ("The widow Harn's son keeps the books.", ""),
    ("The widow Harn, who keeps the mill.", SHE), ("The man's daughter.", ""), ("A keeper of bees.", ""), ("She sings. He listens.", SHE), ("", "")])
def test_a_line_states_pronouns_only_where_it_says_who_they_are(line: str, called: str) -> None:
    assert pronouns.from_line(line) == called


def test_what_is_stated_is_read_in_any_of_its_ways_and_nothing_else_is() -> None:
    assert [pronouns.stated(value) for value in ("She", "he / him / his", "they/them", "unknown", None, 3)] == [
        SHE, HE, THEY, "", "", ""]
    assert pronouns.for_made({"pronouns": "they/them"}, "She laughs.") == {"pronouns": THEY}  # stated before read
    assert pronouns.for_made({"name": "Rosalind"}, "Keeps the gate.") == {}  # a name states nothing


# -- the five sources ----------------------------------------------------------------------------------------------


def test_an_author_s_people_have_what_was_stated_and_no_others() -> None:
    rows = [{"id": "npc:ada", "name": "Ada Vell", "role": "warden", "pronouns": HE},
            {"id": "npc:bo", "name": "Bo Kett", "role": "innkeeper"}]
    revision = SimpleNamespace(world_id="w", revision=1, title="T", canon={"characters": rows}, entity_manifest={},
                               topology={"locations": [{"id": "l", "name": "Strand"}], "routes": []}, adventure_seeds=())
    people = session_world_model(revision, SimpleNamespace(starting_location_id="l"))["npcs"]
    assert pronouns.of(people["npc:ada"]) == HE and pronouns.of(people["npc:bo"]) == ""
    bad = [{"id": "npc:ada", "pronouns": "yes"}]
    assert "play_section_bad_pronouns:characters:npc:ada" in kin_findings(bad, {"npc:ada"})
    assert not [found for found in kin_findings(rows, {"npc:ada", "npc:bo"}) if "pronouns" in found]


def test_world_forge_is_asked_to_state_everybody_s() -> None:
    fields = [field for fields in _DOSSIER_FIELDS.values() for field in fields if field.field_id == "pronouns"]
    assert fields and all(tuple(field.enum_values) == pronouns.CHOICES for field in fields)


def test_people_made_in_play_have_theirs_from_whoever_made_them() -> None:
    stranger = {"name": "Ivo", "calling": "tinker", "line": "Mends pots.", "pronouns": "they/them"}
    assert _stranger(stranger)["pronouns"] == THEY
    assert "pronouns" not in _stranger({**stranger, "pronouns": ""})
    sim = _sim(_at())
    assert person_entry(sim, "Odell", "He mends nets.", {"role": "netmaker", "location_id": SQUARE})[0]["pronouns"] == HE
    kin = hero_kin(sim, [{"who": "sibling", "name": "Rue", "pronouns": "she/her"}, {"who": "parent", "name": "Sam"}])
    assert kin is not None and [pronouns.of(row) for row in kin.people] == [SHE, ""]
    assert pronouns.seeded("child:1") == pronouns.seeded("child:1")
    assert {pronouns.seeded(f"child:{n}") for n in range(20)} == {SHE, HE}  # whom the game itself names


def _found(value: object, into: dict[str, str]) -> dict[str, str]:
    if isinstance(value, dict):
        if value.get("pronouns"):
            into[str(value.get("id") or value.get("entity_id"))] = value["pronouns"]
        for one in value.values():
            _found(one, into)
    elif isinstance(value, list):
        for one in value:
            _found(one, into)
    return into


def test_the_shipped_worlds_state_their_people_s() -> None:
    stated = {}
    for name in ("aurelia-echoes-beyond-the-gate", "vesper-9-city-of-borrowed-minds"):
        stated[name] = _found(json.loads((BUNDLES / name / "lore-additions.json").read_text(encoding="utf-8")), {})
    [market] = BUNDLES.glob("*/world.source.json")
    stated["market"] = _found(json.loads(market.read_text(encoding="utf-8")), {})
    assert all(rows and set(rows.values()) <= set(pronouns.CHOICES) for rows in stated.values())
    # The packed world is not in the repository: its script makes it from the folder.
    with zipfile.ZipFile(io.BytesIO(bundle_bytes(VESPER))) as bundle:
        packed = _found(json.loads(bundle.read("world.json")), {})
    assert packed == stated["vesper-9-city-of-borrowed-minds"]


def test_a_campaign_begun_before_has_names_only() -> None:
    document = _at()  # the starter town as it ships, then as a campaign begun before anything was stated
    for row in _sim(document)["world_model"]["npcs"].values():
        row.pop("pronouns", None)
    sim = _sim(upcast_campaign_document({**document, "schema_version": 75}))
    assert {pronouns.of(row) for row in sim["world_model"]["npcs"].values()} == {""}
    assert pronouns.told(sim, [ALDRIC, "npc:nobody", ALDRIC]) == [
        {"npc_id": ALDRIC, "name": "Captain Aldric", "pronouns": NOT_STATED}]
    sim["world_model"]["npcs"][TOMAS]["pronouns"] = HE
    assert _person_told(sim, TOMAS, ALDRIC, names={}, clean=str, secrets=(), minor=False)["pronouns"] == HE


# -- two of one name -----------------------------------------------------------------------------------------------


def _fight(*names: str) -> dict:
    return {"participants": {"player": {"name": "Collector", "side": "party"},
                             **{f"e:{n}": {"name": name, "side": "enemy", "status": "defeated" if n == 1 else "active"}
                                for n, name in enumerate(names, start=1)}}}


def test_two_foes_of_one_name_are_told_apart_and_keep_their_number() -> None:
    fight = _fight("The Collector", "the  collector", "Wolf")
    assert [told_apart(fight, f"e:{n}") for n in (1, 2, 3)] == [
        "the first Collector", "the second  collector", "Wolf"]  # the first is down, and the second stays the second
    assert which_one(fight, "player") == which_one(fight, "e:9") == ""
    many = _fight(*["Rat"] * 13)
    assert told_apart(many, "e:10") == "the tenth Rat" and which_one(many, "e:13") == "13th"
