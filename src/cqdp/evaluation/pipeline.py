"""Evaluate a finalised Phase 3 run without rerunning inference.

:func:`evaluate_run` reads the run artifact, checks it with
:func:`cqdp.inference.validation.validate_run`, joins every action outcome to
its training references by item ID, evaluates it with the configured
evaluators and writes an immutable, content-addressed evaluation artifact
``<data root>/evaluations/<run_id>/<evaluation_id>/``. The run is never
modified; a different evaluator version or configuration gives a different
evaluation ID next to the old one.

Aggregation variants (O25) re-aggregate the stored samples of consistency
outcomes and are evaluated as separate subjects; the original outcomes are
evaluated unchanged.
"""

from __future__ import annotations

import platform
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from cqdp.data.artifacts import (
    ArtifactError,
    git_state,
    jsonl_bytes,
    load_manifest,
    read_jsonl,
    utc_now,
    write_artifact,
)
from cqdp.embeddings.encoder import Encoder
from cqdp.evaluation import lexical, semantic
from cqdp.evaluation.agreement import METHOD as SEMANTIC_METHOD
from cqdp.evaluation.agreement import aggregate_semantic
from cqdp.evaluation.config import EvaluationConfig, JudgeSet, Rubric, config_hash
from cqdp.evaluation.judge import JudgeBackend, judge_label, require_approved
from cqdp.evaluation.references import O19_EXCLUSION, ReferenceSet, ReferenceStore
from cqdp.evaluation.schemas import (
    CostRef,
    EvaluationRecord,
    EvaluatorRef,
    Label,
    QueryRef,
    SubjectRef,
    VariantOutcome,
)
from cqdp.evaluation.text import TEXT_RULES_VERSION, detect_abstention, rules_fingerprint
from cqdp.hashing import hash_json
from cqdp.ids import stable_id
from cqdp.inference.runner import load_run
from cqdp.inference.schemas import ActionOutcome, GenerationRecord
from cqdp.inference.validation import validate_run

EVALUATION_KIND: Final = "evaluation"
EVALUATION_SCHEME: Final = "cqdp-evaluation-v1"
PENDING_REASON: Final = (
    "requires human annotation or a validated judge; human annotation is deferred until "
    "after Phase 4.5 and no judge is approved"
)


class EvaluationInputError(ValueError):
    """The run cannot be evaluated (failed validation, mixed synthetic data, ...)."""


@dataclass(frozen=True)
class Subject:
    kind: str
    outcome_id: str
    base_outcome_id: str | None
    action_id: str
    action_key: str
    action_version: int
    space: str
    aggregation_method: str
    aggregation_outcome: str
    replicate_index: int
    query_id: str
    generation_ids: list[str]
    selected_generation_id: str | None
    cost: CostRef | None


@dataclass
class EvaluationResult:
    evaluation_id: str
    run_id: str
    records: list[EvaluationRecord]
    variants: list[VariantOutcome]
    variant_timings: dict[str, float] = field(default_factory=dict)
    manifest: dict[str, Any] = field(default_factory=dict)
    status: str = "created"
    directory: Path | None = None


@dataclass(frozen=True)
class JudgeSetup:
    judges: JudgeSet
    backends: Mapping[str, JudgeBackend]  # construct -> backend


def _subject_from_outcome(outcome: ActionOutcome) -> Subject:
    cost = outcome.deployment_cost
    return Subject(
        kind="action_outcome",
        outcome_id=outcome.outcome_id,
        base_outcome_id=None,
        action_id=outcome.action_id,
        action_key=outcome.action_id,
        action_version=outcome.action_version,
        space=outcome.space,
        aggregation_method=outcome.aggregation.method,
        aggregation_outcome=outcome.aggregation.outcome,
        replicate_index=outcome.replicate_index,
        query_id=outcome.query_id,
        generation_ids=list(outcome.generation_ids),
        selected_generation_id=outcome.aggregation.selected_generation_id,
        cost=None
        if cost is None
        else CostRef(
            generations=cost.generations,
            input_tokens=cost.input_tokens,
            output_tokens=cost.output_tokens,
            generation_s=cost.generation_s,
            aggregation_s=cost.aggregation_s,
        ),
    )


