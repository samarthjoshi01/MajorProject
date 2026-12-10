"""A library-independent view of one analysed query.

Feature functions and intervention operators read :class:`Analysis`, a frozen
copy of the tokens, tags, dependency arcs, sentences and entities, instead of a
spaCy ``Doc``. That keeps them testable with small hand-built parses (labelled
as synthetic in the tests) and keeps spaCy an optional, lazily imported
dependency. Only :class:`SpacyAnalyzer` imports spaCy.

Text preprocessing (``cqdp-query-text-v1``): Unicode NFC, then leading and
trailing whitespace removed. Nothing inside the text changes.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

QUERY_TEXT_VERSION = "cqdp-query-text-v1"

# Clause-introducing dependency labels of the ClearNLP scheme used by
# en_core_web_sm. ``acl`` covers participial and infinitival noun modifiers.
SUBORDINATE_DEPS = frozenset({"advcl", "ccomp", "xcomp", "relcl", "acl", "csubj", "csubjpass"})
CLAUSAL_DEPS = SUBORDINATE_DEPS | {"parataxis"}
WH_TAGS = frozenset({"WDT", "WP", "WP$", "WRB"})
QUOTE_CHARS = frozenset({'"', "“", "”", "«", "»"})


class AnalysisUnavailableError(RuntimeError):
    """The trained linguistic model is not installed or not verified."""


def preprocess_query(text: str) -> str:
    """Canonical query text: NFC, outer whitespace removed (``cqdp-query-text-v1``)."""
    if not isinstance(text, str):
        raise TypeError(f"query text must be a string, not {type(text).__name__}")
    return unicodedata.normalize("NFC", text).strip()


@dataclass(frozen=True)
class Token:
    i: int
    text: str
    whitespace: str
    lemma: str
    pos: str
    tag: str
    dep: str
    head: int
    sent: int
    ent_type: str = ""
    is_punct: bool = False
    is_space: bool = False
    like_num: bool = False

    @property
    def lower(self) -> str:
        return self.text.lower().replace("\u2019", "'")

    @property
    def is_word(self) -> bool:
        return not (self.is_punct or self.is_space)


@dataclass(frozen=True)
class Entity:
    start: int
    end: int  # exclusive token index
    label: str
    text: str


@dataclass(frozen=True)
class Analysis:
    """Tokens, sentences and entities of one preprocessed query."""

    text: str
    tokens: tuple[Token, ...]
    sentences: tuple[tuple[int, int], ...]  # token spans, end exclusive
    entities: tuple[Entity, ...]
    analyzer_id: str
    components: frozenset[str] = field(default_factory=frozenset)

    def has(self, component: str) -> bool:
        return component in self.components

    def sentence_tokens(self, index: int) -> tuple[Token, ...]:
        start, end = self.sentences[index]
        return self.tokens[start:end]

    def children(self, i: int) -> list[Token]:
        return [t for t in self.tokens if t.head == i and t.i != i]

    def subtree(self, i: int) -> list[int]:
        """Indices of token ``i`` and all its descendants, in text order."""
        out = {i}
        frontier = [i]
        while frontier:
            current = frontier.pop()
            for child in self.children(current):
                if child.i not in out:
                    out.add(child.i)
                    frontier.append(child.i)
        return sorted(out)

    def inside_quotes(self) -> frozenset[int]:
        """Token indices between paired quotation marks (the marks included)."""
        inside: set[int] = set()
        open_at: int | None = None
        for token in self.tokens:
            if token.text in QUOTE_CHARS or token.text == "''" or token.text == "``":
                if open_at is None:
                    open_at = token.i
                else:
                    inside.update(range(open_at, token.i + 1))
                    open_at = None
        return frozenset(inside)


Piece = tuple[str, str, int]
"""``(text, original trailing whitespace, original token index or -1 if inserted)``."""

NO_SPACE_BEFORE = frozenset(
    {"?", ".", ",", "!", ";", ":", "'s", "n't", "'re", "'ve", "'ll", "'d", "'m", "\u2019s"}
)


def original_piece(token: Token) -> Piece:
    return (token.text, token.whitespace, token.i)


def inserted_piece(text: str) -> Piece:
    return (text, " ", -1)


def assemble(pieces: Sequence[Piece]) -> str:
    """Join pieces into text.

    Two pieces that were adjacent in the original keep the original whitespace
    between them, so quotation marks, hyphens and clitics are untouched. At a
    seam created by an insertion, deletion or move, one space is used, or none
    before closing punctuation and clitics.
    """
    out: list[str] = []
    for k, (text, ws, index) in enumerate(pieces):
        if k + 1 == len(pieces):
            out.append(text)
            break
        next_text, _, next_index = pieces[k + 1]
        if index >= 0 and next_index == index + 1:
            out.append(text + ws)
        else:
            out.append(text + ("" if next_text.lower() in NO_SPACE_BEFORE else " "))
    return "".join(out).strip()


class SpacyAnalyzer:
    """Analyse queries with a verified local spaCy model (lazy import of spaCy)."""

    COMPONENTS = frozenset({"tokenizer", "tagger", "parser", "lemmatizer", "ner"})

    def __init__(self, model_dir: Path, analyzer_id: str, batch_size: int = 64) -> None:
        try:
            import spacy
        except ImportError as exc:  # pragma: no cover - exercised without the nlp extra
            raise AnalysisUnavailableError(
                "spaCy is not installed; install the nlp extra with `uv sync --extra nlp`"
            ) from exc
        self._nlp: Any = spacy.load(model_dir)
        missing = {"tagger", "parser", "lemmatizer", "ner"} - set(self._nlp.pipe_names)
        if missing:
            raise AnalysisUnavailableError(f"the spaCy model lacks components {sorted(missing)}")
        self.analyzer_id = analyzer_id
        self.batch_size = batch_size

    def analyze(self, text: str) -> Analysis:
        return self.analyze_many([text])[0]

    def analyze_many(self, texts: Sequence[str]) -> list[Analysis]:
        cleaned = [preprocess_query(t) for t in texts]
        return [
            self._convert(text, doc)
            for text, doc in zip(
                cleaned, self._nlp.pipe(cleaned, batch_size=self.batch_size), strict=True
            )
        ]

    def _convert(self, text: str, doc: Any) -> Analysis:
        sentences = tuple((s.start, s.end) for s in doc.sents)
        sent_of = {}
        for number, (start, end) in enumerate(sentences):
            for i in range(start, end):
                sent_of[i] = number
        tokens = tuple(
            Token(
                i=t.i,
                text=t.text,
                whitespace=t.whitespace_,
                lemma=t.lemma_,
                pos=t.pos_,
                tag=t.tag_,
                dep=t.dep_,
                head=t.head.i,
                sent=sent_of[t.i],
                ent_type=t.ent_type_,
                is_punct=bool(t.is_punct),
                is_space=bool(t.is_space),
                like_num=bool(t.like_num),
            )
            for t in doc
        )
        entities = tuple(Entity(e.start, e.end, e.label_, e.text) for e in doc.ents)
        return Analysis(text, tokens, sentences, entities, self.analyzer_id, self.COMPONENTS)


def spacy_analyzer_id(model_label: str, wheel_sha256: str, spacy_version: str) -> str:
    return f"spacy-{spacy_version}+{model_label}+{wheel_sha256[:12]}"


ANALYSIS_SCHEMA = "cqdp-analysis-v1"


def analysis_to_dict(a: Analysis) -> dict[str, Any]:
    """Serialise an analysis (used for recorded test fixtures and debugging)."""
    return {
        "schema_version": ANALYSIS_SCHEMA,
        "text": a.text,
        "analyzer_id": a.analyzer_id,
        "components": sorted(a.components),
        "sentences": [list(s) for s in a.sentences],
        "entities": [[e.start, e.end, e.label, e.text] for e in a.entities],
        "tokens": [
            [
                t.i,
                t.text,
                t.whitespace,
                t.lemma,
                t.pos,
                t.tag,
                t.dep,
                t.head,
                t.sent,
                t.ent_type,
                t.is_punct,
                t.is_space,
                t.like_num,
            ]
            for t in a.tokens
        ],
    }


def analysis_from_dict(data: dict[str, Any]) -> Analysis:
    if data.get("schema_version") != ANALYSIS_SCHEMA:
        raise ValueError("unsupported analysis schema")
    return Analysis(
        text=data["text"],
        tokens=tuple(Token(*row) for row in data["tokens"]),
        sentences=tuple((int(s), int(e)) for s, e in data["sentences"]),
        entities=tuple(
            Entity(int(s), int(e), str(label), str(text)) for s, e, label, text in data["entities"]
        ),
        analyzer_id=data["analyzer_id"],
        components=frozenset(data["components"]),
    )
