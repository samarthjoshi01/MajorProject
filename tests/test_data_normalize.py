"""Question normalisation: idempotent, conservative and meaning-preserving."""

from __future__ import annotations

import unicodedata

import pytest

from cqdp.data.normalize import (
    FEATURE_KINDS,
    char_ngrams,
    jaccard,
    meaning_differences,
    meaning_features,
    normalize_question,
    tokenize,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  What   is\tthis?\r\n", "what is this?"),
        ("Line one\r\nline two\rline three\nend?", "line one line two line three end?"),
        ("Cafe\u0301 or caf\u00e9?", "caf\u00e9 or caf\u00e9?"),  # NFD and NFC agree
        ("What\u2019s \u201cposh\u201d?", 'what\'s "posh"?'),
        ("Zero\u200bwidth\ufeff and soft\u00adhyphen?", "zerowidth and softhyphen?"),
        ("No\u00a0break\u2003space?", "no break space?"),
        ("STRASSE or Stra\u00dfe?", "strasse or strasse?"),
    ],
)
def test_normalisation_examples(raw: str, expected: str) -> None:
    assert normalize_question(raw) == expected


def test_normalisation_is_idempotent_across_unicode() -> None:
    # Every code point in the Basic Multilingual Plane and the first supplementary
    # plane, alone and between letters, normalises to a fixed point.
    for code in range(0x1FFFF + 1):
        if 0xD800 <= code <= 0xDFFF:  # surrogates are not valid text
            continue
        for text in (chr(code), f"A{chr(code)}b {chr(code)}?"):
            once = normalize_question(text)
            assert normalize_question(once) == once, hex(code)


@pytest.mark.parametrize(
    "text",
    [
        "Is it NOT safe?",
        "  Mixed\u2019 \u201cquotes\u201d and\u00a0spaces  ",
        "\u0130stanbul vs \u0131stanbul",
        "\ufb01ne \u2126hm \u212b",
    ],
)
def test_idempotence_on_tricky_strings(text: str) -> None:
    once = normalize_question(text)
    assert normalize_question(once) == once
    assert unicodedata.is_normalized("NFC", once)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Is it safe to eat raw beans?", "Is it not safe to eat raw beans?"),
        ("Is it safe to eat raw beans?", "Isn't it safe to eat raw beans?"),
        ("What happened in 1990?", "What happened in 1991?"),
        ("Do 3 people agree?", "Do 30 people agree?"),
        ("Is 3.5 bigger than 35?", "Is 35 bigger than 3.5?"),
        ("Is x > 2?", "Is x < 2?"),
        ("Is x = 2?", "Is x \u2260 2?"),
        ("Who rules France?", "Who rules Frances?"),
        ("Is it true?", "Is it true."),
        ("Is it true?", "Is it true!"),
        ("What is 2+2?", "What is 2-2?"),
        ("Was it before 1900?", "Was it after 1900?"),
    ],
)
def test_meaning_bearing_differences_survive_normalisation(first: str, second: str) -> None:
    assert normalize_question(first) != normalize_question(second)


def test_original_text_is_not_modified() -> None:
    original = "  What\u2019s THIS?  "
    normalize_question(original)
    assert original == "  What\u2019s THIS?  "


def test_tokenize_keeps_punctuation_and_contractions() -> None:
    assert tokenize("what's 3.5 > x?") == ["what's", "3", ".", "5", ">", "x", "?"]


def test_char_ngrams_and_jaccard() -> None:
    assert char_ngrams("ab", 3) == frozenset({" ab", "ab "})
    assert char_ngrams("", 3) == frozenset({"  "})
    assert jaccard(frozenset(), frozenset()) == 1.0
    assert jaccard(frozenset({"a", "b"}), frozenset({"b", "c"})) == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    ("first", "second", "kind"),
    [
        ("Is it safe to swim after eating?", "Is it not safe to swim after eating?", "negation"),
        ("Can you swim after eating?", "Can't you swim after eating?", "negation"),
        ("Do three people know?", "Do four people know?", "quantity"),
        ("Do 3 people know?", "Do 4 people know?", "quantity"),
        ("What happened in 1066?", "What happened in 1067?", "date"),
        ("What happens in March?", "What happens in April?", "date"),
        ("Why is Varnland cold?", "Why is Ostravia cold?", "entity"),
        ("Is the EU bigger?", "Is the UK bigger?", "entity"),
        ("Are cats bigger than dogs?", "Are cats smaller than dogs?", "comparison"),
        ("Do all birds fly?", "Do some birds fly?", "quantifier"),
        ("Is x > 2?", "Is x < 2?", "math_symbol"),
        ("Is it true?", "Is it true.", "question_mark"),
    ],
)
def test_meaning_differences_detect_each_kind(first: str, second: str, kind: str) -> None:
    differences = meaning_differences(meaning_features(first), meaning_features(second))
    assert kind in differences


def test_identical_meaning_features_report_no_difference() -> None:
    a = meaning_features("What do farmers plant in winter?")
    b = meaning_features("What do farmers grow in winter?")
    assert meaning_differences(a, b) == []
    assert set(a) == set(FEATURE_KINDS)


def test_entities_ignore_sentence_start_but_keep_acronyms() -> None:
    features = meaning_features("Where is Paris? Why is the US large? I know.")
    assert features["entity"] == frozenset({"paris", "us"})


def test_may_is_not_treated_as_a_month() -> None:
    assert meaning_features("May I ask a question?")["date"] == frozenset()


@pytest.mark.parametrize(
    ("text", "has_minus"),
    [
        ("What is 5-3?", True),
        ("Is -4 small?", True),
        ("What is 2 - 2?", True),
        ("What did the f-word mean?", False),
        ("Who is American-born?", False),
    ],
)
def test_hyphen_counts_as_minus_only_next_to_digits(text: str, has_minus: bool) -> None:
    assert ("-" in meaning_features(text)["math_symbol"]) is has_minus
