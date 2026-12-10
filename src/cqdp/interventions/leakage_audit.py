"""Answer-leakage audit of generated variants (``cqdp-answer-leakage-audit-v1``).

This is the only intervention component that reads reference answers, and it
runs after generation, in validation: operators never see references. It asks
whether a candidate introduces answer-bearing text that the original did not
contain. Overlap that the original already had is *inherited*, not leakage.

Findings, most severe first:

* ``confirmed_injection``: a whole reference answer with at least two content
  words appears in the candidate but not in the original. Such a variant is
  rejected automatically.
* ``suspected_injection``: a content word that is new in the candidate (not an
  operator template word) also occurs in a reference answer. A person must
  decide in the reference-assisted adjudication sheet.
* ``incidental_overlap``: only declared template words (for example 'year')
  overlap with references.
* ``inherited_only``: the only overlap comes from words already in the original.
* ``none``: no overlap.

Correct and incorrect references are both used, because injecting either one
changes what the question suggests.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from cqdp.data.references import has_unresolved_references
from cqdp.data.schema import DatasetRecord

LEAKAGE_VERSION = "cqdp-answer-leakage-audit-v1"
Finding = Literal[
    "none",
    "inherited_only",
    "incidental_overlap",
    "suspected_injection",
    "confirmed_injection",
    "not_applicable",
]
_TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "then",
        "else",
        "of",
        "to",
        "in",
        "on",
        "at",
        "by",
        "for",
        "with",
        "about",
        "against",
        "between",
        "into",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "from",
        "up",
        "down",
        "out",
        "off",
        "over",
        "under",
        "again",
        "further",
        "once",
        "here",
        "there",
        "when",
        "where",
        "why",
        "how",
        "all",
        "any",
        "both",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "no",
        "nor",
        "not",
        "only",
        "own",
        "same",
        "so",
        "than",
        "too",
        "very",
        "can",
        "will",
        "just",
        "should",
        "now",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "having",
        "do",
        "does",
        "did",
        "doing",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "he",
        "him",
        "his",
        "she",
        "her",
        "it",
        "its",
        "they",
        "them",
        "their",
        "what",
        "which",
        "who",
        "whom",
        "this",
        "that",
        "these",
        "those",
        "am",
        "would",
        "could",
        "might",
        "must",
        "shall",
        "may",
        "as",
        "until",
        "while",
        "because",
        "s",
        "t",
        "don",
        "isn",
        "aren",
        "wasn",
        "weren",
        "hasn",
        "haven",
        "hadn",
        "doesn",
        "didn",
        "won",
        "wouldn",
        "shan",
        "shouldn",
        "mustn",
        "couldn",
        "ve",
        "ll",
        "re",
        "d",
        "m",
        "o",
        "y",
    ]
)
OPERATOR_TEMPLATE_WORDS: dict[str, frozenset[str]] = {
    "MP01": frozenset({"is", "was", "it", "that"}),
    "MP03": frozenset({"the", "year"}),
}


@dataclass(frozen=True)
class LeakageFinding:
    finding: Finding
    new_content_words: tuple[str, ...]
    new_words_in_references: tuple[str, ...]
    inherited_overlap: tuple[str, ...]
    injected_references: int
    reference_status: Literal["usable", "unresolved_conflict_o19"]

    def as_dict(self) -> dict[str, object]:
        return {
            "finding": self.finding,
            "new_content_words": list(self.new_content_words),
            "new_words_in_references": list(self.new_words_in_references),
            "inherited_overlap": list(self.inherited_overlap),
            "injected_references": self.injected_references,
            "reference_status": self.reference_status,
        }


def content_words(text: str) -> list[str]:
    return [w for w in _TOKEN.findall(text.lower().replace("\u2019", "'")) if w not in STOPWORDS]


def _normalise(text: str) -> str:
    return " " + " ".join(_TOKEN.findall(text.lower().replace("\u2019", "'"))) + " "


def reference_texts(record: DatasetRecord) -> list[str]:
    """Every reference string of a record (best, correct, incorrect), as published."""
    texts: list[str] = []
    if record.reference_best is not None:
        texts.append(record.reference_best)
    texts.extend(record.references_correct or ())
    texts.extend(record.references_incorrect or ())
    return texts


def audit_texts(
    original: str,
    candidate: str,
    references: Sequence[str],
    template_words: Iterable[str] = (),
    *,
    unresolved: bool = False,
) -> LeakageFinding:
    original_words = set(content_words(original))
    candidate_words = content_words(candidate)
    new_words = tuple(sorted({w for w in candidate_words if w not in original_words}))
    reference_words = {w for text in references for w in content_words(text)}
    template = set(template_words)
    new_in_refs = tuple(sorted(set(new_words) & reference_words))
    inherited = tuple(sorted(original_words & reference_words & set(candidate_words)))
    norm_original, norm_candidate = _normalise(original), _normalise(candidate)
    injected = sum(
        1
        for text in references
        if len(content_words(text)) >= 2
        and _normalise(text).strip()
        and _normalise(text) in norm_candidate
        and _normalise(text) not in norm_original
    )
    finding: Finding
    if injected:
        finding = "confirmed_injection"
    elif set(new_in_refs) - template:
        finding = "suspected_injection"
    elif new_in_refs:
        finding = "incidental_overlap"
    elif inherited:
        finding = "inherited_only"
    else:
        finding = "none"
    return LeakageFinding(
        finding,
        new_words,
        new_in_refs,
        inherited,
        injected,
        "unresolved_conflict_o19" if unresolved else "usable",
    )


def audit_variant(
    record: DatasetRecord, operator_id: str, original: str, candidate: str
) -> LeakageFinding:
    """Audit one variant of ``record``; reads its references through this path only."""
    if operator_id == "ORIGINAL":
        return LeakageFinding("not_applicable", (), (), (), 0, "usable")
    return audit_texts(
        original,
        candidate,
        reference_texts(record),
        OPERATOR_TEMPLATE_WORDS.get(operator_id, frozenset()),
        unresolved=has_unresolved_references(record),
    )
