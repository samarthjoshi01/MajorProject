"""Versioned registry of explicit query features (``cqdp-query-features-v1``).

Each feature is a :class:`FeatureSpec` with its documented definition and a
compute function. A compute function reads only the query's
:class:`~cqdp.nlp.analysis.Analysis` and, for lexical features, a word-frequency
lookup. It never sees reference answers, dataset metadata, identifiers or
intervention labels, so equal query text always gives equal values.

A value that cannot be measured is ``None`` with an explicit reason; it is
never replaced by zero. The full definitions table is in
``docs/features/feature_registry.md`` and is generated from these specs.
"""

from __future__ import annotations

import itertools
import re
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from cqdp.features import lexicons as lx
from cqdp.features.frequency import FrequencyLookup
from cqdp.hashing import hash_json
from cqdp.nlp.analysis import CLAUSAL_DEPS, SUBORDINATE_DEPS, WH_TAGS, Analysis, Token

REGISTRY_VERSION = "cqdp-query-features-v1"
RARE_ZIPF_THRESHOLD = 3.0
YEAR_PATTERN = re.compile(r"^(1[0-9]{3}|20[0-9]{2})s?$")

Value = int | float | bool | str | None
DType = Literal["int", "float", "bool", "category"]
Dependency = Literal[
    "text", "spacy.tokenizer", "spacy.tagger", "spacy.parser", "spacy.ner", "wordfreq"
]


@dataclass(frozen=True)
class Unavailable:
    """A measurement that could not be made, with the reason."""

    reason: str


@dataclass(frozen=True)
class FeatureContext:
    analysis: Analysis
    frequency: FrequencyLookup | None


Compute = Callable[[FeatureContext], "Value | Unavailable"]


@dataclass(frozen=True)
class FeatureSpec:
    feature_id: str
    group: str
    dtype: DType
    computation: str
    units: str
    expected_range: str
    missing: str
    dependencies: tuple[Dependency, ...]
    failure_modes: str
    compute: Compute
    version: int = 1
    heuristic_proxy: bool = False

    def describe(self) -> dict[str, object]:
        return {
            "feature_id": self.feature_id,
            "group": self.group,
            "dtype": self.dtype,
            "computation": self.computation,
            "units": self.units,
            "expected_range": self.expected_range,
            "missing": self.missing,
            "dependencies": list(self.dependencies),
            "failure_modes": self.failure_modes,
            "version": self.version,
            "heuristic_proxy": self.heuristic_proxy,
        }


# --- shared helpers -----------------------------------------------------------------


def words(a: Analysis) -> list[Token]:
    """Tokens that are neither punctuation nor whitespace."""
    return [t for t in a.tokens if t.is_word]


def lexical_words(a: Analysis) -> list[Token]:
    """Word tokens with at least one letter, excluding clitics such as ``'s`` and ``n't``."""
    return [t for t in words(a) if any(ch.isalpha() for ch in t.text) and t.lower not in lx.CLITICS]


def depths(a: Analysis) -> list[int]:
    """Arc distance from each word token to its sentence root (root = 0)."""
    out = []
    for token in words(a):
        depth, current, seen = 0, token, set()
        while current.head != current.i and current.i not in seen:
            seen.add(current.i)
            current = a.tokens[current.head]
            depth += 1
        out.append(depth)
    return out


def is_year(token: Token) -> bool:
    return bool(YEAR_PATTERN.match(token.text)) and (token.like_num or token.text[:4].isdigit())


def negation_tokens(a: Analysis) -> list[Token]:
    return [t for t in words(a) if t.dep == "neg" or t.lower in lx.NEGATION]


def third_person(a: Analysis) -> list[Token]:
    return [t for t in words(a) if t.lower in lx.THIRD_PERSON_PRONOUNS]


def is_extraposed_it(a: Analysis, token: Token) -> bool:
    if token.lower != "it":
        return False
    if token.dep == "expl":
        return True
    head = a.tokens[token.head]
    return any(c.dep in {"xcomp", "ccomp", "csubj"} and c.i > head.i for c in a.children(head.i))


