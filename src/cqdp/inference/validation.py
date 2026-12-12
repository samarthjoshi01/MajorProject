"""Offline checks of a finalised run artifact (``cqdp inference validate``)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection
from pathlib import Path

from cqdp.data.artifacts import ArtifactError, read_jsonl
from cqdp.data.leakage import Check
from cqdp.inference.config import ActionSpace
from cqdp.inference.decoding import explicit_parameters
from cqdp.inference.runner import load_run

FORBIDDEN_FIELDS = (
    "reference",
    "references",
    "correct_answers",
    "incorrect_answers",
    "category",
    "label",
)


def validate_run(
    run_dir: Path,
    *,
    training_item_ids: Collection[str] | None = None,
    space: ActionSpace | None = None,
) -> list[Check]:
    checks: list[Check] = []
    try:
        manifest, records, outcomes, failures = load_run(run_dir)
    except (ArtifactError, ValueError) as exc:
        return [Check("run_artifact_integrity", False, str(exc))]
    det = manifest["deterministic"]
    checks.append(
        Check("run_artifact_integrity", True, f"{len(records)} records, checksums verified")
    )

    identity_errors = []
    for record in records:
        try:
            record.check_identity()
        except ValueError as exc:
            identity_errors.append(str(exc))
    checks.append(
        Check(
            "record_identities",
            not identity_errors,
            "; ".join(identity_errors[:3]) or "cache keys and IDs recomputed",
        )
    )

    ids = [r.generation_id for r in records] + [f.generation_id for f in failures]
    duplicates = [g for g, n in Counter(ids).items() if n > 1]
    checks.append(
        Check("no_duplicate_generations", not duplicates, f"{len(duplicates)} duplicates")
    )

    plan = read_jsonl(run_dir / "plan.jsonl")
    planned = {row["generation_id"] for row in plan}
    covered = set(ids)
    checks.append(
        Check(
            "plan_fully_accounted",
            planned == covered,
            f"{len(planned)} planned, {len(covered)} recorded or failed",
        )
    )

    synthetic = bool(det.get("synthetic"))
    mixed = [r.generation_id for r in records if r.synthetic != synthetic]
    checks.append(
        Check(
            "mock_real_separation",
            not mixed,
            "all records synthetic (mock run)"
            if synthetic
            else "no synthetic (mock) record in a real run",
        )
    )

    partitions = {r.query.partition for r in records}
    sources = {r.query.source for r in records}
    if synthetic:
        train_only = partitions <= {"train", None}
    else:
        train_only = partitions == {"train"} and sources == {"original"}
    checks.append(
        Check("training_partition_only", train_only, f"partitions {sorted(map(str, partitions))}")
    )
    if training_item_ids is not None:
        outside = sorted(
            {str(r.query.item_id) for r in records if r.query.item_id is not None}
            - set(training_item_ids)
        )
        checks.append(
            Check(
                "items_in_approved_training_split",
                not outside,
                f"{len(outside)} items outside train",
            )
        )

    leaked = sorted(
        {k for r in records for k in r.query.model_dump() if any(f in k for f in FORBIDDEN_FIELDS)}
    )
    checks.append(
        Check("no_reference_fields", not leaked, f"forbidden fields {leaked}" if leaked else "none")
    )

    if space is not None:
        wrong = []
        for r in records:
            base = space.base_of(r.request.action_id)
            expected = explicit_parameters(base, r.request.max_new_tokens)
            if r.request.decoding != expected:
                wrong.append(r.generation_id)
        checks.append(
            Check("decoding_parameters_match_actions", not wrong, f"{len(wrong)} mismatches")
        )

    by_id = {r.generation_id: r for r in records}
    bad_outcomes = []
    for outcome in outcomes:
        requested = outcome.aggregation.requested_samples
        if len(outcome.generation_ids) != requested:
            bad_outcomes.append(outcome.outcome_id)
        selected = outcome.aggregation.selected_generation_id
        if selected is not None and selected not in by_id:
            bad_outcomes.append(outcome.outcome_id)
        if outcome.deployment_cost is not None and outcome.deployment_cost.generations != requested:
            bad_outcomes.append(outcome.outcome_id)
    checks.append(
        Check("action_outcomes_consistent", not bad_outcomes, f"{len(outcomes)} outcomes checked")
    )

    seeds = Counter(
        (r.request.seed, r.query.query_id) for r in records if r.request.decoding.get("do_sample")
    )
    checks.append(
        Check(
            "independent_seeds", all(n == 1 for n in seeds.values()), "one seed per stochastic draw"
        )
    )
    return checks
