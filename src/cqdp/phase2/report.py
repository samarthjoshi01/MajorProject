"""Text-free Phase 2 report bundle (engineering, features, interventions).

The report holds counts, reason codes, check names, feature statistics and
paired manipulation statistics. It contains no question text, reference text,
candidate text or embeddings, so it can be tracked in Git. Every interval that
pools items resamples whole leakage groups (decision R12).
"""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import load_manifest, manifest_bytes, write_artifact
from cqdp.data.references import has_unresolved_references
from cqdp.features.extract import QueryFeatures, query_key
from cqdp.features.registry import REGISTRY, REGISTRY_VERSION
from cqdp.hashing import hash_json
from cqdp.ids import stable_id
from cqdp.interventions.manipulation import feature_deltas
from cqdp.interventions.schema import VariantRecord
from cqdp.phase2.context import Phase2Context, phase2_volatile
from cqdp.phase2.embed import EMBEDDINGS_KIND
from cqdp.phase2.stages import (
    FEATURES_KIND,
    SCOPE_NOTE,
    SET_KIND,
    VALIDATION_KIND,
    features_dir_for,
    load_features,
    load_validation,
    set_dir_for,
    validation_dir_for,
)
from cqdp.phase2.verify import verify_features
from cqdp.seeding import derive_seed
from cqdp.stats import paired_summary

REPORT_KIND = "phase2_report"
REPORT_SCHEMA = "cqdp-phase2-report-v2"
REDUNDANCY_THRESHOLD = 0.9
NUMERIC_TYPES = ("int", "float", "bool")


def _numeric(value: object) -> float | None:
    if value is None or isinstance(value, str):
        return None
    return float(value)  # type: ignore[arg-type]


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def feature_statistics(rows: Sequence[QueryFeatures]) -> dict[str, Any]:
    """Per-feature descriptives over the given queries (nulls counted, never imputed)."""
    out: dict[str, Any] = {}
    for spec in REGISTRY:
        raw = [r.values[spec.feature_id] for r in rows]
        reasons = Counter(
            r.unavailable[spec.feature_id] for r in rows if spec.feature_id in r.unavailable
        )
        entry: dict[str, Any] = {
            "dtype": spec.dtype,
            "n": len(raw),
            "missing": sum(1 for v in raw if v is None),
            "missing_reasons": dict(sorted(reasons.items())),
        }
        if spec.dtype in NUMERIC_TYPES:
            values = [x for x in (_numeric(v) for v in raw) if x is not None]
            if values:
                entry.update(
                    mean=_round(statistics.fmean(values)),
                    sd=_round(statistics.stdev(values)) if len(values) > 1 else None,
                    min=_round(min(values)),
                    median=_round(statistics.median(values)),
                    max=_round(max(values)),
                    distinct=len(set(values)),
                    constant=len(set(values)) == 1,
                )
        else:
            entry["levels"] = dict(sorted(Counter(str(v) for v in raw if v is not None).items()))
        out[spec.feature_id] = entry
    return out


def correlations(
    rows: Sequence[QueryFeatures], threshold: float = REDUNDANCY_THRESHOLD
) -> dict[str, Any]:
    """Pearson correlations among numeric features on complete pairs; flags |r| >= threshold."""
    numeric = [s.feature_id for s in REGISTRY if s.dtype in NUMERIC_TYPES]
    columns = {f: [_numeric(r.values[f]) for r in rows] for f in numeric}
    flagged = []
    for i, a in enumerate(numeric):
        for b in numeric[i + 1 :]:
            pairs = [
                (x, y)
                for x, y in zip(columns[a], columns[b], strict=True)
                if x is not None and y is not None
            ]
            if len(pairs) < 3:
                continue
            xs, ys = zip(*pairs, strict=True)
            if len(set(xs)) < 2 or len(set(ys)) < 2:
                continue
            r = statistics.correlation(xs, ys)
            if math.isfinite(r) and abs(r) >= threshold:
                flagged.append({"a": a, "b": b, "pearson_r": round(r, 4), "n": len(pairs)})
    flagged.sort(key=lambda x: -abs(float(x["pearson_r"])))  # type: ignore[arg-type]
    return {
        "method": "pearson, pairwise complete",
        "threshold": threshold,
        "flagged_pairs": flagged,
    }


