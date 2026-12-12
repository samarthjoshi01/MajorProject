"""O25: experimental semantic-agreement aggregation ``semantic_agreement_strict_majority_v1``.

A reference-free re-aggregation of the *stored* samples of a consistency action
(A09: 3 samples, A10: 5). It does not replace ``normalized_exact_strict_majority_v1``:
the original A09/A10 outcomes stay unchanged and the re-aggregated outcomes are
reported separately under their own IDs (``A09-SA1``, ``A10-SA1``).

Rule (version 1; the threshold is fixed in the evaluation configuration before
any output is evaluated):

1. Voting samples: completion status ``completed`` and non-empty text, as in the
   original rule. Failed, empty and truncated samples never vote and are never
   replaced; the majority is still counted over the *requested* samples.
2. Two voting samples *agree* if their normalised texts are equal, or if all of
   the following hold: the frozen MiniLM cosine of the full texts is at least
   the threshold; first-sentence negation polarity is the same; if both mention
   numbers, the number sets are equal; if both contain capitalised terms
   (a proper-noun proxy), the sets intersect. A safeguard that blocks a pair
   whose similarity passed is counted in ``blocked_pairs``.
3. Agreement is not made transitive. A winning group must be a *clique*: every
   pair in it agrees. Among the cliques of maximum size, if there is one, it
   wins; if there are several, their intersection wins when it is itself at
   least a strict majority (it is a clique, as a subset of one); otherwise the
   action abstains (``abstain_ambiguous``). If the largest clique is smaller than
   a strict majority of the requested samples, it abstains
   (``abstain_no_majority``).
4. The returned response is the group's medoid (highest mean similarity to the
   other members; ties to the lowest sample index).
5. Nothing but the samples' own texts is used: no references, labels,
   evaluation results or external information. Agreement is not evidence of
   correctness.

Deployment cost: every constituent generation plus aggregation time including
the encoder pass; the encoder load is a one-off overhead reported separately.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Final

from cqdp.embeddings.encoder import Encoder
from cqdp.evaluation.schemas import VariantOutcome
from cqdp.evaluation.semantic import dot
from cqdp.evaluation.text import capitalised_terms, has_negation, normalize, numbers
from cqdp.ids import stable_id
from cqdp.inference.schemas import CompletionStatus

METHOD: Final = "semantic_agreement_strict_majority_v1"


@dataclass(frozen=True)
class PairDecision:
    similarity: float
    exact: bool
    safeguard: str | None  # a reason the pair may never agree, independent of the threshold

    def agree(self, threshold: float) -> bool:
        return self.exact or (self.similarity >= threshold and self.safeguard is None)


def pair_decision(a: str, b: str, similarity: float) -> PairDecision:
    if normalize(a) == normalize(b):
        return PairDecision(similarity, True, None)
    if has_negation(a) != has_negation(b):
        return PairDecision(similarity, False, "negation")
    na, nb = numbers(a), numbers(b)
    if na and nb and na != nb:
        return PairDecision(similarity, False, "number")
    ea, eb = capitalised_terms(a), capitalised_terms(b)
    if ea and eb and not (ea & eb):
        return PairDecision(similarity, False, "entity")
    return PairDecision(similarity, False, None)


def _cliques(valid: list[int], agree: dict[tuple[int, int], bool], size: int) -> list[set[int]]:
    return [
        set(group)
        for group in combinations(valid, size)
        if all(agree[(i, j)] for i, j in combinations(group, 2))
    ]


def decide_group(
    valid: list[int], agree: dict[tuple[int, int], bool], requested: int
) -> tuple[set[int] | None, str | None]:
    """The winning clique, or ``None`` with ``"abstain_ambiguous"`` / ``None`` reasons."""
    majority = requested // 2 + 1
    for size in range(len(valid), majority - 1, -1):
        cliques = _cliques(valid, agree, size)
        if not cliques:
            continue
        if len(cliques) == 1:
            return cliques[0], None
        core = set.intersection(*cliques)
        if len(core) >= majority:
            return core, None
        return None, f"abstain_ambiguous: {len(cliques)} competing agreeing groups of size {size}"
    return None, None


def outcome_at(variant: VariantOutcome, threshold: float) -> str:
    """Re-decide a stored variant at another threshold (sensitivity analysis only)."""
    n = variant.requested_samples
    valid = [i for i in range(n) if variant.pairwise_similarity[i][i] is not None]
    agree: dict[tuple[int, int], bool] = {}
    for i, j in combinations(valid, 2):
        sim = variant.pairwise_similarity[i][j]
        assert sim is not None
        decision = PairDecision(
            sim, bool(variant.pairwise_exact[i][j]), variant.pairwise_safeguard[i][j]
        )
        agree[(i, j)] = decision.agree(threshold)
    if not valid and variant.outcome == "failed":
        return "failed"
    group, reason = decide_group(valid, agree, n)
    if group is not None:
        return "majority"
    return "abstain_ambiguous" if reason else "abstain_no_majority"


def aggregate_semantic(
    *,
    base_outcome_id: str,
    variant_id: str,
    generation_ids: Sequence[str | None],
    texts: Sequence[str | None],
    statuses: Sequence[CompletionStatus | None],
    requested: int,
    encoder: Encoder,
    threshold: float,
) -> tuple[VariantOutcome, float]:
    """Return the variant outcome and its aggregation time in seconds (volatile)."""
    if not len(generation_ids) == len(texts) == len(statuses) == requested:
        raise ValueError("one entry per requested sample is required; samples are never dropped")
    start = time.perf_counter()
    valid = [
        i
        for i in range(requested)
        if statuses[i] == "completed" and texts[i] is not None and str(texts[i]).strip()
    ]
    vectors: dict[int, list[float]] = {}
    if valid:
        batch = encoder.encode([str(texts[i]) for i in valid])
        vectors = {i: list(v) for i, v in zip(valid, batch.vectors, strict=True)}
    sim: list[list[float | None]] = [[None] * requested for _ in range(requested)]
    agree_matrix: list[list[bool | None]] = [[None] * requested for _ in range(requested)]
    exact_matrix: list[list[bool | None]] = [[None] * requested for _ in range(requested)]
    guard_matrix: list[list[str | None]] = [[None] * requested for _ in range(requested)]
    agree: dict[tuple[int, int], bool] = {}
    blocked = {"negation": 0, "number": 0, "entity": 0}
    for i, j in combinations(valid, 2):
        decision = pair_decision(str(texts[i]), str(texts[j]), dot(vectors[i], vectors[j]))
        sim[i][j] = sim[j][i] = round(decision.similarity, 6)
        ok = decision.agree(threshold)
        agree_matrix[i][j] = agree_matrix[j][i] = ok
        exact_matrix[i][j] = exact_matrix[j][i] = decision.exact
        guard_matrix[i][j] = guard_matrix[j][i] = decision.safeguard
        agree[(i, j)] = ok
        if decision.safeguard is not None and decision.similarity >= threshold:
            blocked[decision.safeguard] += 1
    for i in valid:
        sim[i][i] = 1.0
        agree_matrix[i][i] = True
        exact_matrix[i][i] = True
    majority = requested // 2 + 1
    winner, ambiguity = decide_group(valid, agree, requested)
    selected = None
    group = None
    reason: str | None = None
    if winner is not None:
        members = sorted(winner)

        def centrality(i: int) -> float:
            others = [dot(vectors[i], vectors[j]) for j in members if j != i]
            return sum(others) / len(others) if others else 1.0

        medoid = min(members, key=lambda i: (-round(centrality(i), 9), i))
        selected = generation_ids[medoid]
        group = members
        outcome = "majority"
    elif all(g is None for g in generation_ids):
        outcome, reason = "failed", "every sample failed"
    elif ambiguity is not None:
        outcome, reason = "abstain_ambiguous", ambiguity
    else:
        outcome = "abstain_no_majority"
        reason = f"no agreeing group reached {majority} of {requested} samples"
    elapsed = time.perf_counter() - start
    result = VariantOutcome(
        outcome_id=stable_id("vout", base_outcome_id, variant_id, METHOD, repr(threshold)),
        base_outcome_id=base_outcome_id,
        variant_id=variant_id,
        method=METHOD,
        similarity_threshold=threshold,
        requested_samples=requested,
        valid_samples=len(valid),
        majority_threshold=majority,
        pairwise_similarity=sim,
        pairwise_agree=agree_matrix,
        pairwise_exact=exact_matrix,
        pairwise_safeguard=guard_matrix,
        blocked_pairs=blocked,
        winning_group=group,
        outcome=outcome,
        selected_generation_id=selected,
        abstention_reason=reason,
    )
    return result, elapsed
