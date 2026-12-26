"""World Forge's illnesses (docs/rpg/design/disease-and-medicine.md, section 13; build step 6): the ordinary-life
stage is told the closed block it may write, publication gathers it into the ``illnesses`` block the import holds, the
bestiary stage marks a creature whose bite carries an illness, and a bloc may be told what it thinks of a sickness."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_illnesses import forged_illnesses, illness_contract
from app.apps.rpg.genesis.forge.world_forge_polities import polity_contract
from app.apps.rpg.genesis.forge.world_forge_profile_generation import _core_domains
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.play_section_generation import _bestiary
from app.apps.rpg.genesis.worlds.providers import world_forge_foundation as provider
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics
from app.apps.rpg.rules.illness_kits import KITS, checked

GREY = {"name": "the grey fever", "symptoms": "feverish and grey", "description": "It comes with the fog."}


def _culture(culture_id: str, illnesses: object) -> dict[str, object]:
    return {"id": culture_id, "kind": "culture", "name": culture_id, "illnesses": illnesses}


def _threat(threat_id: str, **fields: object) -> dict[str, object]:
    return {"id": threat_id, "kind": "threat", "name": threat_id, "threat_level": "low", "creature_kind": "beast",
            "capabilities": ["Bites"], "weaknesses": ["Fire"], **fields}


def test_only_the_ordinary_life_stage_is_told_of_illnesses() -> None:
    contract = illness_contract()
    assert contract["field"] == "illnesses" and set(contract["kinds"]) == set(KITS)
    assert "real-world" in contract["rules"]

    def required(topic: str) -> dict:
        node = CampaignTopicNode(topic_id=topic, title=topic, category=topic)
        return provider._payload(node, seed=1, campaign_context={}, dependency_topics={})["required_output"]

    assert required("cultures")["entity_illnesses"] == contract
    assert "entity_illnesses" not in required("factions")


def test_publication_gathers_what_the_kits_hold_the_first_culture_naming_a_kind() -> None:
    canon = {"entities": {
        "cul:b": _culture("cul:b", {"fever": {"name": "the red fever"}, "rot": {"name": "the creep", "death": 99}}),
        "cul:a": _culture("cul:a", {"fever": GREY, "plague": {"name": "x"}, "cough": "a cough", "bite": {"symptoms": "s"}}),
        "cul:c": _culture("cul:c", ["fever"]),
    }}
    forged = forged_illnesses(canon)
    # no kind the game lacks, no row that isn't one, no figure out of bounds, and no kind left without a name
    assert forged["illnesses"] == {"fever": GREY, "rot": {"name": "the creep"}}
    assert checked(forged["illnesses"]) == (forged["illnesses"], [])
    assert "illnesses" not in canon
    assert forged_illnesses({"entities": {}}) == {"entities": {}}


def test_what_the_canon_already_says_stands() -> None:
    canon = {"entities": [_culture("cul:a", {"fever": GREY, "cough": {"name": "the hack"}})],
             "illnesses": {"fever": {"name": "marsh fever"}}}
    assert forged_illnesses(canon)["illnesses"] == {"fever": {**GREY, "name": "marsh fever"}, "cough": {"name": "the hack"}}


def test_the_threats_stage_marks_a_bite_that_carries() -> None:
    [threats] = [domain for domain in _core_domains() if domain.domain_id == "threats"]
    [field] = [field for field in threats.fields if field.field_id == "carries"]
    assert not field.required and field.enum_values == ("none", "bite")
    canon = {"entities": {row["id"]: row for row in (_threat("thr:rat", carries="bite"), _threat("thr:owl", carries="none"),
                                                     _threat("thr:elk", carries="fever"), _threat("thr:fox"))}}
    assert {row["id"]: row.get("carries") for row in lore_rows(canon, "bestiary")}["thr:rat"] == "bite"
    assert {row.id: row.carries for row in _bestiary(canon)} == {
        "thr:rat": "bite", "thr:owl": None, "thr:elk": None, "thr:fox": None}
    creatures = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1))["creatures"]
    assert [key for key, row in creatures.items() if row.get("carries")] == ["thr:rat"]
    # an author's "none" stands against the lore's word
    authored = {**canon, "bestiary": [{"id": "thr:rat", "name": "thr:rat", "carries": "none"}]}
    creatures = bestiary_mechanics(SimpleNamespace(canon=authored, revision=1))["creatures"]
    assert not creatures["thr:rat"].get("carries")


def test_a_forged_bloc_may_say_what_it_thinks_of_a_sickness() -> None:
    assert "sickness" in str(polity_contract()["shape"]["blocs"])
