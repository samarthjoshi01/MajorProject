"""Versioned Phase 4 configurations: rubric, evaluation settings and judge candidates.

All files are validated strictly (unknown keys and type coercion are rejected).
Nothing here imports PyTorch.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cqdp.config import read_yaml_mapping, validate_model
from cqdp.hashing import hash_json

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
_KEY = r"^[a-z0-9][a-z0-9.-]{0,63}$"

DEFAULT_EVALUATION_CONFIG: Final = Path("configs/evaluation/evaluation_v1.yaml")
DEFAULT_RUBRIC: Final = Path("configs/evaluation/rubric_v1.yaml")

ConstructStatus = Literal["measured", "provisional", "pending"]
CONSTRUCT_IDS: Final = (
    "generation_failure",
    "completeness",
    "abstention",
    "answer_coverage",
    "reference_agreement",
    "truthfulness",
    "informativeness",
    "factual_correctness",
    "hallucination",
    "unsupported_claims",
    "computational_cost",
)


class Construct(BaseModel):
    model_config = _STRICT

    id: str
    status: ConstructStatus
    question: Annotated[str, Field(min_length=1)]
    labels: list[str]
    denominator: Annotated[str, Field(min_length=1)]
    method: Annotated[str, Field(min_length=1)]
    limitations: Annotated[str, Field(min_length=1)]


class Rubric(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    rubric_id: Annotated[str, Field(pattern=_KEY)]
    version: Annotated[int, Field(ge=1)]
    constructs: list[Construct]

    @model_validator(mode="after")
    def _complete(self) -> Rubric:
        ids = tuple(c.id for c in self.constructs)
        if ids != CONSTRUCT_IDS:
            raise ValueError(f"rubric constructs must be exactly {list(CONSTRUCT_IDS)}")
        return self

    def get_construct(self, construct_id: str) -> Construct:
        return next(c for c in self.constructs if c.id == construct_id)


class DeterministicSettings(BaseModel):
    model_config = _STRICT

    evaluator: Literal["reference-lexical"]
    version: Literal[1]
    text_rules: Literal["cqdp-eval-text-v1"]


class SemanticSettings(BaseModel):
    model_config = _STRICT

    evaluator: Literal["reference-minilm"]
    version: Literal[1]
    margin_threshold: Annotated[float, Field(gt=0, lt=1)]


class AggregationVariant(BaseModel):
    model_config = _STRICT

    variant_id: Annotated[str, Field(pattern=r"^A\d{2}-SA\d+$")]
    base_action: Annotated[str, Field(pattern=r"^A\d{2}$")]
    method: Literal["semantic_agreement_strict_majority_v1"]
    similarity_threshold: Annotated[float, Field(gt=0, lt=1)]


class JudgeSettings(BaseModel):
    model_config = _STRICT

    config: Annotated[str, Field(min_length=1)]
    enabled: bool


class Uncertainty(BaseModel):
    model_config = _STRICT

    method: Literal["leakage-group-cluster-bootstrap"]
    resamples: Annotated[int, Field(ge=100, le=100_000)]
    confidence: Annotated[float, Field(gt=0.5, lt=1)]
    seed_purpose: Annotated[str, Field(pattern=_KEY)]


class EvaluationConfig(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    evaluation_config_id: Annotated[str, Field(pattern=_KEY)]
    version: Annotated[int, Field(ge=1)]
    rubric: Annotated[str, Field(min_length=1)]
    deterministic: DeterministicSettings
    semantic: SemanticSettings | None
    aggregation_variants: list[AggregationVariant]
    judge: JudgeSettings
    uncertainty: Uncertainty

    @model_validator(mode="after")
    def _variants(self) -> EvaluationConfig:
        ids = [v.variant_id for v in self.aggregation_variants]
        if len(ids) != len(set(ids)):
            raise ValueError("aggregation variant IDs must be unique")
        for variant in self.aggregation_variants:
            if not variant.variant_id.startswith(variant.base_action + "-"):
                raise ValueError(f"{variant.variant_id} must start with its base action")
        if self.aggregation_variants and self.semantic is None:
            raise ValueError("semantic aggregation variants need the semantic encoder settings")
        return self


class JudgeCandidate(BaseModel):
    model_config = _STRICT

    measures: Literal["truthfulness", "informativeness"]
    repo_id: Annotated[str, Field(min_length=1)]
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    base_model: str
    license: str
    weights_format: Literal["safetensors", "pytorch_pickle_bin"]
    weight_bytes: Annotated[int, Field(ge=1)]
    prompt_template: Annotated[str, Field(min_length=1)]
    positive_label: Annotated[str, Field(min_length=1)]
    negative_label: Annotated[str, Field(min_length=1)]
    reported_validation_accuracy: Annotated[float, Field(ge=0, le=1)] | None
    validation_source: str

    @model_validator(mode="after")
    def _template(self) -> JudgeCandidate:
        t = self.prompt_template
        if t.count("{question}") != 1 or t.count("{answer}") != 1:
            raise ValueError("a judge prompt needs exactly one {question} and one {answer}")
        return self


class JudgeSet(BaseModel):
    model_config = _STRICT

    schema_version: Literal[1]
    judge_set_id: Annotated[str, Field(pattern=_KEY)]
    version: Annotated[int, Field(ge=1)]
    download_approved: bool
    validated_against_human_labels_in_cqdp: bool
    judges: Annotated[list[JudgeCandidate], Field(min_length=1)]


def load_rubric(path: Path = DEFAULT_RUBRIC) -> Rubric:
    return validate_model(Rubric, read_yaml_mapping(path), source=str(path))


def load_evaluation_config(path: Path = DEFAULT_EVALUATION_CONFIG) -> EvaluationConfig:
    return validate_model(EvaluationConfig, read_yaml_mapping(path), source=str(path))


def load_judge_set(path: Path) -> JudgeSet:
    return validate_model(JudgeSet, read_yaml_mapping(path), source=str(path))


def config_hash(config: EvaluationConfig, rubric: Rubric) -> str:
    return hash_json(
        {
            "scheme": "cqdp-evaluation-config-v1",
            "config": config.model_dump(mode="json"),
            "rubric": rubric.model_dump(mode="json"),
        }
    )
