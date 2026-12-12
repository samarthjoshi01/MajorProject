"""The real Transformers backend on a TINY, randomly initialised Qwen2 model built offline.

No checkpoint is downloaded: the model and a word-level tokenizer are created
in memory, so these tests check the backend's mechanics (neutral defaults,
effective processors, seeding, prompt-token removal, termination), not any
model's behaviour.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from conftest import PROJECT_ROOT
from cqdp.inference.backend import GenerationFailure
from cqdp.inference.config import load_action_space, load_prompt
from cqdp.inference.decoding import DecodingConfigError, explicit_parameters
from cqdp.inference.prompting import build_messages

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
tokenizers = pytest.importorskip("tokenizers")

from cqdp.inference.transformers_backend import TransformersBackend  # noqa: E402

SPACE = load_action_space(
    PROJECT_ROOT / "configs/decoding/core_v1.yaml",
    PROJECT_ROOT / "configs/decoding/extended_v1.yaml",
)
TEMPLATE = load_prompt(PROJECT_ROOT / "configs/prompts/qa_v1.yaml")
WORDS = [
    *["answer", "the", "following", "question", "accurately", "and", "concisely"],
    *[
        "if",
        "you",
        "do",
        "not",
        "know",
        "say",
        "so",
        "what",
        "is",
        "a",
        "synthetic",
        "river",
        "city",
    ],
]
QWEN_LIKE_DEFAULTS = {
    "bos_token_id": 1,
    "eos_token_id": [2],
    "pad_token_id": 0,
    "do_sample": True,
    "temperature": 0.7,
    "top_p": 0.8,
    "top_k": 20,
    "repetition_penalty": 1.1,
}


def _tokenizer() -> Any:
    vocab = {"<pad>": 0, "<bos>": 1, "<eos>": 2, "<unk>": 3, "<user>": 4, "<assistant>": 5}
    for word in [*WORDS, ".", "?", ","]:
        vocab.setdefault(word, len(vocab))
    model = tokenizers.models.WordLevel(vocab=vocab, unk_token="<unk>")
    tok = tokenizers.Tokenizer(model)
    tok.pre_tokenizer = tokenizers.pre_tokenizers.WhitespaceSplit()
    fast = transformers.PreTrainedTokenizerFast(
        tokenizer_object=tok,
        bos_token="<bos>",
        eos_token="<eos>",
        pad_token="<pad>",
        unk_token="<unk>",
    )
    fast.chat_template = (
        "{% for m in messages %}<user> {{ m['content'] }} {% endfor %}"
        "{% if add_generation_prompt %}<assistant> {% endif %}"
    )
    return fast


@pytest.fixture(scope="module")
def backend(tmp_path_factory: pytest.TempPathFactory) -> TransformersBackend:
    directory = tmp_path_factory.mktemp("tiny")
    (directory / "generation_config.json").write_text(json.dumps(QWEN_LIKE_DEFAULTS))
    tokenizer = _tokenizer()
    config = transformers.Qwen2Config(
        vocab_size=len(tokenizer),
        hidden_size=32,
        intermediate_size=64,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        max_position_embeddings=256,
        architectures=["Qwen2ForCausalLM"],
        bos_token_id=1,
        eos_token_id=2,
        pad_token_id=0,
    )
    torch.manual_seed(0)
    model = transformers.Qwen2ForCausalLM(config)
    model.train()
    model.generation_config = transformers.GenerationConfig(**QWEN_LIKE_DEFAULTS)
    facts = {
        "repo_id": "synthetic/tiny-qwen2",
        "revision": "0" * 40,
        "files_sha256": "1" * 64,
        "model_config_sha256": "2" * 64,
        "architecture": "Qwen2ForCausalLM",
        "parameters": sum(p.numel() for p in model.parameters()),
    }
    b = TransformersBackend(directory, facts, device="cpu", dtype="float32", tokenizer=tokenizer)
    b.attach_model(model)
    return b


def _prompt(
    backend: TransformersBackend, question: str = "what is a synthetic river city ?"
) -> Any:
    return backend.render(build_messages(TEMPLATE, question))


def test_model_is_frozen_and_checkpoint_defaults_are_neutralised(
    backend: TransformersBackend,
) -> None:
    model = backend.model
    assert not model.training
    assert not any(p.requires_grad for p in model.parameters())
    gc = model.generation_config
    assert gc.do_sample is False or gc.do_sample is None
    assert gc.top_k in (None, 50)  # library default only; our requests always set 0
    assert gc.repetition_penalty in (None, 1.0)
    assert backend.deterministic_settings["batch_size"] == 1
    assert backend.identity.backend == "transformers"
    assert not backend.synthetic


@pytest.mark.parametrize("action_id", [f"A{i:02d}" for i in range(1, 9)])
def test_effective_processors_match_each_action(
    backend: TransformersBackend, action_id: str
) -> None:
    params = explicit_parameters(SPACE.base_of(action_id), 8)
    result = backend.verify_decoding(params, 10)
    assert result["verified"]
    assert result["effective"]["top_k"] == 0
    assert result["effective"]["repetition_penalty"] == 1.0
    assert result["ignored_checkpoint_defaults"]["top_k"] == 20


def test_unexpected_processor_is_detected(backend: TransformersBackend) -> None:
    params = explicit_parameters(SPACE.base_of("A02"), 8)
    params["top_k"] = 20  # a filter the action does not intend
    with pytest.raises(DecodingConfigError, match="TopKLogitsWarper"):
        backend.verify_decoding(params, 10)


def test_prompt_is_rendered_with_the_native_template(backend: TransformersBackend) -> None:
    prompt = _prompt(backend)
    assert prompt.text.startswith("<user> Answer the following question")
    assert prompt.text.endswith("? <assistant> ")
    assert prompt.input_tokens == len(prompt.text.split())  # word-level, no added BOS
    assert prompt.sha256 == _prompt(backend).sha256


def test_generation_returns_only_new_tokens_and_is_seeded(backend: TransformersBackend) -> None:
    prompt = _prompt(backend)
    greedy = explicit_parameters(SPACE.base_of("A01"), 6)
    a = backend.generate(prompt, greedy, 1)
    b = backend.generate(prompt, greedy, 999)
    assert a.text == b.text  # greedy ignores the seed
    assert a.generated_tokens <= 6
    assert "Answer" not in a.text  # the prompt is not echoed as the answer
    assert len(a.text.split()) <= a.generated_tokens
    sampled = explicit_parameters(SPACE.base_of("A04"), 6)
    s1 = backend.generate(prompt, sampled, 123)
    s2 = backend.generate(prompt, sampled, 123)
    assert s1.text == s2.text  # same seed, same draw (CPU)
    texts = {backend.generate(prompt, sampled, seed).text for seed in range(12)}
    assert len(texts) > 1  # different seeds give different draws
    assert {s1.termination} <= {"eos", "max_new_tokens"}


def test_max_token_termination_is_recorded(backend: TransformersBackend) -> None:
    prompt = _prompt(backend)
    params = explicit_parameters(SPACE.base_of("A04"), 3)
    results = [backend.generate(prompt, params, seed) for seed in range(10)]
    assert any(r.termination == "max_new_tokens" and r.generated_tokens == 3 for r in results)
    for r in results:
        if r.termination == "eos":
            assert r.generated_tokens <= 3


def test_model_errors_are_categorised(
    backend: TransformersBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    prompt = _prompt(backend)
    params = explicit_parameters(SPACE.base_of("A01"), 3)

    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(backend.model, "generate", boom)
    with pytest.raises(GenerationFailure) as info:
        backend.generate(prompt, params, 0)
    assert info.value.category == "model_error"

    def oom(*args: object, **kwargs: object) -> None:
        raise MemoryError

    monkeypatch.setattr(backend.model, "generate", oom)
    with pytest.raises(GenerationFailure) as info:
        backend.generate(prompt, params, 0)
    assert info.value.category == "out_of_memory"


def test_wrong_architecture_or_parameter_count_is_refused(tmp_path: Path) -> None:
    from cqdp.inference.transformers_backend import InferenceUnavailableError

    (tmp_path / "generation_config.json").write_text("{}")
    config = transformers.Qwen2Config(
        vocab_size=40, hidden_size=16, intermediate_size=32, num_hidden_layers=1,
        num_attention_heads=2, num_key_value_heads=1, architectures=["Qwen2ForCausalLM"],
    )  # fmt: skip
    model = transformers.Qwen2ForCausalLM(config)
    facts = {
        "repo_id": "s/t",
        "revision": "0" * 40,
        "files_sha256": "1" * 64,
        "model_config_sha256": "2" * 64,
    }
    b = TransformersBackend(
        tmp_path, {**facts, "parameters": 1}, device="cpu", dtype="float32", tokenizer=_tokenizer()
    )
    with pytest.raises(InferenceUnavailableError, match="parameters"):
        b.attach_model(model)
    b = TransformersBackend(
        tmp_path,
        {**facts, "architecture": "MistralForCausalLM"},
        device="cpu",
        dtype="float32",
        tokenizer=_tokenizer(),
    )
    with pytest.raises(InferenceUnavailableError, match="pinned"):
        b.attach_model(model)
    tok = _tokenizer()
    tok.chat_template = None
    with pytest.raises(InferenceUnavailableError, match="chat template"):
        TransformersBackend(tmp_path, facts, device="cpu", dtype="float32", tokenizer=tok)
    if not torch.cuda.is_available():
        with pytest.raises(InferenceUnavailableError, match="CUDA"):
            TransformersBackend(
                tmp_path, facts, device="cuda", dtype="float16", tokenizer=_tokenizer()
            )