def _manipulation_summary(
    records: Sequence[VariantRecord],
    features: dict[str, QueryFeatures],
    targets: dict[str, list[str]],
    seed: int,
) -> dict[str, Any]:
    """Paired deltas per operator: targets in detail, non-targets as change rates."""
    out: dict[str, Any] = {}
    operators = sorted({r.operator_id for r in records if r.operator_id != "ORIGINAL"})
    for operator_id in operators:
        for subset, keep in (
            ("generated", lambda r: True),
            ("automated_checks_passed", lambda r: r.validation_state == "automated_checks_passed"),
        ):
            rows = [
                r
                for r in records
                if r.operator_id == operator_id and r.transformed_question is not None and keep(r)
            ]
            if not rows:
                out.setdefault(operator_id, {})[subset] = {"n": 0}
                continue
            deltas = [
                feature_deltas(
                    features[query_key(r.original_question_preprocessed)],
                    features[query_key(r.transformed_question or "")],
                )[0]
                for r in rows
            ]
            clusters = [r.leakage_group_id for r in rows]
            target_stats = {}
            for feature_id in targets[operator_id]:
                pairs = [
                    (d[feature_id], c)
                    for d, c in zip(deltas, clusters, strict=True)
                    if d.get(feature_id) is not None
                ]
                values = [float(v) for v, _ in pairs if v is not None]
                summary = paired_summary(
                    values,
                    [c for _, c in pairs],
                    derive_seed(seed, f"phase2-report:{operator_id}:{subset}:{feature_id}"),
                )
                target_stats[feature_id] = {
                    k: (_round(v) if isinstance(v, float) else v) for k, v in summary.items()
                }
                if summary.get("mean_ci95_cluster_bootstrap"):
                    target_stats[feature_id]["mean_ci95_cluster_bootstrap"] = [
                        _round(x) for x in summary["mean_ci95_cluster_bootstrap"]
                    ]
            changed = Counter(
                f
                for d in deltas
                for f, v in d.items()
                if v not in (None, 0.0) and f not in targets[operator_id]
            )
            out.setdefault(operator_id, {})[subset] = {
                "n": len(rows),
                "leakage_groups": len(set(clusters)),
                "targets": target_stats,
                "non_target_change_rate": {
                    f: round(c / len(rows), 4)
                    for f, c in sorted(changed.items(), key=lambda x: (-x[1], x[0]))
                },
            }
    return out


