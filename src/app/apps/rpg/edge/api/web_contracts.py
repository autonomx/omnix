"""What the RPG web client reads from the RPG and Hermes routes (WP-9.3).

The routes return plain objects built across the RPG engine. These TypedDicts
document the fields the browser reads, so the web client takes its types from
the generated contract instead of declaring them by hand. A route publishes one
with ``responses=documented(Model)``: the model documents the response and never
filters or validates it, so a field is ``Required`` only where every response
carries it. Keep a model in step with its route when either changes.
"""
from __future__ import annotations

from typing import Any, Literal

from typing_extensions import NotRequired, Required, TypedDict

from app.apps.rpg.genesis.worlds.play_sections_finds import OldStory, PlaceFinds, WrittenText
from app.apps.rpg.genesis.worlds.play_sections_people import FactWrite
from app.apps.rpg.genesis.worlds.play_sections_quests import FactEffect
from app.apps.rpg.genesis.worlds.play_sections_rewards import QuestPromise
from app.apps.rpg.genesis.worlds.world_play_sections import PlaySectionsDraft
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
from .web_contracts_generation import (
    RpgWorldGenerationMutationResponse as RpgWorldGenerationMutationResponse,
    RpgWorldGenerationReviewDecision as RpgWorldGenerationReviewDecision,
    RpgWorldGenerationReviewListResponse as RpgWorldGenerationReviewListResponse, RpgWorldGenerationRun,
    RpgWorldGenerationTopicResult as RpgWorldGenerationTopicResult,
)
from .web_contracts_lore import (
    RpgAuthoringEntityCard as RpgAuthoringEntityCard, RpgAuthoringEntityDossier,
    RpgCampaignLoreResponse as RpgCampaignLoreResponse, RpgLoreDocumentSummary as RpgLoreDocumentSummary,
    RpgLoreEntryResponse as RpgLoreEntryResponse, RpgLoreGenerationJob as RpgLoreGenerationJob,
    RpgLoreLinkablesResponse as RpgLoreLinkablesResponse, RpgLoreReviewResponse as RpgLoreReviewResponse,
    RpgLoreStorage as RpgLoreStorage,
)
from .web_contracts_sharing import (
    RpgGitHubDeviceSignInResponse as RpgGitHubDeviceSignInResponse,
    RpgSharedWorldStateResponse as RpgSharedWorldStateResponse, RpgWorldAdoptionResponse as RpgWorldAdoptionResponse,
    RpgWorldCatalogInstallResponse as RpgWorldCatalogInstallResponse,
    RpgWorldCatalogResponse as RpgWorldCatalogResponse, RpgWorldShareResponse as RpgWorldShareResponse,
    RpgWorldSharingStatusResponse as RpgWorldSharingStatusResponse,
)


def documented(model: Any) -> dict[int | str, dict[str, Any]]:
    """The ``responses`` entry that publishes ``model`` as a route's 200 response."""
    return {200: {"model": model, "description": "The fields the RPG web client reads; the response is not filtered."}}


class RpgEmptyObject(TypedDict):
    """``{}``: what a field holds when there is nothing to report yet."""


class RpgWorldBundleImportResponseLaunchPreparationPrepared(TypedDict, total=False):
    scenario_id: Required[str]
    title: Required[str]


class RpgWorldBundleImportResponseLaunchPreparation(TypedDict, total=False):
    status: NotRequired[Literal['generating', 'ready', 'not_required', 'recovery_required', 'adoption_required']]
    prepared: NotRequired[list[RpgWorldBundleImportResponseLaunchPreparationPrepared]]
    error: NotRequired[str]


class RpgWorldBundleImportResponse(TypedDict, total=False):
    ok: Required[bool]
    status: Required[str]
    world_id: Required[str]
    source_world_id: Required[str]
    bundle_sha256: Required[str]
    counts: Required[dict[str, float]]
    identifier_map: Required[dict[str, str]]
    warnings: Required[list[str]]
    launch_preparation: NotRequired[RpgWorldBundleImportResponseLaunchPreparation]


class RpgWorldDeletionResponse(TypedDict, total=False):
    ok: Required[bool]
    deleted: Required[bool]
    world_id: Required[str]
    world_title: Required[str]
    deleted_counts: Required[dict[str, float]]
    audit_event_id: Required[float]


