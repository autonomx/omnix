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

from app.apps.rpg.genesis.worlds.world_play_sections import PlaySectionsDraft
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion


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


class RpgAuthoringDossierQuote(TypedDict, total=False):
    text: Required[str]
    attribution: NotRequired[str]


class RpgAuthoringDossierQuickFact(TypedDict, total=False):
    label: Required[str]
    value: Required[Any]


class RpgAuthoringDossierSection(TypedDict, total=False):
    id: Required[str]
    title: Required[str]
    paragraphs: Required[list[str]]


class RpgAuthoringEntityDossier(TypedDict, total=False):
    schema_version: Required[Literal['rpg_world_entity_dossier_v1'] | str]
    subtitle: NotRequired[str]
    quote: NotRequired[RpgAuthoringDossierQuote | None]
    quick_facts: Required[list[RpgAuthoringDossierQuickFact]]
    sections: Required[list[RpgAuthoringDossierSection]]
    related_entity_ids: Required[list[str]]
    generated_from_legacy: NotRequired[bool]
    quality_enriched: NotRequired[bool]


class RpgAuthoringCardHighlight(TypedDict, total=False):
    label: Required[str]
    value: Required[Any]


class RpgAuthoringCardGroup(TypedDict, total=False):
    label: Required[str]
    items: Required[list[Any]]
    style: Required[Literal['chips', 'list'] | str]


class RpgAuthoringCardPresentation(TypedDict, total=False):
    variant: Required[str]
    eyebrow: Required[str]
    badges: Required[list[Any]]
    highlights: Required[list[RpgAuthoringCardHighlight]]
    groups: Required[list[RpgAuthoringCardGroup]]


class RpgAuthoringEntityCard(TypedDict, total=False):
    id: Required[str]
    title: Required[str]
    summary: Required[str]
    short_summary: NotRequired[str]
    dossier: NotRequired[RpgAuthoringEntityDossier]
    kind: Required[str]
    card_type: Required[str]
    image_target_id: NotRequired[str]
    presentation: Required[RpgAuthoringCardPresentation]
    metadata: Required[dict[str, Any]]


class RpgCampaignLoreResponseDossierCards(TypedDict, total=False):
    characters: NotRequired[list[RpgAuthoringEntityCard]]
    locations: NotRequired[list[RpgAuthoringEntityCard]]
    factions: NotRequired[list[RpgAuthoringEntityCard]]


class RpgLoreDocumentSummary(TypedDict, total=False):
    document_id: Required[str]
    title: Required[str]
    topic_id: Required[str]
    category: Required[str]
    summary_120: Required[str]
    summary_500: Required[str]
    keywords: Required[list[str]]
    visibility: Required[str]
    status: Required[str]
    canon_revision: Required[float]


class RpgLoreGenerationJob(TypedDict, total=False):
    topic_id: NotRequired[str]
    status: NotRequired[str]
    generator_role: NotRequired[str]
    output_counts: NotRequired[dict[str, float]]
    error: NotRequired[str]


class RpgLoreDossier(TypedDict, total=False):
    id: Required[str]
    kind: Required[Literal['npc', 'location', 'faction']]
    name: Required[str]
    status: Required[str]
    appearance: NotRequired[str]
    personality: NotRequired[str]
    speech_style: NotRequired[str]
    role: NotRequired[str]
    location_id: NotRequired[str]
    faction_ids: NotRequired[list[str]]
    region_id: NotRequired[str]
    sensory_profile: NotRequired[str]
    description: NotRequired[str]
    services: NotRequired[list[str]]
    values: NotRequired[list[str]]
    public_goal: NotRequired[str]
    goals: NotRequired[list[str]]


class RpgLoreStorageCurrentLocation(TypedDict, total=False):
    id: NotRequired[str]
    name: NotRequired[str]


class RpgLoreStorage(TypedDict, total=False):
    mode: NotRequired[str]
    persisted: NotRequired[bool]
    revision: NotRequired[float]
    generated_current_location: NotRequired[bool]
    generated_document_id: NotRequired[str | None]
    current_location: NotRequired[RpgLoreStorageCurrentLocation | None]
    error: NotRequired[str]


class RpgLoreCategory(TypedDict, total=False):
    label: Required[str]
    documents: Required[list[RpgLoreDocumentSummary]]


class RpgLoreDossiers(TypedDict, total=False):
    characters: Required[list[RpgLoreDossier]]
    locations: Required[list[RpgLoreDossier]]
    factions: Required[list[RpgLoreDossier]]


