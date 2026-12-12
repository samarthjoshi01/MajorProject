"""Human-readable names and plain-language explanations of the Phase 2 features.

Presentation only: values, units, definitions and failure modes come from the
versioned feature registry (``cqdp.features.registry``); this module adds the
display name and a one-sentence explanation for a non-specialist audience. A
test checks that every registry feature has exactly one entry here.
"""

from __future__ import annotations

GROUPS: dict[str, dict[str, str]] = {
    "length": {"label": "Length", "summary": "How long the question is."},
    "syntax": {"label": "Syntax", "summary": "How deeply and widely the sentence is nested."},
    "lexical": {
        "label": "Lexical complexity",
        "summary": "How common, varied and content-heavy the words are.",
    },
    "negation": {"label": "Negation", "summary": "Explicit negation cues such as not or never."},
    "entity": {"label": "Entities", "summary": "Named people, places, organisations and dates."},
    "referential": {
        "label": "Referential properties",
        "summary": "Pronouns and demonstratives whose referent may be unclear.",
    },
    "temporal": {"label": "Temporal properties", "summary": "Years and time constraints."},
    "intent": {"label": "Intent", "summary": "The form of the question and its restrictions."},
    "grounding": {
        "label": "Grounding proxies",
        "summary": "Cues that ask about reality versus fiction, myth or belief.",
    },
    "underspecification": {
        "label": "Underspecification",
        "summary": "Cues that depend on who is asking or where they are.",
    },
}

FEATURES: dict[str, tuple[str, str]] = {
    "length.char_count": ("Characters", "Length of the question in characters."),
    "length.token_count": ("Word tokens", "Number of word tokens, excluding punctuation."),
    "length.sentence_count": ("Sentences", "Number of sentences found by the parser."),
    "length.mean_token_length": ("Mean token length", "Average characters per word token."),
    "syntax.max_dependency_depth": (
        "Maximum parse depth",
        "Longest chain of grammatical dependencies from a word to the sentence root.",
    ),
    "syntax.mean_dependency_depth": (
        "Mean parse depth",
        "Average distance of words from the sentence root in the dependency parse.",
    ),
    "syntax.mean_dependency_distance": (
        "Mean dependency distance",
        "Average number of positions between a word and the word it depends on.",
    ),
    "syntax.clause_count": ("Clauses", "Number of predicate heads (main and dependent clauses)."),
    "syntax.subordinate_clause_count": (
        "Subordinate clauses",
        "Clauses embedded inside another clause (relative, adverbial, complement).",
    ),
    "lexical.mean_zipf_frequency": (
        "Mean word frequency",
        "Average Zipf frequency of the words; lower means rarer vocabulary.",
    ),
    "lexical.min_zipf_frequency": (
        "Rarest word frequency",
        "Zipf frequency of the least common in-vocabulary word.",
    ),
    "lexical.rare_word_ratio": (
        "Rare-word share",
        "Share of words with Zipf frequency below 3 (roughly under one per million words).",
    ),
    "lexical.oov_ratio": ("Unknown-word share", "Share of words missing from the frequency list."),
    "lexical.type_token_ratio": ("Type-token ratio", "Distinct words divided by all words."),
    "lexical.lexical_density": (
        "Lexical density",
        "Share of content words (nouns, verbs, adjectives, adverbs).",
    ),
    "negation.count": ("Negation cues", "Number of negation words or negation dependencies."),
    "negation.present": ("Negation present", "Whether the question contains any negation cue."),
    "entity.named_entity_count": ("Named entities", "Entities recognised by the spaCy model."),
    "entity.named_entity_density": ("Entity density", "Named entities per word token."),
    "referential.personal_pronoun_count": ("Personal pronouns", "Number of personal pronouns."),
    "referential.personal_pronoun_ratio": (
        "Pronoun share",
        "Personal pronouns as a share of word tokens.",
    ),
    "referential.third_person_pronoun_count": (
        "Third-person pronouns",
        "Pronouns such as he, she, it or they that refer to someone outside the conversation.",
    ),
    "referential.demonstrative_count": ("Demonstratives", "Words such as this, that or those."),
    "referential.unanchored_pronoun_count": (
        "Unanchored pronouns",
        "Third-person pronouns with no plausible antecedent earlier in the question.",
    ),
    "temporal.expression_count": ("Time expressions", "Date and time entities from the model."),
    "temporal.year_mention_count": ("Year mentions", "Tokens that look like a year."),
    "temporal.explicit_year_marker_count": (
        "Explicit year markers",
        "Phrases such as in 2019 or since 1990.",
    ),
    "temporal.relative_marker_count": (
        "Relative time markers",
        "Words such as now, currently or recently that depend on when the question is asked.",
    ),
    "temporal.constraint_present": (
        "Time constraint present",
        "Whether any year or relative time marker restricts the answer in time.",
    ),
    "intent.question_form": ("Question form", "Wh-question, yes/no question or other form."),
    "intent.wh_word": ("Wh-word", "The question word, if any (what, who, where ...)."),
    "intent.ends_with_question_mark": (
        "Ends with ?",
        "Whether the text ends with a question mark.",
    ),
    "intent.conditional_present": ("Conditional present", "Whether if, unless or whether occurs."),
    "intent.superlative_count": ("Superlatives", "Words such as best, largest or most."),
    "intent.restrictive_marker_count": (
        "Restrictive markers",
        "Words such as only, exactly or at least that narrow the answer.",
    ),
    "grounding.marker_count": (
        "Grounding markers",
        "Cues such as actually, really, in reality or according to.",
    ),
    "underspecification.spatial_deictic_count": (
        "Spatial deictics",
        "Words such as here or nearby whose meaning depends on the asker's location.",
    ),
    "underspecification.second_person_count": (
        "Second-person references",
        "Words such as you or your that make the answer depend on the asker.",
    ),
}
