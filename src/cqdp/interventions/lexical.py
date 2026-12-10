"""MP02: controlled lexical substitution with a curated lexicon (version 1)."""

from __future__ import annotations

from cqdp.interventions.base import Candidate, OperatorResult, OperatorSpec, Target
from cqdp.interventions.config import PROTECTED_WORDS, Lexicon, LexiconEntry
from cqdp.nlp.analysis import Analysis, Token, assemble, original_piece

MP02_SPEC = OperatorSpec(
    operator_id="MP02",
    version=1,
    track="primary_meaning_preserving",
    name="Controlled lexical substitution (frequency lowering)",
    linguistic_target="lexical frequency",
    expected_direction="decrease mean Zipf frequency of lexical words",
    eligibility=(
        "at least one token whose lower-case form, lemma, coarse POS and fine tag match a "
        "lexicon form",
        "the token is outside quotation marks and named entities and is not a proper noun",
        "the entry's context guards hold (allowed dependency, forbidden next word, forbidden "
        "governed preposition, no verb particle)",
    ),
    rules=(
        "replace every eligible token with the lexicon's form for the same tag, keeping the "
        "token's capitalisation and surrounding whitespace",
    ),
    protected_elements=(
        "all non-substituted tokens",
        "quotations, named entities, proper nouns",
        "negation, quantifiers, modals, comparison words, conditionals, temporal words, "
        "grounding words, presupposition triggers, wh-words (never in the lexicon)",
    ),
    invariants=(
        "same number of tokens; only lexicon substitutions differ, position by position",
        "part of speech and tag of each substituted token unchanged",
    ),
    manipulation_targets=(Target("lexical.mean_zipf_frequency", "decrease", 0.0),),
    manipulation_rule="all",
    manipulation_criteria="lexical.mean_zipf_frequency of the candidate is lower than the "
    "original's (any decrease); rare-word ratio and other lexical changes are reported",
    validation_requirements=(
        "token accounting matches the declared substitutions",
        "entities, numbers, quotations, negation, quantifiers, modality, comparison, "
        "conditionals, presupposition triggers, temporal scope and wh-words preserved",
    ),
    rejection_reasons=("no_lexicon_match", "lexicon_match_protected_context"),
    limitations=(
        "The lexicon is small (17 entries) and curated by the implementer; synonym quality "
        "is a judgement that the human audit must check.",
        "Near-synonyms differ in register and connotation (for example legal/lawful), which "
        "can shift interpretation even when the requested information is the same.",
        "Idioms and proverbs are not detected automatically; a substitution inside one can "
        "destroy the reference to the idiom.",
    ),
    literature_basis=(
        "Kostic et al. 2026, synonym substitution (LREC 2026, pp. 4626-4637)",
        "Wang, Wang et al. 2025, The Illusionist's Prompt, synonym guideline (arXiv 2504.02865)",
        "Cho et al. 2025/2026, QueryBandits PARAPHRASE arm (arXiv 2508.16697)",
        "Watson et al. 2026, rare-word and polysemy features (Findings of EACL 2026)",
        "Elazar et al. 2021, ParaRel paraphrase consistency (TACL 2021)",
        "Speer 2022, wordfreq v3.0 (Zenodo, DOI 10.5281/zenodo.7199437)",
    ),
    cqdp_difference="A curated, versioned substitution list with wordfreq-checked frequency "
    "differences and context guards, instead of free paraphrase or LLM synonym choice.",
    construct_validity="Kostic et al. find lexical edits hurt more than syntactic ones, so MP02 "
    "may carry the largest query effect. A substitute can shift polysemy or register; token "
    "length changes are reported as a confounder.",
)


def _match_case(original: str, replacement: str) -> str:
    if original.isupper() and len(original) > 1:
        return replacement.upper()
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


class LexicalSubstitution:
    spec = MP02_SPEC

    def __init__(self, lexicon: Lexicon) -> None:
        self._entries: dict[tuple[str, str], LexiconEntry] = {
            (e.lemma, e.pos): e for e in lexicon.entries
        }

    def _blocked(
        self, a: Analysis, token: Token, entry: LexiconEntry, quoted: frozenset[int]
    ) -> bool:
        if token.i in quoted or token.ent_type or token.pos == "PROPN":
            return True
        if token.lower in PROTECTED_WORDS:
            return True
        if entry.allowed_deps is not None and token.dep not in entry.allowed_deps:
            return True
        following = a.tokens[token.i + 1] if token.i + 1 < len(a.tokens) else None
        if following is not None and following.lower in entry.forbid_next:
            return True
        children = a.children(token.i)
        if any(c.dep == "prt" for c in children):
            return True
        return any(
            c.dep in {"prep", "dative"} and c.lower in entry.forbid_prep_child for c in children
        )

    def apply(self, a: Analysis) -> OperatorResult:
        quoted = a.inside_quotes()
        matches: list[tuple[Token, str]] = []
        blocked = 0
        for token in a.tokens:
            entry = self._entries.get((token.lemma.lower(), token.pos))
            if entry is None or token.tag not in entry.forms:
                continue
            source, target = entry.forms[token.tag]
            if token.lower != source:
                continue
            if self._blocked(a, token, entry, quoted):
                blocked += 1
                continue
            matches.append((token, _match_case(token.text, target)))
        if not matches:
            return OperatorResult.no(
                "lexicon_match_protected_context" if blocked else "no_lexicon_match"
            )
        replaced = {token.i: new for token, new in matches}
        pieces = [
            (replaced[t.i], t.whitespace, t.i) if t.i in replaced else original_piece(t)
            for t in a.tokens
        ]
        substitutions = tuple((t.lower, new.lower()) for t, new in matches)
        return OperatorResult.yes(
            Candidate(
                text=assemble(pieces),
                rule="lexicon_substitution",
                edits=tuple(
                    {"token": t.i, "from": t.text, "to": new, "tag": t.tag} for t, new in matches
                ),
                inserted=tuple(new for _, new in substitutions),
                removed=tuple(old for old, _ in substitutions),
                substitutions=substitutions,
            )
        )