class RpgLoreGeneration(TypedDict, total=False):
    status: NotRequired[str]
    stage: NotRequired[str]
    launch_ready: NotRequired[bool]
    percent: NotRequired[float]
    completed_jobs: NotRequired[float]
    total_jobs: NotRequired[float]
    jobs: NotRequired[list[RpgLoreGenerationJob]]


class RpgCampaignLoreResponse(TypedDict, total=False):
    """The campaign bible: the lore panel reads the documents and dossiers, the world editor the cards."""

    ok: Required[bool]
    session_id: Required[str]
    canon_revision: Required[float]
    content_hash: Required[str]
    categories: Required[list[RpgLoreCategory]]
    visible_count: Required[float]
    hidden_count: Required[float]
    dossiers: NotRequired[RpgLoreDossiers]
    generation: NotRequired[RpgLoreGeneration]
    storage: NotRequired[RpgLoreStorage]
    dossier_cards: NotRequired[RpgCampaignLoreResponseDossierCards]
    topic_cards: NotRequired[dict[str, list[RpgAuthoringEntityCard]]]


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


class RpgWorldProfileResponse(TypedDict, total=False):
    ok: Required[bool]
    review: Required[RpgWorldProfileReview]
    stale_topic_ids: NotRequired[list[str]]


class RpgWorldGenerationRun(TypedDict, total=False):
    run_id: Required[str]
    world_id: Required[str]
    draft_revision: Required[float]
    status: Required[str]
    graph: Required[dict[str, Any]]
    context: Required[dict[str, Any]]
    settings: Required[dict[str, Any]]
    plan: Required[dict[str, Any]]
    progress: Required[dict[str, Any]]
    error: Required[dict[str, Any]]
    parent_run_id: NotRequired[str | None]
    lineage: NotRequired[dict[str, Any]]
    created_at: Required[str]
    updated_at: Required[str]
    completed_at: NotRequired[str | None]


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


class RpgWorldGenerationReviewWaiver(TypedDict, total=False):
    status: Required[Literal['active', 'none'] | str]
    reason: NotRequired[str]
    accepted_by: NotRequired[str]
    accepted_at: NotRequired[str]


class RpgWorldGenerationReviewIssue(TypedDict, total=False):
    code: Required[str]
    topic_id: Required[str]
    entity_id: NotRequired[str]
    field_id: NotRequired[str]
    message: NotRequired[str]
    expected: NotRequired[str]
    allowed_domains: NotRequired[list[str]]
    candidates: NotRequired[list[str]]
    supplied_value: NotRequired[Any]


class RpgWorldGenerationValidationAttempt(TypedDict, total=False):
    schema_version: Required[str]
    attempt_id: Required[str]
    attempt_number: Required[float]
    trigger: Required[Literal['generation', 'manual_retry'] | str]
    run_id: Required[str]
    topic_id: Required[str]
    job_id: Required[str]
    candidate_hash: Required[str]
    result_status: Required[str]
    validation_status: Required[str]
    reason_codes: Required[list[str]]
    issues: Required[list[RpgWorldGenerationReviewIssue]]
    validation_hash: Required[str]
    provider: Required[dict[str, Any]]


class RpgWorldGenerationReviewReport(TypedDict, total=False):
    schema_version: NotRequired[str]
    status: Required[str]
    blocking: Required[bool]
    validation_blocking: NotRequired[bool]
    review_decision: NotRequired[str]
    validation_status: NotRequired[Literal['passed', 'failed', 'not_run'] | str]
    waiver_status: NotRequired[Literal['active', 'none'] | str]
    waiver: NotRequired[RpgWorldGenerationReviewWaiver]
    error_type: NotRequired[str]
    reason_codes: Required[list[str]]
    issues: Required[list[RpgWorldGenerationReviewIssue]]
    outstanding_reason_codes: NotRequired[list[str]]
    outstanding_findings: NotRequired[list[RpgWorldGenerationReviewIssue]]
    attempt_history_schema: NotRequired[str]
    attempt_history: NotRequired[list[RpgWorldGenerationValidationAttempt]]
    summary: NotRequired[str]
    accepted_at: NotRequired[str]
    accepted_by: NotRequired[str]
    previous_validation: NotRequired[RpgWorldGenerationReviewReport]


class RpgWorldGenerationFindingFingerprint(TypedDict, total=False):
    code: Required[str]
    topic_id: Required[str]
    entity_id: Required[str]
    field_id: Required[str]
    bad_value: Required[str]


