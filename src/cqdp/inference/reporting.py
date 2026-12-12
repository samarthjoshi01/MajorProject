"""Text-free summaries of a run: counts, tokens, latency, throughput, memory, agreement.

No response text, question text or reference is included, so the report can
be committed. These are engineering measurements, not hallucination results.
"""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import write_artifact
from cqdp.hashing import canonical_json
from cqdp.ids import stable_id
from cqdp.inference.runner import load_run
from cqdp.inference.schemas import ActionOutcome, GenerationRecord

REPORT_KIND = "generation_run_report"
REPORT_SCHEMA = "cqdp-phase3-run-report-v1"


def _stats(values: Sequence[float]) -> dict[str, float | int | None]:
    if not values:
        return {"n": 0, "mean": None, "median": None, "min": None, "max": None}
    return {
        "n": len(values),
        "mean": round(statistics.fmean(values), 4),
        "median": round(statistics.median(values), 4),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def summarize(
    manifest: dict[str, Any],
    records: Sequence[GenerationRecord],
    outcomes: Sequence[ActionOutcome],
    failures: Sequence[Any],
) -> dict[str, Any]:
    by_action: dict[str, list[GenerationRecord]] = defaultdict(list)
    for r in records:
        by_action[r.request.action_id].append(r)
    actions = {}
    for action_id, rows in sorted(by_action.items()):
        actions[action_id] = {
            "generations": len(rows),
            "completion_status": dict(Counter(r.completion_status for r in rows)),
            "termination": dict(Counter(r.termination for r in rows)),
            "input_tokens": _stats([r.request.prompt.input_tokens for r in rows]),
            "output_tokens": _stats([r.generated_tokens for r in rows]),
            "generation_s": _stats([r.measurement.generation_s for r in rows]),
            "output_tokens_per_s": _stats(
                [
                    r.measurement.output_tokens_per_s
                    for r in rows
                    if r.measurement.output_tokens_per_s
                ]
            ),
        }
    action_costs: dict[str, list[float]] = defaultdict(list)
    agreement: dict[str, Counter[str]] = defaultdict(Counter)
    for o in outcomes:
        if o.deployment_cost is not None:
            action_costs[o.action_id].append(o.deployment_cost.total_s)
        agreement[o.action_id][o.aggregation.outcome] += 1
    peaks = [r.measurement.peak_rss_bytes for r in records if r.measurement.peak_rss_bytes]
    det = manifest["deterministic"]
    sessions = manifest["volatile"].get("sessions", [])
    return {
        "schema": REPORT_SCHEMA,
        "kind": "engineering_measurements_not_evaluation",
        "run_id": manifest["artifact_id"],
        "run_content_hash": manifest["content_hash"],
        "experiment_id": det["experiment_id"],
        "synthetic": det["synthetic"],
        "model": {
            k: det["model"][k]
            for k in (
                "backend",
                "repo_id",
                "revision",
                "device_type",
                "dtype",
                "quantization",
                "software",
            )
        },
        "queries": det["queries"]["count"],
        "status": det["status"],
        "totals": {
            "planned_generations": det["counts"]["planned_generations"],
            "successful_records": len(records),
            "failures": len(failures),
            "failure_categories": dict(Counter(f.error_category for f in failures)),
            "completion_status": dict(Counter(r.completion_status for r in records)),
            "reached_max_new_tokens": sum(1 for r in records if r.termination == "max_new_tokens"),
            "action_outcomes": len(outcomes),
            "multi_sample_outcomes": sum(1 for o in outcomes if o.space == "extended"),
            "input_tokens": sum(r.request.prompt.input_tokens for r in records),
            "output_tokens": sum(r.generated_tokens for r in records),
            "generation_s": round(sum(r.measurement.generation_s for r in records), 3),
        },
        "per_action": actions,
        "deployment_cost_per_action_s": {a: _stats(v) for a, v in sorted(action_costs.items())},
        "consistency_outcomes": {
            a: dict(c)
            for a, c in sorted(agreement.items())
            if a in {o.action_id for o in outcomes if o.space == "extended"}
        },
        "memory": {
            "peak_rss_bytes_max": max(peaks) if peaks else None,
            "gpu_peak_allocated_bytes_max": max(
                (r.measurement.gpu_peak_allocated_bytes or 0 for r in records), default=0
            )
            or None,
        },
        "execution_sessions": [
            {
                k: s.get(k)
                for k in (
                    "executed",
                    "cache_hits",
                    "failed",
                    "skipped_failed",
                    "remaining",
                    "interrupted",
                    "generation_s",
                    "model_load_s",
                    "warmup_s",
                )
            }
            for s in sessions
        ],
    }


def markdown(summary: dict[str, Any]) -> str:
    t = summary["totals"]
    m = summary["model"]
    lines = [
        f"# Phase 3 run report: {summary['experiment_id']}",
        "",
        "Engineering measurements only. No correctness, hallucination or quality result.",
        "",
        f"- Run `{summary['run_id']}` ({summary['status']}); synthetic: {summary['synthetic']}",
        f"- Model {m['repo_id']}@{m['revision'][:12]} on "
        f"{m['device_type']} ({m['dtype']}, backend {m['backend']})",
        f"- Queries: {summary['queries']}; planned generations: {t['planned_generations']}; "
        f"records: {t['successful_records']}; failures: {t['failures']}",
        f"- Completion: {t['completion_status']}; "
        f"reached max_new_tokens: {t['reached_max_new_tokens']}",
        f"- Tokens: {t['input_tokens']} input, {t['output_tokens']} output; "
        f"generation time {t['generation_s']} s",
        "",
        "| Action | Gens | Output tokens (mean / max) | Latency s (mean / median) "
        "| Tokens/s (mean) | Hit max |",
        "| --- | ---: | --- | --- | ---: | ---: |",
    ]
    for action_id, a in summary["per_action"].items():
        lines.append(
            f"| {action_id} | {a['generations']} "
            f"| {a['output_tokens']['mean']} / {a['output_tokens']['max']} "
            f"| {a['generation_s']['mean']} / {a['generation_s']['median']} "
            f"| {a['output_tokens_per_s']['mean']} | {a['termination'].get('max_new_tokens', 0)} |"
        )
    lines += [
        "",
        "Deployment cost per action replicate (all samples plus aggregation, seconds):",
        "",
    ]
    for action_id, s in summary["deployment_cost_per_action_s"].items():
        lines.append(f"- {action_id}: mean {s['mean']}, median {s['median']} (n = {s['n']})")
    if summary["consistency_outcomes"]:
        lines += ["", "Consistency outcomes (agreement is not correctness):", ""]
        for action_id, c in summary["consistency_outcomes"].items():
            lines.append(f"- {action_id}: {c}")
    lines += ["", "Execution sessions:", ""]
    for i, s in enumerate(summary["execution_sessions"], 1):
        lines.append(f"- session {i}: {s}")
    return "\n".join(lines) + "\n"


def write_report(run_dir: Path, report_root: Path) -> tuple[Path, str, dict[str, Any]]:
    manifest, records, outcomes, failures = load_run(run_dir)
    summary = summarize(manifest, records, outcomes, failures)
    report_id = stable_id(
        "p3r",
        REPORT_SCHEMA,
        manifest["content_hash"],
        canonical_json(summary["execution_sessions"]),
    )
    directory = (
        report_root
        / manifest["deterministic"]["experiment_id"]
        / manifest["artifact_id"]
        / report_id
    )
    files = {
        "run_report.json": canonical_json(summary).encode() + b"\n",
        "run_report.md": markdown(summary).encode(),
    }
    _, status = write_artifact(
        directory,
        REPORT_KIND,
        report_id,
        files,
        {"schema": REPORT_SCHEMA, "run_id": manifest["artifact_id"]},
        {},
    )
    return directory, status, summary
