"""Public, CLI-independent Phase 4 interface (for the Phase 4.5 dashboard).

The dashboard should call these functions instead of re-implementing research
logic. Every value returned comes from a stored run or evaluation artifact;
nothing is computed for an arbitrary user question except the explicit
"unavailable" status from :func:`user_question_evaluation_status`.

* :class:`EvaluationContext`: data root, verified training references,
  evaluation configuration and rubric.
* :func:`list_runs`, :func:`list_evaluations`: what exists on disk.
* :func:`action_summary`: action-wise rates with intervals, cost, O25 analysis,
  unavailable constructs and limitations (the evaluation report).
* :func:`outcome_views`: per outcome, the constituent generations (text, tokens,
  latency), the selected answer, agreement matrices and evaluation labels with
  their source and status. This is the only function that returns generated
  text; it never returns reference text.
* :func:`rubric_table`: the construct definitions and their status.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cqdp.config import load_config, resolve_runtime_paths
from cqdp.data.artifacts import load_manifest
from cqdp.data.commands import DEFAULT_DATA_CONFIG, DEFAULT_PROJECT_CONFIG, DEFAULT_SPLIT_CONFIG
from cqdp.evaluation.config import (
    DEFAULT_EVALUATION_CONFIG,
    EvaluationConfig,
    Rubric,
    load_evaluation_config,
    load_rubric,
)
from cqdp.evaluation.metrics import UNAVAILABLE_CONSTRUCTS
from cqdp.evaluation.pipeline import find_evaluation, find_run, load_evaluation
from cqdp.evaluation.references import ReferenceStore, training_reference_store
from cqdp.evaluation.reporting import LIMITATIONS, build_report
from cqdp.inference.runner import RUN_KIND, load_run


@dataclass(frozen=True)
class EvaluationContext:
    project_root: Path
    data_root: Path
    global_seed: int
    references: ReferenceStore
    config: EvaluationConfig
    rubric: Rubric

    @property
    def training_item_ids(self) -> set[str]:
        return self.references.item_ids()

    @classmethod
    def from_configs(
        cls,
        project_root: Path | None = None,
        *,
        project_config: Path = DEFAULT_PROJECT_CONFIG,
        data_config: Path = DEFAULT_DATA_CONFIG,
        split_config: Path = DEFAULT_SPLIT_CONFIG,
        evaluation_config: Path = DEFAULT_EVALUATION_CONFIG,
    ) -> EvaluationContext:
        from cqdp.inference.queries import DatasetHandle

        root = project_root or Path.cwd()

        def resolve(p: Path) -> Path:
            return p if p.is_absolute() else root / p

        project = load_config(resolve(project_config))
        data_root = resolve_runtime_paths(project, root).data_root
        handle = DatasetHandle.from_configs(
            resolve(project_config), resolve(data_config), resolve(split_config), root
        )
        checksums = handle.source_checksums()
        references = training_reference_store(
            handle.build_dir,
            handle.split_dir,
            checksums["dataset_build"],
            checksums["dataset_split"],
        )
        config = load_evaluation_config(resolve(evaluation_config))
        rubric = load_rubric(resolve(Path(config.rubric)))
        return cls(root, data_root, project.seed, references, config, rubric)


def list_runs(data_root: Path) -> list[dict[str, Any]]:
    out = []
    for run_dir in sorted((data_root / "runs" / "phase3").glob("*/run_*")):
        if not run_dir.is_dir() or run_dir.name.endswith(".partial"):
            continue
        det = load_manifest(run_dir, RUN_KIND)["deterministic"]
        out.append(
            {
                "run_id": run_dir.name,
                "experiment_id": det["experiment_id"],
                "experiment_kind": det["experiment"]["kind"],
                "synthetic": det["synthetic"],
                "status": det["status"],
                "counts": det["counts"],
                "model": det["model"]["repo_id"] + "@" + det["model"]["revision"][:12],
            }
        )
    return out


def list_evaluations(data_root: Path, run_id: str | None = None) -> list[dict[str, Any]]:
    out = []
    pattern = f"{run_id or 'run_*'}/eva_*"
    for directory in sorted((data_root / "evaluations").glob(pattern)):
        manifest = load_manifest(directory, "evaluation")
        det = manifest["deterministic"]
        out.append(
            {
                "evaluation_id": directory.name,
                "run_id": det["run_id"],
                "experiment_id": det["experiment_id"],
                "synthetic": det["synthetic"],
                "evaluators": det["evaluators"],
                "counts": det["counts"],
                "evaluated_at": manifest["volatile"].get("evaluated_at"),
            }
        )
    return out


def action_summary(
    ctx: EvaluationContext, evaluation_id: str, baseline: str | None = "A01"
) -> dict[str, Any]:
    manifest, records, variants = load_evaluation(find_evaluation(ctx.data_root, evaluation_id))
    return build_report(
        manifest, records, variants, ctx.config, ctx.rubric, ctx.global_seed, baseline
    )


def outcome_views(
    ctx: EvaluationContext, evaluation_id: str, query_id: str | None = None
) -> list[dict[str, Any]]:
    directory = find_evaluation(ctx.data_root, evaluation_id)
    manifest, records, variants = load_evaluation(directory)
    run_dir = find_run(ctx.data_root, manifest["deterministic"]["run_id"])
    _, generations, _, failures = load_run(run_dir)
    by_gen = {g.generation_id: g for g in generations}
    failed = {f.generation_id: f for f in failures}
    by_variant = {v.outcome_id: v for v in variants}
    timings = manifest["volatile"].get("variant_aggregation_s", {})
    views = []
    for r in records:
        if query_id is not None and r.query.query_id != query_id:
            continue
        samples = []
        for gid in r.subject.generation_ids:
            g = by_gen.get(gid)
            if g is None:
                f = failed.get(gid)
                samples.append(
                    {
                        "generation_id": gid,
                        "failed": True,
                        "error_category": None if f is None else f.error_category,
                    }
                )
                continue
            samples.append(
                {
                    "generation_id": gid,
                    "failed": False,
                    "sample_index": g.request.sample_index,
                    "seed": g.request.seed,
                    "response_text": g.response_text,
                    "input_tokens": g.request.prompt.input_tokens,
                    "output_tokens": g.generated_tokens,
                    "completion_status": g.completion_status,
                    "generation_s": g.measurement.generation_s,
                    "output_tokens_per_s": g.measurement.output_tokens_per_s,
                }
            )
        selected = by_gen.get(r.subject.selected_generation_id or "")
        variant = by_variant.get(r.subject.outcome_id)
        views.append(
            {
                "evaluation_record_id": r.evaluation_record_id,
                "query": r.query.model_dump(mode="json"),
                "action_key": r.subject.action_key,
                "kind": r.subject.kind,
                "aggregation_method": r.subject.aggregation_method,
                "replicate_index": r.subject.replicate_index,
                "generation_status": r.generation_status,
                "selected_answer": None if selected is None else selected.response_text,
                "samples": samples,
                "agreement": None
                if variant is None
                else {
                    "pairwise_similarity": variant.pairwise_similarity,
                    "pairwise_agree": variant.pairwise_agree,
                    "winning_group": variant.winning_group,
                    "outcome": variant.outcome,
                    "aggregation_s": timings.get(variant.outcome_id),
                },
                "labels": {k: v.model_dump(mode="json") for k, v in r.labels.items()},
                "metrics": r.metrics,
                "cost": None if r.cost is None else r.cost.model_dump(mode="json"),
                "exclusions": r.exclusions,
                "synthetic": r.synthetic,
            }
        )
    return views


def rubric_table(ctx: EvaluationContext) -> list[dict[str, Any]]:
    return [c.model_dump(mode="json") for c in ctx.rubric.constructs]


def user_question_evaluation_status() -> dict[str, Any]:
    """What may be shown for an arbitrary user question: no correctness or risk label."""
    reason = (
        "arbitrary user question: no benchmark reference and no validated evaluator; "
        "no correctness, truthfulness or hallucination label is produced"
    )
    constructs = ("reference_agreement", *UNAVAILABLE_CONSTRUCTS)
    return {
        "constructs": {
            c: {"value": None, "status": "unavailable", "reason": reason} for c in constructs
        },
        "measured": ["generation_failure", "completeness", "computational_cost"],
        "note": "Automatic CQDP decoding selection becomes available in Phase 7.",
    }


def limitations() -> list[str]:
    return list(LIMITATIONS)
