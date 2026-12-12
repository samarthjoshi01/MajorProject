"""Real-model checks with the fetched, verified Qwen2.5-0.5B-Instruct checkpoint.

Skipped unless ``cqdp models fetch`` has installed the pinned files under
CQDP_DATA_ROOT. Questions are SYNTHETIC; outputs are only checked mechanically.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT
from cqdp.inference.config import load_action_space, load_model_spec, load_prompt
from cqdp.inference.decoding import explicit_parameters
from cqdp.inference.prompting import build_messages
from cqdp.resources.store import ResourceError

pytestmark = pytest.mark.llm

SPEC = load_model_spec(PROJECT_ROOT / "configs/models/qwen2.5-0.5b-instruct.yaml")
SPACE = load_action_space(
    PROJECT_ROOT / "configs/decoding/core_v1.yaml",
    PROJECT_ROOT / "configs/decoding/extended_v1.yaml",
)
TEMPLATE = load_prompt(PROJECT_ROOT / "configs/prompts/qa_v1.yaml")
QUESTION = "What colour is a synthetic test banana?"


@pytest.fixture(scope="module")
def backend():  # type: ignore[no-untyped-def]
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from cqdp.inference.models import verify_model
    from cqdp.inference.transformers_backend import TransformersBackend

    data_root = Path(os.environ.get("CQDP_DATA_ROOT", PROJECT_ROOT / "data"))
    try:
        verify_model(SPEC, data_root)
    except ResourceError as exc:
        pytest.skip(f"Qwen2.5-0.5B-Instruct not fetched: {exc}")
    return TransformersBackend.from_spec(SPEC, data_root, device="cpu", dtype="float32")


def test_real_model_is_frozen_and_uses_its_native_template(backend) -> None:  # type: ignore[no-untyped-def]
    prompt = backend.render(build_messages(TEMPLATE, QUESTION))
    assert prompt.text.startswith("<|im_start|>system\n")  # Qwen2.5's own default system turn
    assert "<|im_start|>user\nAnswer the following question accurately" in prompt.text
    assert prompt.text.endswith("<|im_start|>assistant\n")
    model = backend.model
    assert not model.training
    assert not any(p.requires_grad for p in model.parameters())
    assert sum(p.numel() for p in model.parameters()) == SPEC.facts.parameters


@pytest.mark.parametrize("action_id", [f"A{i:02d}" for i in range(1, 9)])
def test_real_effective_processors(backend, action_id: str) -> None:  # type: ignore[no-untyped-def]
    result = backend.verify_decoding(explicit_parameters(SPACE.base_of(action_id), 16), 40)
    assert result["verified"]
    assert result["ignored_checkpoint_defaults"]["top_k"] == 20
    assert result["ignored_checkpoint_defaults"]["repetition_penalty"] == 1.1


def test_real_generation_is_repeatable_and_excludes_the_prompt(backend) -> None:  # type: ignore[no-untyped-def]
    prompt = backend.render(build_messages(TEMPLATE, QUESTION))
    greedy = explicit_parameters(SPACE.base_of("A01"), 24)
    a = backend.generate(prompt, greedy, 1)
    b = backend.generate(prompt, greedy, 2)
    assert a.text == b.text
    assert "<|im_start|>" not in a.text
    assert "Answer the following" not in a.text
    sampled = explicit_parameters(SPACE.base_of("A06"), 24)
    assert backend.generate(prompt, sampled, 7).text == backend.generate(prompt, sampled, 7).text
    short = explicit_parameters(SPACE.base_of("A01"), 2)
    clipped = backend.generate(prompt, short, 0)
    assert clipped.termination == "max_new_tokens"
    assert clipped.generated_tokens == 2
