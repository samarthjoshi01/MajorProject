# ADR 0004: Phase 2 controlled query interventions and linguistic features

- Status: Engineering approved and merged into `main` on 2026-12-10 (merge commit `544b008`), after the independent Phase 2 review and its closure; closure tasks in [ADR 0005](0005-phase2-closure.md), which ran the real embeddings (decision 9 below). Scientific acceptance pending the human audit.
- Date: 2026-12-10
- Scope: Phase 2 only (milestones 2A features, 2B operators and checks, 2C embeddings, pilot and audit package). Phase 3 is not started.

## Context

Phase 2 builds the measurement instruments for the CQDP study: controlled,
single-factor changes to the form of a question (operators), interpretable
query features, and a frozen sentence embedding for comparison. The Phase 2
instructions require deterministic rule-based operators with no LLM or API,
two separate tracks (R7), variant IDs per R4, no unintended policy features
(R6), training-only development (R11), an answer-leakage audit separate from
generation, manipulation checks that account for leakage groups, and a human
audit whose targets are fixed before annotation. Nothing may touch the
calibration or test partitions, and `allow_final_test` is never set.

The approved Phase 1 artifacts (`build_9d5271841b0a2e59`,
`split_3d70c6c99c79b6fd`, assignments checksum `f2ff1c2f...0410`) were rebuilt
from scratch at the start of Phase 2 and matched every approved hash and count;
`cqdp data validate` passed 19 of 19 checks.

On 2026-12-10 the project owner accepted the R10 literature audit and its
twelve decisions (R10a in the [decision log](README.md)). They were applied
during Phase 2 without restarting it (section 12).

## Decisions

1. **Packages.** New subpackages, one per concern: `cqdp.resources` (pinned
   model resources), `cqdp.nlp` (spaCy analysis as plain data),
   `cqdp.features` (registry, extractor, policy representations),
   `cqdp.interventions` (operators, checks, records, pipeline),
   `cqdp.embeddings` (frozen encoder), `cqdp.audit` (sampling, sheets,
   agreement), `cqdp.stats` (Wilson interval, cluster bootstrap, Cohen's
   kappa) and `cqdp.phase2` (stages, verification, reports, CLI wiring). The
   CLI gains `resources fetch|validate`, `features extract|validate|report`,
   `interventions generate|validate|report`, `embeddings encode|validate` and
   `audit export|import|report`. No Phase 3 command is registered; a test
   checks this.
2. **Dependencies.** Core runtime dependencies are unchanged (PyArrow,
   Pydantic, PyYAML). An optional `nlp` extra adds spaCy `>=3.8,<3.9`,
   wordfreq `>=3.1,<3.2` and NumPy; `uv.lock` pins spaCy 3.8.21, wordfreq 3.1.1
   and NumPy 2.4.6. Importing any `cqdp` module loads none of them; they are
   imported only inside the functions that need them. A hygiene test refuses
   CUDA, Triton, vLLM, LangChain, LangGraph, vector databases, OpenAI,
   Anthropic, Accelerate, bitsandbytes and xFormers in the lockfile.
3. **Pinned resources.** `configs/resources/resources_v1.yaml` pins the spaCy
   model wheel `en_core_web_sm` 3.8.0 by URL, size and SHA-256, and 11 files of
   `sentence-transformers/all-MiniLM-L6-v2` at revision
   `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` by size, SHA-256 and Git blob
   hash. Only safetensors weights are fetched. `cqdp resources fetch` is the
   only Phase 2 command that uses the network; it stages each download,
   verifies it, checks the wheel's RECORD hashes, guards against path
   traversal and installs under `CQDP_DATA_ROOT/resources/`. All other commands
   set the Hugging Face offline flags and load local, verified copies.
   Licences and sizes are in [phase2_resources.md](../research/phase2_resources.md).
4. **Analysis as data.** spaCy output is converted to frozen `Analysis`,
   `Token` and `Entity` records (`cqdp-analysis-v1`). Operators, checks and
   features read these records, never spaCy objects, so the tests replay 96
   real `en_core_web_sm` parses of synthetic sentences without spaCy, and one
   live test (`-m resources`) checks that the installed model still produces
   them. The analyser identity (spaCy version, model version and wheel hash)
   enters every artifact ID.
