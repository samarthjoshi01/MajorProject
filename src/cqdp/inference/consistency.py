"""Reference-free multi-sample aggregation: normalised exact-match strict majority.

Rule ``normalized_exact_strict_majority_v1``:

1. Only samples whose completion status is ``completed`` (ended at EOS with a
   non-empty answer) vote. Failed, empty and length-truncated samples are kept
   in the record but never vote and are never replaced.
2. Each voting answer is normalised: Unicode NFKC, case folding, every run of
   whitespace becomes one space, then surrounding whitespace, quotes and
   punctuation are stripped. Nothing else is changed (no article removal, no
   synonym handling, no number normalisation).
3. A normalised answer wins only if more than half of the *requested* samples
   share it (2 of 3, 3 of 5). Otherwise the action abstains
   (``abstain_no_majority``); a tie therefore always abstains.
4. The returned response is the raw text of the lowest-index sample in the
   winning group. Reference answers, labels and external information are never
   consulted.

Exact agreement is conservative for free text: semantically equivalent answers
phrased differently do not agree, so abstention is overstated. Agreement is not
evidence of factual correctness.
"""

from __future__ import annotations

import string
import time
import unicodedata
from collections import Counter
from collections.abc import Sequence

from cqdp.inference.schemas import AggregationResult, CompletionStatus

METHOD = "normalized_exact_strict_majority_v1"
_QUOTES = "".join(chr(c) for c in (0x201C, 0x201D, 0x2018, 0x2019, 0xAB, 0xBB))
_STRIP = string.punctuation + string.whitespace + _QUOTES


def normalize_answer(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(folded.split()).strip(_STRIP)


def aggregate(
    generation_ids: Sequence[str | None],
    texts: Sequence[str | None],
    statuses: Sequence[CompletionStatus | None],
    requested: int,
) -> AggregationResult:
    """Aggregate the samples of one consistency action (``None`` marks a failed sample)."""
    if not len(generation_ids) == len(texts) == len(statuses) == requested:
        raise ValueError("one entry per requested sample is required; samples are never dropped")
    start = time.perf_counter()
    normalized: list[str | None] = []
    for text, status in zip(texts, statuses, strict=True):
        value = normalize_answer(text) if text is not None and status == "completed" else None
        normalized.append(value or None)
    votes = Counter(v for v in normalized if v is not None)
    threshold = requested // 2 + 1
    winner = next((v for v, n in votes.most_common(1) if n >= threshold), None)
    selected = None
    if winner is not None:
        index = normalized.index(winner)
        selected = generation_ids[index]
    valid = sum(votes.values())
    if winner is not None:
        outcome, reason = "majority", None
    elif valid == 0 and all(g is None for g in generation_ids):
        outcome, reason = "failed", "every sample failed"
    else:
        outcome = "abstain_no_majority"
        reason = f"no normalised answer reached {threshold} of {requested} samples"
    return AggregationResult(
        method=METHOD,
        requested_samples=requested,
        valid_samples=valid,
        normalized=normalized,
        votes=dict(sorted(votes.items())),
        majority_threshold=threshold,
        outcome=outcome,
        selected_generation_id=selected,
        abstention_reason=reason,
        aggregation_s=time.perf_counter() - start,
    )


def single(generation_id: str | None) -> AggregationResult:
    return AggregationResult(
        method="single",
        requested_samples=1,
        valid_samples=0 if generation_id is None else 1,
        normalized=[],
        votes={},
        majority_threshold=1,
        outcome="single" if generation_id is not None else "failed",
        selected_generation_id=generation_id,
        abstention_reason=None,
        aggregation_s=0.0,
    )
