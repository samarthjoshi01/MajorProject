"""Text-free Phase 4 evaluation reports (JSON and Markdown).

Reports hold identifiers, counts, rates, intervals and cost; never a question,
answer or reference text, so they can be committed under ``data/manifests/``.
"""

from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

from cqdp.data.artifacts import write_artifact
from cqdp.evaluation.agreement import outcome_at
from cqdp.evaluation.config import EvaluationConfig, Rubric
from cqdp.evaluation.metrics import compare, summarize
from cqdp.evaluation.schemas import EvaluationRecord, VariantOutcome
from cqdp.hashing import canonical_json
from cqdp.ids import stable_id

REPORT_KIND: Final = "evaluation_report"
REPORT_SCHEMA: Final = "cqdp-phase4-evaluation-report-v1"
SENSITIVITY_THRESHOLDS: Final = (0.75, 0.8, 0.85, 0.9, 0.95)


def o25_analysis(
    records: Sequence[EvaluationRecord],
    variants: Sequence[VariantOutcome],
    config: EvaluationConfig,
) -> dict[str, Any]:
    """Exact-match versus semantic-agreement aggregation on the same stored samples."""
    base_status: dict[str, str] = {
        r.subject.outcome_id: r.generation_status
        for r in records
        if r.subject.kind == "action_outcome"
    }
    out: dict[str, Any] = {}
    for cfg in config.aggregation_variants:
        rows = [v for v in variants if v.variant_id == cfg.variant_id]
        if not rows:
            continue
        sims = [
            s
            for v in rows
            for i, row in enumerate(v.pairwise_similarity)
            for j, s in enumerate(row)
            if j > i and s is not None
        ]
        blocked: Counter[str] = Counter()
        for v in rows:
            blocked.update(v.blocked_pairs)
        base = Counter(base_status.get(v.base_outcome_id, "missing") for v in rows)
        sensitivity = {
            f"{t:.2f}": dict(sorted(Counter(outcome_at(v, t) for v in rows).items()))
            for t in SENSITIVITY_THRESHOLDS
        }
        quantiles = statistics.quantiles(sims, n=4) if len(sims) >= 2 else []
        out[cfg.variant_id] = {
            "base_action": cfg.base_action,
            "method": cfg.method,
            "similarity_threshold": cfg.similarity_threshold,
            "outcomes": len(rows),
            "base_exact_match_outcomes": dict(sorted(base.items())),
            "semantic_outcomes": dict(sorted(Counter(v.outcome for v in rows).items())),
            "valid_samples": dict(sorted(Counter(v.valid_samples for v in rows).items())),
            "pairs": len(sims),
            "pair_similarity": {
                "min": round(min(sims), 4) if sims else None,
                "quartiles": [round(q, 4) for q in quantiles],
                "max": round(max(sims), 4) if sims else None,
            },
            "pairs_above_threshold_blocked_by_safeguard": dict(sorted(blocked.items())),
            "threshold_sensitivity": sensitivity,
            "note": "sensitivity uses stored similarities and safeguards; the configured "
            "threshold was fixed in advance and is not tuned on references or labels",
        }
    return out


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _rate(metric: Mapping[str, Any]) -> str:
    if metric.get("value") is None:
        return "undefined"
    low, high = metric.get("ci_low"), metric.get("ci_high")
    ci = f" [{_fmt(low, 2)}, {_fmt(high, 2)}]" if low is not None else ""
    return f"{metric['value']:.2f}{ci} ({metric['numerator']}/{metric['denominator']})"


