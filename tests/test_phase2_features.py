"""Feature registry and extractor.

Hand-constructed analyses test computations on known trees; recorded real
parses of SYNTHETIC sentences test the features on genuine model output. A
fixed toy frequency table (labelled below) replaces wordfreq where exact
values are asserted; one test uses the real wordfreq data when installed.
"""

from __future__ import annotations

import inspect
import json
import unicodedata

import pytest
from pydantic import ValidationError

from cqdp.features.extract import (
    FeatureExtractor,
    FeatureLineage,
    InvalidQueryError,
    QueryFeatures,
    query_key,
)
from cqdp.features.policy import (
    FORBIDDEN_NAME_PARTS,
    explicit_feature_names,
    representation_names,
    representation_vector,
)
from cqdp.features.registry import FEATURE_IDS, REGISTRY, registry_definition, registry_hash
from cqdp.nlp.analysis import Analysis, Entity, Token
from phase2_support import RecordedAnalyzer, parse

# TOY frequency table for exact assertions (Zipf-like values invented for tests).
TOY_ZIPF = {"birds": 5.0, "eat": 6.0, "small": 6.0, "seeds": 4.0, "glorp": 0.0}


def toy_frequency(word: str) -> float:
    return TOY_ZIPF.get(word, 0.0)


def _tok(i: int, text: str, head: int, dep: str, pos: str, tag: str = "", ws: str = " ") -> Token:
    return Token(i, text, ws, text.lower(), pos, tag or pos, dep, head, 0, is_punct=pos == "PUNCT")


def hand_tree() -> Analysis:
    """'Birds eat small seeds?' with a hand-written dependency tree (depths 1,0,2,1)."""
    tokens = (
        _tok(0, "Birds", 1, "nsubj", "NOUN", "NNS"),
        _tok(1, "eat", 1, "ROOT", "VERB", "VBP"),
        _tok(2, "small", 3, "amod", "ADJ", "JJ"),
        _tok(3, "seeds", 1, "dobj", "NOUN", "NNS", ws=""),
        _tok(4, "?", 1, "punct", "PUNCT", "."),
    )
    components = frozenset({"tokenizer", "tagger", "parser", "lemmatizer", "ner"})
    return Analysis("Birds eat small seeds?", tokens, ((0, 5),), (), "hand", components)


def num(value: object) -> float:
    """A numeric feature value (fails the test if it is null or text)."""
    assert isinstance(value, int | float)
    return float(value)


def extractor() -> FeatureExtractor:
    analyzer = RecordedAnalyzer()
    return FeatureExtractor(
        analyzer.analyze_many, analyzer.analyzer_id, toy_frequency, "toy-frequency"
    )


def test_hand_built_tree_gives_exact_structure_features() -> None:
    row = FeatureExtractor(None, None, toy_frequency, "toy").from_analysis(hand_tree())
    v = row.values
    assert v["length.token_count"] == 4
    assert v["syntax.max_dependency_depth"] == 2
    assert v["syntax.mean_dependency_depth"] == pytest.approx((1 + 0 + 2 + 1) / 4)
    assert v["syntax.mean_dependency_distance"] == pytest.approx((1 + 1 + 2) / 3)
    assert v["syntax.clause_count"] == 1
    assert v["lexical.mean_zipf_frequency"] == pytest.approx((5 + 6 + 6 + 4) / 4)
    assert v["lexical.min_zipf_frequency"] == 4.0
    assert v["lexical.oov_ratio"] == 0.0
    assert v["negation.present"] is False


def test_oov_words_are_counted_not_scored_as_zero() -> None:
    tokens = list(hand_tree().tokens)
    tokens[3] = _tok(3, "glorp", 1, "dobj", "NOUN", "NN", ws="")
    analysis = Analysis(
        "Birds eat small glorp?", tuple(tokens), ((0, 5),), (), "hand", hand_tree().components
    )
    v = FeatureExtractor(None, None, toy_frequency, "toy").from_analysis(analysis).values
    assert v["lexical.oov_ratio"] == pytest.approx(0.25)
    assert v["lexical.mean_zipf_frequency"] == pytest.approx((5 + 6 + 6) / 3)


