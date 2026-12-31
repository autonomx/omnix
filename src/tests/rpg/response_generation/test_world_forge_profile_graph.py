from dataclasses import replace

from app.apps.rpg.genesis.forge.world_forge_causal_profile import augment_profile_with_causal_traceability
from app.apps.rpg.genesis.forge.world_forge_contract import build_campaign_topic_graph
from app.apps.rpg.genesis.forge.world_forge_profile_generation import STANDARD_DOMAIN_IDS, HeuristicWorldLocalProfileGenerator
from app.apps.rpg.genesis.forge.world_forge_profile_graph import (
    _references_in_order,
    build_profile_launch_topic_graph,
    build_profile_topic_graph,
)
from app.apps.rpg.genesis.forge.world_forge_profiles import (
    DomainDefinition,
    DomainTargetRange,
    FieldDefinition,
    GenreProfile,
    LaunchRequirements,
)


def _post_apocalyptic_profile() -> GenreProfile:
    return GenreProfile(
        profile_id="post_apocalyptic",
        version=1,
        display_name="Post-apocalyptic",
        domains=(
            DomainDefinition(
                "setting_rules",
                "Setting Rules",
                "setting_rule",
                required_before_launch=True,
                semantic_roles=("starting_context",),
                fields=(FieldDefinition("name", "string", required=True),),
            ),
            DomainDefinition(
                "settlements",
                "Settlements",
                "settlement",
                dependencies=("setting_rules",),
                required_before_launch=True,
                semantic_roles=("starting_context",),
                fields=(FieldDefinition("name", "string", required=True),),
                target_range=DomainTargetRange((2, 3), (4, 6), (8, 12)),
            ),
            DomainDefinition(
                "factions",
                "Factions",
                "faction",
                dependencies=("settlements",),
                required_before_launch=True,
                semantic_roles=("initial_conflict",),
                fields=(
                    FieldDefinition("name", "string", required=True),
                    FieldDefinition(
                        "settlement_ids",
                        "entity_ref_list",
                        allowed_target_domains=("settlements",),
                    ),
                ),
            ),
            DomainDefinition(
                "actors",
                "Actors",
                "actor",
                dependencies=("factions", "settlements"),
                required_before_launch=True,
                semantic_roles=("initial_actors",),
                fields=(
                    FieldDefinition("name", "string", required=True),
                    FieldDefinition(
                        "faction_id",
                        "entity_ref",
                        allowed_target_domains=("factions",),
                    ),
                ),
            ),
            DomainDefinition(
                "mutations",
                "Mutations",
                "mutation",
                dependencies=("setting_rules",),
                fields=(FieldDefinition("name", "string", required=True),),
            ),
        ),
        launch_requirements=LaunchRequirements(
            required_domain_ids=(
                "setting_rules",
                "settlements",
                "factions",
                "actors",
            ),
        ),
    )


def test_profile_graph_contains_only_profile_domains() -> None:
    profile = _post_apocalyptic_profile()
    graph = build_profile_topic_graph(
        profile,
        campaign_template="wasteland",
        depth="standard",
    )
    nodes = graph.node_map()
    assert "settlements" in nodes
    assert "mutations" in nodes
    assert "spells" not in nodes
    assert "pantheon" not in nodes
    assert "classes" not in nodes
    assert nodes["settlements"].target_count == 5
    assert graph.metadata["resolved_profile_hash"] == profile.content_hash


def test_launch_graph_uses_profile_requirements_and_dependency_closure() -> None:
    profile = _post_apocalyptic_profile()
    graph = build_profile_topic_graph(
        profile,
        campaign_template="wasteland",
        depth="quick",
    )
    launch = build_profile_launch_topic_graph(graph, profile)
    nodes = launch.node_map()
    assert {"setting_rules", "settlements", "factions", "actors"}.issubset(nodes)
    assert "mutations" not in nodes
    assert nodes["relationships"].dependencies == (
        "setting_rules",
        "settlements",
        "factions",
        "actors",
    )
    assert launch.metadata["deferred_topic_ids"] == ["mutations"]


def test_reference_schema_is_embedded_in_node_metadata() -> None:
    profile = _post_apocalyptic_profile()
    graph = build_profile_topic_graph(profile, campaign_template="wasteland")
    faction = graph.node_map()["factions"]
    assert faction.metadata["entity_kind"] == "faction"
    assert faction.metadata["reference_fields"]["settlement_ids"] == {
        "value_type": "entity_ref_list",
        "allowed_target_domains": ["settlements"],
    }


