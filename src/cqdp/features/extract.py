"""Explicit feature extraction from query text alone.

The extractor's only input is query text (or its analysis) plus the approved
registry. It has no parameter for reference answers, categories, identifiers,
partitions, operator labels or audit decisions, so none of them can reach a
feature value. Lineage is stored separately (:class:`FeatureLineage`) and
joined by ``query_key`` outside the feature vector.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)

from cqdp.features.frequency import FrequencyLookup
from cqdp.features.registry import (
    FEATURE_IDS,
    REGISTRY,
    REGISTRY_VERSION,
    FeatureContext,
    FeatureSpec,
    Unavailable,
    registry_hash,
)
from cqdp.hashing import sha256_hex
from cqdp.ids import stable_id
from cqdp.nlp.analysis import QUERY_TEXT_VERSION, Analysis, preprocess_query

FEATURE_ROW_SCHEMA = "cqdp-query-feature-row-v1"
LINEAGE_SCHEMA = "cqdp-feature-lineage-v1"
_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
_COMPONENT = {
    "spacy.tokenizer": "tokenizer",
    "spacy.tagger": "tagger",
    "spacy.parser": "parser",
    "spacy.ner": "ner",
}

FeatureValue = StrictBool | StrictInt | StrictFloat | StrictStr | None
QueryKey = Annotated[str, Field(pattern=r"^q_[0-9a-f]{64}$")]


class InvalidQueryError(ValueError):
    """The query is empty or not text."""


def query_key(text: str) -> str:
    """Key of a query: SHA-256 of its preprocessed text. Equal text, equal key."""
    cleaned = preprocess_query(text)
    return f"q_{sha256_hex(cleaned.encode('utf-8'))}"


class QueryFeatures(BaseModel):
    """One query's explicit feature values. Contains no lineage or research metadata."""

    model_config = _STRICT

    schema_version: Literal["cqdp-query-feature-row-v1"]
    query_key: QueryKey
    registry_version: Literal["cqdp-query-features-v1"]
    values: dict[str, FeatureValue]
    unavailable: dict[str, StrictStr]

    @model_validator(mode="after")
    def _complete(self) -> QueryFeatures:
        if set(self.values) != set(FEATURE_IDS):
            raise ValueError("values must hold exactly the registry's features")
        missing = {k for k, v in self.values.items() if v is None}
        if missing != set(self.unavailable):
            raise ValueError("every null value needs a reason and only null values have one")
        return self


class FeatureLineage(BaseModel):
    """Research metadata for one extracted query, stored apart from the feature values."""

    model_config = _STRICT

    schema_version: Literal["cqdp-feature-lineage-v1"]
    query_key: QueryKey
    role: Literal["original", "variant"]
    item_id: Annotated[str, Field(pattern=r"^item_[0-9a-f]{16}$")]
    family_id: Annotated[str, Field(pattern=r"^fam_[0-9a-f]{16}$")]
    leakage_group_id: Annotated[str, Field(pattern=r"^grp_[0-9a-f]{16}$")]
    partition: Literal["train", "calibration", "test"]
    variant_id: Annotated[str, Field(pattern=r"^var_[0-9a-f]{16}$")] | None
    operator_id: StrictStr | None
    track: StrictStr | None


Analyze = Callable[[Sequence[str]], list[Analysis]]


class FeatureExtractor:
    """Compute the registry's features for query text.

    ``analyze`` is normally :meth:`SpacyAnalyzer.analyze_many`. When it is
    ``None`` only text-level features are computed and every feature that needs
    the linguistic model is null with reason ``resource_missing:spacy``; nothing
    is substituted by a blank pipeline.
    """

    def __init__(
        self,
        analyze: Analyze | None,
        analyzer_id: str | None,
        frequency: FrequencyLookup | None,
        frequency_id: str | None,
        specs: Sequence[FeatureSpec] = REGISTRY,
    ) -> None:
        self._analyze = analyze
        self._frequency = frequency
        self.analyzer_id = analyzer_id if analyze is not None else None
        self.frequency_id = frequency_id if frequency is not None else None
        self._specs = tuple(specs)

    @property
    def feature_set_id(self) -> str:
        """Identity of the computation: registry, text version and resources."""
        return stable_id(
            "fs",
            REGISTRY_VERSION,
            registry_hash(),
            QUERY_TEXT_VERSION,
            self.analyzer_id or "no-analyzer",
            self.frequency_id or "no-frequency",
        )

    def extract(self, text: str) -> QueryFeatures:
        return self.extract_many([text])[0]

    def extract_many(self, texts: Sequence[str]) -> list[QueryFeatures]:
        cleaned = []
        for text in texts:
            if not isinstance(text, str):
                raise InvalidQueryError(f"query must be text, not {type(text).__name__}")
            value = preprocess_query(text)
            if not value:
                raise InvalidQueryError("query text is empty after preprocessing")
            cleaned.append(value)
        if self._analyze is None:
            analyses = [Analysis(t, (), ((0, 0),), (), "none") for t in cleaned]
        else:
            analyses = self._analyze(cleaned)
        return [self.from_analysis(a) for a in analyses]

    def from_analysis(self, analysis: Analysis) -> QueryFeatures:
        context = FeatureContext(analysis=analysis, frequency=self._frequency)
        values: dict[str, FeatureValue] = {}
        unavailable: dict[str, str] = {}
        for spec in self._specs:
            missing = self._missing_dependency(spec, analysis)
            result = Unavailable(missing) if missing else spec.compute(context)
            if isinstance(result, Unavailable):
                values[spec.feature_id] = None
                unavailable[spec.feature_id] = result.reason
            else:
                values[spec.feature_id] = result
        return QueryFeatures(
            schema_version=FEATURE_ROW_SCHEMA,
            query_key=query_key(analysis.text),
            registry_version=REGISTRY_VERSION,
            values=values,
            unavailable=unavailable,
        )

    def _missing_dependency(self, spec: FeatureSpec, analysis: Analysis) -> str | None:
        for dependency in spec.dependencies:
            if dependency == "wordfreq" and self._frequency is None:
                return "resource_missing:wordfreq"
            component = _COMPONENT.get(dependency)
            if component is not None and not analysis.has(component):
                return "resource_missing:spacy"
        return None
