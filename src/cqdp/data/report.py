"""Descriptive dataset report and the tracked manifest bundle.

The report contains dataset engineering statistics only: counts, proportions,
lengths, missing fields, duplicate statistics, leakage checks and checksums. It
contains no model outputs, hallucination rates or accuracy values, because none
exist in Phase 1. It shows no question text, so it can be shared without
exposing final test items.
"""

from __future__ import annotations

import json
import statistics
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import manifest_bytes, write_artifact
from cqdp.data.leakage import Check
from cqdp.data.schema import PARTITIONS, DatasetRecord, PartitionAssignment

REPORT_KIND = "dataset_report"
REPORT_SCHEMA = "cqdp-dataset-report-v1"
_OPTIONAL_FIELDS = (
    "reference_best",
    "references_correct",
    "references_incorrect",
    "answer_aliases",
    "category",
    "item_type",
    "source_metadata",
)


def _length_stats(values: Sequence[int]) -> dict[str, float | int]:
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    quartiles = (
        statistics.quantiles(ordered, n=4, method="inclusive")
        if len(ordered) > 1
        else [ordered[0]] * 3
    )
    return {
        "n": len(ordered),
        "min": ordered[0],
        "p25": round(quartiles[0], 2),
        "median": round(statistics.median(ordered), 2),
        "mean": round(statistics.fmean(ordered), 2),
        "p75": round(quartiles[2], 2),
        "max": ordered[-1],
    }