def test_cyberpunk_fallback_graph_uses_standard_catalogue_with_genre_flavour() -> None:
    graph = build_campaign_topic_graph(
        campaign_template="cyberpunk",
        genre="cyberpunk",
        tone="neon noir",
        depth="standard",
        background_expansion=True,
    )
    nodes = graph.node_map()

    assert graph.graph_version == "rpg_profile_topic_graph_v2"
    assert set(STANDARD_DOMAIN_IDS).issubset(nodes)
    assert nodes["groups"].title == "Corporations, Gangs, Governments and Institutions"
    assert nodes["technology_augmentations"].title == "Technology and Augmentations"
    assert nodes["actors"].metadata["presentation"]["page_kind"] == "collection"
    assert nodes["actors"].metadata["presentation"]["image_role"] == "portrait"
    assert nodes["setting_rules"].metadata["presentation"]["page_kind"] == "document"
    assert {"spells", "pantheon", "hero_system"}.isdisjoint(nodes)


def _circular_profile() -> GenreProfile:
    def ref(field_id: str, *targets: str, value_type: str = "entity_ref_list") -> FieldDefinition:
        return FieldDefinition(field_id, value_type, required=True, allowed_target_domains=targets)

    base = _post_apocalyptic_profile()
    name = FieldDefinition("name", "string", required=True)
    return replace(base, domains=(
        *base.domains,
        DomainDefinition("theories", "Theories", "theory", dependencies=("actors",),
                         fields=(name, ref("evidence_ids", "clues"), ref("rival_theory_ids", "theories"))),
        DomainDefinition("clues", "Clues", "clue", dependencies=("settlements",),
                         fields=(name, ref("theory_ids", "theories"), ref("about_ids", "theories", "actors"),
                                 ref("kept_by_id", "actors", value_type="entity_ref"))),
    ))


def test_two_topics_that_name_each_other_are_written_one_after_the_other() -> None:
    """The model's layout let theories name clues and clues name theories: approved, then refused as a circle."""

    graph = build_profile_topic_graph(_circular_profile(), campaign_template="persistent_living_world")
    nodes = graph.node_map()

    assert "clues" in nodes["theories"].dependencies
    assert "theories" not in nodes["clues"].dependencies
    assert nodes["theories"].metadata["reference_fields"]["rival_theory_ids"]["allowed_target_domains"] == ["theories"]
    assert nodes["clues"].metadata["reference_fields"] == {
        "about_ids": {"value_type": "entity_ref_list", "allowed_target_domains": ["actors"]},
        "kept_by_id": {"value_type": "entity_ref", "allowed_target_domains": ["actors"]},
    }
    in_words = next(row for row in nodes["clues"].metadata["field_definitions"] if row["field_id"] == "theory_ids")
    assert in_words["value_type"] == "string"


def test_no_reference_closes_a_circle_with_a_field_the_engine_adds() -> None:
    """The generic layout's groups naming a topic whose added fields name the groups: refused as a circle."""
    base = HeuristicWorldLocalProfileGenerator().generate_profile(
        genre="steampunk", description="A city on an engine.", campaign_mode="persistent_living_world"
    )
    named = FieldDefinition("prized_device_ids", "entity_ref_list", allowed_target_domains=("technology_augmentations",))
    layout = replace(base, domains=tuple(
        replace(domain, fields=(*domain.fields, named)) if domain.domain_id == "groups"
        else replace(domain, dependencies=tuple(one for one in domain.dependencies if one != "groups"))
        if domain.domain_id == "technology_augmentations" else domain for domain in base.domains))
    nodes = build_profile_topic_graph(layout, campaign_template="persistent_living_world").node_map()
    assert "technology_augmentations" not in nodes["groups"].dependencies
    assert "groups" in nodes["technology_augmentations"].dependencies
    # Declared outright the other way round: what the author's page says gives way to what the engine's own fields need.
    turned = replace(base, domains=tuple(
        replace(domain, dependencies=(*domain.dependencies, "technology_augmentations")) if domain.domain_id == "groups"
        else replace(domain, dependencies=tuple(one for one in domain.dependencies if one != "groups"))
        if domain.domain_id == "technology_augmentations" else domain for domain in base.domains))
    nodes = build_profile_topic_graph(turned, campaign_template="persistent_living_world").node_map()
    assert "technology_augmentations" not in nodes["groups"].dependencies


def test_a_layout_without_a_circle_is_left_as_it_was_approved() -> None:
    generic = HeuristicWorldLocalProfileGenerator().generate_profile(
        genre="steampunk", description="A city on an engine.", campaign_mode="persistent_living_world"
    )
    for profile in (_post_apocalyptic_profile(), generic):
        augmented = augment_profile_with_causal_traceability(profile)
        assert _references_in_order(augmented, augmented.runtime_capability_defaults.as_dict()) is augmented
