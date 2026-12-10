"""Manipulation checks: did the intended feature move, and what else moved?

``delta_j = feature_j(transformed) - feature_j(original)`` for every numeric or
boolean registry feature (booleans as 0/1). A target passes only if it moved in
the intended direction by at least its minimum change on the re-analysed
candidate; nothing is assumed from the fact that a template was applied.
Categorical features are reported as changed or unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from cqdp.features.extract import QueryFeatures
from cqdp.features.registry import REGISTRY
from cqdp.interventions.base import OperatorSpec, Target

MANIPULATION_VERSION = "cqdp-manipulation-checks-v1"
Status = Literal[
    "passed",
    "failed_no_change",
    "failed_wrong_direction",
    "failed_insufficient_change",
    "unavailable",
    "not_applicable",
]


@dataclass(frozen=True)
class TargetOutcome:
    feature_id: str
    direction: str
    original: float | None
    candidate: float | None
    delta: float | None
    met: bool | None

    def as_dict(self) -> dict[str, object]:
        return {
            "feature_id": self.feature_id,
            "direction": self.direction,
            "original": self.original,
            "candidate": self.candidate,
            "delta": self.delta,
            "met": self.met,
        }


@dataclass(frozen=True)
class ManipulationResult:
    status: Status
    targets: tuple[TargetOutcome, ...]
    deltas: dict[str, float | None]
    categorical_changes: dict[str, bool | None]


def _numeric(value: object) -> float | None:
    if value is None or isinstance(value, str):
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, int | float):
        return float(value)
    return None


def feature_deltas(
    original: QueryFeatures, candidate: QueryFeatures
) -> tuple[dict[str, float | None], dict[str, bool | None]]:
    deltas: dict[str, float | None] = {}
    changes: dict[str, bool | None] = {}
    for spec in REGISTRY:
        before = original.values[spec.feature_id]
        after = candidate.values[spec.feature_id]
        if spec.dtype == "category":
            changes[spec.feature_id] = None if before is None or after is None else before != after
            continue
        a, b = _numeric(before), _numeric(after)
        deltas[spec.feature_id] = None if a is None or b is None else b - a
    return deltas, changes


def _target(t: Target, original: QueryFeatures, candidate: QueryFeatures) -> TargetOutcome:
    before = _numeric(original.values[t.feature_id])
    after = _numeric(candidate.values[t.feature_id])
    if before is None or after is None:
        return TargetOutcome(t.feature_id, t.direction, before, after, None, None)
    delta = after - before
    signed = delta if t.direction == "increase" else -delta
    met = signed > 0 and signed >= t.min_abs_change
    return TargetOutcome(t.feature_id, t.direction, before, after, delta, met)


def check_manipulation(
    spec: OperatorSpec, original: QueryFeatures, candidate: QueryFeatures
) -> ManipulationResult:
    deltas, changes = feature_deltas(original, candidate)
    if not spec.manipulation_targets:
        return ManipulationResult("not_applicable", (), deltas, changes)
    outcomes = tuple(_target(t, original, candidate) for t in spec.manipulation_targets)
    if any(o.met is None for o in outcomes) and not any(o.met for o in outcomes):
        status: Status = "unavailable"
    else:
        met = [bool(o.met) for o in outcomes if o.met is not None]
        passed = all(met) if spec.manipulation_rule == "all" else any(met)
        if spec.manipulation_rule == "all" and any(o.met is None for o in outcomes):
            passed = False
        if passed:
            status = "passed"
        elif all(o.delta == 0 for o in outcomes if o.delta is not None):
            status = "failed_no_change"
        elif any(
            o.delta is not None and (o.delta < 0 if o.direction == "increase" else o.delta > 0)
            for o in outcomes
        ):
            status = "failed_wrong_direction"
        else:
            status = "failed_insufficient_change"
    return ManipulationResult(status, outcomes, deltas, changes)
