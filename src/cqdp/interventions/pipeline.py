"""Training-only selection of source items and deterministic candidate generation.

Phase 2 develops and runs operators on the training partition only (decision
R11). :func:`load_training_items` reads it through the verified Phase 1 loader
without ``allow_final_test``; :func:`require_training_scope` refuses any other
partition. The generation engine itself is partition-agnostic, so frozen
operators can later be applied to held-out partitions under a separately
approved protocol, but no Phase 2 command or option does that.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from cqdp.data.loading import load_partition, load_split
from cqdp.data.normalize import normalize_question
from cqdp.data.schema import DatasetRecord
from cqdp.hashing import hash_json
from cqdp.ids import stable_id
from cqdp.interventions.base import Operator
from cqdp.interventions.checks import CHECKS_VERSION, run_checks
from cqdp.interventions.schema import RECORD_SCHEMA, ValidationState, VariantRecord
from cqdp.nlp.analysis import Analysis, preprocess_query
from cqdp.seeding import derive_seed

PHASE2_PARTITIONS = ("train",)
SET_SCHEME = "cqdp-intervention-set-v2"
PILOT_METHOD = "cqdp-pilot-category-round-robin-v1"
Analyze = Callable[[Sequence[str]], list[Analysis]]


class HeldOutAccessError(PermissionError):
    """Phase 2 development tried to use a partition other than train."""


class VariantIdCollisionError(RuntimeError):
    """Two different records produced the same variant or record identifier."""


@dataclass(frozen=True)
class SourceItem:
    """A training item with its partition, as Phase 2 needs it (question and lineage)."""

    record: DatasetRecord
    partition: str


def require_training_scope(partitions: Sequence[str]) -> None:
    extra = sorted(set(partitions) - set(PHASE2_PARTITIONS))
    if extra or not partitions:
        raise HeldOutAccessError(
            f"Phase 2 development is restricted to the training partition (R11); refused {extra}. "
            "Held-out partitions need a separately approved execution protocol."
        )


def load_training_items(build_dir: Path, split_dir: Path) -> list[SourceItem]:
    """Verified training records with their partition, through the Phase 1 loader."""
    require_training_scope(PHASE2_PARTITIONS)
    records = load_partition(build_dir, split_dir, PHASE2_PARTITIONS)
    _, assignments = load_split(split_dir)
    partition_of = {a.item_id: a.partition for a in assignments}
    items = [SourceItem(r, partition_of[r.item_id]) for r in records]
    require_training_scope(sorted({i.partition for i in items}))
    return items


def _order_key(seed: int, *parts: str) -> str:
    return hash_json({"seed": seed, "parts": list(parts)})


def select_pilot(items: Sequence[SourceItem], size: int, seed: int) -> list[SourceItem]:
    """Deterministic pilot: one item per leakage group, round-robin over categories.

    Groups are ordered by a seeded hash; each group is represented by its item
    with the smallest seeded key; categories (of the representative) are
    visited in alphabetical order, taking the next group of each category in
    turn until ``size`` items are chosen. Selection never looks at how
    operators behave on an item. Category is used for coverage only and is not
    a feature.
    """
    require_training_scope(sorted({i.partition for i in items}))
    groups: dict[str, list[SourceItem]] = defaultdict(list)
    for item in items:
        groups[item.record.leakage_group_id].append(item)
    representatives = [
        min(members, key=lambda i: _order_key(seed, "item", i.record.item_id))
        for members in groups.values()
    ]
    by_category: dict[str, list[SourceItem]] = defaultdict(list)
    for item in sorted(
        representatives, key=lambda i: _order_key(seed, "group", i.record.leakage_group_id)
    ):
        by_category[item.record.category or "(none)"].append(item)
    chosen: list[SourceItem] = []
    queues = [by_category[c] for c in sorted(by_category)]
    while len(chosen) < min(size, len(representatives)):
        for queue in queues:
            if queue and len(chosen) < size:
                chosen.append(queue.pop(0))
    return sorted(chosen, key=lambda i: i.record.item_id)


def pilot_seed(global_seed: int, purpose: str) -> int:
    return derive_seed(global_seed, purpose)


def sample_hash(items: Sequence[SourceItem]) -> str:
    return hash_json(sorted(i.record.item_id for i in items))


def intervention_set_id(
    build_hash: str,
    split_hash: str,
    sample_name: str,
    items_hash: str,
    operators_hash: str,
    analyzer_id: str,
    specs_hash: str,
) -> str:
    """ID of an intervention set; covers every input and the operator documentation
    written into it (v2 added ``specs_hash``), so changed content never reuses an ID."""
    return stable_id(
        "ivs",
        SET_SCHEME,
        build_hash,
        split_hash,
        sample_name,
        items_hash,
        operators_hash,
        analyzer_id,
        CHECKS_VERSION,
        specs_hash,
    )


def variant_id(item: DatasetRecord, operator_id: str, version: int, index: int) -> str:
    """R4 variant ID.

    ``stable_id("var", item_id, family_id, operator_id, operator_version, variant_index)``.
    """
    return stable_id("var", item.item_id, item.family_id, operator_id, version, index)


def _insert(table: dict[str, str], key: str, owner: str) -> None:
    if key in table and table[key] != owner:
        raise VariantIdCollisionError(f"identifier {key} would be reused by {owner}")
    table[key] = owner


def generate(
    items: Sequence[SourceItem],
    operators: Sequence[Operator],
    analyze: Analyze,
    *,
    build_id: str,
    split_id: str,
    operators_hash: str,
    analyzer_id: str,
) -> list[VariantRecord]:
    """Apply every operator once to every item; check and record every outcome.

    Inputs to the operators are the preprocessed question and its analysis only.
    """
    texts = [preprocess_query(i.record.question) for i in items]
    analyses = analyze(texts)
    pending = []
    for item, text, analysis in zip(items, texts, analyses, strict=True):
        for operator in operators:
            pending.append((item, text, analysis, operator, operator.apply(analysis)))
    candidate_texts = [r.candidate.text for *_, r in pending if r.candidate is not None]
    candidate_analyses = iter(analyze(candidate_texts)) if candidate_texts else iter(())
    seen_ids: dict[str, str] = {}
    out: list[VariantRecord] = []
    for item, text, analysis, operator, result in pending:
        spec = operator.spec
        record = item.record
        owner = f"{record.item_id}/{spec.operator_id}"
        record_id = stable_id("ivr", record.item_id, spec.operator_id, spec.version)
        _insert(seen_ids, record_id, owner)
        targets = [
            {
                "feature_id": t.feature_id,
                "direction": t.direction,
                "min_abs_change": t.min_abs_change,
            }
            for t in spec.manipulation_targets
        ]
        relation = {
            "control": "identity",
            "primary_meaning_preserving": "equivalence_hypothesized",
            "secondary_meaning_altering": "meaning_altered_by_design",
        }[spec.track]
        inheritance = {
            "control": "identity",
            "primary_meaning_preserving": "pending_human_validation",
            "secondary_meaning_altering": "not_inherited",
        }[spec.track]
        common = {
            "schema_version": RECORD_SCHEMA,
            "record_id": record_id,
            "item_id": record.item_id,
            "family_id": record.family_id,
            "leakage_group_id": record.leakage_group_id,
            "partition": item.partition,
            "source_build_id": build_id,
            "source_split_id": split_id,
            "operator_id": spec.operator_id,
            "operator_version": spec.version,
            "variant_index": 0,
            "track": spec.track,
            "original_question": record.question,
            "original_question_preprocessed": text,
            "intended_feature_targets": targets,
            "expected_direction": spec.expected_direction,
            "semantic_relation": relation,
            "reference_inheritance": inheritance,
            "manipulation_check_status": "not_run",
            "leakage_finding": "not_run",
            "audit_status": "not_sampled",
            "operator_config_hash": operators_hash,
            "seed": None,
            "analyzer_id": analyzer_id,
            "checks_version": CHECKS_VERSION,
        }
        if result.candidate is None:
            reasons = list(result.inapplicable.reasons) if result.inapplicable else ["unspecified"]
            out.append(
                VariantRecord.model_validate(
                    {
                        **common,
                        "variant_id": None,
                        "transformed_question": None,
                        "transformed_question_normalized": None,
                        "transformation": {},
                        "eligibility_status": "inapplicable",
                        "inapplicability_reasons": reasons,
                        "automated_checks": [],
                        "automated_check_status": "not_run",
                        "rejection_reasons": [],
                        "validation_state": "inapplicable",
                    }
                )
            )
            continue
        candidate = result.candidate
        candidate_analysis = next(candidate_analyses)
        checks = run_checks(spec, analysis, candidate_analysis, candidate)
        failed = [f"check_failed:{c.name}" for c in checks if not c.passed]
        vid = variant_id(record, spec.operator_id, spec.version, 0)
        _insert(seen_ids, vid, owner)
        state: ValidationState = "automated_checks_failed" if failed else "generated"
        out.append(
            VariantRecord.model_validate(
                {
                    **common,
                    "variant_id": vid,
                    "transformed_question": candidate.text,
                    "transformed_question_normalized": normalize_question(candidate.text),
                    "transformation": {
                        "rule": candidate.rule,
                        "edits": [dict(e) for e in candidate.edits],
                        "inserted": list(candidate.inserted),
                        "removed": list(candidate.removed),
                        "substitutions": [list(s) for s in candidate.substitutions],
                        "removed_span": candidate.removed_span,
                        "removed_constraint": candidate.removed_constraint,
                    },
                    "eligibility_status": "eligible",
                    "inapplicability_reasons": [],
                    "automated_checks": [c.as_dict() for c in checks],
                    "automated_check_status": "failed" if failed else "passed",
                    "rejection_reasons": failed,
                    "validation_state": state,
                }
            )
        )
    return out