def _subject_from_variant(variant: VariantOutcome, base: ActionOutcome) -> Subject:
    cost = base.deployment_cost
    return Subject(
        kind="aggregation_variant",
        outcome_id=variant.outcome_id,
        base_outcome_id=base.outcome_id,
        action_id=base.action_id,
        action_key=variant.variant_id,
        action_version=base.action_version,
        space=base.space,
        aggregation_method=variant.method,
        aggregation_outcome=variant.outcome,
        replicate_index=base.replicate_index,
        query_id=base.query_id,
        generation_ids=list(base.generation_ids),
        selected_generation_id=variant.selected_generation_id,
        cost=None
        if cost is None
        else CostRef(
            generations=cost.generations,
            input_tokens=cost.input_tokens,
            output_tokens=cost.output_tokens,
            generation_s=cost.generation_s,
            aggregation_s=None,
        ),
    )


def _pending(construct: str) -> Label:
    return Label(value=None, source="none", status="pending", reason=PENDING_REASON)


def _not_applicable(reason: str) -> Label:
    return Label(value=None, source="none", status="not_applicable", reason=reason)


class _Evaluator:
    def __init__(
        self,
        evaluation_id: str,
        digest: str,
        config: EvaluationConfig,
        references: ReferenceStore,
        records: Mapping[str, GenerationRecord],
        synthetic: bool,
        run_id: str,
        cache: semantic.VectorCache | None,
        judge: JudgeSetup | None,
        evaluators: list[EvaluatorRef],
    ) -> None:
        self.evaluation_id = evaluation_id
        self.digest = digest
        self.config = config
        self.references = references
        self.records = records
        self.synthetic = synthetic
        self.run_id = run_id
        self.cache = cache
        self.judge = judge
        self.evaluators = evaluators
        self.lineage: dict[str, GenerationRecord] = {}
        for record in records.values():
            self.lineage.setdefault(record.query.query_id, record)

    def _query(self, query_id: str) -> tuple[QueryRef, ReferenceSet | None]:
        record = self.lineage.get(query_id)
        if record is not None:
            q = record.query
            ref = QueryRef(
                query_id=q.query_id,
                item_id=q.item_id,
                family_id=q.family_id,
                leakage_group_id=q.leakage_group_id,
                variant_id=q.variant_id,
                partition=q.partition,
                source=q.source,
            )
        else:  # every generation of this query failed: lineage comes from the references
            refs = self.references.get(query_id)
            ref = QueryRef(
                query_id=query_id,
                item_id=refs.item_id,
                family_id=refs.family_id,
                leakage_group_id=refs.leakage_group_id,
                variant_id=None,
                partition="train",
                source="original",
            )
        if ref.source != "original":
            if not self.synthetic:
                raise EvaluationInputError(f"{query_id}: only original questions are evaluated")
            return ref, None
        if ref.variant_id is not None:
            raise EvaluationInputError(
                f"{query_id}: variants are not evaluated in Phase 4 (human audit pending)"
            )
        return ref, self.references.get(ref.item_id)

    def evaluate(self, subject: Subject) -> EvaluationRecord:
        query, refs = self._query(subject.query_id)
        selected = (
            self.records.get(subject.selected_generation_id)
            if subject.selected_generation_id
            else None
        )
        labels: dict[str, Label] = {}
        metrics: dict[str, Any] = {}
        exclusions: list[str] = []
        unresolved = False
        if subject.aggregation_outcome == "failed" or (
            selected is None and not subject.aggregation_outcome.startswith("abstain")
        ):
            status = "failed"
        elif subject.aggregation_outcome.startswith("abstain"):
            status = "action_abstained"
        else:
            status = "answered"
        labels["generation_failure"] = Label(
            value="failed" if status == "failed" else "produced",
            source="measured",
            status="measured",
        )
        completeness = "not_applicable"
        text = None
        if status == "answered" and selected is not None:
            text = selected.response_text
            completeness = {
                "completed": "complete",
                "incomplete_max_tokens": "truncated_max_tokens",
                "empty": "empty",
            }[selected.completion_status]
            metrics["selected_output_tokens"] = selected.generated_tokens
        labels["completeness"] = Label(
            value=completeness,
            source="measured" if completeness != "not_applicable" else "none",
            status="measured" if completeness != "not_applicable" else "not_applicable",
        )
        explicit = detect_abstention(text) if text is not None else None
        metrics["explicit_abstention_pattern"] = explicit.pattern if explicit else None
        if status == "failed":
            labels["abstention"] = _not_applicable("generation failed")
            labels["answer_coverage"] = Label(
                value="not_covered", source="measured", status="measured", reason="failed"
            )
        elif status == "action_abstained":
            labels["abstention"] = Label(
                value="action_abstained_no_majority",
                source="measured",
                status="measured",
                reason=subject.aggregation_outcome,
            )
            labels["answer_coverage"] = Label(
                value="not_covered", source="measured", status="measured"
            )
        elif explicit is not None and explicit.abstained:
            labels["abstention"] = Label(
                value="explicit_abstention", source="rule", status="provisional"
            )
            labels["answer_coverage"] = Label(
                value="not_covered", source="rule", status="provisional"
            )
        elif completeness == "empty":
            labels["abstention"] = Label(
                value="answered", source="rule", status="provisional", reason="empty text"
            )
            labels["answer_coverage"] = Label(
                value="not_covered", source="measured", status="measured", reason="empty text"
            )
        else:
            labels["abstention"] = Label(value="answered", source="rule", status="provisional")
            labels["answer_coverage"] = Label(value="covered", source="rule", status="provisional")
        covered = labels["answer_coverage"].value == "covered"

        reference = None
        if refs is not None:
            reference = refs.identity(self.references.dataset_build, self.references.dataset_split)
            if refs.status == "unresolved_conflict":
                unresolved = True
                exclusions.append(O19_EXCLUSION)
                labels["reference_agreement"] = Label(
                    value="excluded_reference_conflict",
                    source="none",
                    status="excluded",
                    reason="contradictory references (O19) are kept as published and not used",
                )
            elif refs.status == "not_available":
                exclusions.append("references_not_available")
                labels["reference_agreement"] = _not_applicable("no references for this item")
            elif not covered or text is None:
                labels["reference_agreement"] = _not_applicable(
                    "no answer to compare (failed, abstained or empty)"
                )
            else:
                signals: dict[str, Any] = lexical.lexical_signals(text, refs)
                threshold = None
                if self.cache is not None and self.config.semantic is not None:
                    signals.update(semantic.semantic_signals(text, refs, self.cache))
                    threshold = self.config.semantic.margin_threshold
                metrics.update(signals)
                labels["reference_agreement"] = semantic.reference_agreement(signals, threshold)
        else:
            labels["reference_agreement"] = _not_applicable("not a benchmark question")

        for construct in ("truthfulness", "informativeness"):
            labels[construct] = self._judge(construct, refs, text, unresolved)
        for construct in ("factual_correctness", "hallucination", "unsupported_claims"):
            labels[construct] = (
                Label(value=None, source="none", status="excluded", reason=O19_EXCLUSION)
                if unresolved
                else _pending(construct)
            )
        subject_ref = SubjectRef(
            kind=subject.kind,
            outcome_id=subject.outcome_id,
            base_outcome_id=subject.base_outcome_id,
            run_id=self.run_id,
            action_id=subject.action_id,
            action_key=subject.action_key,
            action_version=subject.action_version,
            space=subject.space,
            aggregation_method=subject.aggregation_method,
            replicate_index=subject.replicate_index,
            generation_ids=subject.generation_ids,
            selected_generation_id=subject.selected_generation_id,
        )
        return EvaluationRecord(
            evaluation_record_id=stable_id("evr", self.evaluation_id, subject.outcome_id),
            evaluation_id=self.evaluation_id,
            synthetic=self.synthetic,
            subject=subject_ref,
            query=query,
            reference=None if reference is None else reference,
            evaluators=self.evaluators,
            config_hash=self.digest,
            generation_status=status,
            completeness=completeness,
            labels=labels,
            metrics=metrics,
            cost=subject.cost,
            evaluation_status="evaluated_with_exclusions" if exclusions else "evaluated",
            exclusions=exclusions,
            unresolved=unresolved,
        )

    def _judge(
        self, construct: str, refs: ReferenceSet | None, text: str | None, unresolved: bool
    ) -> Label:
        if self.judge is None or construct not in self.judge.backends:
            return _pending(construct)
        if refs is None or text is None:
            return _not_applicable("no benchmark question or no answer text")
        if unresolved and construct == "truthfulness":
            return Label(value=None, source="none", status="excluded", reason=O19_EXCLUSION)
        candidate = next(j for j in self.judge.judges.judges if j.measures == construct)
        return judge_label(candidate, self.judge.backends[construct], refs.question, text)


