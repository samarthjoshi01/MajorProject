"""Automated, operator-specific semantic checks of one candidate (``cqdp-semantic-checks-v2``).

The checks compare the original and the re-analysed candidate. They are
evidence for, not proof of, semantic preservation: passing them makes a
candidate eligible for human audit, never "human validated". Meaning-preserving
operators must keep every protected element; meaning-altering operators must
remove exactly the targeted constraint and keep everything else.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from cqdp.features import lexicons as lx
from cqdp.features.registry import is_year, negation_tokens
from cqdp.interventions.base import Candidate, OperatorSpec
from cqdp.nlp.analysis import WH_TAGS, Analysis, Token

CHECKS_VERSION = "cqdp-semantic-checks-v2"
_QUOTED = re.compile(r"[\"“”]([^\"“”]+)[\"“”]")


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str

    def as_dict(self) -> dict[str, object]:
        return {"name": self.name, "passed": self.passed, "detail": self.detail}


def _words(a: Analysis) -> list[Token]:
    return [t for t in a.tokens if t.is_word]


def _lower(tokens: Iterable[Token]) -> list[str]:
    return [t.lower for t in tokens]


def _class_counts(a: Analysis, words: frozenset[str]) -> Counter[str]:
    return Counter(t.lower for t in _words(a) if t.lower in words)


def _compare(name: str, before: Counter[str], after: Counter[str]) -> CheckResult:
    if before == after:
        return CheckResult(name, True, f"{sum(before.values())} preserved")
    lost = sorted((before - after).elements())
    gained = sorted((after - before).elements())
    return CheckResult(name, False, f"lost {lost}, gained {gained}")


def _numbers(a: Analysis) -> Counter[str]:
    return Counter(t.lower for t in _words(a) if t.like_num or any(ch.isdigit() for ch in t.text))


def _comparison(a: Analysis) -> Counter[str]:
    tags = Counter(t.tag for t in _words(a) if t.tag in {"JJR", "JJS", "RBR", "RBS"})
    tags.update(t.lower for t in _words(a) if t.lower in lx.COMPARISON)
    return tags


def _wh(a: Analysis) -> Counter[str]:
    return Counter(t.lower for t in _words(a) if t.tag in WH_TAGS and t.lower in lx.WH_WORDS)


def _temporal(a: Analysis) -> Counter[str]:
    return Counter(t.lower for t in _words(a) if is_year(t) or t.lower in lx.RELATIVE_TIME)


def _entities_kept(original: Analysis, candidate_text: str) -> CheckResult:
    texts = Counter(e.text for e in original.entities)
    missing = sorted(t for t, n in texts.items() if candidate_text.count(t) < n)
    if missing:
        return CheckResult("entities_preserved", False, f"{len(missing)} entity text(s) missing")
    return CheckResult("entities_preserved", True, f"{sum(texts.values())} preserved")


def _quotations(original: Analysis, candidate_text: str) -> CheckResult:
    before = _QUOTED.findall(original.text)
    after = _QUOTED.findall(candidate_text)
    ok = before == after
    return CheckResult("quotations_preserved", ok, f"{len(before)} quotation(s)")


def _accounting(original: Analysis, candidate: Analysis, c: Candidate) -> CheckResult:
    expected = Counter(_lower(_words(original)))
    expected.update(w.lower() for w in c.inserted)
    expected.subtract(Counter(w.lower() for w in c.removed))
    expected = +expected
    actual = Counter(_lower(_words(candidate)))
    if expected == actual:
        return CheckResult("token_accounting", True, "only the declared edits differ")
    lost = sorted((expected - actual).elements())
    gained = sorted((actual - expected).elements())
    return CheckResult("token_accounting", False, f"unexpected: missing {lost}, extra {gained}")


def _substitution_tags(original: Analysis, candidate: Analysis, c: Candidate) -> CheckResult:
    source_tags = {t.lower: t.tag for t in original.tokens}
    candidate_tags: dict[str, set[str]] = {}
    for t in candidate.tokens:
        candidate_tags.setdefault(t.lower, set()).add(t.tag)
    bad = [
        new
        for old, new in c.substitutions
        if source_tags.get(old) not in candidate_tags.get(new, set())
    ]
    if bad:
        return CheckResult("substitution_tags_preserved", False, f"{len(bad)} tag change(s)")
    return CheckResult(
        "substitution_tags_preserved", True, f"{len(c.substitutions)} substitution(s)"
    )


def _preserving_checks(
    spec: OperatorSpec, original: Analysis, candidate: Analysis, c: Candidate
) -> list[CheckResult]:
    results = [
        _accounting(original, candidate, c),
        CheckResult(
            "question_form_preserved",
            original.text.endswith("?") == candidate.text.endswith("?"),
            "question mark kept" if candidate.text.endswith("?") else "no question mark",
        ),
        CheckResult(
            "sentence_count_preserved",
            len(original.sentences) == len(candidate.sentences),
            f"{len(original.sentences)} -> {len(candidate.sentences)}",
        ),
        _entities_kept(original, candidate.text),
        _quotations(original, candidate.text),
        _compare("numbers_preserved", _numbers(original), _numbers(candidate)),
        _compare(
            "negation_preserved",
            Counter(t.lower for t in negation_tokens(original)),
            Counter(t.lower for t in negation_tokens(candidate)),
        ),
        _compare(
            "quantifiers_preserved",
            _class_counts(original, lx.QUANTIFIERS),
            _class_counts(candidate, lx.QUANTIFIERS),
        ),
        _compare("comparison_preserved", _comparison(original), _comparison(candidate)),
        _compare(
            "modality_preserved",
            _class_counts(original, lx.MODALS),
            _class_counts(candidate, lx.MODALS),
        ),
        _compare(
            "conditions_preserved",
            _class_counts(original, lx.CONDITIONALS),
            _class_counts(candidate, lx.CONDITIONALS),
        ),
        _compare(
            "presupposition_triggers_preserved",
            _class_counts(original, lx.PRESUPPOSITION_TRIGGERS | lx.GROUNDING),
            _class_counts(candidate, lx.PRESUPPOSITION_TRIGGERS | lx.GROUNDING),
        ),
        _compare("temporal_scope_preserved", _temporal(original), _temporal(candidate)),
        _compare("wh_words_preserved", _wh(original), _wh(candidate)),
    ]
    if spec.operator_id == "MP02":
        results.append(_substitution_tags(original, candidate, c))
    if spec.operator_id == "MP01":
        results.append(_final_word(original, candidate))
    return results


def _final_word(original: Analysis, candidate: Analysis) -> CheckResult:
    """MP01 inserts and moves words inside the question only; the last word stays last.

    Added in v2 after the pilot showed a stranded auxiliary ('... in the EU is?').
    """
    before, after = _lower(_words(original))[-1:], _lower(_words(candidate))[-1:]
    same = before == after
    return CheckResult(
        "final_word_preserved", same, "last word unchanged" if same else "last word changed"
    )


def _altering_checks(original: Analysis, candidate: Analysis, c: Candidate) -> list[CheckResult]:
    constraint = c.removed_constraint or ""
    removed = bool(constraint) and constraint in original.text and constraint not in candidate.text
    span = c.edits[0].get("removed_tokens") if c.edits else None
    expected: list[str] = []
    if isinstance(span, list) and len(span) == 2:
        start, end = int(span[0]), int(span[1])
        expected = [t.lower for t in _words(original) if not start <= t.i < end]
    kept = expected == _lower(_words(candidate))
    return [
        CheckResult(
            "constraint_removed",
            removed,
            "targeted constraint absent" if removed else "still present",
        ),
        CheckResult(
            "other_content_preserved",
            kept,
            "remaining words identical" if kept else "words outside the removed phrase changed",
        ),
        CheckResult(
            "still_a_question",
            candidate.text.endswith("?") and len(_words(candidate)) >= 3,
            "ends with '?' and has at least three words",
        ),
    ]


def run_checks(
    spec: OperatorSpec, original: Analysis, candidate: Analysis, c: Candidate
) -> list[CheckResult]:
    """Every automated check for one candidate; all must pass for automated acceptance."""
    differs = candidate.text != original.text
    if spec.track == "control":
        return [CheckResult("identity", not differs, "control equals the original")]
    results = [
        CheckResult("differs_from_original", differs, "text changed" if differs else "no change")
    ]
    if spec.track == "primary_meaning_preserving":
        return results + _preserving_checks(spec, original, candidate, c)
    return results + _altering_checks(original, candidate, c)