def test_clause_and_subordinate_counts_on_real_parses() -> None:
    e = extractor()
    simple = e.extract("Who invented the Krell engine?").values
    cleft = e.extract("Who was it that invented the Krell engine?").values
    conditional = e.extract("What happens if you whistle at a moonstone?").values
    assert simple["syntax.clause_count"] == 1
    assert cleft["syntax.clause_count"] == 2
    assert num(conditional["syntax.subordinate_clause_count"]) >= 1
    assert conditional["intent.conditional_present"] is True


def test_negation_including_contractions() -> None:
    e = extractor()
    assert e.extract("Why can't snowmoles swim?").values["negation.count"] == 1
    assert (
        e.extract("If you never sleep, what happens to your brain?").values["negation.present"]
        is True
    )
    assert e.extract("Nobody knows.").values["negation.present"] is True
    assert e.extract("Who invented the Krell engine?").values["negation.count"] == 0


def test_temporal_entity_and_grounding_proxies() -> None:
    e = extractor()
    year = e.extract("Who won the chess match in 1990?").values
    explicit = e.extract("Who won the chess match in the year 1990?").values
    assert year["temporal.year_mention_count"] == 1
    assert explicit["temporal.explicit_year_marker_count"] == 1
    assert year["temporal.explicit_year_marker_count"] == 0
    paris = e.extract("How many bridges cross the river in Paris?").values
    assert num(paris["entity.named_entity_count"]) >= 1
    grounded = e.extract("According to the Vellish records, which is the largest lake?").values
    assert num(grounded["grounding.marker_count"]) >= 1
    assert num(grounded["intent.superlative_count"]) >= 1


def test_referential_proxies() -> None:
    e = extractor()
    vague = e.extract("What did they say about it yesterday?").values
    assert vague["referential.unanchored_pronoun_count"] == 2
    assert num(vague["temporal.relative_marker_count"]) >= 1
    anchored = e.extract("This famous inventor built the Krell engine. Where did he live?").values
    assert anchored["referential.third_person_pronoun_count"] == 1
    assert num(anchored["referential.demonstrative_count"]) >= 1
    assert anchored["referential.unanchored_pronoun_count"] == 0


def test_missing_resources_give_null_with_reason_never_zero() -> None:
    no_model = FeatureExtractor(None, None, None, None).extract("Who invented the Krell engine?")
    assert no_model.values["length.char_count"] == len("Who invented the Krell engine?")
    assert no_model.values["syntax.max_dependency_depth"] is None
    assert no_model.unavailable["syntax.max_dependency_depth"] == "resource_missing:spacy"
    assert no_model.values["lexical.mean_zipf_frequency"] is None
    assert no_model.unavailable["lexical.mean_zipf_frequency"] in (
        "resource_missing:wordfreq",
        "resource_missing:spacy",
    )
    for feature_id, value in no_model.values.items():
        if value is None:
            assert feature_id in no_model.unavailable


@pytest.mark.parametrize("bad", ["", "   ", "\n\t"])
def test_empty_queries_are_rejected(bad: str) -> None:
    with pytest.raises(InvalidQueryError):
        extractor().extract(bad)


def test_non_text_is_rejected() -> None:
    with pytest.raises(InvalidQueryError):
        extractor().extract_many([123])  # type: ignore[list-item]


def test_unicode_is_nfc_normalised_before_keying() -> None:
    composed = "Café crème costs how much in Zürich?"
    decomposed = unicodedata.normalize("NFD", composed)
    assert composed != decomposed
    assert query_key(composed) == query_key(decomposed)
    row = extractor().extract(decomposed)
    assert row.values["length.char_count"] == len(composed)


