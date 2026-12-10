"""Policy-facing query representations for the future H4a and baseline comparisons.

Four representations are supported, all built only from query-derived values:

* ``explicit``: the registry features, in registry order;
* ``embedding``: the frozen sentence embedding;
* ``combined``: explicit features followed by the embedding;
* ``none``: no query features (query-agnostic baselines).

No fitted preprocessing happens here. Categorical features become one-hot
columns over their documented, fixed category sets (not learned from data);
booleans become 0/1; missing values stay ``None`` so that imputation, scaling
or reduction can later be fitted on training data only.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from cqdp.features.extract import QueryFeatures
from cqdp.features.lexicons import WH_WORDS
from cqdp.features.registry import REGISTRY

Representation = Literal["explicit", "embedding", "combined", "none"]
REPRESENTATIONS: tuple[Representation, ...] = ("explicit", "embedding", "combined", "none")
CATEGORIES: dict[str, tuple[str, ...]] = {
    "intent.question_form": ("wh", "polar", "alternative", "other_question", "non_question"),
    "intent.wh_word": (*WH_WORDS, "none"),
}
# Research metadata that must never become a policy column (decision R6).
FORBIDDEN_NAME_PARTS = (
    "reference",
    "answer",
    "category",
    "dataset",
    "source_record",
    "item_id",
    "family",
    "leakage",
    "group_id",
    "partition",
    "split",
    "operator",
    "variant",
    "audit",
    "label",
    "hallucination",
    "logprob",
)


def explicit_feature_names() -> list[str]:
    names: list[str] = []
    for spec in REGISTRY:
        if spec.dtype == "category":
            names.extend(f"{spec.feature_id}={c}" for c in CATEGORIES[spec.feature_id])
        else:
            names.append(spec.feature_id)
    return names


def embedding_feature_names(dimension: int) -> list[str]:
    return [f"embedding.{i:04d}" for i in range(dimension)]


def representation_names(mode: Representation, dimension: int = 0) -> list[str]:
    if mode == "none":
        return []
    if mode == "explicit":
        return explicit_feature_names()
    if mode == "embedding":
        return embedding_feature_names(dimension)
    return explicit_feature_names() + embedding_feature_names(dimension)


def _explicit_vector(features: QueryFeatures) -> list[float | None]:
    out: list[float | None] = []
    for spec in REGISTRY:
        value = features.values[spec.feature_id]
        if spec.dtype == "category":
            categories = CATEGORIES[spec.feature_id]
            if value is None:
                out.extend([None] * len(categories))
            else:
                if value not in categories:
                    raise ValueError(f"{spec.feature_id}: unexpected category {value!r}")
                out.extend(1.0 if value == c else 0.0 for c in categories)
        elif value is None:
            out.append(None)
        else:
            out.append(float(value))
    return out


def representation_vector(
    mode: Representation,
    features: QueryFeatures | None,
    embedding: Sequence[float] | None,
) -> list[float | None]:
    """Build one query's policy representation; raises if a needed part is missing."""
    if mode not in REPRESENTATIONS:
        raise ValueError(f"unknown representation {mode!r}")
    if mode == "none":
        return []
    vector: list[float | None] = []
    if mode in ("explicit", "combined"):
        if features is None:
            raise ValueError(f"representation {mode!r} needs explicit features")
        vector.extend(_explicit_vector(features))
    if mode in ("embedding", "combined"):
        if embedding is None:
            raise ValueError(f"representation {mode!r} needs an embedding")
        vector.extend(float(x) for x in embedding)
    return vector
