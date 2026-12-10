"""Small descriptive statistics with dependence-aware uncertainty (decision R12).

Paired deltas from items in the same leakage group are not independent, so
confidence intervals resample whole leakage groups (cluster bootstrap). NumPy
is imported lazily; it is part of the ``nlp`` extra.
"""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from collections.abc import Sequence
from typing import Any


def wilson_interval(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (independent observations)."""
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= successes <= n:
        raise ValueError("successes must be between 0 and n")
    p = successes / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def cluster_bootstrap_mean(
    values: Sequence[float], clusters: Sequence[str], seed: int, resamples: int = 2000
) -> tuple[float, float] | None:
    """Percentile 95% interval of the mean, resampling clusters with replacement."""
    if len(values) != len(clusters):
        raise ValueError("values and clusters must have the same length")
    if len(set(clusters)) < 2:
        return None
    import numpy as np

    grouped: dict[str, list[float]] = defaultdict(list)
    for value, cluster in zip(values, clusters, strict=True):
        grouped[cluster].append(value)
    names = sorted(grouped)
    sums = np.array([sum(grouped[n]) for n in names], dtype=float)
    counts = np.array([len(grouped[n]) for n in names], dtype=float)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(names), size=(resamples, len(names)))
    means = sums[picks].sum(axis=1) / counts[picks].sum(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def paired_summary(
    deltas: Sequence[float], clusters: Sequence[str], seed: int, resamples: int = 2000
) -> dict[str, Any]:
    """Descriptive summary of paired changes with a cluster-bootstrap CI of the mean."""
    n = len(deltas)
    if n == 0:
        return {"n": 0}
    mean = statistics.fmean(deltas)
    sd = statistics.stdev(deltas) if n > 1 else None
    interval = cluster_bootstrap_mean(deltas, clusters, seed, resamples)
    return {
        "n": n,
        "clusters": len(set(clusters)),
        "mean": mean,
        "median": statistics.median(deltas),
        "sd": sd,
        "min": min(deltas),
        "max": max(deltas),
        "share_increase": sum(1 for d in deltas if d > 0) / n,
        "share_decrease": sum(1 for d in deltas if d < 0) / n,
        "share_zero": sum(1 for d in deltas if d == 0) / n,
        "effect_size_dz": (mean / sd) if sd else None,
        "mean_ci95_cluster_bootstrap": list(interval) if interval else None,
    }


def cohen_kappa(first: Sequence[str], second: Sequence[str]) -> float | None:
    """Cohen's kappa for two raters' nominal labels on the same items."""
    if len(first) != len(second):
        raise ValueError("both raters must label the same items")
    n = len(first)
    if n == 0:
        return None
    observed = sum(1 for a, b in zip(first, second, strict=True) if a == b) / n
    labels = set(first) | set(second)
    expected = sum((first.count(c) / n) * (second.count(c) / n) for c in labels)
    if expected == 1.0:
        return None
    return (observed - expected) / (1 - expected)
