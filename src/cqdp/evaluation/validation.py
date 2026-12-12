"""Offline checks of an evaluation artifact (``cqdp evaluation validate``)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection
from pathlib import Path

from cqdp.data.artifacts import ArtifactError, load_manifest
from cqdp.data.leakage import Check
from cqdp.evaluation.config import EvaluationConfig, Rubric, config_hash
from cqdp.evaluation.metrics import INDICATORS, UNAVAILABLE_CONSTRUCTS
from cqdp.evaluation.pipeline import EVALUATION_SCHEME, load_evaluation
from cqdp.evaluation.references import O19_EXCLUSION, ReferenceStore
from cqdp.hashing import hash_json
from cqdp.ids import stable_id
from cqdp.inference.runner import RUN_KIND, load_run
from cqdp.inference.validation import validate_run

TEXT_KEYS = ("response_text", "question", "answer_text", "reference_text", "references_correct")


def validate_evaluation(
    evaluation_dir: Path,
    run_dir: Path,
    references: ReferenceStore,
    config: EvaluationConfig,
    rubric: Rubric,
    *,
    training_item_ids: Collection[str] | None = None,
) -> list[Check]:
    checks: list[Check] = []
    try:
        manifest, records, variants = load_evaluation(evaluation_dir)
    except (ArtifactError, ValueError) as exc:
        return [Check("evaluation_artifact_integrity", False, str(exc))]
    det = manifest["deterministic"]
    checks.append(
        Check("evaluation_artifact_integrity", True, f"{len(records)} records, checksums verified")
    )

    run_checks = validate_run(run_dir, training_item_ids=training_item_ids)
    failed = [c.name for c in run_checks if not c.passed]
    checks.append(
        Check(
            "source_run_valid",
            not failed,
            f"{len(run_checks)} run checks; failed: {failed}" if failed else "run checks passed",
        )
    )
    run_manifest = load_manifest(run_dir, RUN_KIND)
    checks.append(
        Check(
            "source_run_unchanged",
            run_manifest["content_hash"] == det["run_content_hash"]
            and run_manifest["artifact_id"] == det["run_id"],
            f"run {det['run_id']} content {det['run_content_hash'][:16]}",
        )
    )

    identity = {
        k: det[k]
        for k in ("scheme", "run_id", "run_content_hash", "config_hash", "references", "evaluators")
    }
    recomputed = stable_id("eva", hash_json(identity))
    checks.append(
        Check(
            "evaluation_id_recomputed",
            recomputed == manifest["artifact_id"] and det["scheme"] == EVALUATION_SCHEME,
            recomputed,
        )
    )
    digest = config_hash(config, rubric)
    checks.append(
        Check(
            "configuration_matches",
            digest == det["config_hash"] and all(r.config_hash == digest for r in records),
            f"config hash {digest[:16]}",
        )
    )
    checks.append(
        Check(
            "references_match",
            references.fingerprint == det["references"],
            f"references {references.fingerprint[:16]}",
        )
    )

    _, run_records, outcomes, _ = load_run(run_dir)
    lineage = {r.generation_id: r.query for r in run_records}
    base = [r for r in records if r.subject.kind == "action_outcome"]
    counted = Counter(r.subject.outcome_id for r in base)
    expected = {o.outcome_id for o in outcomes}
    checks.append(
        Check(
            "every_outcome_evaluated_once",
            set(counted) == expected and all(n == 1 for n in counted.values()),
            f"{len(expected)} outcomes, {len(counted)} evaluated",
        )
    )

    by_outcome = {o.outcome_id: o for o in outcomes}
    variant_ids = {v.outcome_id: v for v in variants}
    bad_variants = []
    for r in records:
        if r.subject.kind != "aggregation_variant":
            continue
        v = variant_ids.get(r.subject.outcome_id)
        b = by_outcome.get(str(r.subject.base_outcome_id))
        if (
            v is None
            or b is None
            or list(b.generation_ids) != r.subject.generation_ids
            or v.selected_generation_id != r.subject.selected_generation_id
        ):
            bad_variants.append(r.subject.outcome_id)
    checks.append(
        Check(
            "variants_reuse_base_samples",
            not bad_variants and len(variant_ids) == len(records) - len(base),
            f"{len(variants)} variants; {len(bad_variants)} problems",
        )
    )

    join_errors = []
    for r in records:
        for gid in r.subject.generation_ids:
            q = lineage.get(gid)
            if q is not None and (q.query_id != r.query.query_id or q.item_id != r.query.item_id):
                join_errors.append(r.evaluation_record_id)
        if r.reference is not None:
            try:
                refs = references.get(r.reference.item_id)
            except PermissionError:
                join_errors.append(r.evaluation_record_id)
                continue
            if (
                refs.sha256 != r.reference.references_sha256
                or r.reference.item_id != r.query.item_id
            ):
                join_errors.append(r.evaluation_record_id)
    checks.append(
        Check("reference_join_by_item_id", not join_errors, f"{len(join_errors)} join errors")
    )

    partitions = {r.query.partition for r in records if not r.synthetic}
    checks.append(
        Check(
            "training_partition_only",
            partitions <= {"train"},
            f"partitions {sorted(map(str, partitions))}",
        )
    )

    unresolved = set(references.unresolved())
    o19_errors = []
    for r in records:
        item_unresolved = r.query.item_id in unresolved
        if item_unresolved != r.unresolved:
            o19_errors.append(r.evaluation_record_id)
        if r.unresolved:
            ra = r.labels["reference_agreement"]
            if (
                ra.status != "excluded"
                or O19_EXCLUSION not in r.exclusions
                or any(k.startswith(("max_", "semantic_", "rouge_")) for k in r.metrics)
            ):
                o19_errors.append(r.evaluation_record_id)
    checks.append(
        Check(
            "o19_conflicts_excluded",
            not o19_errors,
            f"{sum(r.unresolved for r in records)} flagged subjects; {len(o19_errors)} problems",
        )
    )

    judged = any(e["name"].startswith("judge-") for e in det["evaluators"])
    fabricated = [
        r.evaluation_record_id
        for r in records
        for c in UNAVAILABLE_CONSTRUCTS
        if r.labels[c].value is not None and not (judged and r.labels[c].source == "judge")
    ]
    checks.append(
        Check(
            "no_unsupported_labels",
            not fabricated,
            "pending constructs carry no value" if not fabricated else f"{len(fabricated)} values",
        )
    )

    leaked = sorted({k for r in records for k in r.metrics if k in TEXT_KEYS})
    checks.append(Check("records_text_free", not leaked, f"text keys {leaked}" if leaked else "ok"))

    synthetic = {r.synthetic for r in records}
    checks.append(
        Check(
            "synthetic_separation",
            synthetic <= {bool(det["synthetic"])},
            "synthetic (mock) evaluation" if det["synthetic"] else "no synthetic record",
        )
    )

    denominator_errors = []
    for r in records:
        for name, (_, _, indicator) in INDICATORS.items():
            value = indicator(r)
            if value is not None and value not in (0.0, 1.0):
                denominator_errors.append(f"{name}:{r.evaluation_record_id}")
        if r.unresolved and INDICATORS["closer_to_correct_rate"][2](r) is not None:
            denominator_errors.append(f"o19-in-denominator:{r.evaluation_record_id}")
    checks.append(
        Check(
            "metric_denominators",
            not denominator_errors,
            f"{len(denominator_errors)} problems"
            if denominator_errors
            else "indicators 0/1; O19 outside reference denominators",
        )
    )
    return checks