class RpgWorldDeletionBlocker(TypedDict, total=False):
    code: Required[str]
    count: Required[float]
    message: Required[str]


class RpgWorldDeletionEligibility(TypedDict, total=False):
    can_delete: Required[bool]
    world_id: Required[str]
    world_title: Required[str]
    world_status: Required[str]
    blockers: Required[list[RpgWorldDeletionBlocker]]
    deleted_counts: Required[dict[str, float]]


class RpgWorldDeletionEligibilityResponse(TypedDict, total=False):
    ok: Required[bool]
    eligibility: Required[RpgWorldDeletionEligibility]


class RpgWorldProfileTargetRange(TypedDict, total=False):
    quick: NotRequired[list[float]]
    standard: NotRequired[list[float]]
    epic: NotRequired[list[float]]


class RpgWorldProfilePresentation(TypedDict, total=False):
    page_kind: NotRequired[Literal['document', 'collection'] | str]
    card_variant: NotRequired[str]
    image_role: NotRequired[str]
    group: NotRequired[Literal['world', 'lore', 'game-master'] | str]


class RpgWorldProfileDomainGenerationGuidance(TypedDict, total=False):
    presentation: NotRequired[RpgWorldProfilePresentation]


class RpgWorldProfileDomain(TypedDict, total=False):
    domain_id: Required[str]
    title: Required[str]
    entity_kind: Required[str]
    dependencies: NotRequired[list[str]]
    required_before_launch: NotRequired[bool]
    fields: NotRequired[list[dict[str, Any]]]
    target_range: NotRequired[RpgWorldProfileTargetRange]
    semantic_roles: NotRequired[list[str]]
    generation_guidance: NotRequired[RpgWorldProfileDomainGenerationGuidance]


class RpgWorldGenreProfile(TypedDict, total=False):
    profile_id: Required[str]
    version: Required[float]
    display_name: Required[str]
    domains: Required[list[RpgWorldProfileDomain]]
    aliases: NotRequired[list[str]]
    genre_tags: NotRequired[list[str]]
    launch_requirements: NotRequired[dict[str, Any]]
    runtime_capability_defaults: NotRequired[dict[str, bool]]
    provenance: NotRequired[dict[str, Any]]
    scope: NotRequired[str]


class RpgWorldProfileReview(TypedDict, total=False):
    world_id: Required[str]
    status: Required[str]
    profile_revision: Required[float]
    profile_hash: Required[str]
    approved_profile_hash: Required[str]
    approved_at: NotRequired[str | None]
    approved_by: NotRequired[str | None]
    profile: Required[RpgWorldGenreProfile | RpgEmptyObject]
    requested_genre: Required[str]
    normalized_genre: Required[str]
    source: Required[str]
    generated: Required[bool]
    route: Required[dict[str, Any]]
    review_findings: Required[list[Any]]
    error: Required[dict[str, Any]]
    generic_stands_in: NotRequired[bool]


class RpgWorldProfileResponse(TypedDict, total=False):
    ok: Required[bool]
    review: Required[RpgWorldProfileReview]
    stale_topic_ids: NotRequired[list[str]]


class RpgWorldSummary(TypedDict, total=False):
    id: Required[str]
    title: Required[str]
    description: Required[str]
    status: Required[str]
    source_mode: Required[str]
    genre: Required[str]
    tone: Required[str]
    seed: Required[float]
    draft_revision: Required[float]
    metadata: Required[dict[str, Any]]
    scenario_count: NotRequired[float]
    generation: NotRequired[RpgWorldGenerationRun | None]
    created_at: Required[str]
    updated_at: Required[str]


class RpgWorldImageAttempt(TypedDict, total=False):
    job_id: Required[str]
    prompt: Required[str]
    source_content_hash: Required[str]
    status: Required[str]
    asset_id: NotRequired[str | None]
    error: Required[dict[str, Any]]
    created_at: Required[str]
    updated_at: Required[str]


class RpgWorldImageTarget(TypedDict, total=False):
    world_id: Required[str]
    target_id: Required[str]
    target_type: Required[str]
    entity_id: Required[str]
    role: Required[str]
    source_content_hash: Required[str]
    status: Required[str]
    review_state: Required[str]
    suggested_prompt: Required[str]
    active_asset_id: NotRequired[str | None]
    latest_job_id: NotRequired[str | None]
    metadata: Required[dict[str, Any]]
    attempts: Required[list[RpgWorldImageAttempt]]
    created_at: Required[str]
    updated_at: Required[str]


