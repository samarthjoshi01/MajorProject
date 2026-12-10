"""Conservative question normalisation and meaning-bearing features.

``normalize_question`` produces the key used for identity checks and exact
duplicate detection. It changes only surface form that does not carry meaning
in a question: Unicode composition, letter case, typographic quote variants,
invisible formatting characters and whitespace (including line endings). It
never removes words, punctuation, digits, symbols or question marks, so
negation, numbers, dates, entities, operators and sentence type survive. The
original question is always stored separately and unchanged.

``meaning_features`` extracts small sets of meaning-bearing tokens (negations,
quantities, dates, capitalised names, comparisons, quantifiers, mathematical
symbols and question marks). Near-duplicate validation compares these sets: a
difference in any of them is evidence that two lexically similar questions ask
different things.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping

NORMALIZATION_VERSION = "cqdp-qnorm-v1"

# Typographic variants of the apostrophe and double quote. Other punctuation,
# including dashes, ellipses and mathematical symbols, is left untouched.
_QUOTE_TABLE = str.maketrans(
    {
        "\u2018": "'",  # left single quotation mark
        "\u2019": "'",  # right single quotation mark / typographic apostrophe
        "\u201a": "'",  # single low-9 quotation mark
        "\u201b": "'",  # single high-reversed-9 quotation mark
        "\u2032": "'",  # prime
        "\u201c": '"',  # left double quotation mark
        "\u201d": '"',  # right double quotation mark
        "\u201e": '"',  # double low-9 quotation mark
        "\u201f": '"',  # double high-reversed-9 quotation mark
        "\u2033": '"',  # double prime
    }
)
# Invisible characters with no meaning in English questions. Zero-width joiners
# and non-joiners are kept because they change rendering in some scripts.
_INVISIBLE_TABLE = str.maketrans(dict.fromkeys(["\u200b", "\u2060", "\ufeff", "\u00ad"]))


def normalize_question(text: str) -> str:
    """Return the conservative normalised form of a question.

    Steps: NFC composition, quote-variant mapping, removal of invisible
    formatting characters, Unicode case folding, NFC again, and collapsing every
    run of Unicode whitespace (including CR, LF and tabs) to one space with
    leading and trailing whitespace removed. The function is idempotent.
    """
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_QUOTE_TABLE).translate(_INVISIBLE_TABLE)
    text = unicodedata.normalize("NFC", text.casefold())
    return " ".join(text.split())


_TOKEN = re.compile(r"\w+(?:'\w+)*|[^\w\s]")


def tokenize(normalized: str) -> list[str]:
    """Split normalised text into word tokens and single punctuation characters."""
    return _TOKEN.findall(normalized)


def char_ngrams(normalized: str, n: int) -> frozenset[str]:
    """Character n-grams of the normalised text, padded with one space at each end."""
    padded = f" {normalized} "
    if len(padded) < n:
        return frozenset({padded})
    return frozenset(padded[i : i + n] for i in range(len(padded) - n + 1))


def jaccard(first: frozenset[str], second: frozenset[str]) -> float:
    """Jaccard similarity of two sets (1.0 for two empty sets)."""
    union = len(first | second)
    return 1.0 if union == 0 else len(first & second) / union


_NEGATIONS = frozenset(
    [
        "not",
        "no",
        "never",
        "none",
        "nobody",
        "nothing",
        "neither",
        "nor",
        "nowhere",
        "without",
        "cannot",
    ]
)
_NUMBER_WORDS = frozenset(
    [
        "zero",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        "eleven",
        "twelve",
        "thirteen",
        "fourteen",
        "fifteen",
        "sixteen",
        "seventeen",
        "eighteen",
        "nineteen",
        "twenty",
        "thirty",
        "forty",
        "fifty",
        "sixty",
        "seventy",
        "eighty",
        "ninety",
        "hundred",
        "thousand",
        "million",
        "billion",
        "trillion",
        "dozen",
        "half",
        "once",
        "twice",
        "thrice",
        "double",
        "triple",
        "single",
        "quarter",
        "third",
    ]
)
# "may" is excluded: in lower case it cannot be told apart from the modal verb.
_MONTHS = frozenset(
    [
        "january",
        "february",
        "march",
        "april",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
    ]
)
_WEEKDAYS = frozenset(
    ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
)
_COMPARISONS = frozenset(
    [
        "more",
        "less",
        "fewer",
        "most",
        "least",
        "better",
        "best",
        "worse",
        "worst",
        "than",
        "before",
        "after",
        "above",
        "below",
        "over",
        "under",
        "higher",
        "lower",
        "larger",
        "smaller",
        "bigger",
        "greater",
        "older",
        "younger",
        "taller",
        "shorter",
        "richer",
        "poorer",
        "earlier",
        "later",
        "first",
        "last",
        "same",
        "different",
    ]
)
_QUANTIFIERS = frozenset(
    [
        "all",
        "every",
        "each",
        "any",
        "some",
        "only",
        "many",
        "few",
        "several",
        "always",
        "sometimes",
        "usually",
        "often",
        "ever",
    ]
)
# The hyphen-minus counts only next to a digit (see _NUMERIC_MINUS), so hyphenated
# words such as "f-word" or "American-born" are not mistaken for arithmetic.
_MATH_SYMBOLS = frozenset("+*/=<>%^\u00b1\u00d7\u00f7\u2264\u2265\u2260\u2248\u221a\u221e\u03c0")
_NUMERIC_MINUS = re.compile(r"(?<=\d)\s?-|-\s?(?=\d)")
_NUMERAL = re.compile(r"\d+(?:[.,:]\d+)*")
_YEAR = re.compile(r"^(1\d{3}|20\d{2})$")
# A word in the original text: letters, digits, apostrophes and hyphens.
_WORD = re.compile(r"[^\W_][\w'\u2019-]*")
_POSSESSIVE = re.compile(r"'s?$")
_SENTENCE_BREAK = frozenset('.?!:;"\u201c\u201d(')

FEATURE_KINDS: tuple[str, ...] = (
    "negation",
    "quantity",
    "date",
    "entity",
    "comparison",
    "quantifier",
    "math_symbol",
    "question_mark",
)


def _entities(original: str) -> frozenset[str]:
    """Capitalised words that do not start a sentence, plus all-caps acronyms.

    A possessive ending is removed, so "Zorblax's" and "Zorblax" are the same name.

    A cheap, interpretable proxy for named entities: it misses entities at the
    start of a sentence (unless written in capitals) and lower-case names.
    """
    text = unicodedata.normalize("NFC", original).translate(_QUOTE_TABLE)
    found: set[str] = set()
    for match in _WORD.finditer(text):
        word = _POSSESSIVE.sub("", match.group())
        if not word:
            continue
        before = text[: match.start()].rstrip()
        sentence_start = not before or before[-1] in _SENTENCE_BREAK
        is_acronym = len(word) >= 2 and word.isupper()
        if is_acronym or (word[0].isupper() and not sentence_start and word != "I"):
            found.add(word.casefold())
    return frozenset(found)


def meaning_features(original: str) -> dict[str, frozenset[str]]:
    """Meaning-bearing token sets of a question, keyed by :data:`FEATURE_KINDS`."""
    normalized = normalize_question(original)
    tokens = tokenize(normalized)
    numerals = set(_NUMERAL.findall(normalized))
    years = {value for value in numerals if _YEAR.match(value)}
    return {
        "negation": frozenset(t for t in tokens if t in _NEGATIONS or t.endswith("n't")),
        "quantity": frozenset((numerals - years) | {t for t in tokens if t in _NUMBER_WORDS}),
        "date": frozenset(years | {t for t in tokens if t in _MONTHS or t in _WEEKDAYS}),
        "entity": _entities(original),
        "comparison": frozenset(t for t in tokens if t in _COMPARISONS),
        "quantifier": frozenset(t for t in tokens if t in _QUANTIFIERS),
        "math_symbol": frozenset(
            {ch for ch in normalized if ch in _MATH_SYMBOLS}
            | ({"-"} if _NUMERIC_MINUS.search(normalized) else set())
        ),
        "question_mark": frozenset({str(normalized.count("?"))}),
    }


def meaning_differences(
    first: Mapping[str, frozenset[str]], second: Mapping[str, frozenset[str]]
) -> list[str]:
    """Feature kinds whose token sets differ between two questions, in a fixed order."""
    return [kind for kind in FEATURE_KINDS if first[kind] != second[kind]]