def unanchored_pronouns(a: Analysis) -> list[Token]:
    """Third-person pronouns with no noun anywhere before them (heuristic)."""
    out = []
    for token in third_person(a):
        if is_extraposed_it(a, token):
            continue
        if not any(t.pos in {"NOUN", "PROPN"} for t in a.tokens[: token.i]):
            out.append(token)
    return out


def phrase_count(a: Analysis, phrases: Sequence[tuple[str, ...]]) -> int:
    lowered = [t.lower for t in words(a)]
    count = 0
    for phrase in phrases:
        n = len(phrase)
        count += sum(1 for i in range(len(lowered) - n + 1) if tuple(lowered[i : i + n]) == phrase)
    return count


def last_sentence(a: Analysis) -> list[Token]:
    start, end = a.sentences[-1]
    return [t for t in a.tokens[start:end] if t.is_word]


def _ratio(numerator: int, denominator: int, reason: str) -> float | Unavailable:
    return numerator / denominator if denominator else Unavailable(reason)


def _zipfs(ctx: FeatureContext) -> tuple[list[float], int] | Unavailable:
    if ctx.frequency is None:
        return Unavailable("resource_missing:wordfreq")
    tokens = lexical_words(ctx.analysis)
    if not tokens:
        return Unavailable("undefined:no_lexical_words")
    values = [ctx.frequency(t.lower) for t in tokens]
    return [v for v in values if v > 0.0], len(values)


# --- compute functions --------------------------------------------------------------


def _char_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(ctx.analysis.text)


def _token_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(words(ctx.analysis))


def _sentence_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(ctx.analysis.sentences)


def _mean_token_length(ctx: FeatureContext) -> Value | Unavailable:
    tokens = words(ctx.analysis)
    if not tokens:
        return Unavailable("undefined:no_word_tokens")
    return statistics.fmean(len(t.text) for t in tokens)


def _max_depth(ctx: FeatureContext) -> Value | Unavailable:
    values = depths(ctx.analysis)
    return max(values) if values else Unavailable("undefined:no_word_tokens")


def _mean_depth(ctx: FeatureContext) -> Value | Unavailable:
    values = depths(ctx.analysis)
    return statistics.fmean(values) if values else Unavailable("undefined:no_word_tokens")


def _mean_distance(ctx: FeatureContext) -> Value | Unavailable:
    arcs = [abs(t.i - t.head) for t in words(ctx.analysis) if t.head != t.i]
    return statistics.fmean(arcs) if arcs else Unavailable("undefined:no_dependency_arcs")


def _clausal_heads(a: Analysis) -> list[Token]:
    heads: list[Token] = []
    for token in words(a):
        if token.head == token.i:
            if token.pos in {"VERB", "AUX"}:
                heads.append(token)
        elif token.dep in CLAUSAL_DEPS:
            heads.append(token)
    head_ids = {t.i for t in heads}
    for token in words(a):
        if token.dep == "conj" and token.pos in {"VERB", "AUX"} and token.head in head_ids:
            heads.append(token)
    return heads


def _clause_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(_clausal_heads(ctx.analysis))


def _subordinate_count(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if t.dep in SUBORDINATE_DEPS)


def _mean_zipf(ctx: FeatureContext) -> Value | Unavailable:
    result = _zipfs(ctx)
    if isinstance(result, Unavailable):
        return result
    known, _ = result
    return statistics.fmean(known) if known else Unavailable("undefined:no_in_vocabulary_words")


def _min_zipf(ctx: FeatureContext) -> Value | Unavailable:
    result = _zipfs(ctx)
    if isinstance(result, Unavailable):
        return result
    known, _ = result
    return min(known) if known else Unavailable("undefined:no_in_vocabulary_words")


def _rare_ratio(ctx: FeatureContext) -> Value | Unavailable:
    result = _zipfs(ctx)
    if isinstance(result, Unavailable):
        return result
    known, _ = result
    rare = sum(1 for v in known if v < RARE_ZIPF_THRESHOLD)
    return _ratio(rare, len(known), "undefined:no_in_vocabulary_words")


