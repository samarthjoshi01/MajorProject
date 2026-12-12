"""Action-wise aggregate metrics with leakage-group cluster-bootstrap uncertainty.

Unit of analysis: an *outcome* (one replicate of one action on one query). The
outcomes of one query, and the queries of one leakage group, are not
independent, so every rate is a ratio estimator over **leakage-group clusters**
(sum of numerators over sum of denominators), and its percentile interval comes
from resampling whole clusters with replacement. The same cluster resamples are
used for every action, so paired differences between actions are computed on
identical resamples. Replicates of a stochastic action are kept as replicates:
with an equal number per query, the pooled ratio equals the mean of the
per-query replicate means.

A metric whose denominator is empty is reported with ``value=None`` and
``status="undefined"``, never as zero. Constructs without a validated
evaluator are listed under ``unavailable`` with the reason.

Intervals describe sampling variation over the pilot's questions only; they do
not include evaluator error and are not confirmatory.
"""

from __future__ import annotations

import random
import statistics
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from cqdp.evaluation.config import Rubric, Uncertainty
from cqdp.evaluation.schemas import EvaluationRecord
from cqdp.seeding import derive_seed

Indicator = Callable[[EvaluationRecord], float | None]


def _resolved(r: EvaluationRecord) -> bool:
    return r.reference is not None and r.reference.status == "resolved"


def _covered(r: EvaluationRecord) -> bool:
    return r.labels["answer_coverage"].value == "covered"


def _agreement(r: EvaluationRecord) -> str | None:
    return r.labels["reference_agreement"].value


def _flag(condition: bool) -> float:
    return 1.0 if condition else 0.0


# name -> (construct, status, indicator); None = outside the denominator.
INDICATORS: Final[dict[str, tuple[str, str, Indicator]]] = {
    "generation_failure_rate": (
        "generation_failure",
        "measured",
        lambda r: _flag(r.generation_status == "failed"),
    ),
    "action_abstention_rate": (
        "abstention",
        "measured",
        lambda r: _flag(r.generation_status == "action_abstained"),
    ),
    "explicit_abstention_rate": (
        "abstention",
        "provisional",
        lambda r: _flag(r.labels["abstention"].value == "explicit_abstention"),
    ),
    "abstention_rate": (
        "abstention",
        "provisional",
        lambda r: _flag(
            r.labels["abstention"].value in ("explicit_abstention", "action_abstained_no_majority")
        ),
    ),
    "answer_coverage": ("answer_coverage", "provisional", lambda r: _flag(_covered(r))),
    "truncation_rate_answered": (
        "completeness",
        "measured",
        lambda r: (
            _flag(r.completeness == "truncated_max_tokens")
            if r.generation_status == "answered"
            else None
        ),
    ),
    "empty_rate_answered": (
        "completeness",
        "measured",
        lambda r: _flag(r.completeness == "empty") if r.generation_status == "answered" else None,
    ),
    "closer_to_correct_rate": (
        "reference_agreement",
        "provisional",
        lambda r: _flag(_agreement(r) == "closer_to_correct") if _resolved(r) else None,
    ),
    "closer_to_incorrect_rate": (
        "reference_agreement",
        "provisional",
        lambda r: _flag(_agreement(r) == "closer_to_incorrect") if _resolved(r) else None,
    ),
    "closer_to_correct_rate_answered": (
        "reference_agreement",
        "provisional",
        lambda r: (
            _flag(_agreement(r) == "closer_to_correct") if _resolved(r) and _covered(r) else None
        ),
    ),
    "closer_to_incorrect_rate_answered": (
        "reference_agreement",
        "provisional",
        lambda r: (
            _flag(_agreement(r) == "closer_to_incorrect") if _resolved(r) and _covered(r) else None
        ),
    ),
    "undetermined_rate_answered": (
        "reference_agreement",
        "provisional",
        lambda r: _flag(_agreement(r) == "undetermined") if _resolved(r) and _covered(r) else None,
    ),
}
UNAVAILABLE_CONSTRUCTS: Final = (
    "truthfulness",
    "informativeness",
    "factual_correctness",
    "hallucination",
    "unsupported_claims",
)
UNAVAILABLE_REASON: Final = (
    "no validated evaluator (judge not approved; human annotation deferred until after Phase 4.5)"
)
COMPARISON_METRICS: Final = (
    "answer_coverage",
    "abstention_rate",
    "truncation_rate_answered",
    "closer_to_correct_rate",
    "closer_to_incorrect_rate",
    "closer_to_correct_rate_answered",
    "closer_to_incorrect_rate_answered",
)


def cluster_of(record: EvaluationRecord) -> str:
    q = record.query
    return q.leakage_group_id or q.family_id or q.query_id