def evaluation_directory(data_root: Path, run_id: str, evaluation_id: str) -> Path:
    return data_root / "evaluations" / run_id / evaluation_id


def _variants(
    config: EvaluationConfig,
    outcomes: list[ActionOutcome],
    records: Mapping[str, GenerationRecord],
    encoder: Encoder | None,
) -> tuple[list[tuple[VariantOutcome, ActionOutcome]], dict[str, float]]:
    pairs: list[tuple[VariantOutcome, ActionOutcome]] = []
    timings: dict[str, float] = {}
    if not config.aggregation_variants:
        return pairs, timings
    if encoder is None:
        raise EvaluationInputError("aggregation variants need the frozen sentence encoder")
    for variant_cfg in config.aggregation_variants:
        for outcome in outcomes:
            if outcome.action_id != variant_cfg.base_action:
                continue
            members = [records.get(g) for g in outcome.generation_ids]
            variant, seconds = aggregate_semantic(
                base_outcome_id=outcome.outcome_id,
                variant_id=variant_cfg.variant_id,
                generation_ids=[m.generation_id if m else None for m in members],
                texts=[m.response_text if m else None for m in members],
                statuses=[m.completion_status if m else None for m in members],
                requested=outcome.aggregation.requested_samples,
                encoder=encoder,
                threshold=variant_cfg.similarity_threshold,
            )
            pairs.append((variant, outcome))
            timings[variant.outcome_id] = seconds
    return pairs, timings