class RpgWorldGenerationRepairEvaluationChangedBadValues(TypedDict, total=False):
    location: Required[list[str]]
    previous_bad_value: Required[str]
    current_bad_value: Required[str]


class RpgWorldGenerationRepairEvaluation(TypedDict, total=False):
    schema_version: Required[str]
    outcome: Required[Literal['repaired', 'partially_repaired', 'no_op', 'regressed', 'replaced_with_new_failure', 'not_applicable'] | str]
    candidate_changed: Required[bool]
    original_finding_count: Required[float]
    remaining_finding_count: Required[float]
    repaired_finding_count: Required[float]
    introduced_finding_count: Required[float]
    remaining_finding_fingerprints: Required[list[RpgWorldGenerationFindingFingerprint]]
    repaired_finding_fingerprints: Required[list[RpgWorldGenerationFindingFingerprint]]
    introduced_finding_fingerprints: Required[list[RpgWorldGenerationFindingFingerprint]]
    changed_bad_values: Required[list[RpgWorldGenerationRepairEvaluationChangedBadValues]]


class RpgWorldGenerationReviewState(TypedDict, total=False):
    review_decision: Required[Literal['accepted', 'pending'] | str]
    validation_status: Required[Literal['passed', 'failed', 'not_run'] | str]
    waiver_status: Required[Literal['active', 'none'] | str]
    outstanding_finding_count: Required[float]
    outstanding_findings: Required[list[RpgWorldGenerationReviewIssue]]
    outstanding_reason_codes: Required[list[str]]
    attempt_count: Required[float]
    attempt_history: Required[list[RpgWorldGenerationValidationAttempt]]
    repair_evaluation: Required[RpgWorldGenerationRepairEvaluation | None]
    consecutive_no_op_count: Required[float]
    retry_budget_exhausted: Required[bool]


class RpgWorldGenerationFailureArtifactIssues(TypedDict, total=False):
    stage: Required[str]
    path: Required[str]
    code: Required[str]
    message: Required[str]


class RpgWorldGenerationFailureArtifact(TypedDict, total=False):
    schema_version: Required[Literal['rpg_world_forge_failure_artifact_v1'] | str]
    artifact_id: Required[str]
    run_id: Required[str]
    job_id: Required[str]
    topic_id: Required[str]
    attempt: Required[float]
    stage: Required[str]
    provider: Required[str]
    model: Required[str]
    structured_mode: Required[str]
    strategy_identity: Required[str]
    provider_schema_hash: Required[str]
    canonical_contract_hash: Required[str]
    raw_response_hash: Required[str]
    raw_response_bytes: Required[float]
    sanitized_excerpt: Required[str]
    issues: Required[list[RpgWorldGenerationFailureArtifactIssues]]
    deterministic_repairs: Required[list[str]]
    correction_attempted: Required[bool]
    correction_result: Required[str]
    created_at: Required[str]


class RpgWorldGenerationReviewDecision(TypedDict, total=False):
    decision: Required[Literal['accept', 'keep', 'replace']]
    candidate_hash: Required[str]
    promoted_hash: NotRequired[str]
    decided_at: NotRequired[str]
    edited: NotRequired[bool]
    review_decision: NotRequired[str]
    validation_status: NotRequired[str]
    waiver_status: NotRequired[str]
    outstanding_finding_count: NotRequired[float]


class RpgWorldGenerationTopicResult(TypedDict, total=False):
    run_id: Required[str]
    world_id: Required[str]
    draft_revision: Required[float]
    topic_id: Required[str]
    status: Required[Literal['accepted', 'needs_review', 'failed', 'blocked']]
    candidate: Required[dict[str, Any] | None]
    candidate_hash: Required[str]
    validation: Required[RpgWorldGenerationReviewReport]
    review_state: NotRequired[RpgWorldGenerationReviewState]
    provider: Required[dict[str, Any]]
    failure_artifact: NotRequired[RpgWorldGenerationFailureArtifact | None]
    dependency_hashes: Required[dict[str, str]]
    dependency_trust: Required[dict[str, str]]
    job_id: Required[str]
    created_at: Required[str]
    updated_at: Required[str]
    previous_result: NotRequired[RpgWorldGenerationTopicResult | None]
    decision: NotRequired[RpgWorldGenerationReviewDecision | None]