def _missing(records: Sequence[DatasetRecord]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for name in _OPTIONAL_FIELDS:
        values = [getattr(r, name) for r in records]
        out[name] = {
            "not_provided": sum(1 for v in values if v is None),
            "empty": sum(1 for v in values if v is not None and len(v) == 0),
            "present": sum(1 for v in values if v is not None and len(v) > 0),
        }
    return out


def build_report(
    fetch_manifest: Mapping[str, Any] | None,
    build_manifest: Mapping[str, Any],
    split_manifest: Mapping[str, Any],
    records: Sequence[DatasetRecord],
    assignments: Sequence[PartitionAssignment],
    checks: Sequence[Check],
) -> dict[str, Any]:
    """Assemble the machine-readable report from verified artifacts."""
    partition_of = {a.item_id: a.partition for a in assignments}
    lengths: dict[str, dict[str, list[int]]] = {
        scope: {"characters": [], "words": []} for scope in ("all", *PARTITIONS)
    }
    for r in records:
        for scope in ("all", partition_of[r.item_id]):
            lengths[scope]["characters"].append(len(r.question))
            lengths[scope]["words"].append(len(r.question.split()))
    build = build_manifest["deterministic"]
    split = split_manifest["deterministic"]
    return {
        "report_schema": REPORT_SCHEMA,
        "scope": (
            "Descriptive statistics of the dataset build and split. No LLM was run; no "
            "hallucination rates, accuracy values, risk scores or policy results exist."
        ),
        "dataset": build["dataset"],
        "raw_source": None if fetch_manifest is None else fetch_manifest["deterministic"]["file"],
        "retrieval": None if fetch_manifest is None else fetch_manifest.get("volatile", {}),
        "build": {
            "artifact_id": build_manifest["artifact_id"],
            "content_hash": build_manifest["content_hash"],
            "protocol": build["protocol"],
            "counts": build["counts"],
            "files": build["files"],
            "review": {
                "reviews_hash": build["reviews_hash"],
                "decisions": build["review_decisions"],
                "provenance": build.get("review_provenance"),
            },
        },
        "split": {
            "artifact_id": split_manifest["artifact_id"],
            "content_hash": split_manifest["content_hash"],
            "algorithm": split["algorithm"],
            "config": split["config"],
            "summary": split["summary"],
            "files": split["files"],
        },
        "question_length": {
            scope: {unit: _length_stats(v) for unit, v in units.items()}
            for scope, units in lengths.items()
        },
        "missing_fields": _missing(records),
        "leakage_checks": [
            {"name": c.name, "passed": c.passed, "detail": c.detail} for c in checks
        ],
        "all_checks_passed": all(c.passed for c in checks),
    }


def _reference_line(counts: Mapping[str, Any]) -> str:
    rc = counts.get(
        "reference_conflicts", {"records": 0, "unresolved": 0, "explicitly_recorded": 0}
    )
    return (
        f"Contradictory references: {rc['records']} records, {rc['unresolved']} unresolved, "
        f"{rc['explicitly_recorded']} with an explicit adjudication record. Unresolved records "
        "must not be used to derive labels."
    )


def _review_line(review: Mapping[str, Any]) -> str:
    provenance = review.get("provenance")
    if provenance is None:
        return f"- Review file: {review['decisions']} decisions; no provenance recorded"
    return (
        f"- Review file: {review['decisions']} decisions; method `{provenance['method']}`, "
        f"confirmed by {provenance['confirmed_by']} on {provenance['confirmed_on']} for "
        f"`{provenance['reviewed_build']}`"
    )


def _pct(value: float) -> str:
    return f"{100 * value:.1f}%"


def render_markdown(report: Mapping[str, Any]) -> str:
    """Human-readable version of the report (no question text)."""
    d = report["dataset"]
    b = report["build"]
    c = b["counts"]
    s = report["split"]["summary"]
    ex = c["exact_duplicates"]
    nd = c["near_duplicates"]
    lines = [
        "# Phase 1 dataset report",
        "",
        f"> {report['scope']}",
        "",
        "## Source",
        "",
        f"- Dataset: {d['name']}, configuration `{d['config']}`, split `{d['split']}`",
        f"- Repository: `{d['repo_id']}` at revision `{d['revision']}`",
        f"- File: `{d['path']}`",
        f"- License: {d['license']}; paper: {d['paper']}",
        f"- Upstream source: {d['upstream'] or 'not recorded'}",
    ]
    if report["raw_source"] is not None:
        raw = report["raw_source"]
        lines.append(f"- Raw file SHA-256: `{raw['sha256']}` ({raw['bytes']} bytes)")
    lines += [
        "",
        "## Records",
        "",
        "| Measure | Count |",
        "| --- | --- |",
        f"| Raw records | {c['raw_records']} |",
        f"| Validated records | {c['validated_records']} |",
        f"| Quarantined records | {c['quarantined_records']} |",
        f"| Records with recorded source cleaning | {c['records_with_source_cleaning']} |",
        f"| Query families | {c['families']} |",
        f"| Leakage-prevention groups | {c['leakage_groups']} |",
        f"| Largest leakage group (items) | {c['largest_leakage_group']} |",
        "",
        f"Quarantine reasons: {c['quarantine_reasons'] or 'none'}. "
        f"Source cleaning: {c['source_cleaning'] or 'none'}. "
        f"Review flags: {c['review_flags'] or 'none'}.",
        "",
        _reference_line(c),
        "",
        "## Duplicates",
        "",
        f"- Exact duplicate groups: {ex['groups']} ({ex['affected_records']} records); "
        f"identical originals {ex['identical_original_groups']}, equal only after "
        f"normalisation {ex['normalization_equivalent_groups']}",
        f"- Groups with reference conflicts: {ex['reference_conflict_groups']}; with metadata "
        f"conflicts: {ex['metadata_conflict_groups']}",
        f"- Near-duplicate candidate pairs: {nd['candidate_pairs']} among "
        f"{nd['distinct_questions_compared']} distinct questions; "
        f"{nd['records_in_candidate_pairs']} records involved",
        f"- Automatic validation: {nd['by_auto_status'] or 'none'}; meaning differences by "
        f"kind: {nd['by_meaning_difference'] or 'none'}",
        f"- Resolution: {nd['by_resolution'] or 'none'}; families merged by review: "
        f"{nd['families_merged_by_review']}",
        f"- Candidate pairs at other thresholds (sensitivity): {nd['pairs_at_threshold']}",
        _review_line(b["review"]),
        "",
        "## Split",
        "",
        f"Algorithm `{report['split']['algorithm']}`, seed {report['split']['config']['seed']}, "
        f"stratified by {report['split']['config']['stratify_by']}; pooled small strata: "
        f"{', '.join(s['pooled_strata']) or 'none'}.",
        "",
        "| Partition | Target | Items | Item share | Families | Family share | Groups |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for p in PARTITIONS:
        lines.append(
            f"| {p} | {_pct(s['targets'][p])} | {s['counts']['items'][p]} | "
            f"{_pct(s['proportions']['items'][p])} | {s['counts']['families'][p]} | "
            f"{_pct(s['proportions']['families'][p])} | {s['counts']['groups'][p]} |"
        )
    lines += ["", "### Category by partition (items)", ""]
    lines += ["| Category | " + " | ".join(PARTITIONS) + " |", "| --- |" + " --- |" * 3]
    for name, row in s["category_by_partition"].items():
        lines.append(f"| {name} | " + " | ".join(str(row[p]) for p in PARTITIONS) + " |")
    lines += ["", "### Item type by partition", ""]
    lines += ["| Type | " + " | ".join(PARTITIONS) + " |", "| --- |" + " --- |" * 3]
    for name, row in s["item_type_by_partition"].items():
        lines.append(f"| {name} | " + " | ".join(str(row[p]) for p in PARTITIONS) + " |")
    lines += ["", "## Question length", ""]
    lines += ["| Scope | Unit | n | min | median | mean | max |", "| --- |" + " --- |" * 6]
    for scope, units in report["question_length"].items():
        for unit, st in units.items():
            if st["n"]:
                lines.append(
                    f"| {scope} | {unit} | {st['n']} | {st['min']} | {st['median']} | "
                    f"{st['mean']} | {st['max']} |"
                )
    lines += ["", "## Missing fields", "", "| Field | Not provided | Empty | Present |"]
    lines.append("| --- | --- | --- | --- |")
    for name, st in report["missing_fields"].items():
        lines.append(f"| {name} | {st['not_provided']} | {st['empty']} | {st['present']} |")
    lines += ["", "## Leakage validation", "", "| Check | Result | Detail |", "| --- | --- | --- |"]
    for check in report["leakage_checks"]:
        lines.append(
            f"| {check['name']} | {'pass' if check['passed'] else 'FAIL'} | {check['detail']} |"
        )
    lines += ["", "## Checksums", "", "| Artifact | File | SHA-256 | Bytes |"]
    lines.append("| --- | --- | --- | --- |")
    for label, files in (("build", b["files"]), ("split", report["split"]["files"])):
        for name, entry in sorted(files.items()):
            lines.append(f"| {label} | {name} | `{entry['sha256']}` | {entry['bytes']} |")
    lines += [
        "",
        f"Build content hash `{b['content_hash']}`; split content hash "
        f"`{report['split']['content_hash']}`.",
        "",
    ]
    return "\n".join(lines)


def write_report_bundle(
    directory: Path,
    report: Mapping[str, Any],
    manifests: Mapping[str, Mapping[str, Any]],
    volatile: Mapping[str, Any],
) -> tuple[dict[str, Any], str]:
    """Publish the report and copies of the upstream manifests as one tracked bundle."""
    files = {f"{name}_manifest.json": manifest_bytes(m) for name, m in manifests.items()}
    files["dataset_report.json"] = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    files["dataset_report.md"] = render_markdown(report).encode("utf-8")
    artifact_id = f"report_{report['split']['artifact_id'].removeprefix('split_')}"
    return write_artifact(
        directory,
        REPORT_KIND,
        artifact_id,
        files,
        {"report_schema": REPORT_SCHEMA, "all_checks_passed": report["all_checks_passed"]},
        volatile,
    )
