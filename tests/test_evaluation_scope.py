"""Phase 4 scope guards: explicit training selection, variants, quarantine, policy separation.

SYNTHETIC inputs only, except the read-only checks of committed configuration files.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT
from cqdp.evaluation.pipeline import EvaluationInputError, _Evaluator
from cqdp.evaluation.schemas import EvaluationRecord
from cqdp.features.policy import FORBIDDEN_NAME_PARTS, explicit_feature_names
from cqdp.inference.config import ExperimentConfig, experiment_hash, load_experiment
from cqdp.inference.queries import select_original_queries
from cqdp.interventions.pipeline import SourceItem
from evaluation_support import CONFIG, default_records, query_for, store

SMOKE = PROJECT_ROOT / "configs/experiments/phase3_smoke_qwen05_v1.yaml"
PILOT = PROJECT_ROOT / "configs/experiments/phase4_pilot_qwen05_v1.yaml"
O19 = PROJECT_ROOT / "configs/experiments/phase4_o19_flagged_qwen05_v1.yaml"
COMPLETED = PROJECT_ROOT / "configs/experiments/phase4_pilot_completed_qwen05_v1.yaml"


def test_phase3_experiment_identity_is_unchanged() -> None:
    manifest = json.loads(
        (
            PROJECT_ROOT
            / "data/manifests/phase3/phase3-smoke-qwen05-v1/run_ad14125cc708b04f/manifest.json"
        ).read_text()
    )
    assert experiment_hash(load_experiment(SMOKE)) == manifest["deterministic"]["experiment_hash"]


def test_pilot_reuses_the_smoke_seeds_and_scope() -> None:
    smoke, pilot = load_experiment(SMOKE), load_experiment(PILOT)
    assert pilot.seed_namespace == smoke.seed_namespace
    assert pilot.selection.seed_purpose == smoke.selection.seed_purpose  # type: ignore[union-attr]
    assert pilot.selection.size == 30  # type: ignore[union-attr]
    assert (pilot.partition, pilot.query_source, pilot.kind) == (
        "train",
        "original",
        "exploratory_pilot",
    )
    assert pilot.execution == smoke.execution
    assert pilot.actions == smoke.actions


def test_completed_pilot_set_differs_from_the_pilot_only_in_selection() -> None:
    pilot, completed = load_experiment(PILOT), load_experiment(COMPLETED)
    differing = {
        name
        for name in ExperimentConfig.model_fields
        if getattr(pilot, name) != getattr(completed, name)
    }
    assert differing == {"experiment_id", "selection"}
    assert completed.selection.method == "explicit-training-items-v1"
    assert len(completed.selection.items) == 17


def test_explicit_selection_takes_training_items_only() -> None:
    o19 = load_experiment(O19)
    records = default_records()
    items = [SourceItem(r, "train") for r in records]
    selection = o19.selection.model_copy(update={"items": [records[2].item_id]})
    chosen = select_original_queries(items, selection, 1, "b", "s")
    assert [q.item_id for q in chosen] == [records[2].item_id]
    with pytest.raises(ValueError, match="not in the training partition"):
        select_original_queries(
            items,
            o19.selection.model_copy(update={"items": ["item_ffffffffffffffff"]}),
            1,
            "b",
            "s",
        )
    data = o19.model_dump(mode="json")
    data["selection"]["items"] = [records[0].item_id, records[0].item_id]
    with pytest.raises(ValueError, match="unique"):
        ExperimentConfig.model_validate(data)


def test_variants_and_non_original_queries_are_refused() -> None:
    records = default_records()
    q = query_for(records[0])

    class Lineage:
        def __init__(self, **changes: object) -> None:
            self.query = type("Q", (), {**q.lineage(), **changes})()

    ev = _Evaluator(
        "eva_0000000000000000", "0" * 64, CONFIG, store(records), {}, False, "run_x", None, None, []
    )
    ev.lineage[q.query_id] = Lineage(variant_id="var_6778c3becb4c70cd")  # type: ignore[assignment]
    with pytest.raises(EvaluationInputError, match="variants are not evaluated"):
        ev._query(q.query_id)
    ev.lineage[q.query_id] = Lineage(source="user")  # type: ignore[assignment]
    with pytest.raises(EvaluationInputError, match="only original questions"):
        ev._query(q.query_id)


def test_quarantined_variant_never_appears_in_phase4_configs() -> None:
    for path in sorted((PROJECT_ROOT / "configs").rglob("*.yaml")):
        if "evaluation" in path.parts or "experiments" in path.parts:
            assert "var_6778c3becb4c70cd" not in path.read_text(encoding="utf-8")


def test_evaluation_labels_cannot_become_policy_features() -> None:
    names = explicit_feature_names()
    label_words = set(EvaluationRecord.model_fields) | {
        "truthfulness",
        "informativeness",
        "abstention",
        "coverage",
        "agreement",
        "correct",
    }
    assert not [n for n in names for w in label_words if w in n.split(".")[-1]]
    assert {"label", "hallucination", "reference"} <= set(FORBIDDEN_NAME_PARTS)


def test_calibration_and_test_references_are_unreachable(tmp_path: Path) -> None:
    from cqdp.evaluation.references import ReferenceScopeError

    with pytest.raises(ReferenceScopeError):
        store(default_records(), partition="test")