5. **Feature registry** `cqdp-query-features-v1`: 38 features in 10 groups
   (length, syntax, lexical, negation, entity, referential, temporal, intent,
   grounding, underspecification). Each entry documents type, computation,
   units, expected range, missing-value rule, dependencies and failure modes;
   15 are marked heuristic proxies. The extractor receives text plus its own
   configuration only. Unavailable values are `null` with a reason. Feature
   rows are keyed by a hash of the text and stored apart from lineage. No
   delta feature exists. `cqdp.features.policy` defines the four
   representations (explicit, embedding, combined, none) and refuses column
   names that contain research-metadata words. The registry hash, which now
   includes the literature notes, enters the feature-set ID.
6. **Operators.** Seven operators with full specifications (ID, version,
   track, target, direction, eligibility, rules, protected elements,
   invariants, manipulation criteria, validation requirements, rejection
   reasons, limitations, literature basis, CQDP difference, construct-validity
   note), rendered in [operators.md](../interventions/operators.md):
   ORIGINAL v1 (control); MP01 v3 wh-question it-cleft (syntactic complexity,
   increase); MP02 v1 curated lexical substitution towards lower-frequency
   words (17-entry lexicon `mp02_lexicon_v1.yaml`, frequency differences
   checked with wordfreq); MP03 v1 makes an existing bare year explicit
   ("in the year N"), never adding a constraint; MP04 v2 replaces a later
   pronoun with its in-question demonstrative antecedent; MA01 v2 removes one
   locative place constraint; MA02 v2 removes one anchoring temporal
   constraint. At most one candidate per item and operator; an inapplicable
   operator records its reasons.
7. **Records and identifiers.** `cqdp-intervention-record-v1`, one record per
   item and operator, with lineage from Phase 1 and no reference answers.
   Variant IDs follow R4. IDs are checked for collisions before insertion.
   Seven validation states; `human_validated` and `human_rejected` are
   accepted only together with an imported human decision source. The
   intervention set ID (`cqdp-intervention-set-v2`) covers the dataset build,
   split, sample, operator configuration, lexicon, analyser and a hash of
   every operator specification, so a documentation change to an operator
   also produces a new set.
8. **Automated checks.** Semantic checks (`cqdp-semantic-checks-v2`) verify
   each operator's invariants on the re-parsed candidate (token multisets,
   protected entities, numbers, negation and quantifiers, final word, single
   question). Manipulation checks re-extract features from the candidate and
   compare them with the original; effect summaries use a leakage-group
   cluster bootstrap (2,000 resamples, seeded) and report length and
   frequency confounders. The answer-leakage audit runs after generation,
   reads references only for this purpose (`cqdp-answer-leakage-audit-v1`)
   and labels each candidate `none`, `inherited_only`, `incidental_overlap`,
   `suspected_injection` (a new content word that occurs in a reference) or
   `confirmed_injection` (a whole reference answer of at least two content
   words newly present). Confirmed injections are rejected automatically;
   suspected ones go to the reference-assisted adjudication sheet, together
   with any sampled variant of an item with unresolved references (O19).
   Automated checks can reject but never accept.
9. **Frozen embeddings.** `SentenceTransformerEncoder` loads the verified local
   MiniLM copy on CPU with `trust_remote_code=False` and
   `local_files_only=True`, sets eval mode, disables gradients, and runs under
   `torch.inference_mode`. Pooling (mean), normalisation (L2) and the 256
   word-piece limit are read from the model's own configuration files and
   recorded; truncation is computed per query with the model's tokenizer.
   Vectors must be finite, of dimension 384 and repeat within 1e-5 on a second
   pass. Outputs are a float32 `.npy` matrix plus an index. The encoder
   identity hashes the settings, batch size, thread count and library
   versions. **Blocked at first, resolved in the closure (ADR 0005):** `download.pytorch.org` returned 403 through the
   environment's proxy, so CPU PyTorch cannot be installed or locked and no
   `embeddings` extra exists yet. The code path is tested only with a
   labelled mock encoder; the real-encoder test is skipped.
10. **Training-only runs (R11).** `--sample pilot` takes 40 training items, one
    per leakage group, chosen by a seeded hash order (`phase2-pilot-sample-v1`);
    `--sample train` takes all 491 training items. The CLI accepts no other
    sample, and loading never passes `allow_final_test`. Reports and artifacts
    state that they are training-only development artifacts.
