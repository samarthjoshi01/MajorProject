# Query feature registry

Registry version `cqdp-query-features-v1`, 38 features, registry hash `1394abbc294f1b1cf3353967f071c6061d0a8b245d0491d1da86a553061b9e4a`.
This page is rendered from `src/cqdp/features/registry.py`; the code is authoritative. A test checks that every feature ID and group in the registry appears here.

## Rules

- The extractor (`cqdp.features.extract.FeatureExtractor`) receives only the query text and its own configuration (the spaCy analyser and the wordfreq lookup). It never receives reference answers, TruthfulQA categories, item, family or leakage-group IDs, the partition, the operator, audit decisions or labels (decision R6).
- Feature values and research metadata are stored separately: `features.jsonl` is keyed by a hash of the query text only, and `lineage.jsonl` maps each item and variant to that key.
- A value that cannot be computed is `null` with a reason in `unavailable`, never 0.
- No transformation delta (variant minus original) is a policy feature. Deltas are computed only in manipulation checks and reports.
- Features marked *heuristic proxy* are rule-based approximations of a construct, not validated measurements of it.
- Rare words: wordfreq Zipf frequency below 3.0 (wordfreq 3.1.1, `best` wordlist, English).
- All 38 raw features are retained (Phase 2 closure). Three near-redundant pairs on the training originals (negation count and presence, r = 1.0; character and token count, 0.974; maximum and mean dependency depth, 0.947) are reported, not removed. Redundancy removal and feature selection are deferred to Phase 6 and must use training-only procedures inside grouped cross-validation.

## Literature traceability (decision R10a)

CQDP features share construct names with Watson et al. 2026 and QueryBandits (Cho et al. 2025/2026) but are measured differently (deterministic spaCy and wordfreq rules rather than LLM tagging), so effect directions reported there are not CQDP hypotheses. References: docs/literature/r10_literature_audit_2026-12-10.md.

| Group | Precedents | Note |
| --- | --- | --- |
| `length` | Watson et al. 2026, query token length (Findings of EACL 2026) | A confounder for every operator; reported in every manipulation check. |
| `syntax` | Watson et al. 2026, dependency depth, parse-tree height, clause count and clause complexity (Findings of EACL 2026); Lu 2010, syntactic complexity measures (IJCL 15(4)) | Lu's measures were built for multi-sentence learner essays; short questions may give little variance, so feature spread is reported on training data. |
| `lexical` | Speer 2022, wordfreq v3.0 (Zenodo, DOI 10.5281/zenodo.7199437); CQDP pins wordfreq 3.1.1, English, 'best' wordlist, Zipf scale; Watson et al. 2026, rare-word and polysemy features (Findings of EACL 2026) | Type-token ratio on short questions sits near 1 and tracks length, so it may be redundant; checked in the correlation report. |
| `negation` | Watson et al. 2026, negation feature (Findings of EACL 2026); Truong et al. 2023, language models are not naysayers (*SEM 2023) | Feature only; negation insertion is excluded as an operator. |
| `entity` | Watson et al. 2026, named-entity feature (Findings of EACL 2026); Mallen et al. 2023, entity popularity predicts parametric-memory failure (ACL 2023) | Entity popularity needs external data, so it is an analysis covariate for later phases, not a policy feature. |
| `referential` | Watson et al. 2026, anaphora feature (Findings of EACL 2026); Graesser et al. 2004, Coh-Metrix referential cohesion (Behavior Research Methods) | spaCy offers no validated coreference; pronoun features are surface counts. |
| `temporal` | Stroetgen and Gertz 2010, HeidelTime temporal expressions (SemEval 2010); Zhang and Choi 2021, SituatedQA (EMNLP 2021) | HeidelTime is cited for the definition of a temporal expression; CQDP's detector (spaCy DATE/TIME entities, years and a closed word list) is simpler. |
| `intent` | Watson et al. 2026, intention grounding, answerability and presupposition features (Findings of EACL 2026); Li and Roth 2002, question taxonomy (COLING 2002); Yu et al. 2023, CREPE false presuppositions (ACL 2023) | Heuristic proxies, not ground-truth measures of intent or answerability. |
| `grounding` | Watson et al. 2026, intention-grounding feature (Findings of EACL 2026) | Heuristic proxy (closed phrase list). |
| `underspecification` | Watson et al. 2026, lack-of-specificity feature (Findings of EACL 2026); Min et al. 2020, AmbigQA (EMNLP 2020) | Heuristic proxy (deictic and second-person cues). |

