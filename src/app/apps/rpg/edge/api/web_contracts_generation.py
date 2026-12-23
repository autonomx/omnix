"""What the RPG web client reads of a world being generated: its run, its topics' reviews and its repairs."""
from __future__ import annotations

from typing import Any, Literal

from typing_extensions import NotRequired, Required, TypedDict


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


class RpgWorldGenerationMutationResponse(TypedDict, total=False):
    ok: Required[bool]
    run: Required[RpgWorldGenerationRun]
    worker_started: Required[bool]
    scope: NotRequired[dict[str, Any]]
    retry_of_run_id: NotRequired[str]
    continue_of_run_id: NotRequired[str]
    diagnostic_id: NotRequired[str]
    diagnostic_log: NotRequired[str]
