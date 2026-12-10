"""Phase 2 artifact stages: generate, extract features, validate, report.

Each stage writes one immutable, content-addressed artifact through the Phase 1
``write_artifact`` routine (atomic publication, never overwritten, conflict on
different content). Artifact IDs are derived from their inputs, so a changed
operator, lexicon, feature definition, check version or resource revision gives
a new artifact instead of replacing an old one.

Artifacts holding question text stay under the data root; the report stage
writes text-free summaries for Git.
"""

from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import (
    ArtifactError,
    jsonl_bytes,
    load_manifest,
    manifest_bytes,
    write_artifact,
)
from cqdp.data.normalize import NORMALIZATION_VERSION
from cqdp.features.extract import (
    LINEAGE_SCHEMA,
    FeatureLineage,
    QueryFeatures,
    query_key,
)
from cqdp.features.registry import (
    REGISTRY_VERSION,
    literature_definition,
    registry_definition,
    registry_hash,
)
from cqdp.hashing import hash_json
from cqdp.ids import stable_id
from cqdp.interventions.checks import CHECKS_VERSION
from cqdp.interventions.leakage_audit import LEAKAGE_VERSION, audit_variant
from cqdp.interventions.manipulation import MANIPULATION_VERSION, check_manipulation
from cqdp.interventions.pipeline import generate, intervention_set_id, sample_hash
from cqdp.interventions.schema import VariantRecord
from cqdp.nlp.analysis import QUERY_TEXT_VERSION
from cqdp.phase2.context import Phase2Context, phase2_volatile

SET_KIND = "intervention_set"
FEATURES_KIND = "query_features"
VALIDATION_KIND = "intervention_validation"
SCOPE_NOTE = (
    "Training-only Phase 2 development artifact (R11). Not the final experimental "
    "benchmark; calibration and test partitions were not transformed."
)
PRIMARY_FILE = "primary_variants.jsonl"
SECONDARY_FILE = "secondary_variants.jsonl"


@dataclass(frozen=True)
class StageResult:
    directory: Path
    manifest: dict[str, Any]
    status: str


# --- reading ------------------------------------------------------------------------


def _models(path: Path, model: type[Any]) -> list[Any]:
    rows = []
    with path.open("rb") as handle:
        for number, line in enumerate(handle, start=1):
            try:
                rows.append(model.model_validate_json(line))
            except ValueError:
                raise ArtifactError(
                    f"{path.name}: line {number} is not a valid {model.__name__}"
                ) from None
    return rows


def load_variants(set_dir: Path, *, include_secondary: bool = True) -> list[VariantRecord]:
    """Verify an intervention set and load its records (primary track first)."""
    load_manifest(set_dir, SET_KIND)
    primary: list[VariantRecord] = _models(set_dir / PRIMARY_FILE, VariantRecord)
    if any(r.track == "secondary_meaning_altering" for r in primary):
        raise ArtifactError(f"{set_dir}: meaning-altering records found in the primary file")
    if not include_secondary:
        return primary
    secondary: list[VariantRecord] = _models(set_dir / SECONDARY_FILE, VariantRecord)
    if any(r.track != "secondary_meaning_altering" for r in secondary):
        raise ArtifactError(f"{set_dir}: non-secondary records found in the secondary file")
    return primary + secondary


# --- identifiers --------------------------------------------------------------------


def set_id_for(ctx: Phase2Context, sample: str) -> str:
    return intervention_set_id(
        ctx.build_manifest["content_hash"],
        ctx.split_manifest["content_hash"],
        sample,
        sample_hash(ctx.sample(sample)),
        ctx.operators_hash,
        ctx.analyzer_id,
        hash_json([op.spec.describe() for op in ctx.operators]),
    )


def set_dir_for(ctx: Phase2Context, sample: str) -> Path:
    return ctx.interventions_root() / set_id_for(ctx, sample)


def features_dir_for(ctx: Phase2Context, sample: str) -> Path:
    set_dir = set_dir_for(ctx, sample)
    set_manifest = load_manifest(set_dir, SET_KIND)
    feature_id = stable_id("fea", set_manifest["content_hash"], ctx.extractor.feature_set_id)
    return set_dir / "features" / feature_id


def validation_dir_for(ctx: Phase2Context, sample: str) -> Path:
    features_dir = features_dir_for(ctx, sample)
    features_manifest = load_manifest(features_dir, FEATURES_KIND)
    validation_id = stable_id(
        "val",
        features_manifest["content_hash"],
        ctx.build_manifest["content_hash"],
        MANIPULATION_VERSION,
        LEAKAGE_VERSION,
    )
    return features_dir.parent.parent / "validation" / validation_id


