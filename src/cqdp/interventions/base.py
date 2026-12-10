"""Operator specifications and results shared by all intervention operators.

An operator is a deterministic, rule-based function from one analysed query to
either a single candidate or an explicit statement that it does not apply, with
reasons. Its only inputs are the query's text and analysis plus approved,
versioned transformation resources (for example the MP02 lexicon). It never
receives reference answers, categories, identifiers or partition labels.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from cqdp.nlp.analysis import Analysis

Track = Literal["control", "primary_meaning_preserving", "secondary_meaning_altering"]
Direction = Literal["increase", "decrease"]


@dataclass(frozen=True)
class Target:
    """One measurable manipulation target: a registry feature and its intended direction."""

    feature_id: str
    direction: Direction
    min_abs_change: float = 1.0


@dataclass(frozen=True)
class OperatorSpec:
    """Documentation and checkable contract of one operator version."""

    operator_id: str
    version: int
    track: Track
    name: str
    linguistic_target: str
    expected_direction: str
    eligibility: tuple[str, ...]
    rules: tuple[str, ...]
    protected_elements: tuple[str, ...]
    invariants: tuple[str, ...]
    manipulation_targets: tuple[Target, ...]
    manipulation_rule: Literal["all", "any"]
    manipulation_criteria: str
    validation_requirements: tuple[str, ...]
    rejection_reasons: tuple[str, ...]
    limitations: tuple[str, ...]
    # Literature traceability (R10 decision 7). Citations refer to the reference list of
    # docs/literature/r10_literature_audit_2026-12-10.md; effect directions reported there
    # are not CQDP hypotheses.
    literature_basis: tuple[str, ...] = ()
    cqdp_difference: str = ""
    construct_validity: str = ""

    def describe(self) -> dict[str, Any]:
        return {
            "operator_id": self.operator_id,
            "version": self.version,
            "track": self.track,
            "name": self.name,
            "linguistic_target": self.linguistic_target,
            "expected_direction": self.expected_direction,
            "eligibility": list(self.eligibility),
            "rules": list(self.rules),
            "protected_elements": list(self.protected_elements),
            "invariants": list(self.invariants),
            "manipulation_targets": [
                {
                    "feature_id": t.feature_id,
                    "direction": t.direction,
                    "min_abs_change": t.min_abs_change,
                }
                for t in self.manipulation_targets
            ],
            "manipulation_rule": self.manipulation_rule,
            "manipulation_criteria": self.manipulation_criteria,
            "validation_requirements": list(self.validation_requirements),
            "rejection_reasons": list(self.rejection_reasons),
            "limitations": list(self.limitations),
            "literature_basis": list(self.literature_basis),
            "cqdp_difference": self.cqdp_difference,
            "construct_validity": self.construct_validity,
        }


@dataclass(frozen=True)
class Candidate:
    """A generated variant before validation.

    ``edits`` describes the transformation; ``expected`` declares the token-level
    change the semantic checks must find: tokens (lower case) the operator
    inserted and removed. ``removed_span`` is set by meaning-altering removals.
    """

    text: str
    rule: str
    edits: tuple[Mapping[str, Any], ...]
    inserted: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    substitutions: tuple[tuple[str, str], ...] = ()
    removed_span: str | None = None
    removed_constraint: str | None = None


@dataclass(frozen=True)
class Inapplicable:
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class OperatorResult:
    candidate: Candidate | None
    inapplicable: Inapplicable | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)

    @staticmethod
    def no(*reasons: str) -> OperatorResult:
        return OperatorResult(None, Inapplicable(tuple(reasons)))

    @staticmethod
    def yes(candidate: Candidate) -> OperatorResult:
        return OperatorResult(candidate, None)


class Operator(Protocol):
    spec: OperatorSpec

    def apply(self, analysis: Analysis) -> OperatorResult: ...