class RpgWorldImageTargetsResponse(TypedDict, total=False):
    ok: Required[bool]
    world: Required[RpgWorldSummary]
    targets: Required[list[RpgWorldImageTarget]]


class RpgAuthoringDossierPreviewResponse(TypedDict, total=False):
    ok: Required[bool]
    preview_only: Required[bool]
    world_id: Required[str]
    topic_id: Required[str]
    entity_id: Required[str]
    expected_draft_revision: Required[float]
    expected_content_hash: Required[str]
    short_summary: Required[str]
    dossier: Required[RpgAuthoringEntityDossier]
    generation: Required[dict[str, Any]]
    canonical_fields_preserved: Required[bool]
    stored: Required[Literal[False]]


class RpgAuthoringTopic(TypedDict, total=False):
    topic_id: Required[str]
    draft_revision: Required[float]
    source: Required[str]
    status: Required[str]
    content: Required[dict[str, Any]]
    directives: Required[dict[str, Any]]
    dependency_hashes: Required[dict[str, str]]
    input_hash: Required[str]
    content_hash: Required[str]
    provenance: Required[dict[str, Any]]
    updated_at: Required[str]


class RpgAuthoringEntityMutationResponse(TypedDict, total=False):
    ok: Required[bool]
    topic: Required[RpgAuthoringTopic]
    entity: Required[dict[str, Any]]
    stale_topic_ids: Required[list[str]]
    stale_entity_ids: Required[list[str]]
    canonical_fields_preserved: NotRequired[bool]
    editorial_only: NotRequired[bool]


class RpgDossierEnrichmentCandidate(TypedDict, total=False):
    topic_id: Required[str]
    entity_id: Required[str]
    title: Required[str]
    word_count: Required[float]
    generated_from_legacy: Required[bool]
    issues: Required[list[str]]


class RpgWorldDossierEnrichmentResponseCompleted(TypedDict, total=False):
    topic_id: Required[str]
    entity_id: Required[str]
    content_hash: Required[str]


class RpgWorldDossierEnrichmentResponseFailed(TypedDict, total=False):
    topic_id: Required[str]
    entity_id: Required[str]
    error: Required[str]


class RpgDossierQualityMetrics(TypedDict, total=False):
    entities: Required[float]
    rich_dossiers: Required[float]
    projected_legacy_dossiers: Required[float]
    invalid_or_thin_dossiers: Required[float]
    heading_repairs: Required[float]
    coverage_percent: Required[float]
    average_words: Required[float]
    unresolved_related_entity_ids: Required[float]


class RpgDossierQualityTopicMetrics(TypedDict, total=False):
    topic_id: Required[str]
    entities: Required[float]
    rich: Required[float]
    projected: Required[float]
    invalid: Required[float]
    words: Required[float]
    coverage_percent: Required[float]
    average_words: Required[float]


class RpgWorldDossierQualityResponse(TypedDict, total=False):
    ok: Required[bool]
    world_id: Required[str]
    draft_revision: Required[float]
    schema_version: Required[str]
    metrics: Required[RpgDossierQualityMetrics]
    by_topic: Required[list[RpgDossierQualityTopicMetrics]]
    unresolved_related_entity_ids: Required[list[str]]
    enrichment_candidates: Required[list[RpgDossierEnrichmentCandidate]]


class RpgWorldDossierEnrichmentResponse(TypedDict, total=False):
    ok: Required[bool]
    world_id: Required[str]
    dry_run: Required[bool]
    candidate_count: NotRequired[float]
    candidates: NotRequired[list[RpgDossierEnrichmentCandidate]]
    attempted: NotRequired[float]
    completed: NotRequired[list[RpgWorldDossierEnrichmentResponseCompleted]]
    failed: NotRequired[list[RpgWorldDossierEnrichmentResponseFailed]]
    metrics: NotRequired[RpgDossierQualityMetrics]
    quality: NotRequired[RpgWorldDossierQualityResponse]


RpgAuthoringGroup = Literal['workspace', 'world', 'lore', 'game-master']

RpgAuthoringPageKind = Literal['document', 'collection']