# --- generate -----------------------------------------------------------------------


def _operator_counts(records: Sequence[VariantRecord]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for operator_id in dict.fromkeys(r.operator_id for r in records):
        rows = [r for r in records if r.operator_id == operator_id]
        generated = [r for r in rows if r.variant_id is not None]
        out[operator_id] = {
            "track": rows[0].track,
            "source_items": len(rows),
            "eligible": len(generated),
            "inapplicable": len(rows) - len(generated),
            "inapplicability_reasons": dict(
                sorted(Counter(x for r in rows for x in r.inapplicability_reasons).items())
            ),
            "semantic_checks_passed": sum(
                1 for r in generated if r.automated_check_status == "passed"
            ),
            "semantic_checks_failed": sum(
                1 for r in generated if r.automated_check_status == "failed"
            ),
            "failed_checks": dict(
                sorted(Counter(x for r in generated for x in r.rejection_reasons).items())
            ),
        }
    return out


def run_generate(ctx: Phase2Context, sample: str) -> StageResult:
    items = ctx.sample(sample)
    started = time.perf_counter()
    records = generate(
        items,
        ctx.operators,
        ctx.analyzer.analyze_many,
        build_id=ctx.build_dir.name,
        split_id=ctx.split_dir.name,
        operators_hash=ctx.operators_hash,
        analyzer_id=ctx.analyzer_id,
    )
    elapsed = time.perf_counter() - started
    primary = [r for r in records if r.track != "secondary_meaning_altering"]
    secondary = [r for r in records if r.track == "secondary_meaning_altering"]
    sample_rows = [
        {
            "item_id": i.record.item_id,
            "family_id": i.record.family_id,
            "leakage_group_id": i.record.leakage_group_id,
            "partition": i.partition,
        }
        for i in items
    ]
    files = {
        PRIMARY_FILE: jsonl_bytes(r.model_dump(mode="json") for r in primary),
        SECONDARY_FILE: jsonl_bytes(r.model_dump(mode="json") for r in secondary),
        "sample_items.jsonl": jsonl_bytes(sample_rows),
        "operator_specs.json": manifest_bytes(
            {"operators": [op.spec.describe() for op in ctx.operators]}
        ),
    }
    split_files = ctx.split_manifest["deterministic"]["files"]
    deterministic = {
        "scope": SCOPE_NOTE,
        "source": {
            "build_id": ctx.build_dir.name,
            "build_content_hash": ctx.build_manifest["content_hash"],
            "split_id": ctx.split_dir.name,
            "split_content_hash": ctx.split_manifest["content_hash"],
            "assignments_sha256": split_files["assignments.jsonl"]["sha256"],
        },
        "sample": ctx.sample_spec(sample),
        "operators": {
            "config_hash": ctx.operators_hash,
            "versions": {op.spec.operator_id: op.spec.version for op in ctx.operators},
            "lexicon_version": ctx.lexicon.lexicon_version,
            "variants_per_item_operator": ctx.operators_config.variants_per_item_operator,
        },
        "versions": {
            "analyzer": ctx.analyzer_id,
            "checks": CHECKS_VERSION,
            "query_text": QUERY_TEXT_VERSION,
            "normalization": NORMALIZATION_VERSION,
            "record_schema": "cqdp-intervention-record-v1",
        },
        "seed": {"global": ctx.seed, "generation": None},
        "counts": {
            "records": len(records),
            "primary_records": len(primary),
            "secondary_records": len(secondary),
            "by_operator": _operator_counts(records),
        },
    }
    set_dir = set_dir_for(ctx, sample)
    volatile = phase2_volatile(ctx.root, {"timing_seconds": {"generate": round(elapsed, 3)}})
    manifest, status = write_artifact(
        set_dir, SET_KIND, set_dir.name, files, deterministic, volatile
    )
    return StageResult(set_dir, manifest, status)


# --- features -----------------------------------------------------------------------


def query_texts(records: Sequence[VariantRecord]) -> tuple[dict[str, str], list[FeatureLineage]]:
    texts: dict[str, str] = {}
    lineage: list[FeatureLineage] = []
    seen_originals: set[str] = set()
    for r in records:
        base = {
            "schema_version": LINEAGE_SCHEMA,
            "item_id": r.item_id,
            "family_id": r.family_id,
            "leakage_group_id": r.leakage_group_id,
            "partition": r.partition,
        }
        if r.item_id not in seen_originals:
            seen_originals.add(r.item_id)
            key = query_key(r.original_question_preprocessed)
            texts[key] = r.original_question_preprocessed
            lineage.append(
                FeatureLineage.model_validate(
                    {
                        **base,
                        "query_key": key,
                        "role": "original",
                        "variant_id": None,
                        "operator_id": None,
                        "track": None,
                    }
                )
            )
        if r.transformed_question is not None and r.operator_id != "ORIGINAL":
            key = query_key(r.transformed_question)
            texts[key] = r.transformed_question
            lineage.append(
                FeatureLineage.model_validate(
                    {
                        **base,
                        "query_key": key,
                        "role": "variant",
                        "variant_id": r.variant_id,
                        "operator_id": r.operator_id,
                        "track": r.track,
                    }
                )
            )
    lineage.sort(key=lambda x: (x.query_key, x.item_id, x.variant_id or ""))
    return texts, lineage


def run_features(ctx: Phase2Context, sample: str) -> StageResult:
    set_dir = set_dir_for(ctx, sample)
    records = load_variants(set_dir)
    texts, lineage = query_texts(records)
    keys = sorted(texts)
    started = time.perf_counter()
    rows = ctx.extractor.extract_many([texts[k] for k in keys])
    elapsed = time.perf_counter() - started
    for key, row in zip(keys, rows, strict=True):
        if row.query_key != key:
            raise ArtifactError("feature row key does not match its query")
    unavailable = Counter(f for row in rows for f in row.unavailable)
    files = {
        "features.jsonl": jsonl_bytes(r.model_dump(mode="json") for r in rows),
        "lineage.jsonl": jsonl_bytes(x.model_dump(mode="json") for x in lineage),
        "feature_registry.json": manifest_bytes(
            {
                "registry_version": REGISTRY_VERSION,
                "features": registry_definition(),
                "literature": literature_definition(),
            }
        ),
    }
    deterministic = {
        "scope": SCOPE_NOTE,
        "intervention_set": {
            "set_id": set_dir.name,
            "content_hash": load_manifest(set_dir, SET_KIND)["content_hash"],
        },
        "feature_set": {
            "feature_set_id": ctx.extractor.feature_set_id,
            "registry_version": REGISTRY_VERSION,
            "registry_hash": registry_hash(),
            "query_text_version": QUERY_TEXT_VERSION,
            "analyzer": ctx.extractor.analyzer_id,
            "frequency": ctx.extractor.frequency_id,
        },
        "separation": "features.jsonl holds query-derived values keyed by query_key only; "
        "lineage.jsonl holds research metadata and is never part of the feature vector",
        "counts": {
            "queries": len(rows),
            "lineage_rows": len(lineage),
            "original_queries": sum(1 for x in lineage if x.role == "original"),
            "variant_rows": sum(1 for x in lineage if x.role == "variant"),
            "unavailable_by_feature": dict(sorted(unavailable.items())),
        },
    }
    directory = features_dir_for(ctx, sample)
    volatile = phase2_volatile(
        ctx.root,
        {
            "timing_seconds": {"extract": round(elapsed, 3)},
            "throughput_queries_per_second": round(len(rows) / elapsed, 2) if elapsed else None,
        },
    )
    manifest, status = write_artifact(
        directory, FEATURES_KIND, directory.name, files, deterministic, volatile
    )
    return StageResult(directory, manifest, status)


def load_features(directory: Path) -> tuple[dict[str, QueryFeatures], list[FeatureLineage]]:
    load_manifest(directory, FEATURES_KIND)
    rows: list[QueryFeatures] = _models(directory / "features.jsonl", QueryFeatures)
    lineage: list[FeatureLineage] = _models(directory / "lineage.jsonl", FeatureLineage)
    return {r.query_key: r for r in rows}, lineage


# --- validate -----------------------------------------------------------------------


def _final_state(record: VariantRecord, manipulation: str, leakage: str) -> dict[str, Any]:
    if record.eligibility_status == "inapplicable":
        return {"validation_state": "inapplicable", "rejection_reasons": []}
    reasons = list(record.rejection_reasons)
    if record.operator_id != "ORIGINAL" and manipulation != "passed":
        reasons.append(f"manipulation_check:{manipulation}")
    if leakage == "confirmed_injection":
        reasons.append("answer_injection_confirmed")
    state = "automated_checks_failed" if reasons else "automated_checks_passed"
    return {"validation_state": state, "rejection_reasons": reasons}


def run_validate(ctx: Phase2Context, sample: str) -> StageResult:
    set_dir = set_dir_for(ctx, sample)
    records = load_variants(set_dir)
    features_dir = features_dir_for(ctx, sample)
    features, _ = load_features(features_dir)
    sources = {i.record.item_id: i.record for i in ctx.training_items}
    operators = {op.spec.operator_id: op.spec for op in ctx.operators}
    statuses: list[dict[str, Any]] = []
    manipulation_rows: list[dict[str, Any]] = []
    leakage_rows: list[dict[str, Any]] = []
    for r in records:
        manipulation, leakage = "not_run", "not_run"
        if r.transformed_question is not None:
            spec = operators[r.operator_id]
            original = features[query_key(r.original_question_preprocessed)]
            candidate = features[query_key(r.transformed_question)]
            result = check_manipulation(spec, original, candidate)
            manipulation = result.status
            manipulation_rows.append(
                {
                    "variant_id": r.variant_id,
                    "operator_id": r.operator_id,
                    "track": r.track,
                    "item_id": r.item_id,
                    "leakage_group_id": r.leakage_group_id,
                    "status": result.status,
                    "targets": [t.as_dict() for t in result.targets],
                    "deltas": result.deltas,
                    "categorical_changes": result.categorical_changes,
                }
            )
            finding = audit_variant(
                sources[r.item_id],
                r.operator_id,
                r.original_question_preprocessed,
                r.transformed_question,
            )
            leakage = finding.finding
            leakage_rows.append(
                {"variant_id": r.variant_id, "operator_id": r.operator_id, **finding.as_dict()}
            )
        update = {
            "manipulation_check_status": manipulation,
            "leakage_finding": leakage,
            **_final_state(r, manipulation, leakage),
        }
        statuses.append(
            VariantRecord.model_validate({**r.model_dump(), **update}).model_dump(mode="json")
        )
    counts: dict[str, Any] = {}
    for operator_id in dict.fromkeys(s["operator_id"] for s in statuses):
        rows = [s for s in statuses if s["operator_id"] == operator_id]
        generated = [s for s in rows if s["variant_id"] is not None]
        counts[operator_id] = {
            "track": rows[0]["track"],
            "source_items": len(rows),
            "eligible": len(generated),
            "semantic_checks_passed": sum(
                1 for s in generated if s["automated_check_status"] == "passed"
            ),
            "manipulation": dict(
                sorted(Counter(s["manipulation_check_status"] for s in generated).items())
            ),
            "leakage": dict(sorted(Counter(s["leakage_finding"] for s in generated).items())),
            "automated_checks_passed": sum(
                1 for s in rows if s["validation_state"] == "automated_checks_passed"
            ),
            "automated_checks_failed": sum(
                1 for s in rows if s["validation_state"] == "automated_checks_failed"
            ),
            "rejection_reasons": dict(
                sorted(Counter(x for s in rows for x in s["rejection_reasons"]).items())
            ),
            "human_validated": 0,
        }
    files = {
        "variant_status.jsonl": jsonl_bytes(statuses),
        "manipulation_checks.jsonl": jsonl_bytes(manipulation_rows),
        "leakage_audit.jsonl": jsonl_bytes(leakage_rows),
    }
    deterministic = {
        "scope": SCOPE_NOTE,
        "inputs": {
            "set_id": set_dir.name,
            "set_content_hash": load_manifest(set_dir, SET_KIND)["content_hash"],
            "features_id": features_dir.name,
            "features_content_hash": load_manifest(features_dir, FEATURES_KIND)["content_hash"],
            "references_from_build": ctx.build_manifest["content_hash"],
        },
        "versions": {"manipulation": MANIPULATION_VERSION, "leakage": LEAKAGE_VERSION},
        "note": "automated_checks_passed is automated evidence only; no variant is human "
        "validated until real annotations are imported",
        "counts": counts,
    }
    directory = validation_dir_for(ctx, sample)
    manifest, status = write_artifact(
        directory,
        VALIDATION_KIND,
        directory.name,
        files,
        deterministic,
        phase2_volatile(ctx.root),
    )
    return StageResult(directory, manifest, status)


def load_validation(
    directory: Path,
) -> tuple[list[VariantRecord], list[dict[str, Any]], list[dict[str, Any]]]:
    load_manifest(directory, VALIDATION_KIND)
    statuses: list[VariantRecord] = _models(directory / "variant_status.jsonl", VariantRecord)
    manipulation = [
        json.loads(line)
        for line in (directory / "manipulation_checks.jsonl").read_bytes().splitlines()
    ]
    leakage = [
        json.loads(line) for line in (directory / "leakage_audit.jsonl").read_bytes().splitlines()
    ]
    return statuses, manipulation, leakage


def group_by(rows: Sequence[dict[str, Any]], key: str) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        out[row[key]].append(row)
    return out