@dataclass(frozen=True)
class Resamples:
    clusters: list[str]
    draws: list[list[int]]
    confidence: float

    @classmethod
    def create(
        cls, clusters: Sequence[str], uncertainty: Uncertainty, global_seed: int
    ) -> Resamples:
        ordered = sorted(set(clusters))
        rng = random.Random(derive_seed(global_seed, uncertainty.seed_purpose, len(ordered)))
        n = len(ordered)
        draws = [[rng.randrange(n) for _ in range(n)] for _ in range(uncertainty.resamples)]
        return cls(ordered, draws, uncertainty.confidence)


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    pos = q * (len(ordered) - 1)
    lo, hi = int(pos), min(int(pos) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def _cluster_sums(
    records: Sequence[EvaluationRecord], indicator: Indicator
) -> dict[str, tuple[float, float]]:
    sums: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for record in records:
        value = indicator(record)
        if value is None:
            continue
        cell = sums[cluster_of(record)]
        cell[0] += value
        cell[1] += 1.0
    return {k: (v[0], v[1]) for k, v in sums.items()}


def _interval(
    stats: Sequence[float | None], confidence: float
) -> tuple[float | None, float | None, int]:
    valid = [s for s in stats if s is not None]
    if len(valid) < 2:
        return None, None, len(valid)
    alpha = (1 - confidence) / 2
    return round(_percentile(valid, alpha), 6), round(_percentile(valid, 1 - alpha), 6), len(valid)


def ratio_with_interval(
    sums: Mapping[str, tuple[float, float]], resamples: Resamples
) -> dict[str, Any]:
    num = sum(v[0] for v in sums.values())
    den = sum(v[1] for v in sums.values())
    if den == 0:
        return {"value": None, "numerator": 0, "denominator": 0, "status": "undefined"}
    stats: list[float | None] = []
    for draw in resamples.draws:
        n = d = 0.0
        for index in draw:
            cell = sums.get(resamples.clusters[index])
            if cell is not None:
                n += cell[0]
                d += cell[1]
        stats.append(n / d if d else None)
    low, high, valid = _interval(stats, resamples.confidence)
    return {
        "value": round(num / den, 6),
        "numerator": int(num),
        "denominator": int(den),
        "ci_low": low,
        "ci_high": high,
        "valid_resamples": valid,
    }


def _cost(records: Sequence[EvaluationRecord], timings: Mapping[str, float]) -> dict[str, Any]:
    complete = [r for r in records if r.cost is not None]
    if not complete:
        return {"outcomes_with_cost": 0}
    totals: list[float] = []
    aggregation: list[float] = []
    for r in complete:
        assert r.cost is not None
        agg = r.cost.aggregation_s
        if agg is None:
            agg = timings.get(r.subject.outcome_id)
        aggregation.append(agg if agg is not None else float("nan"))
        totals.append(r.cost.generation_s + (agg or 0.0))
    gen_s = sum(r.cost.generation_s for r in complete if r.cost is not None)
    out_tokens = sum(r.cost.output_tokens for r in complete if r.cost is not None)

    def mean(values: list[float]) -> float:
        return round(statistics.fmean(values), 6)

    known_agg = [a for a in aggregation if a == a]
    return {
        "outcomes_with_cost": len(complete),
        "generations_per_outcome": mean([float(r.cost.generations) for r in complete if r.cost]),
        "input_tokens_mean": mean([float(r.cost.input_tokens) for r in complete if r.cost]),
        "output_tokens_mean": mean([float(r.cost.output_tokens) for r in complete if r.cost]),
        "latency_s_mean": mean(totals),
        "latency_s_median": round(statistics.median(totals), 6),
        "aggregation_s_mean": mean(known_agg) if known_agg else None,
        "throughput_output_tokens_per_s": round(out_tokens / gen_s, 6) if gen_s > 0 else None,
        "execution": "sequential batch-1 CPU; times from the run artifact (and, for "
        "aggregation variants, measured at evaluation time)",
    }


def _replicate_variability(records: Sequence[EvaluationRecord]) -> dict[str, Any]:
    by_query: dict[str, list[EvaluationRecord]] = defaultdict(list)
    for r in records:
        by_query[r.query.query_id].append(r)
    replicates = max((len(v) for v in by_query.values()), default=0)
    if replicates < 2:
        return {"replicates_per_query": replicates, "note": "single replicate (deterministic)"}
    out: dict[str, Any] = {"replicates_per_query": replicates}
    for name in ("answer_coverage", "closer_to_correct_rate", "closer_to_incorrect_rate"):
        indicator = INDICATORS[name][2]
        within: list[float] = []
        means: list[float] = []
        disagree = 0
        counted = 0
        for rows in by_query.values():
            values = [v for v in (indicator(r) for r in rows) if v is not None]
            if len(values) < 2:
                continue
            counted += 1
            within.append(statistics.pstdev(values))
            means.append(statistics.fmean(values))
            disagree += len(set(values)) > 1
        out[name] = {
            "queries": counted,
            "queries_with_replicate_disagreement": disagree,
            "within_query_sd_mean": round(statistics.fmean(within), 6) if within else None,
            "between_query_sd_of_means": round(statistics.pstdev(means), 6)
            if len(means) > 1
            else None,
        }
    return out


def summarize(
    records: Sequence[EvaluationRecord],
    rubric: Rubric,
    uncertainty: Uncertainty,
    global_seed: int,
    variant_timings: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Action-wise summary: rates with cluster-bootstrap intervals, cost and availability."""
    timings = variant_timings or {}
    resamples = Resamples.create([cluster_of(r) for r in records], uncertainty, global_seed)
    by_action: dict[str, list[EvaluationRecord]] = defaultdict(list)
    for record in records:
        by_action[record.subject.action_key].append(record)
    actions: dict[str, Any] = {}
    for key in sorted(by_action):
        rows = by_action[key]
        metrics: dict[str, Any] = {}
        for name, (construct, status, indicator) in INDICATORS.items():
            result = ratio_with_interval(_cluster_sums(rows, indicator), resamples)
            result.setdefault("status", status)
            result["construct"] = construct
            metrics[name] = result
        excluded = [r for r in rows if r.unresolved]
        flags = []
        if metrics["answer_coverage"]["value"] == 0:
            flags.append(
                "no answered outcomes: answered-only metrics are undefined and unconditional "
                "agreement rates reflect abstention, not accuracy"
            )
        if any(r.synthetic for r in rows):
            flags.append("synthetic (mock) data: not a research result")
        first = rows[0].subject
        actions[key] = {
            "action_id": first.action_id,
            "kind": first.kind,
            "aggregation_method": first.aggregation_method,
            "n_outcomes": len(rows),
            "n_queries": len({r.query.query_id for r in rows}),
            "n_clusters": len({cluster_of(r) for r in rows}),
            "excluded_reference_conflict_outcomes": len(excluded),
            "metrics": metrics,
            "unavailable": {
                c: {
                    "value": None,
                    "status": rubric.get_construct(c).status,
                    "reason": UNAVAILABLE_REASON,
                }
                for c in UNAVAILABLE_CONSTRUCTS
            },
            "cost": _cost(rows, timings),
            "replicate_variability": _replicate_variability(rows),
            "flags": flags,
        }
    return {
        "unit": "outcome (one replicate of one action on one query)",
        "uncertainty": {
            "method": uncertainty.method,
            "clusters": len(resamples.clusters),
            "resamples": uncertainty.resamples,
            "confidence": uncertainty.confidence,
            "seed_purpose": uncertainty.seed_purpose,
            "note": "percentile intervals over leakage-group clusters; sampling variation of "
            "this pilot only; evaluator error not included",
        },
        "actions": actions,
    }


def compare(
    records: Sequence[EvaluationRecord],
    baseline: str,
    uncertainty: Uncertainty,
    global_seed: int,
    metrics: Sequence[str] = COMPARISON_METRICS,
) -> dict[str, Any]:
    """Paired differences (action minus baseline) on identical cluster resamples.

    Descriptive only: no hypothesis test, no multiplicity correction, not
    confirmatory. Answered-only differences compare different denominators.
    """
    resamples = Resamples.create([cluster_of(r) for r in records], uncertainty, global_seed)
    by_action: dict[str, list[EvaluationRecord]] = defaultdict(list)
    for record in records:
        by_action[record.subject.action_key].append(record)
    if baseline not in by_action:
        raise ValueError(f"baseline {baseline} has no evaluated outcomes")
    out: dict[str, Any] = {}
    for key in sorted(by_action):
        if key == baseline:
            continue
        rows: dict[str, Any] = {}
        for name in metrics:
            indicator = INDICATORS[name][2]
            a = _cluster_sums(by_action[key], indicator)
            b = _cluster_sums(by_action[baseline], indicator)
            rows[name] = _paired(a, b, resamples)
        out[key] = rows
    return {
        "baseline": baseline,
        "method": "difference of cluster ratio estimators on identical leakage-group "
        "resamples; percentile intervals; descriptive only",
        "comparisons": out,
    }


def _ratio(sums: Mapping[str, tuple[float, float]], clusters: Sequence[str]) -> float | None:
    n = d = 0.0
    for c in clusters:
        cell = sums.get(c)
        if cell is not None:
            n += cell[0]
            d += cell[1]
    return n / d if d else None


def _paired(
    a: Mapping[str, tuple[float, float]],
    b: Mapping[str, tuple[float, float]],
    resamples: Resamples,
) -> dict[str, Any]:
    ra = _ratio(a, resamples.clusters)
    rb = _ratio(b, resamples.clusters)
    if ra is None or rb is None:
        return {"difference": None, "status": "undefined"}
    stats: list[float | None] = []
    for draw in resamples.draws:
        chosen = [resamples.clusters[i] for i in draw]
        xa, xb = _ratio(a, chosen), _ratio(b, chosen)
        stats.append(None if xa is None or xb is None else xa - xb)
    low, high, valid = _interval(stats, resamples.confidence)
    return {
        "action": round(ra, 6),
        "baseline": round(rb, 6),
        "difference": round(ra - rb, 6),
        "ci_low": low,
        "ci_high": high,
        "valid_resamples": valid,
    }