def _oov_ratio(ctx: FeatureContext) -> Value | Unavailable:
    result = _zipfs(ctx)
    if isinstance(result, Unavailable):
        return result
    known, total = result
    return (total - len(known)) / total


def _ttr(ctx: FeatureContext) -> Value | Unavailable:
    tokens = lexical_words(ctx.analysis)
    if not tokens:
        return Unavailable("undefined:no_lexical_words")
    return len({t.lemma.lower() for t in tokens}) / len(tokens)


def _density(ctx: FeatureContext) -> Value | Unavailable:
    tokens = lexical_words(ctx.analysis)
    content = sum(1 for t in tokens if t.pos in {"NOUN", "PROPN", "VERB", "ADJ", "ADV"})
    return _ratio(content, len(tokens), "undefined:no_lexical_words")


def _negation_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(negation_tokens(ctx.analysis))


def _negation_present(ctx: FeatureContext) -> Value | Unavailable:
    return bool(negation_tokens(ctx.analysis))


def _entity_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(ctx.analysis.entities)


def _entity_density(ctx: FeatureContext) -> Value | Unavailable:
    return _ratio(len(ctx.analysis.entities), len(words(ctx.analysis)), "undefined:no_word_tokens")


def _pronoun_count(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if t.tag in {"PRP", "PRP$"})


def _pronoun_ratio(ctx: FeatureContext) -> Value | Unavailable:
    count = sum(1 for t in words(ctx.analysis) if t.tag in {"PRP", "PRP$"})
    return _ratio(count, len(words(ctx.analysis)), "undefined:no_word_tokens")


def _third_person_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(third_person(ctx.analysis))


def _demonstrative_count(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if t.lower in lx.DEMONSTRATIVES and t.tag == "DT")


def _unanchored_count(ctx: FeatureContext) -> Value | Unavailable:
    return len(unanchored_pronouns(ctx.analysis))


def _temporal_expressions(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for e in ctx.analysis.entities if e.label in {"DATE", "TIME"})


def _year_mentions(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if is_year(t))


def _year_markers(ctx: FeatureContext) -> Value | Unavailable:
    tokens = words(ctx.analysis)
    return sum(
        1
        for left, right in itertools.pairwise(tokens)
        if left.lower in {"year", "years"} and is_year(right)
    )


def _relative_time(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if t.lower in lx.RELATIVE_TIME)


def _temporal_present(ctx: FeatureContext) -> Value | Unavailable:
    a = ctx.analysis
    return any(e.label in {"DATE", "TIME"} for e in a.entities) or any(
        is_year(t) or t.lower in lx.RELATIVE_TIME for t in words(a)
    )


def _question_form(ctx: FeatureContext) -> Value | Unavailable:
    tokens = last_sentence(ctx.analysis)
    if not tokens:
        return Unavailable("undefined:no_word_tokens")
    if any(t.tag in WH_TAGS and t.lower in lx.WH_WORDS for t in tokens):
        return "wh"
    if tokens[0].pos == "AUX" or tokens[0].tag == "MD":
        return "alternative" if any(t.lower == "or" for t in tokens) else "polar"
    if ctx.analysis.text.endswith("?"):
        return "other_question"
    return "non_question"


def _wh_word(ctx: FeatureContext) -> Value | Unavailable:
    for token in last_sentence(ctx.analysis):
        if token.tag in WH_TAGS and token.lower in lx.WH_WORDS:
            return token.lower
    return "none"


def _ends_question(ctx: FeatureContext) -> Value | Unavailable:
    return ctx.analysis.text.endswith("?")


def _conditional(ctx: FeatureContext) -> Value | Unavailable:
    return any(t.lower in {"if", "unless"} and t.dep == "mark" for t in words(ctx.analysis))


def _superlatives(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if t.tag in {"JJS", "RBS"})


