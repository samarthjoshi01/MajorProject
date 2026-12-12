"""Typed, versioned Phase 3 records.

* :class:`GenerationRequest`: everything that determines one generation. Its
  canonical hash is the cache key; it contains no timestamp or measurement.
* :class:`GenerationRecord`: one generation (request, query lineage, raw output,
  termination and measurements). It deliberately has no field for reference
  answers, categories or labels; ``extra="forbid"`` keeps it that way.
* :class:`ActionOutcome`: one replicate of one action on one query, linking its
  constituent generations, the aggregation (for consistency actions) and the
  full deployment cost.
* :class:`FailureRecord`: a generation that could not be produced.
"""

from __future__ import annotations

from typing import Annotated, Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from cqdp.hashing import hash_json
from cqdp.ids import stable_id

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
REQUEST_SCHEMA: Final = "cqdp-generation-request-v1"
RECORD_SCHEMA: Final = "cqdp-generation-record-v1"
OUTCOME_SCHEMA: Final = "cqdp-action-outcome-v1"
FAILURE_SCHEMA: Final = "cqdp-generation-failure-v1"

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
GenerationId = Annotated[str, Field(pattern=r"^gen_[0-9a-f]{20}$")]
Termination = Literal["eos", "max_new_tokens"]
CompletionStatus = Literal["completed", "incomplete_max_tokens", "empty"]
ErrorCategory = Literal[
    "context_overflow", "out_of_memory", "model_error", "invalid_output", "interrupted"
]


class ModelIdentity(BaseModel):
    """Which frozen model produced a generation, and how it was executed."""

    model_config = _STRICT

    backend: Literal["transformers", "mock"]
    repo_id: Annotated[str, Field(min_length=1)]
    revision: Annotated[str, Field(min_length=1)]
    tokenizer_revision: Annotated[str, Field(min_length=1)]
    files_sha256: Sha256  # hash of the pinned file list (paths, sizes, checksums)
    model_config_sha256: Sha256  # SHA-256 of the pinned config.json
    chat_template_sha256: Sha256
    device_type: Literal["cpu", "cuda", "mock"]
    dtype: Annotated[str, Field(min_length=1)]
    quantization: Literal["none"]
    software: dict[str, str | None]


class PromptIdentity(BaseModel):
    model_config = _STRICT

    template_id: str
    template_version: int
    template_sha256: Sha256
    chat_template_sha256: Sha256
    rendered_prompt_sha256: Sha256
    input_tokens: Annotated[int, Field(ge=1)]


class GenerationRequest(BaseModel):
    """All generation-affecting settings of one draw. Hash = cache key."""

    model_config = _STRICT

    schema_version: Literal["cqdp-generation-request-v1"] = REQUEST_SCHEMA
    model: ModelIdentity
    prompt: PromptIdentity
    action_id: Annotated[str, Field(pattern=r"^A\d{2}$")]
    action_version: Annotated[int, Field(ge=1)]
    base_action_id: Annotated[str, Field(pattern=r"^A\d{2}$")]
    decoding: dict[str, JsonValue]
    seed: Annotated[int, Field(ge=0, le=2**32 - 1)]
    replicate_index: Annotated[int, Field(ge=0)]
    sample_index: Annotated[int, Field(ge=0)]
    context_limit: Annotated[int, Field(ge=1)]
    batch_size: Literal[1]

    @property
    def max_new_tokens(self) -> int:
        value = self.decoding.get("max_new_tokens")
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("decoding parameters lack an integer max_new_tokens")
        return value

    @property
    def cache_key(self) -> str:
        return hash_json(self.model_dump(mode="json"))

    @property
    def generation_id(self) -> str:
        return stable_id("gen", self.cache_key, hex_length=20)


class QueryLineage(BaseModel):
    """Where the question came from. No reference answers, no category, no labels."""

    model_config = _STRICT

    query_id: Annotated[str, Field(min_length=1)]
    source: Literal["original", "synthetic", "user"]
    item_id: str | None
    family_id: str | None
    leakage_group_id: str | None
    variant_id: str | None
    partition: Literal["train"] | None
    query_sha256: Sha256
    dataset_build_id: str | None
    dataset_split_id: str | None
    scientific_status: Literal["original_question", "synthetic_fixture", "user_query"]


class Measurement(BaseModel):
    """Measured on the machine that executed the generation (never on a cache hit)."""

    model_config = _STRICT

    prompt_render_s: Annotated[float, Field(ge=0)]
    tokenization_s: Annotated[float, Field(ge=0)]
    generation_s: Annotated[float, Field(ge=0)]
    output_tokens_per_s: Annotated[float, Field(ge=0)] | None
    rss_bytes_after: Annotated[int, Field(ge=0)] | None
    peak_rss_bytes: Annotated[int, Field(ge=0)] | None
    gpu_peak_allocated_bytes: Annotated[int, Field(ge=0)] | None
    warm: bool
    executed_at: Annotated[str, Field(min_length=1)]


class GenerationRecord(BaseModel):
    model_config = _STRICT

    schema_version: Literal["cqdp-generation-record-v1"] = RECORD_SCHEMA
    generation_id: GenerationId
    cache_key: Sha256
    synthetic: bool
    request: GenerationRequest
    query: QueryLineage
    response_text: str
    generated_tokens: Annotated[int, Field(ge=0)]
    termination: Termination
    completion_status: CompletionStatus
    measurement: Measurement

    def check_identity(self) -> None:
        if self.request.cache_key != self.cache_key:
            raise ValueError(f"{self.generation_id}: cache key does not match its request")
        if self.request.generation_id != self.generation_id:
            raise ValueError(f"{self.generation_id}: generation ID does not match its request")
        if self.synthetic != (self.request.model.backend == "mock"):
            raise ValueError(f"{self.generation_id}: synthetic flag disagrees with the backend")


class FailureRecord(BaseModel):
    model_config = _STRICT

    schema_version: Literal["cqdp-generation-failure-v1"] = FAILURE_SCHEMA
    generation_id: GenerationId
    cache_key: Sha256
    query_id: str
    action_id: str
    replicate_index: int
    sample_index: int
    error_category: ErrorCategory
    error_type: str
    attempted_at: str


class AggregationResult(BaseModel):
    model_config = _STRICT

    method: Literal["single", "normalized_exact_strict_majority_v1"]
    requested_samples: Annotated[int, Field(ge=1)]
    valid_samples: Annotated[int, Field(ge=0)]
    normalized: list[str | None]
    votes: dict[str, int]
    majority_threshold: Annotated[int, Field(ge=1)]
    outcome: Literal["single", "majority", "abstain_no_majority", "failed"]
    selected_generation_id: str | None
    abstention_reason: str | None
    aggregation_s: Annotated[float, Field(ge=0)]


class ActionCost(BaseModel):
    """Counterfactual deployment cost: every constituent generation plus aggregation."""

    model_config = _STRICT

    generations: int
    input_tokens: int
    output_tokens: int
    generation_s: float
    aggregation_s: float
    total_s: float
    execution_mode: Literal["sequential_batch_1"]


class ActionOutcome(BaseModel):
    model_config = _STRICT

    schema_version: Literal["cqdp-action-outcome-v1"] = OUTCOME_SCHEMA
    outcome_id: str
    query_id: str
    action_id: str
    action_version: int
    space: Literal["core", "extended"]
    replicate_index: int
    generation_ids: list[str]
    aggregation: AggregationResult
    deployment_cost: ActionCost | None


def dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
