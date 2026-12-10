"""The only supported way for later phases to read Phase 2 variants for analysis.

Raw loaders (``load_variants``, ``load_validation``, ``load_features``,
``load_embeddings``) return everything that was generated, including rejected,
quarantined and exploratory variants, because the reports and the audit need
them. Analysis code must go through this module instead. It enforces:

* **quarantine**: a variant listed in the governance file is never returned;
* **analysis roles**: each analysis admits only its own roles, so exploratory
  operators (MP03, MP04) and the meaning-altering robustness track (MA01, MA02)
  never enter the primary analysis, and the tracks are never mixed;
* **validation state**: only ``automated_checks_passed`` or ``human_validated``
  variants are returned; failed, human-rejected and inapplicable records are not.

Every exclusion is counted by reason, so nothing disappears silently.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from cqdp.data.artifacts import load_manifest
from cqdp.features.extract import QueryFeatures, query_key
from cqdp.interventions.governance import Governance
from cqdp.interventions.schema import VariantRecord
from cqdp.phase2.context import Phase2Context
from cqdp.phase2.stages import (
    VALIDATION_KIND,
    features_dir_for,
    load_features,
    load_validation,
    validation_dir_for,
)

Analysis = Literal["primary", "exploratory", "robustness"]
ANALYSIS_ROLES: dict[str, frozenset[str]] = {
    "primary": frozenset({"control", "primary_candidate"}),
    "exploratory": frozenset({"control", "exploratory"}),
    "robustness": frozenset({"control", "exploratory_robustness"}),
}
USABLE_STATES = frozenset({"automated_checks_passed", "human_validated"})


class UsabilityError(ValueError):
    """The governance file and the artifacts disagree; nothing is returned."""


@dataclass(frozen=True)
class UsableSet:
    analysis: str
    roles: frozenset[str]
    governance_hash: str
    validation_id: str
    records: tuple[VariantRecord, ...]
    excluded: dict[str, int] = field(default_factory=dict)

    def counts(self) -> dict[str, int]:
        return dict(sorted(Counter(r.operator_id for r in self.records).items()))


def select_usable(
    statuses: Sequence[VariantRecord],
    governance: Governance,
    analysis: Analysis,
    *,
    governance_hash: str = "",
    validation_id: str = "",
) -> UsableSet:
    """Pure selection rule; see the module docstring."""
    if analysis not in ANALYSIS_ROLES:
        raise UsabilityError(f"unknown analysis {analysis!r}")
    allowed = ANALYSIS_ROLES[analysis]
    quarantined = {q.variant_id: q.operator_id for q in governance.quarantine}
    by_id = {s.variant_id: s for s in statuses if s.variant_id is not None}
    for variant_id, operator_id in quarantined.items():
        record = by_id.get(variant_id)
        if record is not None and record.operator_id != operator_id:
            raise UsabilityError(
                f"quarantine entry {variant_id} names {operator_id}, "
                f"but the variant belongs to {record.operator_id}"
            )
    kept: list[VariantRecord] = []
    excluded: Counter[str] = Counter()
    for s in statuses:
        try:
            role = governance.role(s.operator_id)
        except KeyError as exc:
            raise UsabilityError(str(exc)) from exc
        if s.variant_id is None:
            excluded["inapplicable"] += 1
        elif role not in allowed:
            excluded[f"role_{role}"] += 1
        elif s.variant_id in quarantined:
            excluded["quarantined"] += 1
        elif s.validation_state not in USABLE_STATES:
            excluded[f"state_{s.validation_state}"] += 1
        else:
            kept.append(s)
    return UsableSet(
        analysis,
        allowed,
        governance_hash,
        validation_id,
        tuple(kept),
        dict(sorted(excluded.items())),
    )


def load_usable(ctx: Phase2Context, sample: str, analysis: Analysis = "primary") -> UsableSet:
    """Verified validation artifact, filtered by the current governance file."""
    directory = validation_dir_for(ctx, sample)
    load_manifest(directory, VALIDATION_KIND)
    statuses, _, _ = load_validation(directory)
    return select_usable(
        statuses,
        ctx.governance,
        analysis,
        governance_hash=ctx.governance_hash,
        validation_id=directory.name,
    )


def usable_features(
    ctx: Phase2Context, sample: str, analysis: Analysis = "primary"
) -> list[tuple[VariantRecord, QueryFeatures]]:
    """Feature rows of the usable variants only, in validation order."""
    usable = load_usable(ctx, sample, analysis)
    features, _ = load_features(features_dir_for(ctx, sample))
    out = []
    for record in usable.records:
        text = record.transformed_question
        if text is None:
            raise UsabilityError(f"{record.variant_id} has no query text")
        out.append((record, features[query_key(text)]))
    return out


def usable_embedding_rows(usable: UsableSet, embeddings_dir: Path) -> list[tuple[str, int]]:
    """(variant_id, row in embeddings.npy) for the usable variants only."""
    from cqdp.phase2.embed import load_embeddings

    _, index, _ = load_embeddings(embeddings_dir)
    rows = {row["query_key"]: row["row"] for row in index}
    out: list[tuple[str, int]] = []
    for record in usable.records:
        text = record.transformed_question
        assert record.variant_id is not None
        if text is None or query_key(text) not in rows:
            raise UsabilityError(f"{record.variant_id} has no embedding row")
        out.append((record.variant_id, rows[query_key(text)]))
    return out


def describe(usable: UsableSet) -> dict[str, Any]:
    return {
        "analysis": usable.analysis,
        "roles": sorted(usable.roles),
        "governance_hash": usable.governance_hash,
        "validation_id": usable.validation_id,
        "usable_by_operator": usable.counts(),
        "excluded": usable.excluded,
    }
