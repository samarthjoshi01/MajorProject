"""Word-frequency lookup through wordfreq (lazy import).

Configuration ``wordfreq/en/best``: language ``en``, wordlist ``best``, values
on the Zipf scale, log10 of occurrences per billion words (van Heuven et al.,
2014, as implemented by wordfreq). wordfreq returns 0.0 for a word it has never
seen, which is treated as out of vocabulary, never as a frequency.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from importlib import metadata

FrequencyLookup = Callable[[str], float]
WORDFREQ_LANGUAGE = "en"
WORDFREQ_WORDLIST = "best"


class FrequencyUnavailableError(RuntimeError):
    """wordfreq is not installed."""


def wordfreq_identity() -> str:
    try:
        version = metadata.version("wordfreq")
    except metadata.PackageNotFoundError as exc:
        raise FrequencyUnavailableError(
            "wordfreq is not installed; install the nlp extra with `uv sync --extra nlp`"
        ) from exc
    return f"wordfreq-{version}/{WORDFREQ_LANGUAGE}/{WORDFREQ_WORDLIST}"


def wordfreq_lookup() -> FrequencyLookup:
    """Return a cached ``word -> Zipf`` function backed by wordfreq."""
    try:
        from wordfreq import zipf_frequency
    except ImportError as exc:  # pragma: no cover - exercised without the nlp extra
        raise FrequencyUnavailableError(
            "wordfreq is not installed; install the nlp extra with `uv sync --extra nlp`"
        ) from exc

    @lru_cache(maxsize=65536)
    def lookup(word: str) -> float:
        return float(zipf_frequency(word, WORDFREQ_LANGUAGE, wordlist=WORDFREQ_WORDLIST))

    return lookup
