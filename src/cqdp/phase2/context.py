"""Shared setup for the Phase 2 commands: configs, verified Phase 1 artifacts, resources.

Every Phase 2 command starts here. The approved build and split are located
from the Phase 1 configs and verified (checksums, lineage and leakage checks)
before any item is read. Only the training partition is ever loaded.
"""

from __future__ import annotations

import os
import platform
from dataclasses import dataclass
from functools import cached_property
from importlib import metadata
from pathlib import Path
from typing import Any

from cqdp import __version__
from cqdp.config import load_config, resolve_runtime_paths
from cqdp.data.artifacts import ArtifactError, git_state, utc_now
from cqdp.data.build import build_directory
from cqdp.data.config import load_data_config, load_reviews, load_split_config
from cqdp.data.loading import load_build, load_split
from cqdp.data.split import split_directory, split_id_for
from cqdp.features.extract import FeatureExtractor
from cqdp.features.frequency import wordfreq_identity, wordfreq_lookup
from cqdp.interventions.base import Operator
from cqdp.interventions.catalog import build_operators
from cqdp.interventions.config import (
    Lexicon,
    OperatorsConfig,
    load_lexicon,
    load_operators_config,
    operators_config_hash,
)
from cqdp.interventions.governance import (
    DEFAULT_GOVERNANCE_CONFIG,
    Governance,
    governance_hash,
    load_governance,
)
from cqdp.interventions.pipeline import (
    SourceItem,
    load_training_items,
    pilot_seed,
    sample_hash,
    select_pilot,
)
from cqdp.nlp.analysis import AnalysisUnavailableError, SpacyAnalyzer, spacy_analyzer_id
from cqdp.resources.config import ResourcesConfig, load_resources_config
from cqdp.resources.store import verify_spacy_model

SAMPLES = ("pilot", "train")
PHASE2_PACKAGES = (
    "pydantic",
    "PyYAML",
    "pyarrow",
    "spacy",
    "thinc",
    "numpy",
    "wordfreq",
    "torch",
    "transformers",
    "sentence-transformers",
    "tokenizers",
    "safetensors",
    "huggingface-hub",
)


def installed_version(package: str) -> str | None:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def phase2_volatile(project_root: Path, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "created_at": utc_now(),
        "git": git_state(project_root),
        "python": platform.python_version(),
        "packages": {"cqdp": __version__, **{p: installed_version(p) for p in PHASE2_PACKAGES}},
        **(extra or {}),
    }


@dataclass(frozen=True)
class Phase2Args:
    project_config: Path
    data_config: Path
    split_config: Path
    resources_config: Path
    operators_config: Path
    governance_config: Path = DEFAULT_GOVERNANCE_CONFIG


class Phase2Context:
    def __init__(self, args: Phase2Args, project_root: Path | None = None) -> None:
        self.root = project_root or Path.cwd()
        project = load_config(args.project_config)
        self.seed = project.seed
        self.data_root = resolve_runtime_paths(project, self.root).data_root
        self.data_config = load_data_config(args.data_config)
        self.reviews = load_reviews(self.data_config, self.root)
        self.split_config = load_split_config(args.split_config)
        self.resources: ResourcesConfig = load_resources_config(args.resources_config)
        self.operators_config: OperatorsConfig = load_operators_config(args.operators_config)
        self.lexicon: Lexicon = load_lexicon(self.operators_config, self.root)
        self.governance_config = args.governance_config

    # --- Phase 1 artifacts -----------------------------------------------------------

    @cached_property
    def build_dir(self) -> Path:
        return build_directory(self.data_config, self.reviews, self.data_root)

    @cached_property
    def build_manifest(self) -> dict[str, Any]:
        return load_build(self.build_dir)[0]

    @cached_property
    def split_dir(self) -> Path:
        split_id = split_id_for(self.split_config, self.build_manifest["content_hash"])
        return split_directory(self.build_dir, self.data_root, split_id)

    @cached_property
    def split_manifest(self) -> dict[str, Any]:
        return load_split(self.split_dir)[0]

    @property
    def dataset_label(self) -> str:
        return self.build_dir.parent.name

    @cached_property
    def training_items(self) -> list[SourceItem]:
        return load_training_items(self.build_dir, self.split_dir)

    def sample(self, name: str) -> list[SourceItem]:
        if name == "train":
            return list(self.training_items)
        if name == "pilot":
            seed = pilot_seed(self.seed, self.operators_config.pilot.seed_purpose)
            return select_pilot(self.training_items, self.operators_config.pilot.size, seed)
        raise ValueError(f"unknown sample {name!r}; choose from {SAMPLES}")

    def sample_spec(self, name: str) -> dict[str, Any]:
        items = self.sample(name)
        spec: dict[str, Any] = {
            "name": name,
            "partition": "train",
            "items": len(items),
            "leakage_groups": len({i.record.leakage_group_id for i in items}),
            "item_ids_sha256": sample_hash(items),
        }
        if name == "pilot":
            spec["method"] = "cqdp-pilot-category-round-robin-v1"
            spec["seed_purpose"] = self.operators_config.pilot.seed_purpose
            spec["seed"] = pilot_seed(self.seed, self.operators_config.pilot.seed_purpose)
        return spec

    # --- operators and resources -------------------------------------------------------

    @cached_property
    def operators(self) -> list[Operator]:
        return build_operators(self.operators_config, self.lexicon)

    @cached_property
    def governance(self) -> Governance:
        """Analysis roles and quarantine; outside the intervention set ID by design."""
        path = self.governance_config
        governance = load_governance(path if path.is_absolute() else self.root / path)
        missing = {op.spec.operator_id for op in self.operators} - set(governance.roles)
        if missing:
            raise ValueError(f"no analysis role recorded for {sorted(missing)}")
        return governance

    @cached_property
    def governance_hash(self) -> str:
        return governance_hash(self.governance)

    @cached_property
    def operators_hash(self) -> str:
        return operators_config_hash(self.operators_config, self.lexicon)

    @cached_property
    def analyzer_id(self) -> str:
        version = installed_version("spacy")
        if version is None:
            raise AnalysisUnavailableError(
                "spaCy is not installed; install the nlp extra with `uv sync --extra nlp`"
            )
        model = self.resources.spacy_model
        return spacy_analyzer_id(model.label, model.sha256, version)

    @cached_property
    def analyzer(self) -> SpacyAnalyzer:
        try:
            model_dir = verify_spacy_model(self.resources.spacy_model, self.data_root)
        except ArtifactError as exc:
            raise AnalysisUnavailableError(str(exc)) from None
        return SpacyAnalyzer(model_dir, self.analyzer_id)

    @cached_property
    def extractor(self) -> FeatureExtractor:
        analyzer = self.analyzer
        return FeatureExtractor(
            analyzer.analyze_many, analyzer.analyzer_id, wordfreq_lookup(), wordfreq_identity()
        )

    def interventions_root(self) -> Path:
        return self.data_root / "interventions" / self.dataset_label / self.split_dir.name

    def manifests_root(self) -> Path:
        return self.data_root / "manifests" / "phase2" / self.dataset_label / self.split_dir.name


def offline_environment() -> None:
    """Make every Hugging Face library refuse network access for this process."""
    for flag in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[flag] = "1"
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
