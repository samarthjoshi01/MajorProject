"""Recorded experiment mode: finalised Phase 3 runs and Phase 4 evaluations, read-only.

Everything here is read through the existing research interfaces
(``cqdp.evaluation.api`` and ``cqdp.inference.runner.load_run``), which verify
manifests and content hashes before returning data. Nothing is recomputed: rates,
intervals, denominators and cost come from the evaluation report; texts and
measurements come from the run's generation records. No generative model is
loaded and no inference is executed.

Scope rules enforced here:

* question text is resolved only through the training reference store, so a
  calibration or test item can never be displayed (it is not in the store);
* synthetic (mock) runs and evaluations are hidden unless developer mode is on;
* reference texts are never returned.
"""

from __future__ import annotations

import csv
import io
import json
import threading
from collections import Counter
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

from cqdp.api.errors import (
    ForbiddenScopeError,
    InvalidInputError,
    NotFoundError,
    UnavailableError,
)
from cqdp.data.artifacts import ArtifactError, load_manifest
from cqdp.evaluation import api as research
from cqdp.evaluation.pipeline import find_run
from cqdp.evaluation.references import ReferenceScopeError
from cqdp.inference.runner import RUN_KIND, load_run
from cqdp.inference.schemas import GenerationRecord

RECORD_SORT_KEYS = {
    "query_id": lambda r: r["query_id"],
    "action_id": lambda r: (r["action_id"], r["replicate_index"], r["sample_index"]),
    "generated_tokens": lambda r: r["generated_tokens"],
    "generation_s": lambda r: r["generation_s"],
    "seed": lambda r: r["seed"],
}

EXPERIMENTAL_KEYS = frozenset({"A09-SA1", "A10-SA1"})


def method_family(action_key: str, aggregation_method: str | None) -> str:
    """Presentation grouping used consistently for colour and filtering."""
    if action_key in EXPERIMENTAL_KEYS or (aggregation_method or "").startswith("semantic"):
        return "experimental_semantic_agreement"
    if aggregation_method == "normalized_exact_strict_majority_v1":
        return "multi_sample_exact_match"
    return "single_sample"


@dataclass
class RunData:
    run_id: str
    run_dir: Path
    manifest: dict[str, Any]
    generations: list[GenerationRecord]
    failures: list[Any]
    decoding_verification: dict[str, Any] | None