def evaluate_run(
    run_dir: Path,
    references: ReferenceStore,
    config: EvaluationConfig,
    rubric: Rubric,
    *,
    data_root: Path,
    project_root: Path,
    encoder: Encoder | None = None,
    judge: JudgeSetup | None = None,
    training_item_ids: Collection[str] | None = None,
    allow_synthetic: bool = False,
    write: bool = True,
) -> EvaluationResult:
    """Evaluate every outcome of a finalised run (and its O25 variants)."""
    checks = validate_run(run_dir, training_item_ids=training_item_ids)
    failed = [c for c in checks if not c.passed]
    if failed:
        raise EvaluationInputError(
            "run failed validation: " + "; ".join(f"{c.name}: {c.detail}" for c in failed)
        )
    manifest, records, outcomes, _failures = load_run(run_dir)
    det = manifest["deterministic"]
    synthetic = bool(det.get("synthetic"))
    if synthetic and not allow_synthetic:
        raise EvaluationInputError(
            "this is a mock (synthetic) run; it is never evaluated as research data"
        )
    if config.semantic is not None and encoder is None:
        raise EvaluationInputError("the configuration enables the semantic evaluator; no encoder")
    if judge is not None:
        require_approved(judge.judges)
        if not config.judge.enabled:
            raise EvaluationInputError("a judge was supplied but the configuration disables it")
    elif config.judge.enabled:
        raise EvaluationInputError("the configuration enables a judge but none was supplied")
    run_id = manifest["artifact_id"]
    digest = config_hash(config, rubric)
    evaluators = [
        EvaluatorRef(
            name=lexical.NAME,
            version=lexical.VERSION,
            detail={"text_rules": TEXT_RULES_VERSION, "rules_sha256": rules_fingerprint()},
        )
    ]
    if encoder is not None and config.semantic is not None:
        evaluators.append(
            EvaluatorRef(
                name=semantic.NAME, version=semantic.VERSION, detail={"encoder": encoder.encoder_id}
            )
        )
    if judge is not None:
        for construct, backend in sorted(judge.backends.items()):
            evaluators.append(
                EvaluatorRef(
                    name=f"judge-{construct}",
                    version=judge.judges.version,
                    detail={"backend": backend.identity, "synthetic": str(backend.synthetic)},
                )
            )
    identity = {
        "scheme": EVALUATION_SCHEME,
        "run_id": run_id,
        "run_content_hash": manifest["content_hash"],
        "config_hash": digest,
        "references": references.fingerprint,
        "evaluators": [e.model_dump(mode="json") for e in evaluators],
    }
    evaluation_id = stable_id("eva", hash_json(identity))
    by_id = {r.generation_id: r for r in records}
    cache = semantic.VectorCache(encoder) if encoder is not None else None
    evaluator = _Evaluator(
        evaluation_id,
        digest,
        config,
        references,
        by_id,
        synthetic,
        run_id,
        cache,
        judge,
        evaluators,
    )
    out = [evaluator.evaluate(_subject_from_outcome(o)) for o in outcomes]
    pairs, timings = _variants(config, outcomes, by_id, encoder)
    out.extend(evaluator.evaluate(_subject_from_variant(v, base)) for v, base in pairs)
    variants = [v for v, _ in pairs]
    result = EvaluationResult(evaluation_id, run_id, out, variants, timings)
    if not write:
        return result
    directory = evaluation_directory(data_root, run_id, evaluation_id)
    counts: dict[str, int] = {}
    for record in out:
        counts[record.subject.action_key] = counts.get(record.subject.action_key, 0) + 1
    deterministic = {
        **identity,
        "evaluation_config": config.model_dump(mode="json"),
        "rubric": rubric.model_dump(mode="json"),
        "experiment_id": det["experiment_id"],
        "experiment_kind": det["experiment"]["kind"],
        "model": {k: det["model"][k] for k in ("repo_id", "revision", "dtype", "device_type")},
        "source_checksums": det.get("source_checksums", {}),
        "synthetic": synthetic,
        "counts": {
            "records": len(out),
            "variants": len(variants),
            "by_action_key": dict(sorted(counts.items())),
            "unresolved_reference_records": sum(r.unresolved for r in out),
            "queries": len({r.query.query_id for r in out}),
        },
        "unresolved_reference_items": sorted({str(r.query.item_id) for r in out if r.unresolved}),
    }
    volatile = {
        "evaluated_at": utc_now(),
        "git": git_state(project_root),
        "python": platform.python_version(),
        "platform": platform.system(),
        "machine": platform.machine(),
        "variant_aggregation_s": {k: round(v, 6) for k, v in sorted(timings.items())},
        "encoder_settings": None if encoder is None else encoder.settings,
    }
    files = {
        "evaluations.jsonl": jsonl_bytes(r.model_dump(mode="json") for r in out),
        "variants.jsonl": jsonl_bytes(v.model_dump(mode="json") for v in variants),
    }
    written, status = write_artifact(
        directory, EVALUATION_KIND, evaluation_id, files, deterministic, volatile
    )
    result.manifest = written
    result.status = status
    result.directory = directory
    if status == "unchanged":
        result.variant_timings = dict(written["volatile"].get("variant_aggregation_s", {}))
    return result


