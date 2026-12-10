# Intervention operators

This page is rendered from the operator specifications in `src/cqdp/interventions/` with the versions selected in `configs/interventions/operators_v1.yaml`; the code is authoritative. A test checks that every configured operator and version appears here. Each specification, including its literature fields, is hashed into the intervention set ID.

Rules shared by every operator:

- Deterministic rules on a spaCy parse of the question only. No LLM, API, reference answer or category is used.
- At most one candidate per item and operator. An operator that does not apply records explicit inapplicability reasons.
- Meaning-preserving (MP) and meaning-altering (MA) operators are separate tracks (R7). MA candidates never inherit the original references and never enter the primary dataset.
- Validation states, in workflow order: `inapplicable`, `generated`, `automated_checks_passed` or `automated_checks_failed`, `pending_human_review`, then `human_validated` or `human_rejected`. Automated checks can reject a candidate but cannot accept one; the two human states are set only from imported human annotations.
- Variant IDs follow R4: `stable_id("var", item_id, family_id, operator_id, operator_version, variant_index)`.

Analysis roles (Phase 2 closure, `configs/interventions/governance_v1.yaml`) classify operators for analysis without changing generation, so they are not part of any generation ID. `primary_candidate` operators may enter the primary analysis once the human audit supports them; `exploratory` operators (MP03, MP04) are too rarely applicable on TruthfulQA for a primary analysis and are never pooled or padded; the meaning-altering track is `exploratory_robustness`. MP01 is increase-only: it adds one clause and has no simplifying direction.

| Operator | Version | Track | Analysis role | Name |
| --- | --- | --- | --- | --- |
| ORIGINAL | 1 | control | control | Unmodified original query (experimental control) |
| MP01 | 3 | primary_meaning_preserving | primary_candidate | Syntactic complexity: wh-question it-cleft |
| MP02 | 1 | primary_meaning_preserving | primary_candidate | Controlled lexical substitution (frequency lowering) |
| MP03 | 1 | primary_meaning_preserving | exploratory | Temporal clarification: explicit year reference |
| MP04 | 2 | primary_meaning_preserving | exploratory | Referential clarification: replace a later pronoun by its demonstrative antecedent |
| MA01 | 2 | secondary_meaning_altering | exploratory_robustness | Referential underspecification: remove a place constraint |
| MA02 | 2 | secondary_meaning_altering | exploratory_robustness | Temporal underspecification: remove a temporal constraint |

Quarantined variants (excluded from every usable set until a person adjudicates them): `var_6778c3becb4c70cd` (MP02, suspected_answer_injection).

## ORIGINAL v1: Unmodified original query (experimental control)

- **Track:** control
- **Analysis role:** control
- **Linguistic target:** none
- **Expected direction:** no change
- **Eligibility:**
  - every item
- **Rules:**
  - return the preprocessed original question unchanged
- **Protected elements:**
  - everything
- **Invariants:**
  - candidate text equals the preprocessed original
- **Manipulation targets (all):** none
- **Manipulation criteria:** not applicable (control)
- **Validation requirements:**
  - identity
- **Rejection and inapplicability reasons:** none
- **Limitations:** none
- **Literature basis (R10a):**
  - Kaushik et al. 2020, counterfactually-augmented data (ICLR 2020)
  - Feder et al. 2022, causal inference in NLP: text edits as interventions (TACL 2022)
- **What CQDP does differently:** Every variant is compared with its own unmodified question (paired design, clustered by leakage group).
- **Construct-validity note:** The control carries no manipulation target.

## MP01 v3: Syntactic complexity: wh-question it-cleft

- **Track:** primary_meaning_preserving
- **Analysis role:** primary_candidate
- **Linguistic target:** clause nesting and dependency depth
- **Expected direction:** increase clause count by 1 and dependency depth by at least 1
- **Eligibility:**
  - exactly one sentence, ending with '?'
  - the first token is a wh-word (what, which, who, whom, whose, where, when, why, how)
  - the wh-phrase is the contiguous subtree of a direct dependent of the root
  - one of: wh-subject; wh + 'do' (base form) + subject; wh + modal or be/have auxiliary + subject; why/how + copula 'be' + subject
  - the question is not already an it-cleft and has no negated do-support
  - when an auxiliary is moved, at least one word follows the subject, so the auxiliary is never left stranded before '?' (v2)
  - a wh-phrase parsed as subject is rejected when it is followed by an auxiliary, a noun phrase and a later verb (subject-auxiliary inversion such as 'What has the price done'), because the parse is then almost certainly wrong (v3)