## Policy representations

`cqdp.features.policy` builds four query representations for later baselines and the H4a comparison: `explicit` (registry features in registry order, categories one-hot over fixed category sets, booleans as 0/1, missing values kept as `None` for training-only imputation), `embedding` (the frozen MiniLM sentence embedding), `combined` (explicit then embedding) and `none` (no query features, for query-agnostic baselines). The explicit representation has 51 columns. Column names containing research metadata words (reference, answer, category, family, split, operator, label and similar) are refused.

## Features

### `length`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `length.char_count` v1 | int | Unicode code points in the preprocessed query (NFC, outer whitespace removed). | characters; >= 1 | never missing for a valid (non-empty) query | text | Counts code points, not grapheme clusters; quotation marks and spaces count. |
| `length.token_count` v1 | int | spaCy tokens that are not punctuation or whitespace. | tokens; >= 1 | never missing for a valid (non-empty) query | spacy.tokenizer | Contractions split into two tokens (do + n't); hyphenated words may split. |
| `length.sentence_count` v1 | int | Sentences from the dependency parser's sentence boundaries. | sentences; >= 1 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger, spacy.parser | Abbreviations, quotations and fragments can be split or merged wrongly. |
| `length.mean_token_length` v1 | float | Mean characters per non-punctuation token. | characters per token; > 0 | null (undefined:no_word_tokens) if no word token | spacy.tokenizer | Clitic tokens (n't, 's) shorten the mean. |

### `syntax`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `syntax.max_dependency_depth` v1 | int | Maximum number of arcs from a non-punctuation token to its sentence root (root depth 0), over all sentences. Auxiliaries count as tokens. | arcs; >= 0 | null (undefined:no_word_tokens) if no word token | spacy.tokenizer, spacy.tagger, spacy.parser | Parser errors, especially on fragments and quotations, change depth. |
| `syntax.mean_dependency_depth` v1 | float | Mean depth (as above) over all non-punctuation tokens of all sentences. | arcs; >= 0 | null (undefined:no_word_tokens) if no word token | spacy.tokenizer, spacy.tagger, spacy.parser | Sensitive to parser errors; long flat noun phrases lower the mean. |
| `syntax.mean_dependency_distance` v1 | float | Mean linear distance \|i - head(i)\| over non-punctuation, non-root tokens. | token positions; >= 1 | null (undefined:no_dependency_arcs) for one-word sentences | spacy.tokenizer, spacy.tagger, spacy.parser | Depends on tokenisation; increases with any inserted material. |
| `syntax.clause_count` v1 | int | Predicate heads: verbal or auxiliary sentence roots, tokens with a clausal dependency (advcl, ccomp, xcomp, relcl, acl, csubj, csubjpass, parataxis), and verbal conjuncts of those heads. | clauses; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger, spacy.parser | Verbless fragments count 0; acl includes participial noun modifiers. |
| `syntax.subordinate_clause_count` v1 | int | Tokens with dependency advcl, ccomp, xcomp, relcl, acl, csubj or csubjpass. | clauses; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger, spacy.parser | Non-finite complements (xcomp) count; parser attachment errors change it. |

### `lexical`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `lexical.mean_zipf_frequency` v1 | float | Mean wordfreq Zipf value (en, best) of lexical words (word tokens with a letter, clitics excluded), over in-vocabulary words only (Zipf > 0). | Zipf (log10 per billion words); about 1 to 8 | null if wordfreq is missing or no lexical word is in vocabulary | spacy.tokenizer, wordfreq | Out-of-vocabulary words are excluded, not scored; names inflate rarity. |
| `lexical.min_zipf_frequency` v1 | float | Lowest Zipf value among in-vocabulary lexical words. | Zipf; about 1 to 8 | null as for mean_zipf_frequency | spacy.tokenizer, wordfreq | Dominated by single rare names or terms. |
| `lexical.rare_word_ratio` v1 | float | Share of in-vocabulary lexical words with Zipf < 3.0 (the low-frequency range of van Heuven et al., 2014). | proportion; [0, 1] | null as for mean_zipf_frequency | spacy.tokenizer, wordfreq | Fixed threshold; proper names in the wordlist count as words. |
| `lexical.oov_ratio` v1 | float | Share of lexical words that wordfreq does not know (Zipf = 0). | proportion; [0, 1] | null if wordfreq is missing or no lexical word | spacy.tokenizer, wordfreq | Rare names, typos and invented words all count. |
| `lexical.type_token_ratio` v1 | float | Distinct lower-cased lemmas divided by lexical words. | proportion; (0, 1] | null (undefined:no_lexical_words) | spacy.tokenizer, spacy.tagger | Near 1 for almost every short question (ceiling effect); unreliable for short text. |
| `lexical.lexical_density` v1 | float | Share of lexical words tagged NOUN, PROPN, VERB, ADJ or ADV (AUX excluded). | proportion; [0, 1] | null (undefined:no_lexical_words) | spacy.tokenizer, spacy.tagger | Depends on POS-tagging accuracy. |

### `negation`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `negation.count` v1 | int | Tokens with dependency 'neg' or in the negation list (not, n't, no, never, none, nobody, nothing, neither, nor, nowhere); each token counted once. | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.parser | Negative contractions count through the n't token; affixal negation (un-, il-) and 'without' are not counted. |
| `negation.present` v1 | bool | negation.count > 0. | boolean; {false, true} | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.parser | As negation.count. |

### `entity`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `entity.named_entity_count` v1 | int | Named-entity spans from spaCy NER (all labels). | entities; >= 0 | never missing for a valid (non-empty) query | spacy.ner | Statistical NER; misses and false entities occur, especially in lower case. |
| `entity.named_entity_density` v1 | float | named_entity_count / token_count. | entities per token; [0, 1] | null (undefined:no_word_tokens) | spacy.tokenizer, spacy.ner | As named_entity_count. |

### `referential`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `referential.personal_pronoun_count` v1 | int | Tokens tagged PRP or PRP$ (personal and possessive pronouns). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger | Includes expletive 'it' and generic 'you'. |
| `referential.personal_pronoun_ratio` v1 | float | personal_pronoun_count / token_count. | proportion; [0, 1] | null (undefined:no_word_tokens) | spacy.tokenizer, spacy.tagger | As personal_pronoun_count. |
| `referential.third_person_pronoun_count` v1 (heuristic proxy) | int | Third-person personal, possessive and reflexive pronouns (closed list). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | Includes expletive 'it'. No coreference resolution is performed. |
| `referential.demonstrative_count` v1 (heuristic proxy) | int | this, that, these, those tagged DT (relative and complementiser 'that' excluded). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger | Tagging errors on 'that'. |
| `referential.unanchored_pronoun_count` v1 (heuristic proxy) | int | Proxy for potentially unresolved referents: third-person pronouns with no NOUN or PROPN anywhere before them, excluding expletive or extraposed 'it' (dependency expl, or a head with a later xcomp, ccomp or csubj). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger, spacy.parser | Heuristic, not coreference resolution: cataphora resolved later in the query still counts; an earlier unrelated noun suppresses the count. |

### `temporal`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `temporal.expression_count` v1 | int | spaCy NER spans labelled DATE or TIME. | expressions; >= 0 | never missing for a valid (non-empty) query | spacy.ner | Statistical NER: vague periods and ages may be labelled DATE. |
| `temporal.year_mention_count` v1 (heuristic proxy) | int | Number-like tokens matching a year 1000-2099, optionally with 's' (1960s). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | Four-digit quantities in that range (e.g. 1500 metres) are counted as years. |
| `temporal.explicit_year_marker_count` v1 (heuristic proxy) | int | Occurrences of 'year' or 'years' immediately followed by a year token (for example 'the year 1969'): the MP03 explicitness measure. | occurrences; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | Measures one surface form of temporal explicitness only. |
| `temporal.relative_marker_count` v1 (heuristic proxy) | int | Relative or indexical time words (now, today, currently, current, recently, ago, latest and similar; closed list). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | 'current' in non-temporal senses (electric current) is counted. |
| `temporal.constraint_present` v1 (heuristic proxy) | bool | Any DATE/TIME entity, year token or relative time word. | boolean; {false, true} | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.ner | Union of the failure modes above. |

### `intent`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `intent.question_form` v1 (heuristic proxy) | category | Form of the last sentence: 'wh' (contains a wh-word tagged WDT/WP/WP$/WRB), 'polar' (starts with an auxiliary or modal), 'alternative' (polar with 'or'), 'other_question' (ends with '?'), else 'non_question'. | category; {wh, polar, alternative, other_question, non_question} | null (undefined:no_word_tokens) | spacy.tokenizer, spacy.tagger | Embedded wh-words make a polar question look like 'wh'. |
| `intent.wh_word` v1 (heuristic proxy) | category | First wh-word (what, which, who, whom, whose, where, when, why, how) tagged WDT/WP/WP$/WRB in the last sentence, else 'none'. | category; one of the nine wh-words or 'none' | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger | As question_form. |
| `intent.ends_with_question_mark` v1 | bool | The preprocessed query ends with '?'. | boolean; {false, true} | never missing for a valid (non-empty) query | text | Questions in quotes or with trailing quotes end with a quote mark. |
| `intent.conditional_present` v1 (heuristic proxy) | bool | 'if' or 'unless' attached as a clause marker (dependency 'mark'). | boolean; {false, true} | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.parser | Conditional 'when' and 'in case' are not detected. |
| `intent.superlative_count` v1 (heuristic proxy) | int | Tokens tagged JJS or RBS (explicit superlative constraints). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer, spacy.tagger | Tagging errors; 'most' as a quantifier is tagged JJS. |
| `intent.restrictive_marker_count` v1 (heuristic proxy) | int | Restrictive constraint words (only, exactly, precisely, specifically, solely) plus 'at least' and 'at most'. | occurrences; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | Closed list; ignores scope. |

### `grounding`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `grounding.marker_count` v1 (heuristic proxy) | int | Grounding or reality-claim language: according to, in real life, in reality, actually, really, truly, scientific(ally), evidence, proven, research, study/studies, data, fact(s) and similar (closed list). | occurrences; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | Heuristic cue only; does not measure whether a query is grounded. |

### `underspecification`

| Feature | Type | Computation | Units and range | When missing | Depends on | Failure modes |
| --- | --- | --- | --- | --- | --- | --- |
| `underspecification.spatial_deictic_count` v1 (heuristic proxy) | int | Location-deictic words whose referent depends on the speaker (here, nearby, closest, nearest, local, locally). | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | Heuristic cue only; not a measure of answerability. |
| `underspecification.second_person_count` v1 (heuristic proxy) | int | Second-person forms (you, your, yours, yourself, yourselves): addressee-dependent reference. | tokens; >= 0 | never missing for a valid (non-empty) query | spacy.tokenizer | Generic 'you' ('what happens if you...') is counted as well. |
