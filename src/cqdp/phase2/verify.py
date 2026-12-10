"""Offline verification of the Phase 2 artifacts for one training sample.

Checks are independent re-derivations, not re-reads of the stage's own
counters: manifests and checksums are re-verified, variant IDs are recomputed
from R4, a deterministic subsample of feature rows is re-extracted from text and
compared exactly, and the separation between query-derived values and research
metadata is checked on the stored files.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import ArtifactError, load_manifest
from cqdp.data.leakage import Check
from cqdp.features.extract import QueryFeatures, query_key
from cqdp.features.policy import FORBIDDEN_NAME_PARTS, representation_names
from cqdp.features.registry import FEATURE_IDS, registry_hash
from cqdp.hashing import hash_json
from cqdp.interventions.pipeline import variant_id
from cqdp.interventions.schema import VariantRecord
from cqdp.phase2.context import Phase2Context
from cqdp.phase2.stages import (
    FEATURES_KIND,
    SET_KIND,
    VALIDATION_KIND,
    features_dir_for,
    load_features,
    load_validation,
    load_variants,
    set_dir_for,
    validation_dir_for,
)

RECOMPUTE_SAMPLE = 25
_ROW_KEYS = {"schema_version", "query_key", "registry_version", "values", "unavailable"}


def _check(name: str, passed: bool, detail: str) -> Check:
    return Check(name, passed, detail)


def recompute_sample(keys: list[str], size: int = RECOMPUTE_SAMPLE) -> list[str]:
    """Deterministic subsample of query keys (ordered by a hash of the key)."""
    return sorted(keys, key=lambda k: hash_json(["cqdp-recompute-v1", k]))[:size]


def _record_checks(ctx: Phase2Context, sample: str, records: list[VariantRecord]) -> list[Check]:
    training = {i.record.item_id: i.record for i in ctx.training_items}
    sample_ids = {i.record.item_id for i in ctx.sample(sample)}
    checks = [
        _check(
            "records_training_partition_only",
            all(r.partition == "train" and r.item_id in training for r in records),
            f"{len(records)} records; every item is in the training partition",
        ),
        _check(
            "records_cover_sample",
            {r.item_id for r in records} == sample_ids
            and len(records) == len(sample_ids) * len(ctx.operators),
            f"{len(sample_ids)} items x {len(ctx.operators)} operators",
        ),
    ]
    bad_ids = 0
    for r in records:
        if r.variant_id is None:
            continue
        expected = variant_id(
            training[r.item_id], r.operator_id, r.operator_version, r.variant_index
        )
        bad_ids += expected != r.variant_id
    ids = [r.variant_id for r in records if r.variant_id is not None]
    checks.append(
        _check(
            "variant_ids_recomputed",
            bad_ids == 0 and len(ids) == len(set(ids)),
            f"{len(ids)} variant IDs, {bad_ids} mismatches, {len(ids) - len(set(ids))} duplicates",
        )
    )
    inherited = sum(
        1
        for r in records
        if r.leakage_group_id != training[r.item_id].leakage_group_id
        or r.family_id != training[r.item_id].family_id
    )
    checks.append(
        _check("lineage_inherited", inherited == 0, f"{inherited} records disagree with their item")
    )
    per_pair = Counter((r.item_id, r.operator_id) for r in records)
    checks.append(
        _check(
            "one_candidate_per_item_operator",
            max(per_pair.values(), default=1) == 1,
            f"max records per (item, operator): {max(per_pair.values(), default=0)}",
        )
    )
    human = sum(1 for r in records if r.validation_state in ("human_validated", "human_rejected"))
    checks.append(
        _check("no_unimported_human_states", human == 0, f"{human} records claim a human decision")
    )
    return checks


def _feature_file_checks(directory: Path) -> list[Check]:
    leaked: list[str] = []
    with (directory / "features.jsonl").open("rb") as handle:
        for line in handle:
            row = json.loads(line)
            if set(row) != _ROW_KEYS or set(row["values"]) != set(FEATURE_IDS):
                leaked.append(row.get("query_key", "?"))
    names = representation_names("combined", dimension=1)
    bad_names = [n for n in names if any(part in n for part in FORBIDDEN_NAME_PARTS)]
    return [
        _check(
            "feature_rows_text_metadata_free",
            not leaked,
            f"{len(leaked)} rows hold keys outside the registry schema",
        ),
        _check(
            "policy_feature_names_clean",
            not bad_names,
            f"{len(bad_names)} policy feature names contain a forbidden part",
        ),
    ]


def verify_features(ctx: Phase2Context, sample: str) -> list[Check]:
    """Verify the intervention set, its features and (if present) its validation."""
    checks: list[Check] = []
    set_dir = set_dir_for(ctx, sample)
    try:
        load_manifest(set_dir, SET_KIND)
        records = load_variants(set_dir)
    except (ArtifactError, FileNotFoundError) as exc:
        return [_check("intervention_set", False, str(exc))]
    checks.append(_check("intervention_set", True, f"{set_dir.name} verified"))
    checks.extend(_record_checks(ctx, sample, records))
    features_dir = features_dir_for(ctx, sample)
    try:
        manifest = load_manifest(features_dir, FEATURES_KIND)
        rows, lineage = load_features(features_dir)
    except (ArtifactError, FileNotFoundError) as exc:
        return [*checks, _check("feature_set", False, str(exc))]
    checks.append(_check("feature_set", True, f"{features_dir.name} verified"))
    stored_hash = manifest["deterministic"]["feature_set"]["registry_hash"]
    checks.append(
        _check(
            "registry_hash_current", stored_hash == registry_hash(), f"stored {stored_hash[:12]}"
        )
    )
    expected_keys = {query_key(r.original_question_preprocessed) for r in records}
    expected_keys |= {
        query_key(r.transformed_question)
        for r in records
        if r.transformed_question is not None and r.operator_id != "ORIGINAL"
    }
    checks.append(
        _check(
            "features_cover_queries",
            set(rows) == expected_keys and {x.query_key for x in lineage} == expected_keys,
            f"{len(rows)} feature rows for {len(expected_keys)} distinct queries",
        )
    )
    checks.extend(_feature_file_checks(features_dir))
    texts = {
        query_key(r.original_question_preprocessed): r.original_question_preprocessed
        for r in records
    }
    texts |= {
        query_key(r.transformed_question): r.transformed_question
        for r in records
        if r.transformed_question
    }
    chosen = recompute_sample(sorted(rows))
    fresh: list[QueryFeatures] = ctx.extractor.extract_many([texts[k] for k in chosen])
    mismatched = [k for k, row in zip(chosen, fresh, strict=True) if row != rows[k]]
    checks.append(
        _check(
            "features_recomputed_exactly",
            not mismatched,
            f"{len(chosen)} rows re-extracted from text, {len(mismatched)} differ",
        )
    )
    nulls = sum(1 for r in rows.values() for v in r.values.values() if v is None)
    reasons = sum(len(r.unavailable) for r in rows.values())
    checks.append(
        _check("nulls_have_reasons", nulls == reasons, f"{nulls} null values, {reasons} reasons")
    )
    validation_dir = validation_dir_for(ctx, sample)
    if not validation_dir.exists():
        checks.append(_check("validation", True, "not yet run (optional for this check)"))
        return checks
    try:
        statuses, manipulation, leakage = load_validation(validation_dir)
        load_manifest(validation_dir, VALIDATION_KIND)
    except ArtifactError as exc:
        return [*checks, _check("validation", False, str(exc))]
    checks.append(_check("validation", True, f"{validation_dir.name} verified"))
    by_id = {r.record_id: r for r in records}
    changed = sum(
        1
        for s in statuses
        if s.record_id not in by_id
        or s.transformed_question != by_id[s.record_id].transformed_question
        or s.variant_id != by_id[s.record_id].variant_id
    )
    checks.append(
        _check(
            "validation_matches_set",
            changed == 0 and len(statuses) == len(records),
            f"{len(statuses)} status rows, {changed} disagree with the intervention set",
        )
    )
    confirmed = [x for x in leakage if x["finding"] == "confirmed_injection"]
    accepted_confirmed = sum(
        1
        for s in statuses
        if s.validation_state == "automated_checks_passed"
        and s.variant_id in {x["variant_id"] for x in confirmed}
    )
    checks.append(
        _check(
            "confirmed_leakage_excluded",
            accepted_confirmed == 0,
            f"{len(confirmed)} confirmed injections, {accepted_confirmed} still accepted",
        )
    )
    generated = sum(1 for s in statuses if s.variant_id is not None and s.operator_id != "ORIGINAL")
    checks.append(
        _check(
            "manipulation_rows_complete",
            len(manipulation)
            == generated + sum(1 for s in statuses if s.operator_id == "ORIGINAL"),
            f"{len(manipulation)} manipulation rows",
        )
    )
    return checks


def describe(checks: list[Check]) -> dict[str, Any]:
    return {c.name: {"passed": c.passed, "detail": c.detail} for c in checks}
