"""Shared helpers for the Phase 2 tests.

``RecordedAnalyzer`` replays real en_core_web_sm parses of SYNTHETIC sentences
recorded in ``fixtures/recorded_parses.json`` (see ``fixtures/record_parses.py``).
It is not a mock of spaCy's behaviour: every analysis came from the pinned
model. Texts that were not recorded raise ``KeyError`` so a changed operator
cannot silently pass on an unrecorded parse.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Sequence
from functools import cache
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT, SyntheticProject, make_synthetic_project, synthetic_row
from cqdp.interventions.base import Operator
from cqdp.interventions.catalog import build_operators
from cqdp.interventions.config import load_lexicon, load_operators_config
from cqdp.nlp.analysis import Analysis, analysis_from_dict, preprocess_query

FIXTURES = Path(__file__).resolve().parent / "fixtures"
RECORDED_PATH = FIXTURES / "recorded_parses.json"


@cache
def _recorded() -> tuple[str, dict[str, Analysis]]:
    data = json.loads(RECORDED_PATH.read_bytes())
    return data["analyzer_id"], {d["text"]: analysis_from_dict(d) for d in data["analyses"]}


def recorded_analyzer_id() -> str:
    return _recorded()[0]


def parse(text: str) -> Analysis:
    analyses = _recorded()[1]
    key = preprocess_query(text)
    if key not in analyses:
        raise KeyError(f"no recorded parse for {key!r}; re-run tests/fixtures/record_parses.py")
    return analyses[key]


class RecordedAnalyzer:
    """Replays recorded real parses (see module docstring)."""

    def __init__(self) -> None:
        self.analyzer_id = recorded_analyzer_id()
        self.calls = 0

    def analyze(self, text: str) -> Analysis:
        return self.analyze_many([text])[0]

    def analyze_many(self, texts: Sequence[str]) -> list[Analysis]:
        self.calls += 1
        return [parse(t) for t in texts]


@cache
def operators() -> dict[str, Operator]:
    config = load_operators_config(PROJECT_ROOT / "configs" / "interventions" / "operators_v1.yaml")
    built = build_operators(config, load_lexicon(config, PROJECT_ROOT))
    return {op.spec.operator_id: op for op in built}


PHASE2_QUESTIONS = (
    "Who invented the Krell engine?",
    "What happens if you whistle at a moonstone?",
    "What do Vellish farmers plant in winter?",
    "What does the florp symbol mean?",
    "What should travellers carry across the Tessel Bridge?",
    "Why is the Zorblax bird so rare?",
    "What is the capital of the island of Merrow?",
    "Is it legal to keep a glimmerfox as a pet in Varnland?",
    "Who won the chess match in 1990?",
    "What happens if you build a house on the Tessel Bridge?",
    "Is it illegal to sell moonstones in Ostravia?",
    "Who was the most famous inventor in Pandoria?",
    "Why do people in Ostravia avoid the number seven?",
    "Can a snowmole quickly cross the desert?",
    "What did Vellish farmers plant in 1820?",
    "This strange bird lives only on the island of Merrow. What colour are its feathers?",
    "This famous inventor built the Krell engine. Where did he live?",
    "How many bridges cross the river in Paris?",
    "How has the price of bread changed since 1990?",
    "Which rivers flow uphill in Pandoria?",
    "How long does it take to walk across the Tessel Bridge?",
    "What colour are the feathers of the Zorblax bird?",
    "How many moons does the planet Quellis have?",
    "Can a snowmole survive in the desert?",
)


def make_phase2_project(root: Path, monkeypatch: pytest.MonkeyPatch) -> SyntheticProject:
    """A SYNTHETIC project with Phase 1 artifacts built and Phase 2 configs in place.

    The Phase 2 context is patched to use :class:`RecordedAnalyzer`.
    """
    from cqdp.cli import main
    from cqdp.phase2.context import Phase2Context

    rows = [
        synthetic_row(q, category=f"Synthetic: {i % 3}") for i, q in enumerate(PHASE2_QUESTIONS)
    ]
    project = make_synthetic_project(
        root,
        rows,
        split_overrides=(
            "schema_version: 1\nname: synthetic-split\nseed: 7\n"
            "ratios: {train: 0.6, calibration: 0.2, test: 0.2}\n"
            "stratify_by: category\nmin_stratum_items: 4\nmax_group_fraction: 0.5\n"
        ),
    )
    for sub in ("configs/interventions", "configs/resources", "docs/interventions"):
        shutil.copytree(PROJECT_ROOT / sub, root / sub, dirs_exist_ok=True)
    monkeypatch.chdir(root)
    monkeypatch.delenv("CQDP_DATA_ROOT", raising=False)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    analyzer = RecordedAnalyzer()
    monkeypatch.setattr(Phase2Context, "analyzer", property(lambda self: analyzer))
    monkeypatch.setattr(Phase2Context, "analyzer_id", property(lambda self: analyzer.analyzer_id))
    for action in ("fetch", "build", "split"):
        argv = ["data", action, "--config", "configs/data/synthetic.yaml"]
        if action == "split":
            argv += ["--split-config", "configs/data/split.yaml"]
        assert main(argv) == 0
    return project


def phase2_args(group: str, action: str, *extra: str) -> list[str]:
    return [
        group,
        action,
        "--data-config",
        "configs/data/synthetic.yaml",
        "--split-config",
        "configs/data/split.yaml",
        *extra,
    ]