class RpgAuthoringSection(TypedDict, total=False):
    id: Required[str]
    label: Required[str]
    group: Required[RpgAuthoringGroup]
    page_kind: Required[RpgAuthoringPageKind]
    topic_ids: Required[list[str]]
    entity_kind: NotRequired[str]
    dependencies: Required[list[str]]
    required_before_launch: Required[bool]
    supports_generation: Required[bool]
    supports_images: Required[bool]
    supports_entity_editing: Required[bool]
    operational_status: Required[str]
    editorial_status: Required[str]
    entity_count: Required[float]


class RpgWorldTokenUsage(TypedDict, total=False):
    prompt_tokens: Required[float]
    completion_tokens: Required[float]
    total_tokens: Required[float]
    provider_reported_topics: Required[float]
    estimated_topics: Required[float]
    unavailable_topics: Required[float]
    topic_count: Required[float]
    in_flight_topics: NotRequired[float]
    generation_duration_ms: NotRequired[float]
    timed_topics: NotRequired[float]
    repair_count: NotRequired[float]
    repair_tokens: NotRequired[float]
    provider_reported_repairs: NotRequired[float]
    estimated_repairs: NotRequired[float]


class RpgAuthoringManifestResponse(TypedDict, total=False):
    ok: Required[bool]
    world: Required[RpgWorldSummary]
    sections: Required[list[RpgAuthoringSection]]
    generation: Required[RpgWorldGenerationRun | RpgEmptyObject]
    token_usage: NotRequired[RpgWorldTokenUsage]


class RpgPublishedLaunchResponse(TypedDict, total=False):
    ok: Required[bool]
    status: NotRequired[str]
    session_id: NotRequired[str]
    session: NotRequired[dict[str, Any]]
    game: NotRequired[dict[str, Any]]
    binding: NotRequired[dict[str, Any]]
    launch_mode: NotRequired[str]
    world_forge_invoked: NotRequired[bool]
    error: NotRequired[str]


class RpgDeferredMaterializationResponse(TypedDict, total=False):
    ok: Required[bool]
    status: Required[str]
    reused: Required[bool]
    materialization: Required[dict[str, Any]]


class RpgScenarioRevision(TypedDict, total=False):
    revision: Required[float]
    world_id: Required[str]
    world_revision: Required[float]
    document: Required[dict[str, Any]]
    content_hash: Required[str]
    created_at: Required[str]


class RpgWorldLaunchRepairResponse(TypedDict, total=False):
    ok: Required[bool]
    status: Required[str]
    world: Required[dict[str, Any]]
    promotion: Required[dict[str, Any]]
    scenario_revision: Required[RpgScenarioRevision]
    certification: Required[dict[str, Any]]


class RpgStarterBubblePromotionResponse(TypedDict, total=False):
    ok: Required[bool]
    status: Required[str]
    reused: Required[bool]
    promotion: Required[dict[str, Any]]


class RpgStarterBubbleResponse(TypedDict, total=False):
    ok: Required[bool]
    starter_bubble: Required[dict[str, Any]]
    predictive_materialization: Required[list[dict[str, Any]]]


class RpgWorldTopic(TypedDict, total=False):
    topic_id: Required[str]
    draft_revision: Required[float]
    source: Required[str]
    status: Required[str]
    content: Required[dict[str, Any]]
    directives: Required[dict[str, Any]]
    dependency_hashes: Required[dict[str, str]]
    input_hash: Required[str]
    content_hash: Required[str]
    provenance: Required[dict[str, Any]]
    updated_at: Required[str]


class RpgMapBlueprintRevision(TypedDict, total=False):
    world_id: Required[str]
    map_id: Required[str]
    blueprint_revision: Required[float]
    document: Required[dict[str, Any]]
    content_hash: Required[str]
    semantic_interface_hash: Required[str]
    status: Required[Literal['ready', 'invalid']]
    findings: Required[list[dict[str, Any]]]
    created_at: Required[str]


RpgPlaySectionSource = Literal["authored", "derived"]


class RpgPlaySectionsReadiness(TypedDict):
    """Each section (``world_play_sections.SECTIONS``): written by the world, or inferred from its lore at launch."""

    economy: RpgPlaySectionSource
    routines: RpgPlaySectionSource
    knowledge: RpgPlaySectionSource
    pressures: RpgPlaySectionSource
    bestiary: RpgPlaySectionSource
    quests: RpgPlaySectionSource
    fact_effects: RpgPlaySectionSource
    deed_facts: RpgPlaySectionSource
    group_members: RpgPlaySectionSource
    budgets: RpgPlaySectionSource
    place_works: RpgPlaySectionSource


