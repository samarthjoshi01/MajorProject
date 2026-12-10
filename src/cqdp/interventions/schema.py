"""Typed, versioned intervention records (``cqdp-intervention-record-v1``).

One record per (item, operator): either a generated candidate or an explicit
statement that the operator does not apply, with reasons. Lineage fields come
from the source item; the record never carries reference answers, which stay
in the dataset build and are read only by the separate leakage audit and the
reference-assisted adjudication sheet.

Validation states (in order of the workflow): ``inapplicable``; ``generated``
(semantic checks passed, manipulation and leakage checks not yet run);
``automated_checks_passed`` / ``automated_checks_failed``;
``pending_human_review`` (sampled for audit); ``human_validated`` /
``human_rejected``. The last two can only be set from imported human
annotations, identified by ``human_decision_source``.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

RECORD_SCHEMA = "cqdp-intervention-record-v1"
ValidationState = Literal[
    "inapplicable",
    "generated",
    "automated_checks_passed",
    "automated_checks_failed",
    "pending_human_review",
    "human_validated",
    "human_rejected",
]
HUMAN_STATES = frozenset({"human_validated", "human_rejected"})
_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)


RecordId = Annotated[str, Field(pattern=r"^ivr_[0-9a-f]{16}$")]
VariantId = Annotated[str, Field(pattern=r"^var_[0-9a-f]{16}$")]
ItemId = Annotated[str, Field(pattern=r"^item_[0-9a-f]{16}$")]
FamilyId = Annotated[str, Field(pattern=r"^fam_[0-9a-f]{16}$")]
GroupId = Annotated[str, Field(pattern=r"^grp_[0-9a-f]{16}$")]
BuildId = Annotated[str, Field(pattern=r"^build_[0-9a-f]{16}$")]
SplitId = Annotated[str, Field(pattern=r"^split_[0-9a-f]{16}$")]
ImportId = Annotated[str, Field(pattern=r"^aimp_[0-9a-f]{16}$")]


class VariantRecord(BaseModel):
    model_config = _STRICT

    schema_version: Literal["cqdp-intervention-record-v1"]
    # Identity and lineage
    record_id: RecordId
    variant_id: VariantId | None
    item_id: ItemId
    family_id: FamilyId
    leakage_group_id: GroupId
    partition: Literal["train", "calibration", "test"]
    source_build_id: BuildId
    source_split_id: SplitId
    operator_id: Literal["ORIGINAL", "MP01", "MP02", "MP03", "MP04", "MA01", "MA02"]
    operator_version: Annotated[int, Field(ge=1)]
    variant_index: Annotated[int, Field(ge=0)]
    track: Literal["control", "primary_meaning_preserving", "secondary_meaning_altering"]
    # Query content
    original_question: Annotated[str, Field(min_length=1)]
    original_question_preprocessed: Annotated[str, Field(min_length=1)]
    transformed_question: Annotated[str, Field(min_length=1)] | None
    transformed_question_normalized: Annotated[str, Field(min_length=1)] | None
    transformation: dict[str, JsonValue]
    # Validation
    eligibility_status: Literal["eligible", "inapplicable"]
    inapplicability_reasons: list[str]
    intended_feature_targets: list[dict[str, JsonValue]]
    expected_direction: str
    semantic_relation: Literal["identity", "equivalence_hypothesized", "meaning_altered_by_design"]
    reference_inheritance: Literal["identity", "pending_human_validation", "not_inherited"]
    automated_checks: list[dict[str, JsonValue]]
    automated_check_status: Literal["passed", "failed", "not_run"]
    manipulation_check_status: str
    leakage_finding: str
    rejection_reasons: list[str]
    validation_state: ValidationState
    audit_status: Literal["not_sampled", "sampled_pending", "annotated"]
    human_decision_source: ImportId | None = None
    # Reproducibility
    operator_config_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    seed: int | None
    analyzer_id: str
    checks_version: str

    @model_validator(mode="after")
    def _consistent(self) -> VariantRecord:
        generated = self.transformed_question is not None
        if generated != (self.variant_id is not None):
            raise ValueError("a variant ID exists exactly when a candidate was generated")
        if (self.eligibility_status == "inapplicable") == generated:
            raise ValueError("inapplicable records have no candidate; eligible ones have one")
        if self.eligibility_status == "inapplicable" and not self.inapplicability_reasons:
            raise ValueError("an inapplicable record needs at least one reason")
        if self.validation_state in HUMAN_STATES and self.human_decision_source is None:
            raise ValueError("human validation states require imported human annotations")
        if self.track == "secondary_meaning_altering" and (
            self.semantic_relation != "meaning_altered_by_design"
            or self.reference_inheritance != "not_inherited"
        ):
            raise ValueError("meaning-altering variants never inherit equivalence or references")
        if self.track == "primary_meaning_preserving" and self.semantic_relation != (
            "equivalence_hypothesized"
        ):
            raise ValueError("meaning-preserving variants carry a hypothesis, not a verdict")
        return self
