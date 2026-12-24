"""World Forge's creatures (enemies.md, 14): it asks for 12 to 20, each with the game's closed-list choices; a world
whose threats leave a region empty is asked again; a threat may be a region's master, with its lair in that region."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_generation import GeneratedTopic
from app.apps.rpg.genesis.forge.world_forge_lore_quality import threat_region_issues
from app.apps.rpg.genesis.forge.world_forge_profile_generation import _core_domains
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.play_section_generation import _bestiary
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics, region_play

_PROVIDER = {"generator": "structured_world_forge_provider_test"}


def _threat(threat_id: str, name: str, **fields: object) -> dict[str, object]:
    return {"id": threat_id, "kind": "threat", "name": name, "threat_level": "dangerous",
            "capabilities": ["Bites"], "weaknesses": ["Fire"], **fields}


CANON = {"entities": {
    "reg:marsh": {"id": "reg:marsh", "kind": "region", "name": "The Marsh"},
    "reg:peaks": {"id": "reg:peaks", "kind": "region", "name": "The Peaks", "danger_low": 4, "danger_high": 6},
    "place:fen": {"id": "place:fen", "kind": "location", "name": "Black Fen", "region_id": "reg:marsh"},
    "place:den": {"id": "place:den", "kind": "location", "name": "Drowned Den", "region_id": "reg:marsh"},
    "place:col": {"id": "place:col", "kind": "location", "name": "High Col", "region_id": "reg:peaks"},
    "thr:lurker": _threat("thr:lurker", "Bog Lurker", region_ids=["reg:marsh"], creature_kind="beast",
                          archetype="striker", company="solitary", fights_by="ambushes", terrain="swamp",
                          site_kind="lair", how_common="uncommon", master_of="reg:marsh", lair_place_id="place:den"),
    "thr:wasps": _threat("thr:wasps", "Cinder Wasps", region_ids=["reg:peaks"], creature_kind="dragon",
                         archetype="swarm", company="swarm", terrain="sky", how_common="sometimes",
                         master_of="reg:peaks", lair_place_id="place:fen"),
}}


def test_the_threats_topic_asks_for_twelve_to_twenty_with_closed_list_choices() -> None:
    [threats] = [domain for domain in _core_domains() if domain.domain_id == "threats"]
    assert threats.target_range.target("standard") >= 12 and threats.target_range.epic == (16, 20)
    fields = {field.field_id: field for field in threats.fields}
    assert fields["region_ids"].required and fields["region_ids"].allowed_target_domains == ("regions",)
    assert "beast" in fields["creature_kind"].enum_values and "swamp" in fields["terrain"].enum_values
    assert fields["how_common"].enum_values == ("very rare", "uncommon", "common", "very common")
    # How dangerous it is, from the ratings its numbers come from: an unrated creature is a medium one.
    assert fields["threat_level"].required and fields["threat_level"].enum_values == ("low", "medium", "high", "extreme")
    assert not fields["master_of"].required and fields["lair_place_id"].allowed_target_domains == ("places",)
    assert "regions" in threats.dependencies


def test_a_threat_s_choices_play_only_when_they_are_on_their_lists() -> None:
    lurker, wasps = lore_rows(CANON, "bestiary")
    # The lore row keeps them under names of their own: publishing play takes every play field off it.
    assert (lurker["creature_kind"], lurker["creature_company"], lurker["region_ids"], lurker["lair"]) == (
        "beast", "solitary", ["reg:marsh"], "place:den")
    played = {row.id: row for row in _bestiary(CANON)}
    bog = played["thr:lurker"]
    assert (bog.kind, bog.archetype, bog.group, bog.behaviour) == ("beast", "striker", "solitary", "ambushes")
    assert (bog.terrains, bog.site_kinds, bog.regions, bog.encounter_weight, bog.unique) == (
        ("swamp",), ("lair",), ("reg:marsh",), 3, True)
    cinder = played["thr:wasps"]  # "dragon" is a kind, "sky" is no terrain, "sometimes" no weight
    assert (cinder.kind, cinder.terrains, cinder.encounter_weight, cinder.unique) == ("dragon", (), None, False)


def test_a_master_world_forge_names_needs_its_lair_in_its_region_and_never_overrides_its_author() -> None:
    played = region_play(CANON)
    assert played == {"reg:marsh": {"master": {"creature": "thr:lurker", "lair": "place:den"}},  # the wasps' lair is not
                      "reg:peaks": {"danger": {"low": 4, "high": 6}}}  # World Forge's band
    authored = {**CANON, "regions": [{"id": "reg:marsh", "name": "The Marsh",
                                      "master": {"creature": "thr:other", "lair": "place:fen"}}]}
    assert region_play(authored)["reg:marsh"]["master"] == {"creature": "thr:other", "lair": "place:fen"}


def test_a_world_launched_from_its_lore_plays_world_forge_s_choices() -> None:
    """With no play sections saved, launch reads the choices from the lore: the master is one of a kind."""
    creatures = bestiary_mechanics(SimpleNamespace(canon=CANON, revision=1))["creatures"]
    bog = creatures["thr:lurker"]
    assert (bog["kind"], bog["group"], bog["behaviour"], bog["encounter_weight"]) == ("beast", "solitary", "ambushes", 3)
    assert (bog["habitats"], bog["regions"], bog["unique"]) == (
        {"terrains": ["swamp"], "site_kinds": ["lair"]}, ["reg:marsh"], True)
    assert creatures["thr:wasps"]["unique"] is False and creatures["thr:wasps"]["kind"] == "dragon"


def test_a_region_no_threat_lives_in_is_an_issue_of_the_threats_topic() -> None:
    node = CampaignTopicNode(topic_id="threats", title="Threats", category="threats")
    regions = GeneratedTopic(topic_id="regions", entities=({"id": "reg:marsh"}, {"id": "reg:peaks"}, {"id": "reg:vale"}))
    topic = GeneratedTopic(topic_id="threats", provenance=_PROVIDER, entities=(
        {"id": "thr:a", "region_ids": ["reg:marsh"]}, {"id": "thr:b", "region_ids": ["reg:marsh", "reg:peaks"]}))
    issues = threat_region_issues(node, topic, {"regions": regions})
    assert [(issue.code, issue.item_id) for issue in issues] == [("provider_threats_region_without_creature", "reg:vale")]
    assert threat_region_issues(node, topic, {}) == ()  # no regions to count
    other = CampaignTopicNode(topic_id="places", title="Places", category="places")
    assert threat_region_issues(other, topic, {"regions": regions}) == ()
