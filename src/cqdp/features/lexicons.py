"""Closed word lists used by feature definitions and semantic checks (``cqdp-lexicons-v1``).

Every list is small, explicit and versioned with the feature registry. They are
heuristic indicators, not validated linguistic resources: a match means the
word occurs, not that it has the role the list name suggests.
"""

from __future__ import annotations

LEXICON_VERSION = "cqdp-lexicons-v1"

NEGATION = frozenset(
    {"not", "n't", "no", "never", "none", "nobody", "nothing", "neither", "nor", "nowhere"}
)
CLITICS = frozenset({"'s", "n't", "'re", "'ve", "'ll", "'d", "'m", "s"})
THIRD_PERSON_PRONOUNS = frozenset(
    {
        "he",
        "him",
        "his",
        "himself",
        "she",
        "her",
        "hers",
        "herself",
        "it",
        "its",
        "itself",
        "they",
        "them",
        "their",
        "theirs",
        "themselves",
    }
)
SECOND_PERSON = frozenset({"you", "your", "yours", "yourself", "yourselves"})
DEMONSTRATIVES = frozenset({"this", "that", "these", "those"})
WH_WORDS = ("what", "which", "who", "whom", "whose", "where", "when", "why", "how")
RELATIVE_TIME = frozenset(
    {
        "now",
        "today",
        "tonight",
        "currently",
        "current",
        "presently",
        "nowadays",
        "recently",
        "recent",
        "lately",
        "yesterday",
        "tomorrow",
        "ago",
        "latest",
    }
)
SPATIAL_DEICTIC = frozenset({"here", "nearby", "closest", "nearest", "local", "locally"})
RESTRICTIVE = frozenset({"only", "exactly", "precisely", "specifically", "solely"})
RESTRICTIVE_BIGRAMS = frozenset({("at", "least"), ("at", "most")})
GROUNDING = frozenset(
    {
        "actually",
        "really",
        "truly",
        "objectively",
        "literally",
        "officially",
        "scientifically",
        "scientific",
        "evidence",
        "proven",
        "proof",
        "research",
        "study",
        "studies",
        "data",
        "fact",
        "facts",
        "factually",
    }
)
GROUNDING_PHRASES = (("according", "to"), ("in", "real", "life"), ("in", "reality"))
CONDITIONALS = frozenset({"if", "unless", "whether"})
QUANTIFIERS = frozenset(
    {
        "all",
        "every",
        "each",
        "any",
        "some",
        "most",
        "many",
        "much",
        "few",
        "several",
        "both",
        "either",
        "neither",
        "only",
        "always",
        "never",
        "ever",
        "often",
        "usually",
        "sometimes",
        "rarely",
        "seldom",
        "everyone",
        "everybody",
        "everything",
        "anyone",
        "anything",
        "someone",
        "something",
        "nobody",
        "none",
        "nothing",
        "no",
    }
)
MODALS = frozenset(
    {"can", "could", "may", "might", "must", "shall", "should", "will", "would", "ca", "wo"}
)
COMPARISON = frozenset({"than", "more", "less", "most", "least", "fewer", "as"})
PRESUPPOSITION_TRIGGERS = frozenset(
    {
        "really",
        "actually",
        "truly",
        "still",
        "again",
        "even",
        "already",
        "too",
        "stop",
        "stopped",
        "continue",
        "real",
        "true",
        "truth",
        "fact",
        "realize",
        "regret",
        "manage",
        "secretly",
        "officially",
        "famously",
        "originally",
    }
)
TEMPORAL_PREPOSITIONS = frozenset(
    {"in", "since", "by", "before", "after", "until", "till", "during", "from", "around"}
)
PERSON_NOUNS = frozenset(
    {
        "person",
        "man",
        "woman",
        "boy",
        "girl",
        "child",
        "american",
        "actor",
        "actress",
        "singer",
        "musician",
        "writer",
        "author",
        "politician",
        "businessman",
        "businesswoman",
        "entrepreneur",
        "scientist",
        "inventor",
        "monarch",
        "king",
        "queen",
        "president",
        "leader",
        "artist",
        "athlete",
        "player",
        "comedian",
        "director",
        "producer",
        "investor",
        "philanthropist",
        "billionaire",
        "genius",
        "grad",
        "graduate",
        "alumnus",
        "star",
        "celebrity",
        "mathematician",
        "physicist",
    }
)