class RpgWorldGenerationReviewAnalytics(TypedDict, total=False):
    status: Required[dict[str, float]]
    by_code: Required[dict[str, float]]
    by_field: Required[dict[str, float]]
    by_topic: Required[dict[str, float]]
    by_domain: Required[dict[str, float]]
    by_model: Required[dict[str, float]]
    by_prompt_version: Required[dict[str, float]]
    by_provider: Required[dict[str, float]]


class RpgWorldGenerationReviewListResponse(TypedDict, total=False):
    ok: Required[bool]
    run_id: Required[str]
    parent_run_id: NotRequired[str | None]
    topic_results: Required[list[RpgWorldGenerationTopicResult]]
    analytics: Required[RpgWorldGenerationReviewAnalytics]
    review_decisions: Required[dict[str, RpgWorldGenerationReviewDecision]]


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


class RpgWorldGenerationMutationResponse(TypedDict, total=False):
    ok: Required[bool]
    run: Required[RpgWorldGenerationRun]
    worker_started: Required[bool]
    scope: NotRequired[dict[str, Any]]
    retry_of_run_id: NotRequired[str]
    continue_of_run_id: NotRequired[str]
    diagnostic_id: NotRequired[str]
    diagnostic_log: NotRequired[str]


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


class RpgPlaySectionsReferences(TypedDict):
    """What a section may name: the world's people, places, items, creatures, regions, quests and groups, the types of
    shots a seller may sell, the trades there are, and its governments' offices."""

    people: list[RpgPlaySectionsReference]
    places: list[RpgPlaySectionsReference]
    items: list[RpgPlaySectionsReference]
    creatures: list[RpgPlaySectionsReference]
    regions: list[RpgPlaySectionsReference]
    quests: list[RpgPlaySectionsReference]
    shots: list[RpgPlaySectionsReference]
    groups: list[RpgPlaySectionsReference]
    trades: list[RpgPlaySectionsReference]
    offices: list[RpgPlaySectionsReference]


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


class RpgWorldCatalogInstalled(TypedDict, total=False):
    world_id: Required[str]
    version: Required[int]
    bundle_sha256: Required[str]
    adopted: Required[bool]


class RpgWorldCatalogEntry(TypedDict, total=False):
    id: Required[str]
    version: Required[int]
    title: Required[str]
    summary: Required[str]
    genre: Required[str]
    tone: Required[str]
    author: Required[str]
    published_at: Required[str]
    bundle: Required[dict[str, Any]]
    has_cover: Required[bool]
    installed: Required[RpgWorldCatalogInstalled | None]


class RpgWorldCatalogResponse(TypedDict, total=False):
    ok: Required[bool]
    repo: Required[str]
    updated_at: Required[str]
    worlds: Required[list[RpgWorldCatalogEntry]]


class RpgWorldCatalogInstallResponse(TypedDict, total=False):
    ok: Required[bool]
    status: Required[Literal['installed']]
    reused: Required[bool]
    world_id: Required[str]
    version: Required[int]
    bundle_sha256: Required[str]
    adopted: Required[bool]


class RpgSharedWorldStateResponse(TypedDict, total=False):
    ok: Required[bool]
    world_id: Required[str]
    shared: Required[bool]
    bundle_sha256: Required[str]
    source_world_id: Required[str]
    catalog: Required[dict[str, Any]]
    adopted: Required[bool]
    adoption: Required[dict[str, Any]]


class RpgWorldAdoptionResponse(TypedDict, total=False):
    ok: Required[bool]
    status: Required[Literal['adopted']]
    reused: Required[bool]
    world_id: Required[str]
    adoption: Required[dict[str, Any]]
    world_revision: NotRequired[int]
    world_release: NotRequired[int]
    launch_ready: NotRequired[bool]
    openings: NotRequired[list[dict[str, Any]]]


class RpgWorldSharingStatusResponse(TypedDict, total=False):
    ok: Required[bool]
    connected: Required[bool]
    login: Required[str | None]
    device_sign_in: Required[bool]
    catalog_repo: Required[str]
    status: NotRequired[Literal['pending', 'connected']]


class RpgGitHubDeviceSignInResponse(TypedDict, total=False):
    ok: Required[bool]
    flow_id: Required[str]
    user_code: Required[str]
    verification_uri: Required[str]
    interval: Required[int]


class RpgWorldShareResponse(TypedDict, total=False):
    ok: Required[bool]
    status: Required[Literal['submitted']]
    world_id: Required[str]
    catalog_id: Required[str]
    pull_request_url: Required[str]
    bundle_sha256: Required[str]
    bundle_bytes: Required[int]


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


