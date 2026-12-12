"""Explicit decoding parameters and a reference implementation of the filters.

:func:`explicit_parameters` turns an action into a *complete* set of generation
parameters. Every parameter that could change the next-token distribution is
set explicitly, because Transformers fills any unset value first from the
checkpoint's ``generation_config.json`` (Qwen2.5 ships ``do_sample=true``,
``temperature=0.7``, ``top_p=0.8``, ``top_k=20`` and ``repetition_penalty=1.1``)
and then from library defaults (``top_k=50``). The backend additionally replaces
the checkpoint's generation defaults with a neutral configuration and verifies
the logits processors that Transformers actually builds (:data:`EXPECTED_PROCESSORS`).

The reference filters (:func:`reference_probabilities`) restate the intended
mathematics independently of Transformers, for tests on synthetic distributions:

* temperature: ``softmax(logits / T)``;
* top-p (nucleus): keep the smallest set of most probable tokens whose cumulative
  probability reaches ``p`` (the token that crosses ``p`` is kept), renormalise;
* min-p: keep tokens with ``prob >= min_p * max_prob`` after temperature, renormalise.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from cqdp.inference.config import SingleAction

DECODING_SCHEME = "cqdp-decoding-explicit-v1"

# Logits processors Transformers must build for each strategy (class names, in order).
NEUTRAL: dict[str, Any] = {
    "num_beams": 1,
    "num_beam_groups": 1,
    "num_return_sequences": 1,
    "top_k": 0,
    "typical_p": 1.0,
    "epsilon_cutoff": 0.0,
    "eta_cutoff": 0.0,
    "repetition_penalty": 1.0,
    "encoder_repetition_penalty": 1.0,
    "no_repeat_ngram_size": 0,
    "length_penalty": 1.0,
    "min_new_tokens": 0,
    "renormalize_logits": False,
    "remove_invalid_values": False,
    "use_cache": True,
}


class DecodingConfigError(ValueError):
    """An action cannot be expressed exactly, or the backend would not honour it."""


def explicit_parameters(action: SingleAction, max_new_tokens: int) -> dict[str, Any]:
    """The complete, explicit generation parameters for one draw of ``action``."""
    if max_new_tokens < 1:
        raise DecodingConfigError("max_new_tokens must be positive")
    params: dict[str, Any] = {"scheme": DECODING_SCHEME, **NEUTRAL}
    params["max_new_tokens"] = max_new_tokens
    if action.strategy == "greedy":
        params.update(do_sample=False, temperature=1.0, top_p=1.0, min_p=None)
    else:
        params.update(
            do_sample=True,
            temperature=action.temperature,
            top_p=1.0 if action.top_p is None else action.top_p,
            min_p=action.min_p,
        )
    return params


def expected_processors(params: dict[str, Any]) -> list[str]:
    """Logits processors that must be active, in Transformers' application order."""
    if not params["do_sample"]:
        return []
    out = []
    if params["temperature"] != 1.0:
        out.append("TemperatureLogitsWarper")
    if params["top_p"] < 1.0:
        out.append("TopPLogitsWarper")
    if params["min_p"] is not None:
        out.append("MinPLogitsWarper")
    return out


# --- reference mathematics (no Transformers) -----------------------------------------


def _softmax(logits: Sequence[float]) -> list[float]:
    finite = [x for x in logits if x != -math.inf]
    if not finite:
        raise ValueError("all logits are -inf")
    top = max(finite)
    exps = [0.0 if x == -math.inf else math.exp(x - top) for x in logits]
    total = sum(exps)
    return [e / total for e in exps]


def reference_probabilities(
    logits: Sequence[float],
    *,
    temperature: float = 1.0,
    top_p: float = 1.0,
    min_p: float | None = None,
) -> list[float]:
    """Next-token distribution after temperature, then top-p, then min-p."""
    if temperature <= 0:
        raise ValueError("temperature must be positive; greedy is argmax, not T=0")
    probs = _softmax([x / temperature for x in logits])
    keep = [p > 0 for p in probs]
    if top_p < 1.0:
        order = sorted(range(len(probs)), key=lambda i: (-probs[i], i))
        cumulative = 0.0
        nucleus: set[int] = set()
        for i in order:
            nucleus.add(i)
            cumulative += probs[i]
            if cumulative >= top_p:
                break
        keep = [k and i in nucleus for i, k in enumerate(keep)]
    if min_p is not None:
        threshold = min_p * max(probs)
        keep = [k and p >= threshold for k, p in zip(keep, probs, strict=True)]
    kept = [p if k else 0.0 for p, k in zip(probs, keep, strict=True)]
    total = sum(kept)
    return [p / total for p in kept]


def greedy_choice(logits: Sequence[float]) -> int:
    """Argmax with the lowest index winning ties (as ``torch.argmax``)."""
    best = max(logits)
    return next(i for i, x in enumerate(logits) if x == best)