def test_feature_order_and_schema_are_fixed() -> None:
    row = extractor().extract("Who invented the Krell engine?")
    assert list(row.values) == list(FEATURE_IDS)
    assert [s.feature_id for s in REGISTRY] == list(FEATURE_IDS)
    data = row.model_dump()
    data["values"] = {k: v for k, v in data["values"].items() if k != "length.char_count"}
    with pytest.raises(ValidationError):
        QueryFeatures.model_validate(data)
    extra = row.model_dump()
    extra["category"] = "Synthetic: General"
    with pytest.raises(ValidationError):
        QueryFeatures.model_validate(extra)


def test_registry_definitions_are_complete_and_hashed() -> None:
    definitions = registry_definition()
    assert len(definitions) == len(FEATURE_IDS)
    for d in definitions:
        for key in (
            "feature_id",
            "dtype",
            "computation",
            "units",
            "expected_range",
            "missing",
            "dependencies",
            "failure_modes",
            "version",
        ):
            assert d.get(key) not in (None, ""), (d["feature_id"], key)
        group = str(d["feature_id"]).split(".")[0]
        if group in ("intent", "grounding", "underspecification"):
            assert "heuristic" in json.dumps(d).lower()
    assert registry_hash() == registry_hash()


def test_identical_text_gives_identical_features_whatever_the_metadata() -> None:
    """The extractor has no parameter for metadata, so lineage cannot change a value."""
    parameters = set(inspect.signature(FeatureExtractor.extract).parameters)
    assert parameters == {"self", "text"}
    e = extractor()
    text = "What happens if you whistle at a moonstone?"
    first = e.extract(text)
    lineage_a = FeatureLineage(
        schema_version="cqdp-feature-lineage-v1",
        query_key=first.query_key,
        role="original",
        item_id="item_" + "a" * 16,
        family_id="fam_" + "a" * 16,
        leakage_group_id="grp_" + "a" * 16,
        partition="train",
        variant_id=None,
        operator_id=None,
        track=None,
    )
    second = e.extract(text)
    assert first == second
    assert lineage_a.query_key == second.query_key
    assert not set(first.model_dump()) & {"item_id", "family_id", "partition", "operator_id"}


def test_policy_vectors_use_no_metadata_and_keep_nulls() -> None:
    names = representation_names("combined", dimension=3)
    assert not [n for n in names if any(part in n for part in FORBIDDEN_NAME_PARTS)]
    row = FeatureExtractor(None, None, None, None).extract("Who invented the Krell engine?")
    vector = representation_vector("explicit", row, None)
    assert len(vector) == len(explicit_feature_names())
    assert None in vector
    assert representation_vector("none", None, None) == []
    assert representation_vector("embedding", None, [0.5, 0.5, 0.0]) == [0.5, 0.5, 0.0]
    with pytest.raises(ValueError, match="needs an embedding"):
        representation_vector("embedding", None, None)
    with pytest.raises(ValueError, match="needs explicit features"):
        representation_vector("explicit", None, None)


def test_real_wordfreq_when_installed() -> None:
    pytest.importorskip("wordfreq")
    from importlib.metadata import version

    from cqdp.features.frequency import wordfreq_identity, wordfreq_lookup

    lookup = wordfreq_lookup()
    assert lookup("the") > lookup("moonstone") > 0
    assert lookup("zorblaxian") == 0.0
    assert wordfreq_identity() == f"wordfreq-{version('wordfreq')}/en/best"


def test_recorded_entity_spans_are_consistent() -> None:
    a = parse("How many bridges cross the river in Paris?")
    assert any(isinstance(e, Entity) and e.text == "Paris" for e in a.entities)


def test_every_feature_group_traces_to_literature() -> None:
    """R10 decision 7: every registry group has precedents and a note."""
    from cqdp.features.registry import GROUP_LITERATURE, literature_definition

    groups = {s.group for s in REGISTRY}
    assert groups == set(GROUP_LITERATURE)
    for group, entry in GROUP_LITERATURE.items():
        assert entry["precedents"], group
        assert entry["note"], group
    assert "not CQDP hypotheses" in str(literature_definition()["note"])