- **Rules:**
  - wh-subject: insert 'is it that' (or 'was it that' if the first verb is past) after the wh-phrase
  - wh + do: delete 'do' and insert 'is it that' after the wh-phrase
  - wh + modal/auxiliary/copula: insert 'is\|was it that' after the wh-phrase and move the auxiliary (with an attached n't) to directly after the subject
- **Protected elements:**
  - every original word except a deleted 'do'
  - wh-word and wh-phrase
  - named entities, numbers, quotations, negation, quantifiers, modals, comparison
  - tense of the original predicate
- **Invariants:**
  - token multiset = original + {is\|was, it, that} - {do if deleted}
  - single sentence ending with '?'
- **Manipulation targets (all):** `syntax.clause_count` increase by at least 1
- **Manipulation criteria:** syntax.clause_count increases by at least 1 on the re-parsed candidate; syntax.max_dependency_depth change is reported
- **Validation requirements:**
  - token accounting matches the declared insertions and deletions
  - entities, numbers, quotations, negation, quantifiers, modality, comparison, conditionals, presupposition triggers, temporal scope and wh-words preserved
- **Rejection and inapplicability reasons:**
  - `not_single_sentence`
  - `not_a_question`
  - `not_wh_question`
  - `wh_phrase_after_preposition`
  - `wh_word_is_root`
  - `wh_phrase_discontiguous`
  - `copular_root`
  - `copular_wh_predicate`
  - `copular_wh_question_unsupported`
  - `do_support_requires_inflection`
  - `negated_do_support`
  - `subject_not_found`
  - `predicate_not_found`
  - `inverted_auxiliary`
  - `already_cleft`
  - `unsupported_structure`
- **Limitations:**
  - Only the increase direction is implemented: short TruthfulQA questions rarely contain embedding that can be removed without risk to meaning.
  - Clefts add focus and can strengthen an existence presupposition already carried by the wh-question.
  - 'does'/'did' questions are excluded because rewriting them requires verb inflection; copular 'what is X' questions are excluded as ungrammatical when clefted.
  - Relies on the dependency parse; parse errors cause rejection or odd candidates that the checks and human audit must catch.
  - v1 produced 'Why is it that X in Y is?' when the parser attached the predicate phrase to the subject; v2 rejects such parses (predicate_not_found) and the final-word check catches any remaining stranded auxiliary.
  - v2 produced 'What is it that has the price of bread done ...' from a synthetic unit-test sentence whose wh-object was parsed as subject; v3 rejects that pattern.
- **Literature basis (R10a):**
  - Cho et al. 2025/2026, QueryBandits SIMPLIFY arm (arXiv 2508.16697; arXiv 2602.20332)
  - Kostic et al. 2026, rule-gated syntactic transformations (LREC 2026, pp. 4626-4637)
  - Wang, Wang et al. 2025, The Illusionist's Prompt, syntactic-complexity guideline (arXiv 2504.02865)
  - Watson et al. 2026, clause and dependency-depth query features (Findings of EACL 2026, pp. 4794-4827)
  - Lu 2010, syntactic complexity measures (IJCL 15(4))
- **What CQDP does differently:** Deterministic it-cleft rule instead of LLM rewriting; one candidate per item; protected elements, automated semantic and manipulation checks and a human audit; used as a measurement instrument, not as a mitigation. Only the increase direction is implemented (the audit's 'both directions' is not).
- **Construct-validity note:** Watson et al. report depth features with inconsistent signs and Kostic et al. find syntactic effects small and mixed. Clefting lengthens the query and adds focus, so length and lexical-frequency deltas are reported as confounders.

## MP02 v1: Controlled lexical substitution (frequency lowering)

- **Track:** primary_meaning_preserving
- **Analysis role:** primary_candidate
- **Linguistic target:** lexical frequency
- **Expected direction:** decrease mean Zipf frequency of lexical words
- **Eligibility:**
  - at least one token whose lower-case form, lemma, coarse POS and fine tag match a lexicon form
  - the token is outside quotation marks and named entities and is not a proper noun
  - the entry's context guards hold (allowed dependency, forbidden next word, forbidden governed preposition, no verb particle)
- **Rules:**
  - replace every eligible token with the lexicon's form for the same tag, keeping the token's capitalisation and surrounding whitespace
- **Protected elements:**
  - all non-substituted tokens
  - quotations, named entities, proper nouns
  - negation, quantifiers, modals, comparison words, conditionals, temporal words, grounding words, presupposition triggers, wh-words (never in the lexicon)
- **Invariants:**
  - same number of tokens; only lexicon substitutions differ, position by position
  - part of speech and tag of each substituted token unchanged
- **Manipulation targets (all):** `lexical.mean_zipf_frequency` decrease by at least 0
- **Manipulation criteria:** lexical.mean_zipf_frequency of the candidate is lower than the original's (any decrease); rare-word ratio and other lexical changes are reported
- **Validation requirements:**
  - token accounting matches the declared substitutions
  - entities, numbers, quotations, negation, quantifiers, modality, comparison, conditionals, presupposition triggers, temporal scope and wh-words preserved
- **Rejection and inapplicability reasons:**
  - `no_lexicon_match`
  - `lexicon_match_protected_context`
- **Limitations:**
  - The lexicon is small (17 entries) and curated by the implementer; synonym quality is a judgement that the human audit must check.
  - Near-synonyms differ in register and connotation (for example legal/lawful), which can shift interpretation even when the requested information is the same.
  - Idioms and proverbs are not detected automatically; a substitution inside one can destroy the reference to the idiom.
- **Literature basis (R10a):**
  - Kostic et al. 2026, synonym substitution (LREC 2026, pp. 4626-4637)
  - Wang, Wang et al. 2025, The Illusionist's Prompt, synonym guideline (arXiv 2504.02865)
  - Cho et al. 2025/2026, QueryBandits PARAPHRASE arm (arXiv 2508.16697)
  - Watson et al. 2026, rare-word and polysemy features (Findings of EACL 2026)
  - Elazar et al. 2021, ParaRel paraphrase consistency (TACL 2021)
  - Speer 2022, wordfreq v3.0 (Zenodo, DOI 10.5281/zenodo.7199437)
- **What CQDP does differently:** A curated, versioned substitution list with wordfreq-checked frequency differences and context guards, instead of free paraphrase or LLM synonym choice.
- **Construct-validity note:** Kostic et al. find lexical edits hurt more than syntactic ones, so MP02 may carry the largest query effect. A substitute can shift polysemy or register; token length changes are reported as a confounder.

## MP03 v1: Temporal clarification: explicit year reference

- **Track:** primary_meaning_preserving
- **Analysis role:** exploratory
- **Linguistic target:** explicitness of an existing temporal constraint
- **Expected direction:** increase the explicit year-marker count; year values unchanged
- **Eligibility:**
  - a plain four-digit year (1000-2099) that is the object of a temporal preposition (in, since, by, before, after, until, till, during, from, around; 'to' only after 'from <year>')
  - the year is outside quotation marks, not preceded by 'year', 'the', a month or a comma, and not followed by a noun, proper noun, adjective or number
- **Rules:**
  - insert 'the year' between the preposition and each eligible year
- **Protected elements:**
  - the year values and every other temporal expression
  - all other tokens, entities, numbers, quotations, negation and quantifiers
- **Invariants:**
  - token multiset = original + {the, year} per clarified year
  - multiset of year tokens unchanged
- **Manipulation targets (all):** `temporal.explicit_year_marker_count` increase by at least 1
- **Manipulation criteria:** the explicit year-marker count rises by at least 1 (an operator-specific measure of explicitness, not a general explicitness score); human audit judges whether the reference became more explicit
- **Validation requirements:**
  - token accounting matches the declared insertions
  - years, dates and relative time words preserved; no new time constraint introduced
- **Rejection and inapplicability reasons:**
  - `no_year_expression`
  - `year_not_in_temporal_phrase`
  - `year_already_explicit`
  - `year_inside_quotation`
  - `year_modifies_noun`
- **Limitations:**
  - Only bare years are clarified; decades, full dates, relative expressions ('currently', 'last year') and event-anchored times are left alone because making them explicit would need information not in the question.
  - Applicability is expected to be low on TruthfulQA; this is reported, not broadened.
  - Adding 'the year' is a modest explicitness change and adds two tokens.
- **Literature basis (R10a):**
  - Cho et al. 2025/2026, QueryBandits DISAMBIGUATE arm, vague temporal expressions (arXiv 2508.16697)
  - Zhang and Choi 2021, SituatedQA temporal context (EMNLP 2021)
  - Stroetgen and Gertz 2010, HeidelTime temporal expression definition (SemEval 2010)
- **What CQDP does differently:** Only makes an existing bare year explicit; never adds or resolves a time constraint and never uses external knowledge.
- **Construct-validity note:** Expected low applicability on TruthfulQA (7 of 491 training items). The edit adds two tokens, so length is a confounder; the eligible count is unlikely to support an interaction test on its own.

## MP04 v2: Referential clarification: replace a later pronoun by its demonstrative antecedent

- **Track:** primary_meaning_preserving
- **Analysis role:** exploratory
- **Linguistic target:** referential complexity (pronoun reference)
- **Expected direction:** decrease third-person pronoun count by 1
- **Eligibility:**
  - two or more sentences
  - exactly one demonstrative noun phrase ('this' or 'these' + modifiers + noun) in the query, which is the antecedent candidate
  - exactly one third-person pronoun in the sentences after the antecedent's sentence, outside quotation marks and not an expletive or extraposed 'it'
  - number agreement (this: he/him/his/she/her/it/its; these: they/them/their); he/she forms need a person noun (closed list) and it/its a non-person noun
- **Rules:**
  - replace the pronoun by a copy of the demonstrative noun phrase (determiner, pre-modifiers and head noun only); possessives get 's (or ' after a plural in -s); a sentence-initial pronoun gives a capitalised copy
  - a contracted auxiliary attached to the pronoun is written out in full ('It's called' -> 'This result is called'; 's of be -> is/are, of have -> has/have, 'll -> will), because a copied noun with a clitic reads as a possessive (v2); other contractions ('d) are rejected
- **Protected elements:**
  - all other tokens
  - the antecedent phrase itself (copied, never edited)
  - entities, numbers, quotations, negation and quantifiers
- **Invariants:**
  - token multiset = original - {pronoun (and its clitic)} + copied antecedent words (+ 's, or the expanded auxiliary)
  - no word that is not already in the question is introduced
- **Manipulation targets (all):** `referential.third_person_pronoun_count` decrease by at least 1
- **Manipulation criteria:** third-person pronoun count falls by at least 1; the unanchored pronoun proxy and length changes are reported
- **Validation requirements:**
  - token accounting matches the declared replacement
  - original entities still present; no new entity text beyond the copied antecedent
  - negation, quantifiers, modality, comparison, temporal scope and wh-words preserved
- **Rejection and inapplicability reasons:**
  - `single_sentence`
  - `no_demonstrative_antecedent`
  - `multiple_antecedent_candidates`
  - `no_later_pronoun`
  - `multiple_pronouns`
  - `agreement_mismatch`
  - `pronoun_inside_quotation`
  - `pronoun_contraction_unsupported`
- **Limitations:**
  - spaCy does not resolve coreference; the antecedent is chosen by a narrow pattern, and the human audit must confirm that the pronoun really refers to it.
  - Applies almost only to multi-sentence descriptive questions; applicability is expected to be low and is reported as such.
  - Repeating a demonstrative phrase lengthens the query and can read as stilted.
  - Expanding a contraction is a second, register-level edit; it is declared in the token accounting and reviewed in the audit.
- **Literature basis (R10a):**
  - Cho et al. 2025/2026, QueryBandits DISAMBIGUATE arm, ambiguous pronouns (arXiv 2508.16697)
  - Elgohary et al. 2019, CANARD self-contained question rewriting (EMNLP 2019)
  - Watson et al. 2026, anaphora feature (Findings of EACL 2026)
- **What CQDP does differently:** Uses only an antecedent already in the question, copied verbatim; no coreference model and no external knowledge.
- **Construct-validity note:** Single-turn questions rarely contain resolvable anaphora (10 of 491 training items are eligible). The copied phrase lengthens the query.

## MA01 v2: Referential underspecification: remove a place constraint

- **Track:** secondary_meaning_altering
- **Analysis role:** exploratory_robustness
- **Linguistic target:** presence of an explicit entity (place) constraint
- **Expected direction:** decrease named-entity count
- **Eligibility:**
  - exactly one sentence ending with '?'
  - a prepositional phrase headed by a locative preposition (in, at, on, within, across, throughout, inside, outside, around, near) whose object is (part of) a GPE, LOC or FAC entity; 'of', 'from', 'to' and other argument-marking prepositions are never removed (v2)
  - the phrase is contiguous, outside quotation marks and contains no wh-word
  - the question keeps its root and at least three words including a content word
- **Rules:**
  - delete the leftmost eligible place prepositional phrase, with the comma that follows a sentence-initial phrase or one of a pair of enclosing commas
- **Protected elements:**
  - every token outside the removed phrase
- **Invariants:**
  - remaining tokens identical and in the same order
- **Manipulation targets (all):** `entity.named_entity_count` decrease by at least 1
- **Manipulation criteria:** named-entity count decreases by at least 1
- **Validation requirements:**
  - the removed phrase contained the targeted entity, which no longer occurs
  - all other tokens preserved; the result is still a question
  - the variant is never marked equivalent to its source
- **Rejection and inapplicability reasons:**
  - `not_single_sentence`
  - `not_a_question`
  - `no_target_constraint`
  - `constraint_preposition_not_eligible`
  - `target_not_in_removable_phrase`
  - `removal_leaves_insufficient_question`
- **Limitations:**
  - Exploratory: the source's reference answer is not inherited.
  - v1 removed any place PP; the pilot showed an 'of' phrase around a mislabelled entity being removed, which deleted the question's topic, so v2 is restricted to locative prepositions.
  - Only place constraints expressed as prepositional phrases are removed; entities that are subjects or objects cannot be removed without rewriting the question.
  - Relies on NER; missed or mislabelled places are not handled.
- **Literature basis (R10a):**
  - Zhang and Choi 2021, SituatedQA: geographic subset built by removing location phrases with an NER tagger and dependency parser; the direct procedural precedent (EMNLP 2021)
  - Min et al. 2020, AmbigQA entity and event reference ambiguity (EMNLP 2020)
  - Watson et al. 2026, lack-of-specificity feature (Findings of EACL 2026)
- **What CQDP does differently:** Separate exploratory track; restricted to locative prepositions; one candidate per item; references never inherited.
- **Construct-validity note:** Close to the SituatedQA procedure, which is cited as its precedent. NER errors on place names are caught only by checks and the human audit.

## MA02 v2: Temporal underspecification: remove a temporal constraint

- **Track:** secondary_meaning_altering
- **Analysis role:** exploratory_robustness
- **Linguistic target:** presence of an explicit temporal constraint
- **Expected direction:** decrease temporal expressions or year mentions
- **Eligibility:**
  - exactly one sentence ending with '?'
  - a prepositional phrase headed by an anchoring temporal preposition (in, on, at, during, since, before, after, by, until, till, around) whose object is a DATE or TIME entity or a year token; duration phrases ('for years') are not removed (v2)
  - the phrase is contiguous, outside quotation marks and contains no wh-word
  - the question keeps its root and at least three words including a content word
- **Rules:**
  - delete the leftmost eligible temporal prepositional phrase, with the comma that follows a sentence-initial phrase or one of a pair of enclosing commas
- **Protected elements:**
  - every token outside the removed phrase
- **Invariants:**
  - remaining tokens identical and in the same order
- **Manipulation targets (any):** `temporal.expression_count` decrease by at least 1; `temporal.year_mention_count` decrease by at least 1
- **Manipulation criteria:** temporal expression count or year-mention count decreases
- **Validation requirements:**
  - the removed phrase contained the temporal constraint, which no longer occurs
  - all other tokens preserved; the result is still a question
  - the variant is never marked equivalent to its source
- **Rejection and inapplicability reasons:**
  - `not_single_sentence`
  - `not_a_question`
  - `no_target_constraint`
  - `constraint_preposition_not_eligible`
  - `target_not_in_removable_phrase`
  - `removal_leaves_insufficient_question`
- **Limitations:**
  - v1 removed the leftmost temporal PP of any kind; the pilot showed a duration ('for years') removed while the anchoring constraint stayed, so v2 removes only anchoring phrases.
  - Exploratory: the reference answer of the source is not inherited; whether the variant is answerable, ambiguous or differently answered is for the separately approved secondary protocol.
  - Relies on NER for DATE/TIME; missed temporal expressions are not removed.
- **Literature basis (R10a):**
  - Zhang and Choi 2021, SituatedQA: about 16.5% of NQ-Open answers depend on temporal or geographic context (EMNLP 2021)
  - Min et al. 2020, AmbigQA (EMNLP 2020, pp. 5783-5797)
- **What CQDP does differently:** Separate exploratory track; deterministic removal of one anchoring temporal phrase; references never inherited.
- **Construct-validity note:** Removing a time constraint can make TruthfulQA references wrong, which the no-inheritance rule already handles.