class RpgStartingItemChoice(TypedDict):
    """One of the world's things a new hero may pick for their starting pack (``starting_item_choices``)."""

    id: str
    name: str
    type: str
    description: str


class RpgCreedChoice(TypedDict):
    """A creed a new hero may hold (belief-and-culture.md, section 4): never its secret."""

    id: str
    name: str
    description: str
    held_at: list[str]  # the starts of this revision's openings that hold it, read as the launch reads them


class RpgPathChoice(TypedDict):
    """A path a new hero may start on (ability-trees.md): one of the tree's that the campaign will play."""

    id: str
    name: str
    summary: str
    capability: str
    skills: list[str]  # its skills' names


class RpgWorldRevision(TypedDict, total=False):
    revision: Required[float]
    document: Required[dict[str, Any]]
    content_hash: Required[str]
    created_at: Required[str]
    play_sections: NotRequired[RpgPlaySectionsReadiness]  # in the world's detail
    starting_items: NotRequired[list[RpgStartingItemChoice]]  # in the world's detail (Q-59)
    creeds: NotRequired[list[RpgCreedChoice]]  # in the world's detail (belief-and-culture.md, Q-471)


class RpgWorldSystemReadiness(TypedDict):
    """One game system in a published world: written by its author, inferred at launch, or missing."""

    system: Literal["people", "companions", "economy", "routines", "knowledge", "pressures", "consequences",
                    "law", "politics", "belief", "brokers", "illnesses", "games", "professions", "travel",
                    "bestiary", "quests", "main_story", "ability_tree", "atlas"]
    source: Literal["written", "inferred", "missing"]
    written: NotRequired[int]
    total: NotRequired[int]


class RpgPlaySectionsReadinessView(TypedDict):
    published: RpgPlaySectionsReadiness | None
    draft: RpgPlaySectionsReadiness
    systems: list[RpgWorldSystemReadiness]


class RpgPlaySectionsReference(TypedDict):
    id: str
    name: str


class RpgPlaySectionsRoad(TypedDict):
    id: str
    name: str


class RpgPlaySectionsSettlement(TypedDict):
    """A town or a district as the world's map has it: its size, how many plots its size gives a hero to build on, its
    buildings and its places, by id, and the roads that leave it (building-and-places.md, 12)."""

    id: str
    name: str
    size: str
    plots: int
    buildings: list[str]
    places: list[str]
    works: list[str]
    roads: list[RpgPlaySectionsRoad]


class RpgPlaySectionsReferences(TypedDict):
    """What a section may name: the world's people, places, items, creatures, regions, quests, groups and
    settlements, the types of shots a seller may sell, the trades there are, and its governments' offices; and, for
    its professions, the trades that make things, the stations, the groups of goods and those a ground bears, the kinds
    of ground, the kinds of gear and what a special material can give one; and, for its old stories, the spots, the
    inscriptions and the marked things a piece can be found by."""

    people: list[RpgPlaySectionsReference]
    places: list[RpgPlaySectionsReference]
    items: list[RpgPlaySectionsReference]
    creatures: list[RpgPlaySectionsReference]
    regions: list[RpgPlaySectionsReference]
    quests: list[RpgPlaySectionsReference]
    shots: list[RpgPlaySectionsReference]
    settlements: list[RpgPlaySectionsSettlement]
    groups: list[RpgPlaySectionsReference]
    trades: list[RpgPlaySectionsReference]
    offices: list[RpgPlaySectionsReference]
    making_trades: list[RpgPlaySectionsReference]
    stations: list[RpgPlaySectionsReference]
    goods_groups: list[RpgPlaySectionsReference]
    ground_goods: list[RpgPlaySectionsReference]
    grounds: list[RpgPlaySectionsReference]
    gear_kinds: list[RpgPlaySectionsReference]
    properties: list[RpgPlaySectionsReference]
    spots: list[RpgPlaySectionsReference]
    inscriptions: list[RpgPlaySectionsReference]
    things: list[RpgPlaySectionsReference]


