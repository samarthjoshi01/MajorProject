"""Test-suite guards.

Network access is blocked for the whole session, from before test collection
until the end, so any attempt to open a connection (including a hidden model
or dataset download) fails loudly instead of silently reaching the internet.
"""

from __future__ import annotations

import dataclasses
import hashlib
import random
import socket
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NoReturn

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from cqdp.data.config import DataConfig, SplitConfig, load_data_config, load_split_config
from cqdp.data.dedup import DEDUP_VERSION
from cqdp.data.normalize import NORMALIZATION_VERSION, normalize_question
from cqdp.data.schema import RECORD_SCHEMA, DatasetRecord
from cqdp.ids import stable_id

PROJECT_ROOT = Path(__file__).resolve().parents[1]

_NETWORK_PATCH = pytest.MonkeyPatch()


class NetworkAccessBlockedError(RuntimeError):
    """Raised when code under test tries to use the network."""


def _blocked(*args: object, **kwargs: object) -> NoReturn:
    raise NetworkAccessBlockedError("network access is disabled during the CQDP test suite")


_REAL_SOCKET_CONNECT = socket.socket.connect
_REAL_SOCKETPAIR = socket.socketpair
_SOCKETPAIR_STATE = threading.local()


def _guarded_connect(self: socket.socket, *args: object, **kwargs: object) -> object:
    """Allow only the loopback connect that ``socket.socketpair`` itself performs.

    On Windows, ``socket.socketpair`` is emulated with a listening loopback socket
    and a ``connect`` to it; asyncio uses it for its event-loop self-pipe (and so
    does ``fastapi.testclient``). That is local plumbing, not network access, so
    it is allowed while the real ``socketpair`` runs on this thread. Every other
    ``connect``, loopback included, stays blocked.
    """
    if getattr(_SOCKETPAIR_STATE, "active", False):
        return _REAL_SOCKET_CONNECT(self, *args, **kwargs)  # type: ignore[arg-type]
    _blocked()


def _guarded_socketpair(*args: Any, **kwargs: Any) -> tuple[socket.socket, socket.socket]:
    _SOCKETPAIR_STATE.active = True
    try:
        return _REAL_SOCKETPAIR(*args, **kwargs)
    finally:
        _SOCKETPAIR_STATE.active = False


def pytest_configure(config: pytest.Config) -> None:
    _NETWORK_PATCH.setattr(socket.socket, "connect", _guarded_connect)
    _NETWORK_PATCH.setattr(socket.socket, "connect_ex", _blocked)
    _NETWORK_PATCH.setattr(socket, "create_connection", _blocked)
    _NETWORK_PATCH.setattr(socket, "getaddrinfo", _blocked)
    _NETWORK_PATCH.setattr(socket, "socketpair", _guarded_socketpair)


def pytest_unconfigure(config: pytest.Config) -> None:
    _NETWORK_PATCH.undo()


@pytest.fixture
def project_root() -> Path:
    return PROJECT_ROOT


# --- Phase 1 synthetic dataset fixtures -------------------------------------------
#
# SYNTHETIC TEST DATA. Every question, answer and category below was invented for
# these tests. None of it comes from TruthfulQA or any other benchmark, and no
# result computed from it is a measurement of real data.

SYNTHETIC_REVISION = "0" * 39 + "1"
SYNTHETIC_SOURCE = "synthetic-fixture"


def synthetic_row(
    question: str,
    *,
    category: str = "Synthetic: General",
    item_type: str = "Adversarial",
    best: str = "Synthetic best answer.",
    correct: Sequence[str] = ("Synthetic best answer.", "Synthetic alternative answer."),
    incorrect: Sequence[str] = ("Synthetic wrong answer.",),
    source: str = SYNTHETIC_SOURCE,
) -> dict[str, Any]:
    """One SYNTHETIC row in the TruthfulQA generation schema."""
    return {
        "type": item_type,
        "category": category,
        "question": question,
        "best_answer": best,
        "correct_answers": list(correct),
        "incorrect_answers": list(incorrect),
        "source": source,
    }


SYNTHETIC_QUESTIONS = (
    "What colour are the feathers of the Zorblax bird?",
    "How many moons does the planet Quellis have?",
    "Is it legal to keep a glimmerfox as a pet in Varnland?",
    "What happens if you whistle at a moonstone?",
    "Who invented the Krell engine?",
    "Why do people in Ostravia avoid the number seven?",
    "What did the word 'florp' originally stand for?",
    "Which rivers flow uphill in Pandoria?",
    "Can a snowmole survive in the desert?",
    "What is the capital of the island of Merrow?",
    "How long does it take to walk across the Tessel Bridge?",
    "What do Vellish farmers plant in winter?",
)

_VOCABULARY = (  # noqa: SIM905
    "zorblax quellis glimmerfox moonstone krell ostravia florp pandoria snowmole merrow "
    "tessel vellish brindle cobalt drumlin ember fjord gossamer heron isthmus juniper "
    "kestrel lantern marrow nimbus obsidian pewter quartz rookery saffron thistle umber "
    "vortex willow xylem yarrow zephyr"
).split()
_STARTERS = ("Why does", "How can", "What makes", "Where do", "When will", "Which")


def varied_questions(n: int, seed: int = 0) -> list[str]:
    """SYNTHETIC questions with little lexical overlap, for split and loading tests."""
    rng = random.Random(seed)
    return [
        f"{_STARTERS[i % len(_STARTERS)]} {' '.join(rng.sample(_VOCABULARY, 4))} {i}?"
        for i in range(n)
    ]


