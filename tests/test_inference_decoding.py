"""Decoding parameters and the intended mathematics on SYNTHETIC distributions."""

from __future__ import annotations

import math
import random

import pytest

from conftest import PROJECT_ROOT
from cqdp.inference.config import SingleAction, load_action_space
from cqdp.inference.decoding import (
    DecodingConfigError,
    expected_processors,
    explicit_parameters,
    greedy_choice,
    reference_probabilities,
)

SPACE = load_action_space(
    PROJECT_ROOT / "configs" / "decoding" / "core_v1.yaml",
    PROJECT_ROOT / "configs" / "decoding" / "extended_v1.yaml",
)


def _params(action_id: str) -> dict[str, object]:
    return explicit_parameters(SPACE.base_of(action_id), 128)


def test_greedy_disables_sampling_rather_than_using_zero_temperature() -> None:
    p = _params("A01")
    assert p["do_sample"] is False
    assert p["temperature"] == 1.0
    assert expected_processors(p) == []


@pytest.mark.parametrize("action_id", [f"A{i:02d}" for i in range(1, 11)])
def test_every_action_disables_unintended_filters(action_id: str) -> None:
    p = _params(action_id)
    assert p["top_k"] == 0
    assert p["num_beams"] == 1
    assert p["repetition_penalty"] == 1.0
    assert p["no_repeat_ngram_size"] == 0
    assert p["typical_p"] == 1.0
    assert p["epsilon_cutoff"] == 0.0
    assert p["eta_cutoff"] == 0.0
    assert p["length_penalty"] == 1.0
    assert p["max_new_tokens"] == 128
    base = SPACE.base_of(action_id)
    if base.strategy in ("temperature", "min_p", "greedy"):
        assert p["top_p"] == 1.0
    if base.strategy != "min_p":
        assert p["min_p"] is None


def test_expected_processors_per_strategy() -> None:
    assert expected_processors(_params("A02")) == ["TemperatureLogitsWarper"]
    assert expected_processors(_params("A04")) == []
    assert expected_processors(_params("A05")) == ["TopPLogitsWarper"]
    assert expected_processors(_params("A08")) == ["MinPLogitsWarper"]
    mixed = explicit_parameters(
        SingleAction(action_id="A99", version=1, strategy="top_p", temperature=0.7, top_p=0.9), 8
    )
    assert expected_processors(mixed) == ["TemperatureLogitsWarper", "TopPLogitsWarper"]
    with pytest.raises(DecodingConfigError):
        explicit_parameters(SPACE.base_of("A01"), 0)


LOGITS = [2.0, 1.0, 0.5, 0.0, -1.0, -3.0]


def test_temperature_sharpens_and_flattens() -> None:
    base = reference_probabilities(LOGITS)
    cold = reference_probabilities(LOGITS, temperature=0.2)
    hot = reference_probabilities(LOGITS, temperature=2.0)
    assert math.isclose(sum(base), 1.0)
    assert cold[0] > base[0] > hot[0]
    assert cold[-1] < base[-1] < hot[-1]
    assert all(p > 0 for p in cold)  # temperature alone never truncates
    with pytest.raises(ValueError, match="greedy is argmax"):
        reference_probabilities(LOGITS, temperature=0.0)


def test_top_p_keeps_the_smallest_nucleus_reaching_p() -> None:
    probs = reference_probabilities(LOGITS)
    nucleus = reference_probabilities(LOGITS, top_p=0.9)
    kept = [i for i, p in enumerate(nucleus) if p > 0]
    order = sorted(range(len(probs)), key=lambda i: -probs[i])
    cumulative = [sum(probs[j] for j in order[: k + 1]) for k in range(len(order))]
    k = next(i for i, c in enumerate(cumulative) if c >= 0.9)
    assert kept == sorted(order[: k + 1])
    assert math.isclose(sum(nucleus), 1.0)


def test_min_p_threshold_is_relative_to_the_top_token() -> None:
    probs = reference_probabilities(LOGITS)
    out = reference_probabilities(LOGITS, min_p=0.1)
    for p, q in zip(probs, out, strict=True):
        assert (q > 0) == (p >= 0.1 * max(probs))
    assert math.isclose(sum(out), 1.0)


def test_greedy_choice_is_argmax_with_lowest_index_ties() -> None:
    assert greedy_choice([0.1, 3.0, 3.0, -1.0]) == 1


def _transformers_probs(warper: object, logits: list[float]) -> list[float]:
    import torch

    scores = torch.tensor([logits], dtype=torch.float64)
    out = warper(torch.zeros((1, 1), dtype=torch.long), scores)  # type: ignore[operator]
    return [float(x) for x in torch.softmax(out, dim=-1)[0]]


@pytest.mark.parametrize("seed", range(20))
def test_reference_matches_transformers_warpers_on_random_distributions(seed: int) -> None:
    pytest.importorskip("torch")
    generation = pytest.importorskip("transformers.generation.logits_process")
    rng = random.Random(seed)
    logits = [rng.gauss(0, 2) for _ in range(40)]
    t = rng.choice([0.2, 0.5, 1.0, 1.7])
    top_p = rng.choice([0.5, 0.9, 0.95])
    min_p = rng.choice([0.05, 0.1, 0.3])
    temperature = generation.TemperatureLogitsWarper(t)
    cases = [
        ([temperature], {"temperature": t}),
        ([generation.TopPLogitsWarper(top_p)], {"top_p": top_p}),
        ([generation.MinPLogitsWarper(min_p)], {"min_p": min_p}),
        ([temperature, generation.TopPLogitsWarper(top_p)], {"temperature": t, "top_p": top_p}),
    ]
    import torch

    for warpers, kwargs in cases:
        scores = torch.tensor([logits], dtype=torch.float64)
        for w in warpers:
            scores = w(torch.zeros((1, 1), dtype=torch.long), scores)
        got = [float(x) for x in torch.softmax(scores, dim=-1)[0]]
        want = reference_probabilities(logits, **kwargs)
        assert [g > 0 for g in got] == [w > 0 for w in want], kwargs
        for g, w in zip(got, want, strict=True):
            assert math.isclose(g, w, rel_tol=1e-9, abs_tol=1e-12)


def test_sampling_frequencies_follow_the_filtered_distribution() -> None:
    torch = pytest.importorskip("torch")
    generation = pytest.importorskip("transformers.generation.logits_process")
    scores = torch.tensor([LOGITS], dtype=torch.float32)
    scores = generation.MinPLogitsWarper(0.1)(torch.zeros((1, 1), dtype=torch.long), scores)
    probs = torch.softmax(scores, dim=-1)
    torch.manual_seed(0)
    draws = torch.multinomial(probs.repeat(20000, 1), 1).flatten().tolist()
    want = reference_probabilities(LOGITS, min_p=0.1)
    for token, p in enumerate(want):
        share = draws.count(token) / len(draws)
        assert abs(share - p) < 0.02
        if p == 0:
            assert share == 0