class RpgPlaySectionsResponse(TypedDict):
    """How a world plays, in the world editor (RQ-4.1): the author's draft (else what the latest revision carries),
    the hash a save must name, whether a draft is kept and not yet published, readiness as published and as drafted,
    the references the next publication would refuse, what it only notes, and what the sections may name."""

    ok: bool
    world_id: str
    document: PlaySectionsDraft
    content_hash: str
    saved: bool
    unpublished: bool
    published_revision: int | None
    readiness: RpgPlaySectionsReadinessView
    findings: list[str]
    notes: list[str]
    references: RpgPlaySectionsReferences


class RpgPlaySectionsDraftResponse(TypedDict):
    """World Forge's first draft from the world's lore; not kept until the author saves it."""

    ok: bool
    world_id: str
    document: PlaySectionsDraft


class RpgForgedOldStory(TypedDict):
    """An old story as the page takes it in: the story, its texts, and what lies in the places for it."""

    story: OldStory
    texts: dict[str, WrittenText]
    place_finds: list[PlaceFinds]


class RpgOldStoryProposalResponse(TypedDict):
    """World Forge's old story for the author to read, change and save; not kept until they do."""

    ok: bool
    world_id: str
    proposal: RpgForgedOldStory | None
    refused: str


class RpgDraftedRewards(TypedDict):
    """What one quest gives, as the page takes it in: what each reward is, the facts they leave, and what those change."""

    quest_id: str
    promises: list[QuestPromise]
    sets: list[FactWrite]
    fact_effects: list[FactEffect]


class RpgRewardsProposalResponse(TypedDict):
    """World Forge's reading of a quest's rewards for the author to read, change and save; not kept until they do."""

    ok: bool
    world_id: str
    quest_id: str
    proposal: RpgDraftedRewards | None
    refused: str


class RpgWorldRelease(TypedDict, total=False):
    world_revision: Required[float]
    release: Required[float]
    document: Required[dict[str, Any]]
    release_hash: Required[str]
    created_at: Required[str]


class RpgScenarioSummary(TypedDict, total=False):
    id: Required[str]
    world_id: Required[str]
    title: Required[str]
    description: Required[str]
    status: Required[str]
    metadata: Required[dict[str, Any]]
    created_at: Required[str]
    updated_at: Required[str]


class RpgCampaignImportResponse(TypedDict):
    """A campaign imported from a save package (RQ-8.6), as it now loads."""

    ok: bool
    session_id: str
    session: dict[str, Any]


class RpgWorldDetailResponse(TypedDict, total=False):
    ok: Required[bool]
    world: Required[RpgWorldSummary]
    topics: Required[list[RpgWorldTopic]]
    map_blueprints: Required[list[RpgMapBlueprintRevision]]
    revisions: Required[list[RpgWorldRevision]]
    releases: Required[list[RpgWorldRelease]]
    scenarios: Required[list[RpgScenarioSummary]]
    scenario_revisions: Required[dict[str, list[RpgScenarioRevision]]]
    generation_runs: Required[list[RpgWorldGenerationRun]]
    hero_paths: NotRequired[list[RpgPathChoice]]  # the world's own tree's, or the generic tree's


class RpgWorldCampaignSummary(TypedDict, total=False):
    campaign_id: Required[str]
    title: Required[str]
    status: Required[str]
    revision: Required[float]
    updated_at: Required[str]
    world_id: Required[str]
    world_revision: Required[float]
    world_release: Required[float]
    scenario_id: Required[str]
    scenario_revision: Required[float]
    binding: Required[dict[str, Any]]


class RpgWorldLibraryResponse(TypedDict, total=False):
    ok: Required[bool]
    worlds: Required[list[RpgWorldSummary]]
    scenarios: Required[list[RpgScenarioSummary]]
    campaigns: Required[list[RpgWorldCampaignSummary]]
    generation_runs: Required[list[RpgWorldGenerationRun]]


class RpgTableLook(TypedDict, total=True):
    """What the play screen dresses itself by (play-screen-look.md, 6.4): the world's genre key and its art style,
    each empty when unknown."""

    genre: str
    art_style: str


class RpgLaunchResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: NotRequired[str]
    status: NotRequired[str]
    session: NotRequired[dict[str, Any]]
    game: NotRequired[dict[str, Any]]
    environment_snapshot: NotRequired[dict[str, Any]]
    creation_server_trace: NotRequired[dict[str, Any]]
    creation_job: NotRequired[dict[str, Any]]
    creation_progress: NotRequired[dict[str, Any]]
    around_you: NotRequired[dict[str, Any]]  # the strip's threads (ambient-talk.md, 5)
    table: NotRequired[RpgTableLook]  # the session read only (play-screen-look.md, 6.4)
    suggestions: NotRequired[list[Suggestion]]  # the session read only: what the scene offers now (RQ-7.3)
    error: NotRequired[str]