class RpgLoreLink(TypedDict, total=False):
    """A name in a text that opens its entry's lore (EV-12): the entry, and where the name stands in the text."""

    entry_id: Required[str]
    start: Required[int]
    end: Required[int]


class RpgLoreLinkable(TypedDict, total=False):
    """An entry a text may link (EV-12): its family and names. None the hero may not be shown."""

    entry_id: Required[str]
    family: Required[str]
    names: Required[list[str]]


class RpgLoreLinkablesResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    entries: Required[list[RpgLoreLinkable]]


class RpgLoreLearned(TypedDict, total=False):
    known_as: Required[str]
    told: Required[list[str]]
    facts: Required[list[str]]


class RpgLoreEntryLinks(TypedDict, total=False):
    text: Required[str]
    lore: Required[list[RpgLoreLink]]


class RpgLoreMemory(TypedDict, total=False):
    """Something a person remembers of the hero (Q-75), with its day; a promise's standing when it is one."""

    day: Required[int]
    text: Required[str]
    promise: str


class RpgLoreQuestFrom(TypedDict, total=False):
    title: Required[str]
    status: Required[str]


class RpgLoreWithYou(TypedDict, total=False):
    """A person and the hero, as the hero could tell it: how they take the hero (friendly, neutral or wary), whether
    they know the hero's name (Q-128), what they remember of the hero, the trades, their wares and their quests; their
    kin the hero has met, how they and the hero are bound, and whether they grieve (family.md, section 12)."""

    regard: Required[str]
    knows_your_name: Required[bool]
    remembers: Required[list[RpgLoreMemory]]
    dealings: Required[list[str]]
    sells: Required[list[str]]
    quests: Required[list[RpgLoreQuestFrom]]
    told_name: str  # the false name the hero gave them, until they show that they know (stealth-and-intrigue.md, 18)
    kin: list[str]  # their close kin the hero has met, in words (family.md, 12)
    family: str  # how they and the hero are bound: a spouse, a parent, separated
    grieving: bool


class RpgLoreSinceYouMet(TypedDict, total=False):
    """A turn in a person's life the hero knows of (npc-lives.md, section 8): when, in words, and how they know."""

    day: Required[int]
    text: Required[str]
    how: Required[str]


class RpgLoreWhoTheyKnow(TypedDict, total=False):
    """Someone a person knows, as the hero knows it (social-life.md, section 8): their name, how the two know each
    other ("live under one roof", "work together", "fallen out"), and how the hero knows."""

    name: Required[str]
    how: Required[str]
    known: Required[str]


class RpgLoreEntryView(TypedDict, total=False):
    """What a link opens (EV-12): the entry's public lore, what the hero has learned of it, and links onward; for a
    person, also how they and the hero stand (``with_you``) and the turns in their life the hero knows of
    (``since_you_met``)."""

    entry_id: Required[str]
    family: Required[str]
    name: Required[str]
    lore: Required[dict[str, str]]
    learned: Required[RpgLoreLearned]
    links: Required[RpgLoreEntryLinks]
    with_you: RpgLoreWithYou
    since_you_met: list[RpgLoreSinceYouMet]
    who_they_know: list[RpgLoreWhoTheyKnow]


class RpgLoreDraft(TypedDict, total=False):
    """One of the game master's inventions filed for its world's review (EV-0, part 2)."""

    id: Required[int]
    world_id: Required[str]
    campaign_id: Required[str]
    entry_id: Required[str]
    family: Required[str]
    name: Required[str]
    group_key: Required[str]
    entry: Required[dict[str, Any]]
    provenance: Required[dict[str, Any]]
    status: Required[str]
    findings: NotRequired[dict[str, Any] | None]
    canon_id: Required[str]
    linked_to: NotRequired[int | None]
    created_at: Required[str]
    decided_at: NotRequired[str | None]


class RpgLoreDraftGroup(TypedDict, total=False):
    group_key: Required[str]
    drafts: Required[list[RpgLoreDraft]]


class RpgLoreReviewResponse(TypedDict, total=False):
    ok: Required[bool]
    world_id: Required[str]
    groups: NotRequired[list[RpgLoreDraftGroup]]
    draft: NotRequired[RpgLoreDraft]


class RpgLoreEntryResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    entry: Required[RpgLoreEntryView]


class RpgItemDescriptionResponse(TypedDict, total=False):
    """A thing's description written by the model (Q-129): ``description`` when ready, ``pending`` while written."""

    ok: Required[bool]
    session_id: Required[str]
    item_id: Required[str]
    description: Required[str]
    pending: Required[bool]