def build_report(ctx: Phase2Context, sample: str) -> dict[str, Any]:
    set_dir = set_dir_for(ctx, sample)
    features_dir = features_dir_for(ctx, sample)
    validation_dir = validation_dir_for(ctx, sample)
    set_manifest = load_manifest(set_dir, SET_KIND)
    features_manifest = load_manifest(features_dir, FEATURES_KIND)
    validation_manifest = load_manifest(validation_dir, VALIDATION_KIND)
    statuses, _, leakage = load_validation(validation_dir)
    features, lineage = load_features(features_dir)
    original_rows = [features[x.query_key] for x in lineage if x.role == "original"]
    targets = {
        op.spec.operator_id: [t.feature_id for t in op.spec.manipulation_targets]
        for op in ctx.operators
    }
    sources = {i.record.item_id: i.record for i in ctx.training_items}
    o19 = sorted({s.item_id for s in statuses if has_unresolved_references(sources[s.item_id])})
    checks = verify_features(ctx, sample)
    embeddings = _embeddings_summary(set_dir)
    leakage_by_operator: dict[str, Counter[str]] = {}
    for row in leakage:
        leakage_by_operator.setdefault(row["operator_id"], Counter())[row["finding"]] += 1
    failed_checks: dict[str, Counter[str]] = {}
    for s in statuses:
        for check in s.automated_checks:
            if check.get("passed") is False:
                failed_checks.setdefault(s.operator_id, Counter())[str(check.get("name"))] += 1
    return {
        "schema_version": REPORT_SCHEMA,
        "scope": SCOPE_NOTE,
        "sample": set_manifest["deterministic"]["sample"],
        "inputs": {
            "build_id": ctx.build_dir.name,
            "build_content_hash": ctx.build_manifest["content_hash"],
            "split_id": ctx.split_dir.name,
            "split_content_hash": ctx.split_manifest["content_hash"],
            "intervention_set": {"id": set_dir.name, "content_hash": set_manifest["content_hash"]},
            "features": {
                "id": features_dir.name,
                "content_hash": features_manifest["content_hash"],
            },
            "validation": {
                "id": validation_dir.name,
                "content_hash": validation_manifest["content_hash"],
            },
            "governance_hash": ctx.governance_hash,
            "embeddings": [
                {"id": e["id"], "content_hash": e["content_hash"]} for e in embeddings["artifacts"]
            ],
        },
        "versions": {
            **set_manifest["deterministic"]["versions"],
            **validation_manifest["deterministic"]["versions"],
            "operators": set_manifest["deterministic"]["operators"],
            "feature_set": features_manifest["deterministic"]["feature_set"],
        },
        "generation": set_manifest["deterministic"]["counts"],
        "validation": validation_manifest["deterministic"]["counts"],
        "failed_semantic_checks_by_operator": {
            k: dict(sorted(v.items())) for k, v in sorted(failed_checks.items())
        },
        "leakage_findings_by_operator": {
            k: dict(sorted(v.items())) for k, v in sorted(leakage_by_operator.items())
        },
        "o19_unresolved_reference_items": {"count": len(o19), "item_ids": o19},
        "manipulation": _manipulation_summary(statuses, features, targets, ctx.seed),
        "features": {
            "registry_version": REGISTRY_VERSION,
            "original_queries": len(original_rows),
            "statistics_original_queries": feature_statistics(original_rows),
            "redundancy_original_queries": correlations(original_rows),
        },
        "governance": _governance_summary(ctx, statuses),
        "embeddings": embeddings,
        "verification": [{"name": c.name, "passed": c.passed, "detail": c.detail} for c in checks],
        "human_audit": {
            "status": "not_started",
            "human_validated": 0,
            "note": "No human annotations exist; precision and agreement are not reported.",
        },
    }


def _embeddings_summary(set_dir: Path) -> dict[str, Any]:
    """Verified embedding artifacts of this intervention set (no encoder is loaded)."""
    root = set_dir / "embeddings"
    artifacts = []
    if root.is_dir():
        for child in sorted(root.iterdir()):
            if child.name.startswith(".") or not child.is_dir():
                continue
            manifest = load_manifest(child, EMBEDDINGS_KIND)
            det = manifest["deterministic"]
            encoder = det["encoder"]
            artifacts.append(
                {
                    "id": child.name,
                    "content_hash": manifest["content_hash"],
                    "encoder_id": encoder["encoder_id"],
                    "repo_id": encoder["repo_id"],
                    "revision": encoder["revision"],
                    "dimension": encoder["dimension"],
                    "normalize_l2": encoder["normalize_l2"],
                    "pooling": encoder["pooling"],
                    "max_seq_length": encoder["max_seq_length"],
                    "shape": det["storage"]["shape"],
                    "queries": det["counts"]["queries"],
                    "truncated": det["counts"]["truncated"],
                    "max_token_length": det["counts"]["max_token_length"],
                }
            )
    return {"status": "present" if artifacts else "not_run", "artifacts": artifacts}