class RpgTalkLinesResponse(TypedDict, total=False):
    """Conversations' lines by id, each with its state: written, pending or gist; with no ids asked, the "Around
    you" strip (ambient-talk.md, 5)."""

    ok: Required[bool]
    lines: Required[dict[str, Any]]
    around_you: NotRequired[dict[str, Any]]


class RpgOverheardResponse(TypedDict, total=True):
    """The journal's *Overheard*, newest first (ambient-talk.md, 4)."""

    ok: bool
    overheard: list[dict[str, Any]]


class RpgChronicleRow(TypedDict, total=True):
    """One event of the chronicle as the journal shows it (living-world.md, section 5)."""

    day: int
    kind: str
    act: str
    text: str
    cause: str  # why a fact came about, as the hero knows it (delayed-consequences.md, section 3); "" for others
    deed: str  # names a row that tells of the hero, of which a song can be made (music.md, section 5); "" for others


class RpgChronicleSeason(TypedDict, total=True):
    """A season of the world's calendar and its events, newest first."""

    label: str
    rows: list[RpgChronicleRow]


class RpgConductAct(TypedDict, total=True):
    """One of the hero's own deeds as *Your character* tells it: what they did, and where and when."""

    text: str
    when: str


class RpgConductWord(TypedDict, total=True):
    """A word that holds of the hero, and the deeds that did most for it (conduct-and-character.md, section 4)."""

    word: str
    acts: list[RpgConductAct]
    ends: NotRequired[list[str]]  # a world's own scale's two ends (section 5)


class RpgTurnCharacter(TypedDict, total=False):
    """What a turn says of the hero's own conduct, to the player alone (conduct-and-character.md, section 4): the
    line when a word is gained or lost, and the last page when the campaign ends on it."""

    line: NotRequired[str]
    page: NotRequired[list[RpgConductWord]]


class RpgChronicleResponse(TypedDict, total=True):
    """The journal's *Chronicle*: what the hero knows of what happened, by season, newest first; ``ended``: the
    campaign has ended, and the whole chronicle is open (living-world.md, section 5, Q-460); ``your_character``: its
    last page, once it has ended (conduct-and-character.md, section 4)."""

    ok: bool
    ended: bool
    seasons: list[RpgChronicleSeason]
    your_character: list[RpgConductWord]


class RpgTurnDraftResponse(TypedDict, total=True):
    """The narration written so far for a turn still running (display only; the turn's answer replaces it)."""

    text: str
    done: bool
    found: bool


class RpgLoadoutActionResponse(RpgLaunchResponse, total=False):
    event: NotRequired[dict[str, Any]]
    your_character: NotRequired[RpgTurnCharacter]


class RpgSessionMutationResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: NotRequired[str]
    session: NotRequired[dict[str, Any]]
    archived: NotRequired[bool]
    deleted: NotRequired[str]
    error: NotRequired[str]


class RpgPresetSummary(TypedDict, total=False):
    preset_id: Required[str]
    name: Required[str]
    description: Required[str]
    kind: Required[str]
    level: NotRequired[float]
    location: NotRequired[str]
    clone_on_start: NotRequired[bool]


class RpgSessionListResponse(TypedDict, total=False):
    ok: Required[bool]
    sessions: Required[list[dict[str, Any]]]
    presets: NotRequired[list[RpgPresetSummary]]


class RpgPresetListResponse(TypedDict, total=False):
    ok: Required[bool]
    presets: Required[list[RpgPresetSummary]]


class RpgSavePoint(TypedDict, total=False):
    """A named moment of a campaign to return to (rewind.md)."""

    name: Required[str]
    revision: Required[int]
    created_at: Required[str]


class RpgSavePointsResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    save_points: Required[list[RpgSavePoint]]
    save_point: NotRequired[RpgSavePoint]


class RpgItemDescriptionResponse(TypedDict, total=False):
    """A thing's description written by the model (Q-129): ``description`` when ready, ``pending`` while written."""

    ok: Required[bool]
    session_id: Required[str]
    item_id: Required[str]
    description: Required[str]
    pending: Required[bool]