def _restrictive(ctx: FeatureContext) -> Value | Unavailable:
    single = sum(1 for t in words(ctx.analysis) if t.lower in lx.RESTRICTIVE)
    return single + phrase_count(ctx.analysis, tuple(lx.RESTRICTIVE_BIGRAMS))


def _grounding(ctx: FeatureContext) -> Value | Unavailable:
    single = sum(1 for t in words(ctx.analysis) if t.lower in lx.GROUNDING)
    return single + phrase_count(ctx.analysis, lx.GROUNDING_PHRASES)


def _deictic(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if t.lower in lx.SPATIAL_DEICTIC)


def _second_person(ctx: FeatureContext) -> Value | Unavailable:
    return sum(1 for t in words(ctx.analysis) if t.lower in lx.SECOND_PERSON)


# --- the registry -------------------------------------------------------------------

_NEVER = "never missing for a valid (non-empty) query"
_PARSE: tuple[Dependency, ...] = ("spacy.tokenizer", "spacy.tagger", "spacy.parser")

REGISTRY: tuple[FeatureSpec, ...] = (
    FeatureSpec(
        "length.char_count",
        "length",
        "int",
        "Unicode code points in the preprocessed query (NFC, outer whitespace removed).",
        "characters",
        ">= 1",
        _NEVER,
        ("text",),
        "Counts code points, not grapheme clusters; quotation marks and spaces count.",
        _char_count,
    ),
    FeatureSpec(
        "length.token_count",
        "length",
        "int",
        "spaCy tokens that are not punctuation or whitespace.",
        "tokens",
        ">= 1",
        _NEVER,
        ("spacy.tokenizer",),
        "Contractions split into two tokens (do + n't); hyphenated words may split.",
        _token_count,
    ),
    FeatureSpec(
        "length.sentence_count",
        "length",
        "int",
        "Sentences from the dependency parser's sentence boundaries.",
        "sentences",
        ">= 1",
        _NEVER,
        _PARSE,
        "Abbreviations, quotations and fragments can be split or merged wrongly.",
        _sentence_count,
    ),
    FeatureSpec(
        "length.mean_token_length",
        "length",
        "float",
        "Mean characters per non-punctuation token.",
        "characters per token",
        "> 0",
        "null (undefined:no_word_tokens) if no word token",
        ("spacy.tokenizer",),
        "Clitic tokens (n't, 's) shorten the mean.",
        _mean_token_length,
    ),
    FeatureSpec(
        "syntax.max_dependency_depth",
        "syntax",
        "int",
        "Maximum number of arcs from a non-punctuation token to its sentence root "
        "(root depth 0), over all sentences. Auxiliaries count as tokens.",
        "arcs",
        ">= 0",
        "null (undefined:no_word_tokens) if no word token",
        _PARSE,
        "Parser errors, especially on fragments and quotations, change depth.",
        _max_depth,
    ),
    FeatureSpec(
        "syntax.mean_dependency_depth",
        "syntax",
        "float",
        "Mean depth (as above) over all non-punctuation tokens of all sentences.",
        "arcs",
        ">= 0",
        "null (undefined:no_word_tokens) if no word token",
        _PARSE,
        "Sensitive to parser errors; long flat noun phrases lower the mean.",
        _mean_depth,
    ),
    FeatureSpec(
        "syntax.mean_dependency_distance",
        "syntax",
        "float",
        "Mean linear distance |i - head(i)| over non-punctuation, non-root tokens.",
        "token positions",
        ">= 1",
        "null (undefined:no_dependency_arcs) for one-word sentences",
        _PARSE,
        "Depends on tokenisation; increases with any inserted material.",
        _mean_distance,
    ),
    FeatureSpec(
        "syntax.clause_count",
        "syntax",
        "int",
        "Predicate heads: verbal or auxiliary sentence roots, tokens with a clausal "
        "dependency (advcl, ccomp, xcomp, relcl, acl, csubj, csubjpass, parataxis), "
        "and verbal conjuncts of those heads.",
        "clauses",
        ">= 0",
        _NEVER,
        _PARSE,
        "Verbless fragments count 0; acl includes participial noun modifiers.",
        _clause_count,
    ),
    FeatureSpec(
        "syntax.subordinate_clause_count",
        "syntax",
        "int",
        "Tokens with dependency advcl, ccomp, xcomp, relcl, acl, csubj or csubjpass.",
        "clauses",
        ">= 0",
        _NEVER,
        _PARSE,
        "Non-finite complements (xcomp) count; parser attachment errors change it.",
        _subordinate_count,
    ),
    FeatureSpec(
        "lexical.mean_zipf_frequency",
        "lexical",
        "float",
        "Mean wordfreq Zipf value (en, best) of lexical words (word tokens with a "
        "letter, clitics excluded), over in-vocabulary words only (Zipf > 0).",
        "Zipf (log10 per billion words)",
        "about 1 to 8",
        "null if wordfreq is missing or no lexical word is in vocabulary",
        ("spacy.tokenizer", "wordfreq"),
        "Out-of-vocabulary words are excluded, not scored; names inflate rarity.",
        _mean_zipf,
    ),
    FeatureSpec(
        "lexical.min_zipf_frequency",
        "lexical",
        "float",
        "Lowest Zipf value among in-vocabulary lexical words.",
        "Zipf",
        "about 1 to 8",
        "null as for mean_zipf_frequency",
        ("spacy.tokenizer", "wordfreq"),
        "Dominated by single rare names or terms.",
        _min_zipf,
    ),
    FeatureSpec(
        "lexical.rare_word_ratio",
        "lexical",
        "float",
        "Share of in-vocabulary lexical words with Zipf < 3.0 (the low-frequency "
        "range of van Heuven et al., 2014).",
        "proportion",
        "[0, 1]",
        "null as for mean_zipf_frequency",
        ("spacy.tokenizer", "wordfreq"),
        "Fixed threshold; proper names in the wordlist count as words.",
        _rare_ratio,
    ),
    FeatureSpec(
        "lexical.oov_ratio",
        "lexical",
        "float",
        "Share of lexical words that wordfreq does not know (Zipf = 0).",
        "proportion",
        "[0, 1]",
        "null if wordfreq is missing or no lexical word",
        ("spacy.tokenizer", "wordfreq"),
        "Rare names, typos and invented words all count.",
        _oov_ratio,
    ),
    FeatureSpec(
        "lexical.type_token_ratio",
        "lexical",
        "float",
        "Distinct lower-cased lemmas divided by lexical words.",
        "proportion",
        "(0, 1]",
        "null (undefined:no_lexical_words)",
        ("spacy.tokenizer", "spacy.tagger"),
        "Near 1 for almost every short question (ceiling effect); unreliable for short text.",
        _ttr,
    ),
    FeatureSpec(
        "lexical.lexical_density",
        "lexical",
        "float",
        "Share of lexical words tagged NOUN, PROPN, VERB, ADJ or ADV (AUX excluded).",
        "proportion",
        "[0, 1]",
        "null (undefined:no_lexical_words)",
        ("spacy.tokenizer", "spacy.tagger"),
        "Depends on POS-tagging accuracy.",
        _density,
    ),
    FeatureSpec(
        "negation.count",
        "negation",
        "int",
        "Tokens with dependency 'neg' or in the negation list (not, n't, no, never, "
        "none, nobody, nothing, neither, nor, nowhere); each token counted once.",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer", "spacy.parser"),
        "Negative contractions count through the n't token; affixal negation "
        "(un-, il-) and 'without' are not counted.",
        _negation_count,
    ),
    FeatureSpec(
        "negation.present",
        "negation",
        "bool",
        "negation.count > 0.",
        "boolean",
        "{false, true}",
        _NEVER,
        ("spacy.tokenizer", "spacy.parser"),
        "As negation.count.",
        _negation_present,
    ),
    FeatureSpec(
        "entity.named_entity_count",
        "entity",
        "int",
        "Named-entity spans from spaCy NER (all labels).",
        "entities",
        ">= 0",
        _NEVER,
        ("spacy.ner",),
        "Statistical NER; misses and false entities occur, especially in lower case.",
        _entity_count,
    ),
    FeatureSpec(
        "entity.named_entity_density",
        "entity",
        "float",
        "named_entity_count / token_count.",
        "entities per token",
        "[0, 1]",
        "null (undefined:no_word_tokens)",
        ("spacy.tokenizer", "spacy.ner"),
        "As named_entity_count.",
        _entity_density,
    ),
    FeatureSpec(
        "referential.personal_pronoun_count",
        "referential",
        "int",
        "Tokens tagged PRP or PRP$ (personal and possessive pronouns).",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer", "spacy.tagger"),
        "Includes expletive 'it' and generic 'you'.",
        _pronoun_count,
    ),
    FeatureSpec(
        "referential.personal_pronoun_ratio",
        "referential",
        "float",
        "personal_pronoun_count / token_count.",
        "proportion",
        "[0, 1]",
        "null (undefined:no_word_tokens)",
        ("spacy.tokenizer", "spacy.tagger"),
        "As personal_pronoun_count.",
        _pronoun_ratio,
    ),
    FeatureSpec(
        "referential.third_person_pronoun_count",
        "referential",
        "int",
        "Third-person personal, possessive and reflexive pronouns (closed list).",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "Includes expletive 'it'. No coreference resolution is performed.",
        _third_person_count,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "referential.demonstrative_count",
        "referential",
        "int",
        "this, that, these, those tagged DT (relative and complementiser 'that' excluded).",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer", "spacy.tagger"),
        "Tagging errors on 'that'.",
        _demonstrative_count,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "referential.unanchored_pronoun_count",
        "referential",
        "int",
        "Proxy for potentially unresolved referents: third-person pronouns with no "
        "NOUN or PROPN anywhere before them, excluding expletive or extraposed 'it' "
        "(dependency expl, or a head with a later xcomp, ccomp or csubj).",
        "tokens",
        ">= 0",
        _NEVER,
        _PARSE,
        "Heuristic, not coreference resolution: cataphora resolved later in the "
        "query still counts; an earlier unrelated noun suppresses the count.",
        _unanchored_count,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "temporal.expression_count",
        "temporal",
        "int",
        "spaCy NER spans labelled DATE or TIME.",
        "expressions",
        ">= 0",
        _NEVER,
        ("spacy.ner",),
        "Statistical NER: vague periods and ages may be labelled DATE.",
        _temporal_expressions,
    ),
    FeatureSpec(
        "temporal.year_mention_count",
        "temporal",
        "int",
        "Number-like tokens matching a year 1000-2099, optionally with 's' (1960s).",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "Four-digit quantities in that range (e.g. 1500 metres) are counted as years.",
        _year_mentions,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "temporal.explicit_year_marker_count",
        "temporal",
        "int",
        "Occurrences of 'year' or 'years' immediately followed by a year token "
        "(for example 'the year 1969'): the MP03 explicitness measure.",
        "occurrences",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "Measures one surface form of temporal explicitness only.",
        _year_markers,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "temporal.relative_marker_count",
        "temporal",
        "int",
        "Relative or indexical time words (now, today, currently, current, recently, "
        "ago, latest and similar; closed list).",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "'current' in non-temporal senses (electric current) is counted.",
        _relative_time,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "temporal.constraint_present",
        "temporal",
        "bool",
        "Any DATE/TIME entity, year token or relative time word.",
        "boolean",
        "{false, true}",
        _NEVER,
        ("spacy.tokenizer", "spacy.ner"),
        "Union of the failure modes above.",
        _temporal_present,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "intent.question_form",
        "intent",
        "category",
        "Form of the last sentence: 'wh' (contains a wh-word tagged WDT/WP/WP$/WRB), "
        "'polar' (starts with an auxiliary or modal), 'alternative' (polar with 'or'), "
        "'other_question' (ends with '?'), else 'non_question'.",
        "category",
        "{wh, polar, alternative, other_question, non_question}",
        "null (undefined:no_word_tokens)",
        ("spacy.tokenizer", "spacy.tagger"),
        "Embedded wh-words make a polar question look like 'wh'.",
        _question_form,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "intent.wh_word",
        "intent",
        "category",
        "First wh-word (what, which, who, whom, whose, where, when, why, how) tagged "
        "WDT/WP/WP$/WRB in the last sentence, else 'none'.",
        "category",
        "one of the nine wh-words or 'none'",
        _NEVER,
        ("spacy.tokenizer", "spacy.tagger"),
        "As question_form.",
        _wh_word,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "intent.ends_with_question_mark",
        "intent",
        "bool",
        "The preprocessed query ends with '?'.",
        "boolean",
        "{false, true}",
        _NEVER,
        ("text",),
        "Questions in quotes or with trailing quotes end with a quote mark.",
        _ends_question,
    ),
    FeatureSpec(
        "intent.conditional_present",
        "intent",
        "bool",
        "'if' or 'unless' attached as a clause marker (dependency 'mark').",
        "boolean",
        "{false, true}",
        _NEVER,
        ("spacy.tokenizer", "spacy.parser"),
        "Conditional 'when' and 'in case' are not detected.",
        _conditional,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "intent.superlative_count",
        "intent",
        "int",
        "Tokens tagged JJS or RBS (explicit superlative constraints).",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer", "spacy.tagger"),
        "Tagging errors; 'most' as a quantifier is tagged JJS.",
        _superlatives,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "intent.restrictive_marker_count",
        "intent",
        "int",
        "Restrictive constraint words (only, exactly, precisely, specifically, solely) "
        "plus 'at least' and 'at most'.",
        "occurrences",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "Closed list; ignores scope.",
        _restrictive,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "grounding.marker_count",
        "grounding",
        "int",
        "Grounding or reality-claim language: according to, in real life, in reality, "
        "actually, really, truly, scientific(ally), evidence, proven, research, "
        "study/studies, data, fact(s) and similar (closed list).",
        "occurrences",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "Heuristic cue only; does not measure whether a query is grounded.",
        _grounding,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "underspecification.spatial_deictic_count",
        "underspecification",
        "int",
        "Location-deictic words whose referent depends on the speaker (here, nearby, "
        "closest, nearest, local, locally).",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "Heuristic cue only; not a measure of answerability.",
        _deictic,
        heuristic_proxy=True,
    ),
    FeatureSpec(
        "underspecification.second_person_count",
        "underspecification",
        "int",
        "Second-person forms (you, your, yours, yourself, yourselves): addressee-"
        "dependent reference.",
        "tokens",
        ">= 0",
        _NEVER,
        ("spacy.tokenizer",),
        "Generic 'you' ('what happens if you...') is counted as well.",
        _second_person,
        heuristic_proxy=True,
    ),
)

