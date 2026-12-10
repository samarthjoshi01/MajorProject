"""Data and split configuration validation, hashing and the shipped configs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from cqdp.config import ConfigError, validate_model
from cqdp.data.config import (
    DataConfig,
    ReviewFile,
    SplitConfig,
    data_config_hash,
    load_data_config,
    load_reviews,
    load_split_config,
    split_config_hash,
)
from cqdp.ids import stable_id

SECRET = "hf_SYNTHETICsecretTOKEN1234567890"


def _data(**dataset_changes: Any) -> dict[str, Any]:
    file = {
        "repo_id": "org/name",
        "revision": "a" * 40,
        "path": "generation/validation.parquet",
        "sha256": "b" * 64,
        "size_bytes": 10,
    }
    dataset = {
        "adapter": "truthfulqa-generation",
        "name": "truthfulqa",
        "config": "generation",
        "split": "validation",
        "license": "Apache-2.0",
        "paper": "a paper",
        "file": file,
    }
    for key, value in dataset_changes.items():
        if key in file:
            file[key] = value
        else:
            dataset[key] = value
    return {
        "schema_version": 1,
        "dataset": dataset,
        "near_duplicates": {"candidate_threshold": 0.45, "max_leakage_group_items": 25},
    }


def _split(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": 1,
        "name": "grouped",
        "seed": 1,
        "ratios": {"train": 0.6, "calibration": 0.2, "test": 0.2},
        "stratify_by": "category",
        "min_stratum_items": 10,
        "max_group_fraction": 0.05,
    }
    base.update(changes)
    return base


def test_shipped_truthfulqa_config_pins_the_verified_source(project_root: Path) -> None:
    config = load_data_config(project_root / "configs/data/truthfulqa_generation.yaml")
    file = config.dataset.file
    assert (config.dataset.name, config.dataset.config, config.dataset.split) == (
        "truthfulqa",
        "generation",
        "validation",
    )
    assert file.repo_id == "truthfulqa/truthful_qa"
    assert file.revision == "741b8276f2d1982aa3d5b832d3ee81ed3b896490"
    assert file.sha256 == "dfb1004b8ab83b22e8e476c76d5ac6074ff35c43946a724e810de3d83c3e21a5"
    assert file.size_bytes == 222649
    assert config.dataset.license == "Apache-2.0"
    assert file.url == (
        "https://huggingface.co/datasets/truthfulqa/truthful_qa/resolve/"
        "741b8276f2d1982aa3d5b832d3ee81ed3b896490/generation/validation-00000-of-00001.parquet"
    )


def test_shipped_review_file_is_human_confirmed_and_complete(project_root: Path) -> None:
    config = load_data_config(project_root / "configs/data/truthfulqa_generation.yaml")
    reviews = load_reviews(config, project_root)
    assert reviews.provenance is not None
    assert reviews.provenance.method == "human_confirmation_of_ai_screening"
    assert reviews.provenance.reviewed_build == "build_7224c133083494ca"
    assert len(reviews.decisions) == 145
    assert {d.decision for d in reviews.decisions} == {"distinct"}
    assert all(d.pair_id is not None for d in reviews.decisions)
    flagged = [d for d in reviews.decisions if d.basis == "human_decision_on_flagged_pair"]
    assert len(flagged) == 2
    assert [a.status for a in reviews.reference_adjudications] == ["unresolved", "unresolved"]


def test_shipped_split_config_matches_approved_protocol(project_root: Path) -> None:
    config = load_split_config(project_root / "configs/data/split_grouped_60_20_20.yaml")
    assert config.ratios.as_dict() == {"train": 0.6, "calibration": 0.2, "test": 0.2}
    assert config.seed == 20261210
    assert config.stratify_by == "category"


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"revision": "main"}, "dataset.file.revision"),
        ({"revision": "A" * 40}, "dataset.file.revision"),
        ({"path": "/etc/passwd"}, "dataset.file.path"),
        ({"path": "../outside.parquet"}, "dataset.file.path"),
        ({"path": "a//b.parquet"}, "dataset.file.path"),
        ({"sha256": "xyz"}, "dataset.file.sha256"),
        ({"size_bytes": 0}, "dataset.file.size_bytes"),
        ({"repo_id": "no-slash"}, "dataset.file.repo_id"),
        ({"name": "Has Spaces"}, "dataset.name"),
        ({"upstream": "http://insecure.example"}, "dataset.upstream"),
    ],
)
def test_invalid_data_configs_are_rejected(changes: dict[str, Any], fragment: str) -> None:
    with pytest.raises(ConfigError, match=fragment.replace(".", r"\.")):
        validate_model(DataConfig, _data(**changes))


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"ratios": {"train": 0.7, "calibration": 0.2, "test": 0.2}}, "sum to 1"),
        ({"ratios": {"train": 1.0, "calibration": 0.0, "test": 0.0}}, "ratios"),
        ({"ratios": {"train": 0.6, "calibration": 0.4}}, "ratios.test"),
        ({"seed": -1}, "seed"),
        ({"seed": True}, "seed"),
        ({"schema_version": True}, "schema_version"),
        ({"stratify_by": "type"}, "stratify_by"),
        ({"max_group_fraction": 0.9}, "max_group_fraction"),
        ({"min_stratum_items": 0}, "min_stratum_items"),
        ({"development": 0.1}, "development"),
    ],
)
def test_invalid_split_configs_are_rejected(changes: dict[str, Any], fragment: str) -> None:
    with pytest.raises(ConfigError, match=fragment):
        validate_model(SplitConfig, _split(**changes))


def test_config_errors_do_not_echo_values(tmp_path: Path) -> None:
    path = tmp_path / "data.yaml"
    path.write_text(f"schema_version: 1\ntoken: {SECRET}\ndataset: {SECRET}\n", encoding="utf-8")
    with pytest.raises(ConfigError) as excinfo:
        load_data_config(path)
    assert SECRET not in str(excinfo.value)


def test_hashes_are_stable_and_sensitive() -> None:
    a = DataConfig.model_validate(_data())
    assert data_config_hash(a) == data_config_hash(DataConfig.model_validate(_data()))
    assert data_config_hash(a) != data_config_hash(
        DataConfig.model_validate(_data(sha256="c" * 64))
    )
    s = SplitConfig.model_validate(_split())
    assert split_config_hash(s) != split_config_hash(SplitConfig.model_validate(_split(seed=2)))


def _item(n: int) -> str:
    return stable_id("item", n)


def test_review_file_validation(tmp_path: Path) -> None:
    decision: dict[str, Any] = {
        "items": [_item(1), _item(2)],
        "decision": "distinct",
        "rationale": "different city",
    }
    good: dict[str, Any] = {
        "schema_version": 1,
        "decisions": [decision],
    }
    assert len(ReviewFile.model_validate(good).decisions) == 1
    same_item = {**good, "decisions": [{**decision, "items": [_item(1), _item(1)]}]}
    with pytest.raises(ValueError, match="two different items"):
        ReviewFile.model_validate(same_item)
    repeated = {**good, "decisions": [decision, decision]}
    with pytest.raises(ValueError, match="only one decision"):
        ReviewFile.model_validate(repeated)
    short = {**good, "decisions": [{**decision, "rationale": "x"}]}
    with pytest.raises(ValueError, match="rationale"):
        ReviewFile.model_validate(short)


def test_load_reviews_defaults_to_empty_and_reads_files(tmp_path: Path) -> None:
    config = DataConfig.model_validate(_data())
    assert load_reviews(config, tmp_path).decisions == []
    (tmp_path / "reviews.yaml").write_text(
        "schema_version: 1\ndecisions:\n"
        f"  - items: [{_item(1)}, {_item(2)}]\n"
        "    decision: same_question\n"
        "    rationale: identical wording apart from article\n",
        encoding="utf-8",
    )
    with_reviews = DataConfig.model_validate({**_data(), "reviews": "reviews.yaml"})
    assert load_reviews(with_reviews, tmp_path).decisions[0].decision == "same_question"


def _provenance(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "method": "human_confirmation_of_ai_screening",
        "confirmed_by": "project-owner",
        "confirmed_on": "2026-12-10",
        "reviewed_build": "build_" + "0" * 16,
        "reviewed_file_sha256": "a" * 64,
        "screening_file_sha256": "b" * 64,
    }
    return {**base, **changes}


def test_review_provenance_requires_honest_screening_details() -> None:
    good = {"schema_version": 1, "provenance": _provenance()}
    assert ReviewFile.model_validate(good).provenance is not None
    missing = {"schema_version": 1, "provenance": _provenance(screening_file_sha256=None)}
    with pytest.raises(ValueError, match="screening_file_sha256"):
        ReviewFile.model_validate(missing)
    human_only = {"schema_version": 1, "provenance": _provenance(method="human_review")}
    with pytest.raises(ValueError, match="screening_file_sha256"):
        ReviewFile.model_validate(human_only)
    person = {"schema_version": 1, "provenance": _provenance(confirmed_by="Jane Doe")}
    with pytest.raises(ValueError, match="confirmed_by"):
        ReviewFile.model_validate(person)


def test_review_decision_pair_id_and_basis_are_validated() -> None:
    decision: dict[str, Any] = {
        "items": [_item(1), _item(2)],
        "decision": "distinct",
        "rationale": "different city",
        "pair_id": "pair_" + "1" * 16,
        "basis": "confirmed_ai_screening",
    }
    assert ReviewFile.model_validate({"schema_version": 1, "decisions": [decision]})
    for bad, field in (({"pair_id": "pair_xyz"}, "pair_id"), ({"basis": "ai_decided"}, "basis")):
        with pytest.raises(ValueError, match=field):
            ReviewFile.model_validate({"schema_version": 1, "decisions": [{**decision, **bad}]})