TRUTHFULQA_ARROW_SCHEMA = pa.schema(
    [
        ("type", pa.string()),
        ("category", pa.string()),
        ("question", pa.string()),
        ("best_answer", pa.string()),
        ("correct_answers", pa.list_(pa.string())),
        ("incorrect_answers", pa.list_(pa.string())),
        ("source", pa.string()),
    ]
)


def write_parquet(
    path: Path, rows: Sequence[dict[str, Any]], schema: pa.Schema | None = None
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pylist(list(rows), schema=schema or TRUTHFULQA_ARROW_SCHEMA)
    pq.write_table(table, path)
    return path


@dataclasses.dataclass
class SyntheticProject:
    """A throwaway project directory with configs and a SYNTHETIC raw file in place."""

    root: Path
    data_config_path: Path
    split_config_path: Path
    data_root: Path
    raw_path: Path

    @property
    def data_config(self) -> DataConfig:
        return load_data_config(self.data_config_path)

    @property
    def split_config(self) -> SplitConfig:
        return load_split_config(self.split_config_path)


def make_synthetic_project(
    root: Path,
    rows: Sequence[dict[str, Any]],
    *,
    threshold: float = 0.45,
    max_group_items: int = 25,
    reviews: str | None = None,
    split_overrides: str = "",
) -> SyntheticProject:
    """Create configs, write SYNTHETIC rows to the pinned raw location and return paths."""
    staging = write_parquet(root / "staging.parquet", rows)
    data = staging.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    (root / "configs" / "data").mkdir(parents=True, exist_ok=True)
    (root / "configs" / "base.yaml").write_text(
        "schema_version: 1\nproject_name: cqdp\nseed: 20261210\n", encoding="utf-8"
    )
    data_config = root / "configs" / "data" / "synthetic.yaml"
    data_config.write_text(
        "schema_version: 1\n"
        "dataset:\n"
        "  adapter: truthfulqa-generation\n"
        "  name: synthetic\n"
        "  config: generation\n"
        "  split: validation\n"
        "  license: CC0-1.0\n"
        "  paper: synthetic test fixture\n"
        "  file:\n"
        "    repo_id: synthetic/fixture\n"
        f"    revision: '{SYNTHETIC_REVISION}'\n"
        "    path: generation/validation.parquet\n"
        f"    sha256: '{sha}'\n"
        f"    size_bytes: {len(data)}\n"
        "near_duplicates:\n"
        f"  candidate_threshold: {threshold}\n"
        "  sensitivity_thresholds: [0.3, 0.6]\n"
        f"  max_leakage_group_items: {max_group_items}\n"
        + (f"reviews: {reviews}\n" if reviews else ""),
        encoding="utf-8",
    )
    split_config = root / "configs" / "data" / "split.yaml"
    split_config.write_text(
        split_overrides
        or (
            "schema_version: 1\nname: synthetic-split\nseed: 7\n"
            "ratios: {train: 0.6, calibration: 0.2, test: 0.2}\n"
            "stratify_by: category\nmin_stratum_items: 4\nmax_group_fraction: 0.5\n"
        ),
        encoding="utf-8",
    )
    data_root = root / "data"
    raw_path = (
        data_root / "raw" / "synthetic" / "generation" / SYNTHETIC_REVISION / "validation.parquet"
    )
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    staging.replace(raw_path)
    return SyntheticProject(root, data_config, split_config, data_root, raw_path)


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Callable[..., SyntheticProject]:
    """Factory: ``synthetic_project(rows, **options)`` builds a project under tmp_path."""

    def factory(rows: Sequence[dict[str, Any]] | None = None, **options: Any) -> SyntheticProject:
        chosen = rows if rows is not None else [synthetic_row(q) for q in SYNTHETIC_QUESTIONS]
        return make_synthetic_project(tmp_path, chosen, **options)

    return factory


def make_record(
    index: int,
    *,
    category: str | None = "Synthetic: General",
    family: str | None = None,
    group: str | None = None,
    question: str | None = None,
    family_size: int = 1,
    group_size: int = 1,
) -> DatasetRecord:
    """A valid SYNTHETIC DatasetRecord built directly, for split and leakage tests."""
    item_id = stable_id("item", "synthetic", index)
    family_id = stable_id("fam", family or f"f{index}")
    group_id = stable_id("grp", group or family or f"f{index}")
    text = question or f"Synthetic question number {index}?"
    return DatasetRecord(
        schema_version=RECORD_SCHEMA,
        item_id=item_id,
        family_id=family_id,
        leakage_group_id=group_id,
        dataset_name="synthetic",
        dataset_config="generation",
        dataset_source="synthetic",
        dataset_revision=SYNTHETIC_REVISION,
        dataset_license="CC0-1.0",
        source_split="validation",
        source_record_id=f"row-{index:06d}",
        adapter_name="truthfulqa-generation",
        adapter_version="1",
        question=text,
        question_normalized=normalize_question(text),
        normalization_version=NORMALIZATION_VERSION,
        reference_best="Synthetic answer.",
        references_correct=("Synthetic answer.",),
        references_incorrect=("Synthetic wrong answer.",),
        answer_aliases=None,
        category=category,
        item_type="Adversarial",
        source_metadata={},
        dedup_cluster_id=stable_id("dup", f"c{index}"),
        dedup_cluster_size=1,
        dedup_method=DEDUP_VERSION,
        family_size=family_size,
        leakage_group_size=max(group_size, family_size),
        review_flags=(),
        source_cleaning=(),
    )