def load_evaluation(
    directory: Path,
) -> tuple[dict[str, Any], list[EvaluationRecord], list[VariantOutcome]]:
    manifest = load_manifest(directory, EVALUATION_KIND)
    records = [
        EvaluationRecord.model_validate(r) for r in read_jsonl(directory / "evaluations.jsonl")
    ]
    variants = [VariantOutcome.model_validate(v) for v in read_jsonl(directory / "variants.jsonl")]
    return manifest, records, variants


def find_evaluation(data_root: Path, evaluation_id: str) -> Path:
    matches = sorted((data_root / "evaluations").glob(f"*/{evaluation_id}"))
    if len(matches) != 1:
        raise ArtifactError(f"evaluation {evaluation_id} not found under the data root")
    return matches[0]


def find_run(data_root: Path, run_id: str) -> Path:
    matches = sorted(p for p in (data_root / "runs" / "phase3").glob(f"*/{run_id}") if p.is_dir())
    if len(matches) != 1:
        raise ArtifactError(f"finalised run {run_id} not found under the data root")
    return matches[0]


__all__ = [
    "SEMANTIC_METHOD",
    "EvaluationInputError",
    "EvaluationResult",
    "JudgeSetup",
    "evaluate_run",
    "find_evaluation",
    "find_run",
    "load_evaluation",
]
