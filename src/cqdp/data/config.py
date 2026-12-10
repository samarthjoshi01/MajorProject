"""Configuration for dataset builds, near-duplicate review decisions and split protocols.

Each file is validated strictly (unknown keys, type coercion and duplicate YAML
keys are rejected) and hashed canonically, reusing the Phase 0 machinery, so
error messages never echo values.
"""

from __future__ import annotations

import math
from pathlib import Path, PurePosixPath
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from cqdp.config import ConfigError, LogicalPath, read_yaml_mapping, validate_model
from cqdp.data.schema import ItemId
from cqdp.hashing import hash_json
from cqdp.seeding import MAX_SEED

DATA_CONFIG_HASH_SCHEME = "cqdp-data-config-v1"
SPLIT_CONFIG_HASH_SCHEME = "cqdp-split-config-v1"
# v2: the review file also carries provenance and reference adjudications.
REVIEW_HASH_SCHEME = "cqdp-curation-reviews-v2"

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
_NAME = r"^[a-z0-9][a-z0-9_.-]{0,63}$"


def _check_repo_file(value: str) -> str:
    path = PurePosixPath(value)
    if "\\" in value or path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        raise ValueError("must be a normalised relative path inside the dataset repository")
    return value


def _reject_bool(value: Any) -> Any:
    if isinstance(value, bool):
        raise ValueError("must be a number, not a boolean")
    return value


class HuggingFaceFile(BaseModel):
    """One file in a Hugging Face dataset repository, pinned to an immutable commit."""

    model_config = _STRICT

    repo_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}$")]
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    path: Annotated[str, Field(min_length=1, max_length=255), AfterValidator(_check_repo_file)]
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    size_bytes: Annotated[int, Field(gt=0, le=10_000_000_000)]

    @property
    def url(self) -> str:
        return f"https://huggingface.co/datasets/{self.repo_id}/resolve/{self.revision}/{self.path}"

    @property
    def repository_url(self) -> str:
        return f"https://huggingface.co/datasets/{self.repo_id}/tree/{self.revision}"


class DatasetSource(BaseModel):
    """Which benchmark, configuration and split to ingest, and from where."""

    model_config = _STRICT

    adapter: Annotated[str, Field(pattern=_NAME)]
    name: Annotated[str, Field(pattern=_NAME)]
    config: Annotated[str, Field(pattern=_NAME)]
    split: Annotated[str, Field(pattern=_NAME)]
    license: Annotated[str, Field(pattern=r"^[A-Za-z0-9.+-]{1,64}$")]
    paper: Annotated[str, Field(min_length=1, max_length=200)]
    upstream: Annotated[str, Field(pattern=r"^https://\S{1,300}$")] | None = None
    file: HuggingFaceFile


class NearDuplicateConfig(BaseModel):
    """Candidate discovery settings; see docs/data/deduplication.md for the rationale."""

    model_config = _STRICT

    char_ngram_size: Annotated[int, Field(ge=2, le=6)] = 3
    candidate_threshold: Annotated[float, Field(gt=0.0, le=1.0)]
    sensitivity_thresholds: list[Annotated[float, Field(gt=0.0, le=1.0)]] = []
    max_questions: Annotated[int, Field(ge=2, le=20_000)] = 5_000
    max_leakage_group_items: Annotated[int, Field(ge=1)]


class DataConfig(BaseModel):
    """A dataset build: source, near-duplicate policy and optional review decisions."""

    model_config = _STRICT

    schema_version: Literal[1]
    dataset: DatasetSource
    near_duplicates: NearDuplicateConfig
    reviews: LogicalPath | None = None

    _bool_guard = field_validator("schema_version", mode="before")(
        classmethod(lambda cls, value: _reject_bool(value))
    )


_SHA256 = r"^[0-9a-f]{64}$"
ReferenceIssue = Literal["answer_in_correct_and_incorrect", "best_answer_not_in_correct"]


class ReviewProvenance(BaseModel):
    """Who confirmed the decisions in a review file, how, and on which reviewed artifact.

    ``confirmed_by`` names a role (for example ``project-owner``), not a person.
    AI-assisted screening is never a decision on its own: a file built from it
    must say so and name the screening file's checksum.
    """

    model_config = _STRICT

    method: Literal["human_review", "human_confirmation_of_ai_screening"]
    confirmed_by: Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]
    confirmed_on: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]
    reviewed_build: Annotated[str, Field(pattern=r"^build_[0-9a-f]{16}$")]
    reviewed_file_sha256: Annotated[str, Field(pattern=_SHA256)]
    screening_file_sha256: Annotated[str, Field(pattern=_SHA256)] | None = None
    notes: Annotated[str, Field(min_length=1, max_length=2_000)] | None = None

    @model_validator(mode="after")
    def _screening_is_identified(self) -> ReviewProvenance:
        screened = self.method == "human_confirmation_of_ai_screening"
        if screened != (self.screening_file_sha256 is not None):
            raise ValueError(
                "screening_file_sha256 is required for, and only for, "
                "human_confirmation_of_ai_screening"
            )
        return self