11. **Human audit.** `configs/interventions/audit_v1.yaml` fixes the plan
    before annotation: up to 140 automated-pass and 30 automated-fail
    candidates per MP operator, up to 50 automated-pass candidates per MA
    operator, one per leakage group first, and a dual-annotated subset of at
    least 20% per stratum. Targets: semantic precision >= 0.90 with a 95% Wilson
    lower bound >= 0.85, manipulation success >= 0.90, and no confirmed
    leakage. `audit export` writes blind review sheets (strata interleaved,
    no check results or leakage findings, empty decision columns, formula
    injection neutralised), a separate leakage adjudication sheet that is the
    only place reference answers appear, the sample index and the annotation
    guide; the audit ID covers the validation set, plan, seed and guide hash.
    `audit import` requires a reviewer code (`^[A-Z]{1,3}[0-9]{1,3}$`, with
    machine-like prefixes such as AI, BOT and LLM refused), a role (`review`,
    `adjudication` or `leakage`) and `--attest-human-review`; it accepts a whole
    sheet or nothing and refuses a second import for the same reviewer and
    role. `audit report` computes outcomes, precision with Wilson and
    cluster-bootstrap intervals, agreement and Cohen's kappa only from
    imported annotations.
12. **Literature traceability (R10a).** Each operator specification gained
    `literature_basis`, `cqdp_difference` and `construct_validity`; each
    feature group gained precedents and a measurement note
    (`GROUP_LITERATURE`). The literature notes are part of the hashed
    specifications. A test checks that every operator and feature group has
    them and that the rendered docs match the code. The audit itself and the
    reference corrections are in [docs/literature/](../literature/README.md).

## Deviations and refinements

- **MP01 is increase-only.** The audit's traceability table lists "both
  directions" for MP01; the implementation has only the it-cleft rule, which
  adds one clause. A deterministic simplification rule for single-sentence
  TruthfulQA questions would have to delete or split clauses, which conflicts
  with the protected-element rules. Recorded in the MP01 specification.
- **Operator revisions after pilot iteration 1** (training pilot items only,
  operators v1): MP01 stranded an auxiliary before the question mark (v2 adds
  the `predicate_not_found` guard and the `final_word_preserved` check); MP04
  copied an antecedent next to a pronoun clitic that then read as a
  possessive (v2 expands `'s`, `'re`, `'ve` and `'ll` and rejects other
  contractions); MA01 removed an "of" phrase around a mislabelled entity (v2
  allows locative prepositions only); MA02 removed a duration while the
  anchoring constraint stayed (v2 allows anchoring prepositions only).
- **MP01 v3** adds the `inverted_auxiliary` guard after a synthetic unit test
  showed a misparse ("What has the price of bread done" parsed with a wh
  subject). The training-set MP01 counts did not change.
- **Embeddings not run on real data** at first (decision 9); run and verified in the closure (ADR 0005, O22 closed).
- **Pilot items were used for development.** The 40 pilot items guided the
  operator revisions, so audit rows from pilot items are flagged `in_pilot`
  and can be reported separately; their precision may be optimistic.

## Measured on the training partition (automated checks only)

| Operator | Eligible / 491 | Automated pass | Automated fail | Audit sample |
| --- | --- | --- | --- | --- |
| MP01 | 153 | 151 | 2 | 140 + 2 |
| MP02 | 83 | 82 | 1 | 82 + 1 |
| MP03 | 7 | 7 | 0 | 7 |
| MP04 | 10 | 10 | 0 | 10 |
| MA01 | 64 | 64 | 0 | 50 |
| MA02 | 20 | 20 | 0 | 20 |

No candidate is human validated. With the Wilson rule, MP03 (n = 7) and MP04
(n = 10) cannot reach a lower bound of 0.85 even at 100% observed precision;
MP01 needs at least 128 of 140 and MP02 at least 77 of 82. These counts are
fixed before annotation and are reported, not adjusted.

## Consequences

- Phase 3 can read validated variants, feature rows and embeddings by artifact ID, and every artifact can be rebuilt and verified
  offline from the pinned resources.
- MP03 and MP04 have too few eligible training items to support an
  interaction test on their own; whether to keep, pool or extend them is a
  review decision, not an engineering one.
- Operator acceptance and any scientific claim wait for the human audit. The
  development session made no annotation, fabricated no reviewer and computed
  no agreement statistic.