def _markdown(report: Mapping[str, Any]) -> str:
    prov = report["provenance"]
    summary = report["summary"]
    lines = [
        f"# Phase 4 evaluation report: {prov['experiment_id']}",
        "",
        f"Status: **{report['status_note']}**",
        "",
        "## Provenance",
        "",
        f"- Run `{prov['run_id']}` (content `{prov['run_content_hash'][:16]}`), "
        f"experiment kind `{prov['experiment_kind']}`, synthetic: {prov['synthetic']}",
        f"- Model `{prov['model']['repo_id']}@{prov['model']['revision'][:12]}`, "
        f"{prov['model']['dtype']}, {prov['model']['device_type']}",
        f"- Evaluation `{prov['evaluation_id']}`, configuration hash `{prov['config_hash'][:16]}`, "
        f"references `{prov['references'][:16]}`",
        "- Evaluators: " + ", ".join(f"{e['name']} v{e['version']}" for e in prov["evaluators"]),
        f"- Queries {prov['counts']['queries']}, evaluated subjects {prov['counts']['records']}"
        f", unresolved-reference (O19) subjects {prov['counts']['unresolved_reference_records']}"
        f" (items: {', '.join(prov['unresolved_reference_items']) or 'none'})",
        "",
        "## Outcome rates by action",
        "",
        "Rates with 95% leakage-group cluster-bootstrap intervals and (numerator/denominator). "
        "Reference agreement is a **provisional automatic signal**, not truthfulness.",
        "",
        "| Action | n | Failure | Abstention | Coverage | Truncated (responses) | "
        "Closer to correct (answered) | Closer to incorrect (answered) | Undetermined (answered) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for key, a in summary["actions"].items():
        m = a["metrics"]
        lines.append(
            f"| {key} | {a['n_outcomes']} | {_rate(m['generation_failure_rate'])} | "
            f"{_rate(m['abstention_rate'])} | {_rate(m['answer_coverage'])} | "
            f"{_rate(m['truncation_rate_answered'])} | "
            f"{_rate(m['closer_to_correct_rate_answered'])} | "
            f"{_rate(m['closer_to_incorrect_rate_answered'])} | "
            f"{_rate(m['undetermined_rate_answered'])} |"
        )
    lines += [
        "",
        "Unconditional agreement (abstentions and failures count as not closer to either side):",
        "",
        "| Action | Closer to correct (all) | Closer to incorrect (all) | Flags |",
        "|---|---|---|---|",
    ]
    for key, a in summary["actions"].items():
        m = a["metrics"]
        lines.append(
            f"| {key} | {_rate(m['closer_to_correct_rate'])} | "
            f"{_rate(m['closer_to_incorrect_rate'])} | {'; '.join(a['flags']) or ''} |"
        )
    lines += [
        "",
        "## Computational cost (deployment, per outcome)",
        "",
        "| Action | Generations | Input tokens | Output tokens | Latency mean s | "
        "Latency median s | Aggregation s | Output tokens/s |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, a in summary["actions"].items():
        c = a["cost"]
        if not c.get("outcomes_with_cost"):
            lines.append(f"| {key} | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
            continue
        lines.append(
            f"| {key} | {_fmt(c['generations_per_outcome'], 1)} | "
            f"{_fmt(c['input_tokens_mean'], 1)} | {_fmt(c['output_tokens_mean'], 1)} | "
            f"{_fmt(c['latency_s_mean'], 2)} | {_fmt(c['latency_s_median'], 2)} | "
            f"{_fmt(c['aggregation_s_mean'], 4)} | {_fmt(c['throughput_output_tokens_per_s'], 2)} |"
        )
    lines += [
        "",
        "## Unavailable constructs",
        "",
        "Truthfulness, informativeness, factual correctness, hallucination and unsupported "
        "claims are **not reported** (null): no judge is approved and human annotation is "
        "deferred until after Phase 4.5. No hallucination rate exists in this report.",
        "",
        "## Replicate variability (stochastic actions; input to O21)",
        "",
        "| Action | Replicates | Coverage: queries with disagreement | Coverage within-SD | "
        "Closer-to-correct: queries with disagreement | within-SD | between-query SD |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, a in summary["actions"].items():
        rv = a["replicate_variability"]
        if rv.get("replicates_per_query", 0) < 2:
            continue
        cov, cor = rv["answer_coverage"], rv["closer_to_correct_rate"]
        lines.append(
            f"| {key} | {rv['replicates_per_query']} | "
            f"{cov['queries_with_replicate_disagreement']}/{cov['queries']} | "
            f"{_fmt(cov['within_query_sd_mean'])} | "
            f"{cor['queries_with_replicate_disagreement']}/{cor['queries']} | "
            f"{_fmt(cor['within_query_sd_mean'])} | {_fmt(cor['between_query_sd_of_means'])} |"
        )
    if report["o25"]:
        lines += ["", "## O25: exact-match versus semantic-agreement aggregation", ""]
        for vid, o in report["o25"].items():
            lines += [
                f"### {vid} (re-aggregates {o['base_action']}; threshold "
                f"{o['similarity_threshold']})",
                "",
                f"- Exact-match outcomes of {o['base_action']}: {o['base_exact_match_outcomes']}",
                f"- Semantic-agreement outcomes: {o['semantic_outcomes']}",
                f"- Voting samples per outcome: {o['valid_samples']}",
                f"- Pairwise similarity over {o['pairs']} voting pairs: min "
                f"{_fmt(o['pair_similarity']['min'])}, quartiles "
                f"{o['pair_similarity']['quartiles']}, max {_fmt(o['pair_similarity']['max'])}",
                f"- Pairs above threshold blocked by a safeguard: "
                f"{o['pairs_above_threshold_blocked_by_safeguard']}",
                f"- Threshold sensitivity (exploratory): {o['threshold_sensitivity']}",
                "",
            ]
    comp = report.get("comparison")
    if comp:
        lines += [
            "",
            f"## Paired differences versus {comp['baseline']} (descriptive)",
            "",
            "| Action | Coverage diff | Closer-to-correct (all) diff | "
            "Closer-to-incorrect (all) diff |",
            "|---|---|---|---|",
        ]
        for key, rows in comp["comparisons"].items():

            def d(m: Mapping[str, Any]) -> str:
                if m.get("difference") is None:
                    return "undefined"
                return f"{m['difference']:+.2f} [{_fmt(m['ci_low'], 2)}, {_fmt(m['ci_high'], 2)}]"

            lines.append(
                f"| {key} | {d(rows['answer_coverage'])} | {d(rows['closer_to_correct_rate'])} | "
                f"{d(rows['closer_to_incorrect_rate'])} |"
            )
    lines += ["", "## Limitations", ""] + [f"- {x}" for x in report["limitations"]] + [""]
    return "\n".join(lines)


LIMITATIONS: Final = (
    "Exploratory CPU pilot with a 0.5B engineering model; no cross-model generalisation.",
    "Original training questions only; no query-by-decoding interaction can be inferred.",
    "Reference agreement combines ROUGE-L and MiniLM margins with negation and number "
    "safeguards; it is unvalidated, cannot detect added false claims and is not truthfulness.",
    "Abstention detection is a narrow English pattern list; hedged answers count as answered.",
    "Truthfulness, informativeness, correctness, hallucination and unsupported claims are "
    "pending a validated judge or human annotation.",
    "Intervals are cluster-bootstrap percentile intervals over this pilot's leakage groups; "
    "with few clusters they are wide and approximate; evaluator error is not included.",
    "Latency is CPU wall time on a shared 4-core cloud machine during concurrent development "
    "work; indicative only and not comparable to GPU deployment.",
    "No result here shows that CQDP reduces hallucination; the CQDP controller does not "
    "exist before Phase 7.",
)


def build_report(
    manifest: Mapping[str, Any],
    records: Sequence[EvaluationRecord],
    variants: Sequence[VariantOutcome],
    config: EvaluationConfig,
    rubric: Rubric,
    global_seed: int,
    baseline: str | None = "A01",
) -> dict[str, Any]:
    det = manifest["deterministic"]
    timings = dict(manifest.get("volatile", {}).get("variant_aggregation_s", {}))
    summary = summarize(records, rubric, config.uncertainty, global_seed, timings)
    keys = {r.subject.action_key for r in records}
    comparison = (
        compare(records, baseline, config.uncertainty, global_seed)
        if baseline is not None and baseline in keys
        else None
    )
    synthetic = bool(det.get("synthetic"))
    return {
        "schema": REPORT_SCHEMA,
        "status_note": (
            "SYNTHETIC mock data: not a research result"
            if synthetic
            else "preliminary exploratory pilot evaluation; provisional automatic signals only; "
            "not confirmatory"
        ),
        "provenance": {
            "evaluation_id": manifest["artifact_id"],
            "evaluation_content_hash": manifest["content_hash"],
            "run_id": det["run_id"],
            "run_content_hash": det["run_content_hash"],
            "experiment_id": det["experiment_id"],
            "experiment_kind": det["experiment_kind"],
            "model": det["model"],
            "config_hash": det["config_hash"],
            "references": det["references"],
            "evaluators": det["evaluators"],
            "source_checksums": det["source_checksums"],
            "synthetic": synthetic,
            "counts": det["counts"],
            "unresolved_reference_items": det["unresolved_reference_items"],
        },
        "summary": summary,
        "comparison": comparison,
        "o25": o25_analysis(records, variants, config),
        "limitations": list(LIMITATIONS),
    }


def write_report(report: Mapping[str, Any], out_root: Path) -> tuple[Path, str]:
    """Publish the report as an immutable artifact; returns its directory and status."""
    prov = report["provenance"]
    report_id = stable_id("p4r", prov["evaluation_content_hash"], canonical_json(report))
    directory = out_root / prov["experiment_id"] / prov["evaluation_id"] / report_id
    files = {
        "evaluation_report.json": (json.dumps(report, sort_keys=True, indent=1) + "\n").encode(),
        "evaluation_report.md": _markdown(report).encode(),
    }
    _, status = write_artifact(
        directory,
        REPORT_KIND,
        report_id,
        files,
        {"schema": REPORT_SCHEMA, "evaluation_id": prov["evaluation_id"]},
        {},
    )
    return directory, status


def per_query_rows(records: Sequence[EvaluationRecord]) -> list[dict[str, Any]]:
    """Text-free per-query view (for dashboards): action -> labels per replicate."""
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for r in records:
        grouped[r.query.query_id][r.subject.action_key].append(
            {
                "replicate": r.subject.replicate_index,
                "generation_status": r.generation_status,
                "completeness": r.completeness,
                "abstention": r.labels["abstention"].value,
                "reference_agreement": r.labels["reference_agreement"].value,
            }
        )
    return [
        {
            "query_id": q,
            "actions": {k: sorted(v, key=lambda x: x["replicate"]) for k, v in a.items()},
        }
        for q, a in sorted(grouped.items())
    ]
