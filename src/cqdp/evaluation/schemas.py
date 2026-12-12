"""Typed, immutable Phase 4 evaluation records.

An :class:`EvaluationRecord` evaluates one *subject*: an action outcome of a
finalised Phase 3 run, or an experimental re-aggregation of one (O25). It holds
identifiers, the reference identity, per-construct labels with their source and
status, supporting metrics and exclusion reasons. It holds no question, answer
or reference text, so it can never feed text into a later policy, and it is
stored apart from the run, which is never modified.

Label sources are kept apart: ``measured`` (computed from run artifacts),
``rule`` (deterministic text rules), ``similarity`` (frozen-encoder signals),
``combined_automatic`` (rule plus similarity), ``judge`` and ``human``. A
construct without a validated method carries ``status="pending"`` and a null
value.
"""

from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
RECORD_SCHEMA: Final = "cqdp-evaluation-record-v1"
VARIANT_SCHEMA: Final = "cqdp-aggregation-variant-outcome-v1"

LabelSource = Literal[
    "measured", "rule", "similarity", "combined_automatic", "judge", "human", "none"
]
LabelStatus = Literal["measured", "provisional", "pending", "excluded", "not_applicable"]
GenerationStatus = Literal["answered", "failed", "action_abstained"]
Completeness = Literal["complete", "truncated_max_tokens", "empty", "not_applicable"]
MetricValue = float | int | bool | str | None


class Label(BaseModel):
    model_config = _STRICT

    value: str | None
    source: LabelSource
    status: LabelStatus
    reason: str | None = None


class EvaluatorRef(BaseModel):
    model_config = _STRICT

    name: str
    version: int
    detail: dict[str, str]


class SubjectRef(BaseModel):
    model_config = _STRICT

    kind: Literal["action_outcome", "aggregation_variant"]
    outcome_id: str
    base_outcome_id: str | None
    run_id: str
    action_id: Annotated[str, Field(pattern=r"^A\d{2}$")]
    action_key: str  # A01..A10, or a variant such as A09-SA1
    action_version: int
    space: Literal["core", "extended"]
    aggregation_method: str
    replicate_index: int
    generation_ids: list[str]
    selected_generation_id: str | None


class QueryRef(BaseModel):
    model_config = _STRICT

    query_id: str
    item_id: str | None
    family_id: str | None
    leakage_group_id: str | None
    variant_id: str | None
    partition: Literal["train"] | None
    source: Literal["original", "synthetic", "user"]


class ReferenceRef(BaseModel):
    model_config = _STRICT

    dataset_build: str
    dataset_split: str
    item_id: str
    references_sha256: str
    status: Literal["resolved", "unresolved_conflict", "not_available"]


class CostRef(BaseModel):
    """Deployment cost of the subject. For a variant, aggregation time is measured
    separately (see the evaluation manifest) and is ``None`` here."""

    model_config = _STRICT

    generations: int
    input_tokens: int
    output_tokens: int
    generation_s: float
    aggregation_s: float | None


class EvaluationRecord(BaseModel):
    model_config = _STRICT

    schema_version: Literal["cqdp-evaluation-record-v1"] = RECORD_SCHEMA
    evaluation_record_id: Annotated[str, Field(pattern=r"^evr_[0-9a-f]{16}$")]
    evaluation_id: Annotated[str, Field(pattern=r"^eva_[0-9a-f]{16}$")]
    synthetic: bool
    subject: SubjectRef
    query: QueryRef
    reference: ReferenceRef | None
    evaluators: list[EvaluatorRef]
    config_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    generation_status: GenerationStatus
    completeness: Completeness
    labels: dict[str, Label]
    metrics: dict[str, MetricValue]
    cost: CostRef | None
    evaluation_status: Literal["evaluated", "evaluated_with_exclusions"]
    exclusions: list[str]
    unresolved: bool


class VariantOutcome(BaseModel):
    """One experimental re-aggregation (O25) of an existing consistency outcome.

    The constituent generations are the base outcome's, unchanged; only the
    aggregation differs. No reference, label or evaluation result is used.
    """

    model_config = _STRICT

    schema_version: Literal["cqdp-aggregation-variant-outcome-v1"] = VARIANT_SCHEMA
    outcome_id: str
    base_outcome_id: str
    variant_id: str
    method: Literal["semantic_agreement_strict_majority_v1"]
    similarity_threshold: float
    requested_samples: int
    valid_samples: int
    majority_threshold: int
    pairwise_similarity: list[list[float | None]]
    pairwise_agree: list[list[bool | None]]
    pairwise_exact: list[list[bool | None]]
    pairwise_safeguard: list[list[str | None]]
    blocked_pairs: dict[str, int]
    winning_group: list[int] | None
    outcome: Literal["majority", "abstain_no_majority", "abstain_ambiguous", "failed"]
    selected_generation_id: str | None
    abstention_reason: str | None
