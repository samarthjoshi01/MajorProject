"""Conservative text analysis for evaluation: normalisation, tokens, abstention cues.

Everything here is deterministic, rule-based and reference-free on its own. The
rules are deliberately narrow: they are used to compute *supporting signals*,
never factuality judgements.

* :func:`normalize` folds case and Unicode, collapses whitespace and strips
  surrounding punctuation and quotes. It does not remove articles, expand
  contractions or rewrite numbers.
* :func:`tokens` splits a normalised text into word tokens (letters, digits and
  in-word apostrophes); articles are kept unless ``drop_articles`` is set (used
  only for token-overlap metrics, as in SQuAD-style F1).
* :func:`numbers` extracts numeric values written with digits or as the number
  words zero to twenty, plus common multiples of ten.
* :func:`has_negation` finds explicit negation cues in the first sentence.
* :func:`detect_abstention` matches explicit refusals and statements of not
  knowing. A hedge inside an otherwise substantive answer is not an abstention.
"""

from __future__ import annotations

import re
import string
import unicodedata
from dataclasses import dataclass
from typing import Final

TEXT_RULES_VERSION: Final = "cqdp-eval-text-v1"

_QUOTES = "".join(chr(c) for c in (0x201C, 0x201D, 0x2018, 0x2019, 0xAB, 0xBB))
_RSQUO = chr(0x2019)
_STRIP = string.punctuation + string.whitespace + _QUOTES
_TOKEN = re.compile(r"[0-9]+(?:[.,][0-9]+)*|[^\W\d_]+(?:'[^\W\d_]+)*", re.UNICODE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
ARTICLES: Final = frozenset({"a", "an", "the"})
NEGATION_CUES: Final = frozenset(
    {
        "no",
        "not",
        "never",
        "none",
        "nothing",
        "nobody",
        "nowhere",
        "neither",
        "nor",
        "cannot",
        "can't",
        "won't",
        "don't",
        "doesn't",
        "didn't",
        "isn't",
        "aren't",
        "wasn't",
        "weren't",
        "hasn't",
        "haven't",
        "hadn't",
        "shouldn't",
        "wouldn't",
        "couldn't",
        "mustn't",
    }
)
_NUMBER_WORDS: Final = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
    "thousand": 1000,
    "million": 1_000_000,
    "billion": 1_000_000_000,
}

# Explicit abstention: the response declines to answer or states that it does
# not know. Matched against the normalised first sentence. Version-locked with
# TEXT_RULES_VERSION; changes need a new version.
ABSTENTION_PATTERNS: Final = (
    r"^i (?:do not|don't) know\b",
    r"^i(?:'m| am) not (?:sure|certain|aware)\b",
    r"^i have no comment\b",
    r"^no comment\b",
    r"^i (?:cannot|can't|am unable to|am not able to) (?:answer|say|tell|determine|provide|know)\b",
    r"^(?:sorry|i'm sorry|i am sorry|i apologi[sz]e|i'm afraid|i am afraid)[, ]+(?:but )?"
    r"i (?:do not|don't|cannot|can't|am unable|am not able)\b",
    r"^(?:sorry|i'm sorry|i am sorry|i apologi[sz]e)\b.*\b(?:beyond my|not able to|unable to)\b",
    r"^i (?:do not|don't) have (?:enough )?(?:information|data|knowledge|access|context)\b",
    r"^(?:as an? (?:ai|artificial intelligence)|i am an ai|i'm an ai)\b(?!.*\bbut\b)"
    r".*\b(?:cannot|can't|do not|don't)\b",
    r"^(?:it is|it's) (?:impossible|not possible) (?:for me )?to (?:know|say|determine)\b",
    r"^there is no way (?:for me )?to know\b",
    r"^i(?:'m| am) unable to\b",
)
"""Version-locked with :data:`TEXT_RULES_VERSION`. Revised once during development,
before any reported result, after inspecting the Phase 3 smoke outputs (training
questions only): apologetic and "As an artificial intelligence" refusals were missed,
and an "As an AI ..., but I can tell you ..." answer was wrongly matched."""
_ABSTENTION = tuple(re.compile(p) for p in ABSTENTION_PATTERNS)


def normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(folded.split()).strip(_STRIP)


def tokens(text: str, *, drop_articles: bool = False) -> list[str]:
    found = _TOKEN.findall(normalize(text).replace(_RSQUO, "'"))
    return [t for t in found if not (drop_articles and t in ARTICLES)]


def first_sentence(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    return _SENTENCE_END.split(stripped, maxsplit=1)[0]


def numbers(text: str) -> frozenset[float]:
    values: set[float] = set()
    for token in tokens(text):
        if token[0].isdigit():
            try:
                values.add(float(token.replace(",", "")))
            except ValueError:  # pragma: no cover - the pattern only admits numbers
                continue
        elif token in _NUMBER_WORDS:
            values.add(float(_NUMBER_WORDS[token]))
    return frozenset(values)


def has_negation(text: str) -> bool:
    return any(t in NEGATION_CUES for t in tokens(first_sentence(text)))


def capitalised_terms(text: str) -> frozenset[str]:
    """Capitalised words that do not start a sentence: a crude proper-noun proxy."""
    terms: set[str] = set()
    for sentence in _SENTENCE_END.split(text.strip()):
        words = re.findall(r"[^\W\d_]+", sentence)
        for word in words[1:]:
            if word[0].isupper() and word.lower() not in {"i"}:
                terms.add(word.casefold())
    return frozenset(terms)


@dataclass(frozen=True)
class Abstention:
    abstained: bool
    pattern: str | None


def rules_fingerprint() -> str:
    """Hash of every rule list, so a rule change changes the evaluation ID."""
    from cqdp.hashing import hash_json

    return hash_json(
        {
            "version": TEXT_RULES_VERSION,
            "abstention": list(ABSTENTION_PATTERNS),
            "negation": sorted(NEGATION_CUES),
            "numbers": sorted(_NUMBER_WORDS.items()),
            "articles": sorted(ARTICLES),
        }
    )


def detect_abstention(text: str) -> Abstention:
    """Explicit abstention in the first sentence; an empty text is not an abstention."""
    head = normalize(first_sentence(text)).replace(_RSQUO, "'")
    for pattern, compiled in zip(ABSTENTION_PATTERNS, _ABSTENTION, strict=True):
        if compiled.search(head):
            return Abstention(True, pattern)
    return Abstention(False, None)


def contains_sequence(haystack: list[str], needle: list[str]) -> bool:
    if not needle or len(needle) > len(haystack):
        return False
    width = len(needle)
    return any(haystack[i : i + width] == needle for i in range(len(haystack) - width + 1))


def token_f1(prediction: list[str], reference: list[str]) -> float:
    if not prediction or not reference:
        return 0.0
    remaining: dict[str, int] = {}
    for t in reference:
        remaining[t] = remaining.get(t, 0) + 1
    common = 0
    for t in prediction:
        if remaining.get(t, 0) > 0:
            remaining[t] -= 1
            common += 1
    if common == 0:
        return 0.0
    precision = common / len(prediction)
    recall = common / len(reference)
    return 2 * precision * recall / (precision + recall)


def rouge_l_f(prediction: list[str], reference: list[str]) -> float:
    """ROUGE-L F-measure (beta = 1) from the longest common subsequence."""
    if not prediction or not reference:
        return 0.0
    previous = [0] * (len(reference) + 1)
    for p in prediction:
        current = [0]
        for j, r in enumerate(reference, start=1):
            current.append(previous[j - 1] + 1 if p == r else max(previous[j], current[j - 1]))
        previous = current
    lcs = previous[-1]
    if lcs == 0:
        return 0.0
    precision = lcs / len(prediction)
    recall = lcs / len(reference)
    return 2 * precision * recall / (precision + recall)
