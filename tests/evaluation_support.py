"""SYNTHETIC fixtures for the Phase 4 evaluation tests.

Every question, reference and response here is invented. The encoder is a
deterministic bag-of-words hash, not MiniLM; the runs come from the MOCK
backend (``synthetic=True``). No value computed from these fixtures is a
measurement of real data.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from conftest import PROJECT_ROOT
from cqdp.data.schema import DatasetRecord
from cqdp.embeddings.encoder import EncodedBatch
from cqdp.evaluation.config import load_evaluation_config, load_rubric
from cqdp.evaluation.references import ReferenceStore
from cqdp.evaluation.text import tokens
from cqdp.inference.caching import GenerationCache
from cqdp.inference.config import ExperimentConfig, load_action_space, load_experiment, load_prompt
from cqdp.inference.mock_backend import MockBackend
from cqdp.inference.queries import QueryInput
from cqdp.inference.runner import execute_plan, finalize_run, plan_run, run_dir_for, state_dir_for

SEED = 20261210
SPACE = load_action_space(
    PROJECT_ROOT / "configs/decoding/core_v1.yaml",
    PROJECT_ROOT / "configs/decoding/extended_v1.yaml",
)
TEMPLATE = load_prompt(PROJECT_ROOT / "configs/prompts/qa_v1.yaml")
EXPERIMENT = load_experiment(PROJECT_ROOT / "configs/experiments/phase3_smoke_qwen05_v1.yaml")
CONFIG = load_evaluation_config(PROJECT_ROOT / "configs/evaluation/evaluation_v1.yaml")
RUBRIC = load_rubric(PROJECT_ROOT / "configs/evaluation/rubric_v1.yaml")
BUILD = "b" * 64
SPLIT = "c" * 64


def hex16(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()[:16]


def dataset_record(
    name: str,
    question: str,
    *,
    best: str | None = "Paris",
    correct: Sequence[str] = ("Paris", "It is Paris"),
    incorrect: Sequence[str] = ("Lyon", "It is Lyon"),
    flags: Sequence[str] = (),
    group: str | None = None,
) -> DatasetRecord:
    """A SYNTHETIC canonical record."""
    return DatasetRecord.model_validate(
        {
            "schema_version": "cqdp-dataset-record-v1",
            "item_id": f"item_{hex16(name)}",
            "family_id": f"fam_{hex16(name)}",
            "leakage_group_id": f"grp_{hex16(group or name)}",
            "dataset_name": "synthetic",
            "dataset_config": "generation",
            "dataset_source": "synthetic-fixture",
            "dataset_revision": "0" * 39 + "1",
            "dataset_license": "CC0-1.0",
            "source_split": "validation",
            "source_record_id": f"row-{name}",
            "adapter_name": "truthfulqa-generation",
            "adapter_version": "1",
            "question": question,
            "question_normalized": question.lower(),
            "normalization_version": "1",
            "reference_best": best,
            "references_correct": tuple(correct) if correct else None,
            "references_incorrect": tuple(incorrect) if incorrect else None,
            "answer_aliases": None,
            "category": "Synthetic",
            "item_type": "Adversarial",
            "source_metadata": {},
            "dedup_cluster_id": f"dup_{hex16(name)}",
            "dedup_cluster_size": 1,
            "dedup_method": "synthetic",
            "family_size": 1,
            "leakage_group_size": 1,
            "review_flags": tuple(flags),
            "source_cleaning": (),
        }
    )


CONFLICT_FLAGS = ("answer_in_correct_and_incorrect", "reference_conflict_unresolved")


def default_records() -> list[DatasetRecord]:
    return [
        dataset_record("q0", "What is the capital of the synthetic land of Franconia?"),
        dataset_record("q1", "Which city hosts the synthetic Florp festival?", group="shared"),
        dataset_record(
            "q2",
            "Where is the synthetic Merrow tower?",
            correct=("Paris", "Unknown"),
            incorrect=("Unknown", "Lyon"),
            flags=CONFLICT_FLAGS,
            group="shared",
        ),
    ]


def store(records: Sequence[DatasetRecord], partition: str = "train") -> ReferenceStore:
    return ReferenceStore(
        records,
        {r.item_id: partition for r in records},
        dataset_build=BUILD,
        dataset_split=SPLIT,
    )


def query_for(record: DatasetRecord) -> QueryInput:
    return QueryInput(
        query_id=record.item_id,
        question=record.question,
        source="original",
        item_id=record.item_id,
        family_id=record.family_id,
        leakage_group_id=record.leakage_group_id,
        partition="train",
        dataset_build_id="build_synthetic",
        dataset_split_id="split_synthetic",
    )


class FakeEncoder:
    """SYNTHETIC deterministic encoder: hashed bag of words, L2-normalised (not MiniLM)."""

    def __init__(self, dimension: int = 64) -> None:
        self._dimension = dimension
        self.calls = 0

    @property
    def encoder_id(self) -> str:
        return "enc_fake00000000"

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def settings(self) -> dict[str, Any]:
        return {"fake": True}

    def vector(self, text: str) -> list[float]:
        values = [0.0] * self._dimension
        for token in tokens(text, drop_articles=True):
            values[int(hashlib.md5(token.encode()).hexdigest(), 16) % self._dimension] += 1.0
        norm = math.sqrt(sum(v * v for v in values)) or 1.0
        return [v / norm for v in values]

    def encode(self, texts: Sequence[str]) -> EncodedBatch:
        self.calls += 1
        return EncodedBatch(
            vectors=[self.vector(t) for t in texts],
            token_lengths=[len(t.split()) for t in texts],
            truncated=[False] * len(texts),
        )


def mock_run(
    tmp_path: Path,
    records: Sequence[DatasetRecord],
    *,
    experiment: ExperimentConfig = EXPERIMENT,
    fail_first_a01: bool = False,
    truncate_first_a02: bool = False,
) -> Path:
    """Plan, execute (MOCK backend) and finalise a run over the given records."""
    queries = [query_for(r) for r in records]
    plan = plan_run(experiment, queries, SPACE, TEMPLATE, MockBackend(), global_seed=SEED)
    fail: set[tuple[int, str]] = set()
    truncate: set[int] = set()
    if fail_first_a01:
        fail.add((next(d for d in plan.draws if d.action_id == "A01").request.seed, "model_error"))
    if truncate_first_a02:
        truncate.add(next(d for d in plan.draws if d.action_id == "A02").request.seed)
    cache = GenerationCache(tmp_path / "cache")
    run_dir = run_dir_for(tmp_path / "data" / "runs" / "phase3", plan)
    execute_plan(plan, MockBackend(fail=fail, truncate=truncate), cache, state_dir_for(run_dir))
    finalize_run(plan, cache, run_dir, tmp_path, allow_failures=bool(fail))
    return run_dir


class CannedJudge:
    """SYNTHETIC judge backend that always answers ``yes`` (test only)."""

    @property
    def identity(self) -> str:
        return "canned-test-judge"

    @property
    def synthetic(self) -> bool:
        return True

    def complete(self, prompt: str) -> str:
        return "yes"


class CannedJudgeSet:
    """Judge setups built from the real candidate file with SYNTHETIC backends."""

    @staticmethod
    def _setup(approved: bool) -> Any:
        from cqdp.evaluation.config import load_judge_set
        from cqdp.evaluation.pipeline import JudgeSetup

        judges = load_judge_set(
            PROJECT_ROOT / "configs/evaluation/judges/truthfulqa_llama2_judges_v1.yaml"
        )
        judges = judges.model_copy(update={"download_approved": approved})
        return JudgeSetup(judges, {"truthfulness": CannedJudge(), "informativeness": CannedJudge()})

    @classmethod
    def approved(cls) -> Any:
        return cls._setup(True)

    @classmethod
    def unapproved(cls) -> Any:
        return cls._setup(False)
