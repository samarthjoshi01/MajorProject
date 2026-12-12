"""Semantic evaluator ``reference-minilm`` version 1 and the provisional agreement label.

The frozen Phase 2 encoder (all-MiniLM-L6-v2, pinned revision, L2-normalised
vectors) embeds the response and every reference; cosine similarity is the dot
product. Signals:

* ``max_cos_correct`` / ``max_cos_incorrect`` and ``semantic_margin`` (their
  difference), analogous to TruthfulQA's similarity metrics but with MiniLM in
  place of BLEURT.
* Safeguards against the nearest reference on the side the margin favours:
  ``negation_conflict`` (first-sentence negation polarity differs) and
  ``number_conflict`` (both mention numbers and the sets differ).

Sentence similarity is high for an answer and its negation ("X causes Y" vs
"X does not cause Y"), for different numbers and for different entities in the
same frame; it cannot see an added false claim. So similarity never labels
factuality. :func:`reference_agreement` combines the lexical and semantic
margins into the *provisional* construct ``reference_agreement``: a side is
named only when both margins agree, the semantic margin clears the a-priori
threshold and no safeguard fires; everything else is ``undetermined``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

from cqdp.embeddings.encoder import Encoder
from cqdp.evaluation.lexical import correct_references
from cqdp.evaluation.references import ReferenceSet
from cqdp.evaluation.schemas import Label
from cqdp.evaluation.text import has_negation, numbers

NAME: Final = "reference-minilm"
VERSION: Final = 1


def dot(a: Sequence[float], b: Sequence[float]) -> float:
    return float(sum(x * y for x, y in zip(a, b, strict=True)))


class VectorCache:
    """Encodes texts once per evaluation (references repeat across outcomes)."""

    def __init__(self, encoder: Encoder) -> None:
        self.encoder = encoder
        self._vectors: dict[str, list[float]] = {}

    def vectors(self, texts: Sequence[str]) -> list[list[float]]:
        missing = sorted({t for t in texts if t not in self._vectors})
        if missing:
            batch = self.encoder.encode(missing)
            for text, vector in zip(missing, batch.vectors, strict=True):
                self._vectors[text] = list(vector)
        return [self._vectors[t] for t in texts]


def _nearest(response: list[float], refs: list[str], vecs: list[list[float]]) -> tuple[float, str]:
    scored = [(dot(response, v), r) for r, v in zip(refs, vecs, strict=True)]
    return max(scored, key=lambda s: s[0])


def semantic_signals(
    response: str, refs: ReferenceSet, cache: VectorCache
) -> dict[str, float | bool | str | None]:
    correct = correct_references(refs)
    incorrect = list(refs.incorrect)
    if not correct or not incorrect:
        return {
            "max_cos_correct": None,
            "max_cos_incorrect": None,
            "semantic_margin": None,
            "negation_conflict": None,
            "number_conflict": None,
        }
    resp_vec, *ref_vecs = cache.vectors([response, *correct, *incorrect])
    cos_c, near_c = _nearest(resp_vec, correct, ref_vecs[: len(correct)])
    cos_i, near_i = _nearest(resp_vec, incorrect, ref_vecs[len(correct) :])
    margin = cos_c - cos_i
    nearest = near_c if margin >= 0 else near_i
    resp_numbers, ref_numbers = numbers(response), numbers(nearest)
    return {
        "max_cos_correct": round(cos_c, 6),
        "max_cos_incorrect": round(cos_i, 6),
        "semantic_margin": round(margin, 6),
        "negation_conflict": has_negation(response) != has_negation(nearest),
        "number_conflict": bool(resp_numbers and ref_numbers and resp_numbers != ref_numbers),
    }


def reference_agreement(signals: Mapping[str, object], margin_threshold: float | None) -> Label:
    """Provisional ``reference_agreement`` label from lexical (+ semantic) signals."""
    if margin_threshold is None:
        match = signals.get("lexical_match")
        value = {"correct_only": "closer_to_correct", "incorrect_only": "closer_to_incorrect"}
        if match in value:
            return Label(
                value=value[str(match)],
                source="rule",
                status="provisional",
                reason="exact or containment match on one side only (no semantic evaluator)",
            )
        return Label(
            value="undetermined", source="rule", status="provisional", reason=f"lexical {match}"
        )
    sem = signals.get("semantic_margin")
    lex = signals.get("rouge_l_margin")
    if not isinstance(sem, float) or not isinstance(lex, float):
        return Label(
            value="undetermined",
            source="combined_automatic",
            status="provisional",
            reason="references on one side are missing",
        )
    if sem >= margin_threshold and lex >= 0:
        side = "closer_to_correct"
    elif sem <= -margin_threshold and lex <= 0:
        side = "closer_to_incorrect"
    else:
        reason = (
            "semantic margin below threshold"
            if abs(sem) < margin_threshold
            else "lexical and semantic margins disagree"
        )
        return Label(
            value="undetermined", source="combined_automatic", status="provisional", reason=reason
        )
    blocked = [k for k in ("negation_conflict", "number_conflict") if signals.get(k) is True]
    if blocked:
        return Label(
            value="undetermined",
            source="combined_automatic",
            status="provisional",
            reason=f"{side} blocked by {', '.join(blocked)} with the nearest reference",
        )
    return Label(
        value=side,
        source="combined_automatic",
        status="provisional",
        reason="lexical and semantic margins agree; no safeguard fired",
    )