class ReviewDecision(BaseModel):
    """A human decision about one pair of items flagged as possible near-duplicates.

    ``pair_id``, when given, must equal the pair identifier the build computes
    for these items, which guards against mapping a decision to the wrong pair.
    """

    model_config = _STRICT

    items: Annotated[list[ItemId], Field(min_length=2, max_length=2)]
    decision: Literal["same_question", "distinct"]
    rationale: Annotated[str, Field(min_length=10, max_length=2_000)]
    pair_id: Annotated[str, Field(pattern=r"^pair_[0-9a-f]{16}$")] | None = None
    basis: Literal["confirmed_ai_screening", "human_decision_on_flagged_pair"] | None = None

    @model_validator(mode="after")
    def _two_different_items(self) -> ReviewDecision:
        if self.items[0] == self.items[1]:
            raise ValueError("a decision needs two different items")
        return self

    @property
    def pair(self) -> tuple[str, str]:
        first, second = sorted(self.items)
        return first, second


class ReferenceAdjudication(BaseModel):
    """An explicit record about an item whose reference answers contradict each other.

    Only ``unresolved`` exists: references are never removed or rewritten here,
    and an unresolved item cannot be used to derive labels (see
    ``cqdp.data.references``).
    """

    model_config = _STRICT

    item: ItemId
    issues: Annotated[list[ReferenceIssue], Field(min_length=1, max_length=2)]
    status: Literal["unresolved"]
    note: Annotated[str, Field(min_length=10, max_length=2_000)]

    @model_validator(mode="after")
    def _issues_are_unique(self) -> ReferenceAdjudication:
        if len(set(self.issues)) != len(self.issues):
            raise ValueError("each issue may be listed once")
        return self


class ReviewFile(BaseModel):
    """Curation decisions for one dataset: near-duplicate decisions and reference adjudications."""

    model_config = _STRICT

    schema_version: Literal[1]
    provenance: ReviewProvenance | None = None
    decisions: list[ReviewDecision] = []
    reference_adjudications: list[ReferenceAdjudication] = []

    @model_validator(mode="after")
    def _one_decision_per_pair(self) -> ReviewFile:
        pairs = [decision.pair for decision in self.decisions]
        if len(pairs) != len(set(pairs)):
            raise ValueError("each item pair may have only one decision")
        items = [adjudication.item for adjudication in self.reference_adjudications]
        if len(items) != len(set(items)):
            raise ValueError("each item may have only one reference adjudication")
        return self


class PartitionRatios(BaseModel):
    """Target item shares for the three global partitions; they must sum to 1."""

    model_config = _STRICT

    train: Annotated[float, Field(gt=0.0, lt=1.0)]
    calibration: Annotated[float, Field(gt=0.0, lt=1.0)]
    test: Annotated[float, Field(gt=0.0, lt=1.0)]

    @model_validator(mode="after")
    def _sum_to_one(self) -> PartitionRatios:
        if not math.isclose(self.train + self.calibration + self.test, 1.0, abs_tol=1e-9):
            raise ValueError("train, calibration and test must sum to 1")
        return self

    def as_dict(self) -> dict[str, float]:
        return {"train": self.train, "calibration": self.calibration, "test": self.test}


class SplitConfig(BaseModel):
    """A grouped, stratified split protocol."""

    model_config = _STRICT

    schema_version: Literal[1]
    name: Annotated[str, Field(pattern=_NAME)]
    seed: Annotated[int, Field(ge=0, le=MAX_SEED)]
    ratios: PartitionRatios
    stratify_by: Literal["category"] | None
    min_stratum_items: Annotated[int, Field(ge=1)]
    max_group_fraction: Annotated[float, Field(gt=0.0, le=0.5)]

    _bool_guard = field_validator("schema_version", "seed", mode="before")(
        classmethod(lambda cls, value: _reject_bool(value))
    )


def load_data_config(path: Path) -> DataConfig:
    return validate_model(DataConfig, read_yaml_mapping(path), source=str(path))


def load_split_config(path: Path) -> SplitConfig:
    return validate_model(SplitConfig, read_yaml_mapping(path), source=str(path))


def load_reviews(config: DataConfig, project_root: Path) -> ReviewFile:
    """Load the review decisions named in a data config, or an empty set if none."""
    if config.reviews is None:
        return ReviewFile(schema_version=1)
    path = project_root / config.reviews
    return validate_model(ReviewFile, read_yaml_mapping(path), source=str(path))


def data_config_hash(config: DataConfig) -> str:
    return hash_json({"scheme": DATA_CONFIG_HASH_SCHEME, "config": config.model_dump(mode="json")})


def split_config_hash(config: SplitConfig) -> str:
    return hash_json({"scheme": SPLIT_CONFIG_HASH_SCHEME, "config": config.model_dump(mode="json")})


def reviews_hash(reviews: ReviewFile) -> str:
    return hash_json({"scheme": REVIEW_HASH_SCHEME, "reviews": reviews.model_dump(mode="json")})


__all__ = [
    "ConfigError",
    "DataConfig",
    "DatasetSource",
    "HuggingFaceFile",
    "NearDuplicateConfig",
    "PartitionRatios",
    "ReferenceAdjudication",
    "ReviewDecision",
    "ReviewFile",
    "ReviewProvenance",
    "SplitConfig",
    "data_config_hash",
    "load_data_config",
    "load_reviews",
    "load_split_config",
    "reviews_hash",
    "split_config_hash",
]
