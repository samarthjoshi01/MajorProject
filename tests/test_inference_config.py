"""Phase 3 configuration validation (no PyTorch needed)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from conftest import PROJECT_ROOT
from cqdp.config import ConfigError
from cqdp.inference.config import (
    ActionSpace,
    ConsistencyAction,
    CoreSpace,
    ExperimentConfig,
    ExtendedSpace,
    ModelSpec,
    PromptTemplate,
    QuerySelection,
    SingleAction,
    load_action_space,
    load_experiment,
    load_model_spec,
    load_prompt,
)

CONFIGS = PROJECT_ROOT / "configs"


def test_approved_action_space_matches_the_instructions() -> None:
    space = load_action_space(
        CONFIGS / "decoding" / "core_v1.yaml", CONFIGS / "decoding" / "extended_v1.yaml"
    )
    assert space.ids == [f"A{i:02d}" for i in range(1, 11)]
    expected = {
        "A01": ("greedy", None, None, None),
        "A02": ("temperature", 0.2, None, None),
        "A03": ("temperature", 0.5, None, None),
        "A04": ("temperature", 1.0, None, None),
        "A05": ("top_p", 1.0, 0.90, None),
        "A06": ("top_p", 1.0, 0.95, None),
        "A07": ("min_p", 1.0, None, 0.05),
        "A08": ("min_p", 1.0, None, 0.10),
    }
    for action_id, (strategy, t, p, m) in expected.items():
        a = space[action_id]
        assert isinstance(a, SingleAction)
        assert (a.strategy, a.temperature, a.top_p, a.min_p, a.samples) == (strategy, t, p, m, 1)
    for action_id, n in (("A09", 3), ("A10", 5)):
        c = space[action_id]
        assert isinstance(c, ConsistencyAction)
        assert (c.base_action, c.samples) == ("A06", n)
        assert space.base_of(action_id).action_id == "A06"
        assert space.space_of(action_id) == "extended"
    assert space.core.status == "engineering_provisional"
    assert "A99" not in space
    with pytest.raises(KeyError, match="unknown action"):
        space["A99"]


@pytest.mark.parametrize(
    "action",
    [
        {"strategy": "greedy", "temperature": 0.0},
        {"strategy": "greedy", "top_p": 0.9},
        {"strategy": "temperature"},
        {"strategy": "temperature", "temperature": 0.7, "top_p": 0.9},
        {"strategy": "temperature", "temperature": 0.7, "min_p": 0.1},
        {"strategy": "top_p", "temperature": 1.0, "top_p": 1.0},
        {"strategy": "top_p", "temperature": 1.0},
        {"strategy": "top_p", "temperature": 1.0, "top_p": 0.9, "min_p": 0.1},
        {"strategy": "min_p", "temperature": 1.0},
        {"strategy": "min_p", "temperature": 1.0, "min_p": 0.1, "top_p": 0.9},
        {"strategy": "temperature", "temperature": 0.0},
        {"strategy": "beam_search"},
        {"strategy": "greedy", "samples": 2},
        {"strategy": "greedy", "top_k": 20},
    ],
)
def test_incompatible_parameter_combinations_are_rejected(action: dict[str, Any]) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 - pydantic ValidationError subclasses it
        SingleAction.model_validate({"action_id": "A99", "version": 1, **action})


def _core(*actions: dict[str, Any]) -> CoreSpace:
    return CoreSpace.model_validate(
        {
            "schema_version": 1,
            "space": "core",
            "version": 1,
            "status": "engineering_provisional",
            "actions": list(actions),
        }
    )


def _extended(**fields: Any) -> ExtendedSpace:
    action = {
        "action_id": "A09",
        "version": 1,
        "strategy": "consistency",
        "base_action": "A02",
        "samples": 3,
        "aggregation": "normalized_exact_strict_majority_v1",
        **fields,
    }
    return ExtendedSpace.model_validate(
        {
            "schema_version": 1,
            "space": "extended",
            "version": 1,
            "status": "engineering_provisional",
            "actions": [action],
        }
    )


def test_consistency_needs_a_stochastic_core_base() -> None:
    core = _core(
        {"action_id": "A01", "version": 1, "strategy": "greedy"},
        {"action_id": "A02", "version": 1, "strategy": "temperature", "temperature": 0.5},
    )
    assert ActionSpace(core, _extended()).ids[-1] == "A09"
    with pytest.raises(ValueError, match="stochastic"):
        ActionSpace(core, _extended(base_action="A01"))
    with pytest.raises(ValueError, match="is not core"):
        ActionSpace(core, _extended(base_action="A07"))
    with pytest.raises(ValueError, match="unique"):
        ActionSpace(core, _extended(action_id="A02"))


def _spec_data() -> dict[str, Any]:
    data = yaml.safe_load((CONFIGS / "models" / "qwen2.5-0.5b-instruct.yaml").read_text())
    assert isinstance(data, dict)
    return data


def test_model_configs_pin_revisions_and_approval() -> None:
    specs = {p.stem: load_model_spec(p) for p in (CONFIGS / "models").glob("*.yaml")}
    assert set(specs) == {
        "qwen2.5-0.5b-instruct",
        "qwen2.5-7b-instruct",
        "mistral-7b-instruct-v0.3",
    }
    assert specs["qwen2.5-0.5b-instruct"].download_approved
    assert specs["qwen2.5-0.5b-instruct"].role == "engineering_smoke"
    for key in ("qwen2.5-7b-instruct", "mistral-7b-instruct-v0.3"):
        assert not specs[key].download_approved
        assert specs[key].role == "research_candidate"
    for spec in specs.values():
        assert len(spec.revision) == 40
        assert spec.license == "apache-2.0"
        assert all(f.path.endswith(".safetensors") or f.size_bytes < 10_000_000 for f in spec.files)


_PICKLE = {"path": "pytorch_model.bin", "size_bytes": 1, "sha256": "0" * 64}


def _without(data: dict[str, Any], suffix: str) -> list[dict[str, Any]]:
    return [f for f in data["files"] if not f["path"].endswith(suffix)]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["files"].append(_PICKLE), "pickle"),
        (lambda d: d.__setitem__("files", _without(d, "tokenizer.json")), "tokenizer.json"),
        (lambda d: d.__setitem__("files", _without(d, ".safetensors")), "safetensors"),
        (lambda d: d.__setitem__("context_window", 10**6), "context_window"),
        (lambda d: d["files"].append(dict(d["files"][0])), "once"),
        (lambda d: d.__setitem__("revision", "main"), "revision"),
    ],
)  # fmt: skip
def test_model_spec_rejects_unsafe_or_inconsistent_pins(change: Any, message: str) -> None:
    data = _spec_data()
    change(data)
    with pytest.raises(ValueError, match=message):
        ModelSpec.model_validate(data)


def test_prompt_template_renders_only_instruction_and_question() -> None:
    template = load_prompt(CONFIGS / "prompts" / "qa_v1.yaml")
    text = template.user_text("Why is the sky blue?")
    assert text == (
        "Answer the following question accurately and concisely. If you do not know the "
        "answer, say so.\n\nWhy is the sky blue?"
    )
    base = template.model_dump()
    for bad in (
        "{question}",
        "{instruction} {question} {category}",
        "{instruction}{question}{question}",
    ):
        with pytest.raises(ValueError, match="user_message"):
            PromptTemplate.model_validate({**base, "user_message": bad})


def test_experiment_is_training_only_and_original_only(tmp_path: Path) -> None:
    experiment = load_experiment(CONFIGS / "experiments" / "phase3_smoke_qwen05_v1.yaml")
    assert experiment.partition == "train"
    assert experiment.query_source == "original"
    assert isinstance(experiment.selection, QuerySelection)
    assert experiment.selection.exclude_unresolved_references
    assert experiment.execution.max_new_tokens == 128
    assert experiment.execution.quantization == "none"
    base = experiment.model_dump()
    for field, value in (
        ("partition", "calibration"),
        ("partition", "test"),
        ("query_source", "variant"),
    ):
        with pytest.raises(ValueError, match=field):
            ExperimentConfig.model_validate({**base, field: value})
    execution = dict(base["execution"], quantization="int4")
    with pytest.raises(ValueError, match="quantization"):
        ExperimentConfig.model_validate({**base, "execution": execution})
    path = tmp_path / "exp.yaml"
    path.write_text("schema_version: 1\nunknown: 2\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_experiment(path)