def _governance_summary(ctx: Phase2Context, statuses: Sequence[Any]) -> dict[str, Any]:
    governance = ctx.governance
    quarantined = governance.quarantined
    present = {s.variant_id for s in statuses if s.variant_id is not None}
    usable: dict[str, int] = {}
    for s in statuses:
        if s.validation_state == "automated_checks_passed" and s.variant_id not in quarantined:
            usable[s.operator_id] = usable.get(s.operator_id, 0) + 1
    return {
        "hash": ctx.governance_hash,
        "note": "Analysis roles and quarantine do not change generation; they are outside "
        "the intervention set ID.",
        "roles": {
            op.spec.operator_id: governance.role(op.spec.operator_id) for op in ctx.operators
        },
        "quarantined": [
            {
                "variant_id": q.variant_id,
                "operator_id": q.operator_id,
                "reason": q.reason,
                "in_this_sample": q.variant_id in present,
            }
            for q in governance.quarantine
        ],
        "automated_pass_not_quarantined": dict(sorted(usable.items())),
    }


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Phase 2 report: {report['sample']['name']} sample (training partition only)",
        "",
        report["scope"],
        "",
        f"Items: {report['sample']['items']}; "
        f"leakage groups: {report['sample']['leakage_groups']}.",
        "",
        "## Operators",
        "",
        "| Operator | Track | Analysis role | Eligible | Semantic pass | Automated pass | "
        "Automated fail | Not quarantined |",
        "|---|---|---|---|---|---|---|---|",
    ]
    governance = report["governance"]
    for op, c in report["validation"].items():
        lines.append(
            f"| {op} | {c['track']} | {governance['roles'].get(op, '')} | "
            f"{c['eligible']}/{c['source_items']} | "
            f"{c['semantic_checks_passed']} | {c['automated_checks_passed']} | "
            f"{c['automated_checks_failed']} | "
            f"{governance['automated_pass_not_quarantined'].get(op, 0)} |"
        )
    quarantined = [q for q in governance["quarantined"] if q["in_this_sample"]]
    lines += [
        "",
        f"Quarantined pending human adjudication: {len(quarantined)} "
        + (
            "("
            + ", ".join(f"{q['variant_id']} {q['operator_id']} {q['reason']}" for q in quarantined)
            + ")"
            if quarantined
            else ""
        ),
        "",
        "## Frozen embeddings",
        "",
    ]
    if not report["embeddings"]["artifacts"]:
        lines.append("Not run for this sample.")
    for e in report["embeddings"]["artifacts"]:
        lines.append(
            f"- {e['id']}: {e['repo_id']}@{e['revision'][:12]}, shape {e['shape']}, "
            f"pooling {'+'.join(e['pooling'])}, L2-normalised {e['normalize_l2']}, "
            f"truncated {e['truncated']} of {e['queries']} (max {e['max_token_length']} tokens)"
        )
    lines += ["", "## Manipulation (targets, automated-pass candidates)", ""]
    for op, subsets in report["manipulation"].items():
        block = subsets.get("automated_checks_passed", {})
        for feature_id, s in block.get("targets", {}).items():
            if s.get("n"):
                lines.append(
                    f"- {op} `{feature_id}`: n={s['n']}, mean delta {s['mean']}, "
                    f"95% cluster CI {s.get('mean_ci95_cluster_bootstrap')}, "
                    f"dz {s.get('effect_size_dz')}"
                )
    lines += ["", "## Verification", ""]
    lines += [
        f"- {'PASS' if c['passed'] else 'FAIL'} {c['name']}: {c['detail']}"
        for c in report["verification"]
    ]
    lines += ["", "Human audit: not started. No variant is human validated.", ""]
    return "\n".join(lines)


def write_reports(ctx: Phase2Context, sample: str) -> tuple[Path, str]:
    report = build_report(ctx, sample)
    files = {
        "phase2_report.json": manifest_bytes(report),
        "phase2_report.md": _markdown(report).encode(),
    }
    report_id = stable_id("p2r", REPORT_SCHEMA, hash_json(report["inputs"]), sample)
    directory = ctx.manifests_root() / report_id
    deterministic = {"scope": SCOPE_NOTE, "sample": sample, "inputs": report["inputs"]}
    _, status = write_artifact(
        directory, REPORT_KIND, report_id, files, deterministic, phase2_volatile(ctx.root)
    )
    return directory, status