class RecordedStore:
    """Cached, verified, read-only access to the recorded artifacts."""

    def __init__(self, ctx: research.EvaluationContext, *, developer_mode: bool = False) -> None:
        self.ctx = ctx
        self.developer_mode = developer_mode
        self._lock = threading.Lock()
        self._summaries: dict[str, dict[str, Any]] = {}
        self._views: dict[str, list[dict[str, Any]]] = {}
        self._runs: dict[str, RunData] = {}

    @property
    def data_root(self) -> Path:
        return self.ctx.data_root

    # --- inventories -------------------------------------------------------------------

    @cached_property
    def runs(self) -> list[dict[str, Any]]:
        rows = research.list_runs(self.data_root)
        return [r for r in rows if self.developer_mode or not r["synthetic"]]

    @cached_property
    def evaluations(self) -> list[dict[str, Any]]:
        rows = research.list_evaluations(self.data_root)
        return [r for r in rows if self.developer_mode or not r["synthetic"]]

    def run_meta(self, run_id: str) -> dict[str, Any]:
        for row in self.runs:
            if row["run_id"] == run_id:
                return row
        raise NotFoundError(f"no recorded run {run_id!r}")

    def evaluation_meta(self, evaluation_id: str) -> dict[str, Any]:
        for row in self.evaluations:
            if row["evaluation_id"] == evaluation_id:
                return row
        raise NotFoundError(f"no recorded evaluation {evaluation_id!r}")

    @property
    def default_evaluation_id(self) -> str | None:
        """The evaluation with the most evaluated questions (ties: the most recent)."""
        if not self.evaluations:
            return None
        best = max(
            self.evaluations,
            key=lambda e: (e["counts"]["queries"], e.get("evaluated_at") or ""),
        )
        return str(best["evaluation_id"])

    # --- question text (training scope only) -------------------------------------------

    def question_text(self, item_id: str | None) -> str | None:
        """Text of a training question; ``None`` for anything outside the training store."""
        if item_id is None:
            return None
        try:
            return self.ctx.references.get(item_id).question
        except (ReferenceScopeError, KeyError):
            return None

    def reference_status(self, item_id: str) -> str | None:
        try:
            return str(self.ctx.references.get(item_id).status)
        except (ReferenceScopeError, KeyError):
            return None

    def require_training(self, item_id: str) -> None:
        if item_id not in self.ctx.training_item_ids:
            raise ForbiddenScopeError(
                "only original training questions are available in the Studio",
                hint="calibration and final-test partitions are never exposed",
            )

    # --- evaluations -------------------------------------------------------------------

    def summary(self, evaluation_id: str) -> dict[str, Any]:
        self.evaluation_meta(evaluation_id)
        with self._lock:
            if evaluation_id not in self._summaries:
                try:
                    self._summaries[evaluation_id] = research.action_summary(
                        self.ctx, evaluation_id, baseline="A01"
                    )
                except (ArtifactError, ValueError, FileNotFoundError) as exc:
                    raise UnavailableError(
                        f"evaluation {evaluation_id} could not be loaded: {exc}",
                        hint="run `cqdp evaluation validate --evaluation " + evaluation_id + "`",
                    ) from exc
            return self._summaries[evaluation_id]

    def views(self, evaluation_id: str) -> list[dict[str, Any]]:
        self.evaluation_meta(evaluation_id)
        with self._lock:
            if evaluation_id not in self._views:
                try:
                    rows = research.outcome_views(self.ctx, evaluation_id)
                except (ArtifactError, ValueError, FileNotFoundError) as exc:
                    raise UnavailableError(
                        f"evaluation {evaluation_id} could not be loaded: {exc}"
                    ) from exc
                for row in rows:
                    row["family"] = method_family(row["action_key"], row["aggregation_method"])
                self._views[evaluation_id] = rows
            return self._views[evaluation_id]

    def outcomes(
        self,
        evaluation_id: str,
        *,
        query_id: str | None = None,
        action_keys: list[str] | None = None,
        replicate: int | None = None,
    ) -> list[dict[str, Any]]:
        if query_id is not None:
            self.require_training(query_id)
        rows = []
        for view in self.views(evaluation_id):
            if query_id is not None and view["query"]["query_id"] != query_id:
                continue
            if action_keys and view["action_key"] not in action_keys:
                continue
            if replicate is not None and view["replicate_index"] != replicate:
                continue
            rows.append(view)
        return rows

    def evaluated_questions(self, evaluation_id: str) -> list[dict[str, Any]]:
        """Questions of one evaluation with per-question outcome counts."""
        counts: Counter[str] = Counter()
        flags: dict[str, set[str]] = {}
        for view in self.views(evaluation_id):
            qid = view["query"]["item_id"]
            counts[qid] += 1
            flags.setdefault(qid, set()).update(view["exclusions"])
        return [
            {
                "item_id": qid,
                "question": self.question_text(qid),
                "outcomes": n,
                "exclusions": sorted(flags[qid]),
            }
            for qid, n in sorted(counts.items())
        ]

    # --- runs and generation records ---------------------------------------------------

    def run_data(self, run_id: str) -> RunData:
        self.run_meta(run_id)
        with self._lock:
            if run_id not in self._runs:
                try:
                    run_dir = find_run(self.data_root, run_id)
                    manifest, generations, _outcomes, failures = load_run(run_dir)
                except (ArtifactError, ValueError, FileNotFoundError) as exc:
                    raise UnavailableError(
                        f"run {run_id} could not be loaded: {exc}",
                        hint="run `cqdp studio verify` to check the restored artifacts",
                    ) from exc
                verification_path = run_dir / "decoding_verification.json"
                verification = (
                    json.loads(verification_path.read_bytes())
                    if verification_path.is_file()
                    else None
                )
                self._runs[run_id] = RunData(
                    run_id, run_dir, manifest, list(generations), list(failures), verification
                )
            return self._runs[run_id]

    def evaluation_index(self, run_id: str) -> dict[str, list[dict[str, Any]]]:
        """generation_id -> the evaluation records that include it (any evaluation)."""
        index: dict[str, list[dict[str, Any]]] = {}
        for evaluation in self.evaluations:
            if evaluation["run_id"] != run_id:
                continue
            for view in self.views(evaluation["evaluation_id"]):
                for sample in view["samples"]:
                    index.setdefault(sample["generation_id"], []).append(
                        {"evaluation_id": evaluation["evaluation_id"], "view": view}
                    )
        return index

    def record_rows(self, run_id: str) -> list[dict[str, Any]]:
        data = self.run_data(run_id)
        index = self.evaluation_index(run_id)
        rows = []
        for g in data.generations:
            evaluated = index.get(g.generation_id, [])
            rows.append(
                {
                    "generation_id": g.generation_id,
                    "run_id": run_id,
                    "query_id": g.query.query_id,
                    "item_id": g.query.item_id,
                    "model": f"{g.request.model.repo_id}@{g.request.model.revision[:12]}",
                    "action_id": g.request.action_id,
                    "base_action_id": g.request.base_action_id,
                    "replicate_index": g.request.replicate_index,
                    "sample_index": g.request.sample_index,
                    "seed": g.request.seed,
                    "completion_status": g.completion_status,
                    "termination": g.termination,
                    "input_tokens": g.request.prompt.input_tokens,
                    "generated_tokens": g.generated_tokens,
                    "generation_s": round(g.measurement.generation_s, 6),
                    "output_tokens_per_s": None
                    if g.measurement.output_tokens_per_s is None
                    else round(g.measurement.output_tokens_per_s, 4),
                    "evaluation_status": "evaluated_provisional_signals"
                    if evaluated
                    else "not_evaluated",
                    "evaluation_ids": sorted({e["evaluation_id"] for e in evaluated}),
                    "synthetic": g.synthetic,
                }
            )
        return rows

    def filter_rows(
        self,
        run_id: str,
        *,
        search: str | None = None,
        action: str | None = None,
        status: str | None = None,
        replicate: int | None = None,
        sort: str = "query_id",
        descending: bool = False,
    ) -> list[dict[str, Any]]:
        rows = self.record_rows(run_id)
        if action:
            rows = [r for r in rows if r["action_id"] == action]
        if status:
            rows = [r for r in rows if r["completion_status"] == status]
        if replicate is not None:
            rows = [r for r in rows if r["replicate_index"] == replicate]
        if search:
            needle = search.strip().lower()
            text = {
                g.generation_id: g.response_text.lower() for g in self.run_data(run_id).generations
            }
            rows = [
                r
                for r in rows
                if needle in r["generation_id"].lower()
                or needle in r["query_id"].lower()
                or needle in str(r["seed"])
                or needle in text.get(r["generation_id"], "")
                or needle in (self.question_text(r["item_id"]) or "").lower()
            ]
        key = RECORD_SORT_KEYS.get(sort)
        if key is None:
            raise InvalidInputError(
                f"unknown sort key {sort!r}; use one of {sorted(RECORD_SORT_KEYS)}"
            )
        return sorted(rows, key=key, reverse=descending)

    def record_detail(self, run_id: str, generation_id: str) -> dict[str, Any]:
        data = self.run_data(run_id)
        record = next((g for g in data.generations if g.generation_id == generation_id), None)
        if record is None:
            raise NotFoundError(f"no generation {generation_id!r} in run {run_id}")
        evaluations = []
        for entry in self.evaluation_index(run_id).get(generation_id, []):
            view = entry["view"]
            evaluations.append(
                {
                    "evaluation_id": entry["evaluation_id"],
                    "evaluation_record_id": view["evaluation_record_id"],
                    "action_key": view["action_key"],
                    "aggregation_method": view["aggregation_method"],
                    "selected": any(
                        s["generation_id"] == generation_id
                        and view["selected_answer"] is not None
                        and s.get("response_text") == view["selected_answer"]
                        for s in view["samples"]
                    ),
                    "generation_status": view["generation_status"],
                    "labels": view["labels"],
                    "exclusions": view["exclusions"],
                }
            )
        det = data.manifest["deterministic"]
        dumped = record.model_dump(mode="json")
        measurement = dumped["measurement"]
        return {
            "generation_id": record.generation_id,
            "run_id": run_id,
            "mode": "recorded",
            "question": self.question_text(record.query.item_id),
            "query": dumped["query"],
            "response_text": record.response_text,
            "completion_status": record.completion_status,
            "termination": record.termination,
            "generated_tokens": record.generated_tokens,
            "request": {
                "action_id": record.request.action_id,
                "action_version": record.request.action_version,
                "base_action_id": record.request.base_action_id,
                "decoding": dumped["request"]["decoding"],
                "seed": record.request.seed,
                "replicate_index": record.request.replicate_index,
                "sample_index": record.request.sample_index,
                "context_limit": record.request.context_limit,
                "batch_size": record.request.batch_size,
                "prompt": dumped["request"]["prompt"],
            },
            "model": dumped["request"]["model"],
            "measurement": measurement,
            "cache": {
                "status": "recorded_in_research_cache",
                "cache_key": record.cache_key,
                "note": "finalised from the content-addressed Phase 3 generation cache; "
                "no inference was executed to display it",
            },
            "source": {
                "artifact": "phase3 generation run",
                "run_id": run_id,
                "experiment_id": det["experiment_id"],
                "experiment_kind": det["experiment"]["kind"],
                "run_content_hash": data.manifest.get("content_hash"),
                "file": "generations.jsonl",
                "regenerated": det["experiment_id"] == "phase3-smoke-qwen05-v1",
            },
            "evaluations": evaluations,
            "synthetic": record.synthetic,
        }

    def run_detail(self, run_id: str) -> dict[str, Any]:
        meta = self.run_meta(run_id)
        data = self.run_data(run_id)
        det = data.manifest["deterministic"]
        actions = Counter(g.request.action_id for g in data.generations)
        statuses = Counter(g.completion_status for g in data.generations)
        by_action: dict[str, Counter[str]] = {}
        for g in data.generations:
            by_action.setdefault(g.request.action_id, Counter())[g.completion_status] += 1
        queries = {g.query.query_id for g in data.generations}
        verification = data.decoding_verification
        return {
            **meta,
            "content_hash": data.manifest.get("content_hash"),
            "experiment": det["experiment"],
            "model_identity": det["model"],
            "unique_questions": len(queries),
            "generations_by_action": dict(sorted(actions.items())),
            "completion_statuses": dict(sorted(statuses.items())),
            "completion_by_action": {
                k: dict(sorted(v.items())) for k, v in sorted(by_action.items())
            },
            "failures": len(data.failures),
            "decoding_verification": None
            if verification is None
            else {"verified": True, "actions": sorted(verification.get("actions", {}))}
            if isinstance(verification, dict)
            else None,
            "evaluations": [e for e in self.evaluations if e["run_id"] == run_id],
            "regenerated": det["experiment_id"] == "phase3-smoke-qwen05-v1",
        }

    def export(self, run_id: str, rows: list[dict[str, Any]], fmt: str) -> tuple[bytes, str]:
        """Filtered records with question and response text; local, authorised use only."""
        texts = {g.generation_id: g.response_text for g in self.run_data(run_id).generations}
        enriched = [
            {
                **{k: v for k, v in r.items() if k != "evaluation_ids"},
                "evaluation_ids": ";".join(r["evaluation_ids"]),
                "question": self.question_text(r["item_id"]),
                "response_text": texts[r["generation_id"]],
            }
            for r in rows
        ]
        if fmt == "json":
            body = {
                "notice": "PRIVATE research export: TruthfulQA training questions and model "
                "outputs; do not publish. Factuality is not evaluated.",
                "run_id": run_id,
                "records": enriched,
            }
            return json.dumps(body, indent=2, ensure_ascii=False).encode(
                "utf-8"
            ), "application/json"
        buffer = io.StringIO()
        fields = list(enriched[0]) if enriched else ["generation_id"]
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        writer.writerows(enriched)
        return buffer.getvalue().encode("utf-8"), "text/csv"

    # --- unit counts -------------------------------------------------------------------

    def unit_counts(self, evaluation_id: str) -> dict[str, Any]:
        """Distinct units of analysis, so repeated generations are never counted as questions."""
        views = self.views(evaluation_id)
        meta = self.evaluation_meta(evaluation_id)
        run = self.run_data(meta["run_id"])
        base = [v for v in views if v["kind"] == "action_outcome"]
        variants = [v for v in views if v["kind"] != "action_outcome"]
        return {
            "unique_questions": len({v["query"]["query_id"] for v in views}),
            "generation_records": len(run.generations),
            "action_executions": len(base),
            "aggregation_variant_outcomes": len(variants),
            "replicates_per_stochastic_action": max(
                (v["replicate_index"] for v in base), default=-1
            )
            + 1,
            "constituent_samples": sum(len(v["samples"]) for v in base),
            "leakage_group_clusters": len({v["query"]["leakage_group_id"] for v in views}),
        }


def load_manifest_safe(directory: Path, kind: str) -> dict[str, Any] | None:
    try:
        return load_manifest(directory, kind)
    except (ArtifactError, FileNotFoundError, ValueError):
        return None


__all__ = ["RUN_KIND", "RecordedStore", "load_manifest_safe", "method_family"]