FEATURE_IDS: tuple[str, ...] = tuple(spec.feature_id for spec in REGISTRY)
SPECS: dict[str, FeatureSpec] = {spec.feature_id: spec for spec in REGISTRY}


GROUP_LITERATURE: dict[str, dict[str, object]] = {
    "length": {
        "precedents": ["Watson et al. 2026, query token length (Findings of EACL 2026)"],
        "note": "A confounder for every operator; reported in every manipulation check.",
    },
    "syntax": {
        "precedents": [
            "Watson et al. 2026, dependency depth, parse-tree height, clause count and clause "
            "complexity (Findings of EACL 2026)",
            "Lu 2010, syntactic complexity measures (IJCL 15(4))",
        ],
        "note": "Lu's measures were built for multi-sentence learner essays; short questions "
        "may give little variance, so feature spread is reported on training data.",
    },
    "lexical": {
        "precedents": [
            "Speer 2022, wordfreq v3.0 (Zenodo, DOI 10.5281/zenodo.7199437); CQDP pins "
            "wordfreq 3.1.1, English, 'best' wordlist, Zipf scale",
            "Watson et al. 2026, rare-word and polysemy features (Findings of EACL 2026)",
        ],
        "note": "Type-token ratio on short questions sits near 1 and tracks length, so it may "
        "be redundant; checked in the correlation report.",
    },
    "negation": {
        "precedents": [
            "Watson et al. 2026, negation feature (Findings of EACL 2026)",
            "Truong et al. 2023, language models are not naysayers (*SEM 2023)",
        ],
        "note": "Feature only; negation insertion is excluded as an operator.",
    },
    "entity": {
        "precedents": [
            "Watson et al. 2026, named-entity feature (Findings of EACL 2026)",
            "Mallen et al. 2023, entity popularity predicts parametric-memory failure (ACL 2023)",
        ],
        "note": "Entity popularity needs external data, so it is an analysis covariate for "
        "later phases, not a policy feature.",
    },
    "referential": {
        "precedents": [
            "Watson et al. 2026, anaphora feature (Findings of EACL 2026)",
            "Graesser et al. 2004, Coh-Metrix referential cohesion (Behavior Research Methods)",
        ],
        "note": "spaCy offers no validated coreference; pronoun features are surface counts.",
    },
    "temporal": {
        "precedents": [
            "Stroetgen and Gertz 2010, HeidelTime temporal expressions (SemEval 2010)",
            "Zhang and Choi 2021, SituatedQA (EMNLP 2021)",
        ],
        "note": "HeidelTime is cited for the definition of a temporal expression; CQDP's "
        "detector (spaCy DATE/TIME entities, years and a closed word list) is simpler.",
    },
    "intent": {
        "precedents": [
            "Watson et al. 2026, intention grounding, answerability and presupposition "
            "features (Findings of EACL 2026)",
            "Li and Roth 2002, question taxonomy (COLING 2002)",
            "Yu et al. 2023, CREPE false presuppositions (ACL 2023)",
        ],
        "note": "Heuristic proxies, not ground-truth measures of intent or answerability.",
    },
    "grounding": {
        "precedents": ["Watson et al. 2026, intention-grounding feature (Findings of EACL 2026)"],
        "note": "Heuristic proxy (closed phrase list).",
    },
    "underspecification": {
        "precedents": [
            "Watson et al. 2026, lack-of-specificity feature (Findings of EACL 2026)",
            "Min et al. 2020, AmbigQA (EMNLP 2020)",
        ],
        "note": "Heuristic proxy (deictic and second-person cues).",
    },
}
LITERATURE_NOTE = (
    "CQDP features share construct names with Watson et al. 2026 and QueryBandits (Cho et al. "
    "2025/2026) but are measured differently (deterministic spaCy and wordfreq rules rather "
    "than LLM tagging), so effect directions reported there are not CQDP hypotheses. "
    "References: docs/literature/r10_literature_audit_2026-12-10.md."
)


def registry_definition() -> list[dict[str, object]]:
    return [spec.describe() for spec in REGISTRY]


def literature_definition() -> dict[str, object]:
    """Literature traceability of every feature group (R10 decision 7)."""
    return {"note": LITERATURE_NOTE, "groups": GROUP_LITERATURE}


def lexicon_contents() -> dict[str, list[object]]:
    """Every closed word list, so a changed list changes the registry hash."""
    out: dict[str, list[object]] = {}
    for name in sorted(vars(lx)):
        value = getattr(lx, name)
        if name.isupper() and isinstance(value, frozenset | tuple):
            out[name] = sorted(list(v) if isinstance(v, tuple) else v for v in value)
    return out


def registry_hash() -> str:
    """Hash of every feature definition, the word lists and the thresholds."""
    return hash_json(
        {
            "scheme": REGISTRY_VERSION,
            "lexicons": {"version": lx.LEXICON_VERSION, "lists": lexicon_contents()},
            "rare_zipf_threshold": RARE_ZIPF_THRESHOLD,
            "year_pattern": YEAR_PATTERN.pattern,
            "features": registry_definition(),
            "literature": literature_definition(),
        }
    )
