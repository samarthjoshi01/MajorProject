# ADR 0002: Phase 1 dataset engineering

- Status: Accepted; conditionally approved in the independent Phase 1 review of 2026-12-10, with closure corrections in [ADR 0003](0003-phase1-closure.md); Phase 1 approved and completed on 2026-12-10, merged into `main`
- Date: 2026-12-10
- Scope: Phase 1 only (TruthfulQA ingestion, deduplication, families, leakage groups, split, validation)

## Context

Phase 1 turns TruthfulQA into a frozen, versioned dataset with a leakage-safe
train, calibration and test split, before any query variant or model output
exists. The Phase 1 instructions require exact provenance, no silent record
removal, no invented fields, conservative deduplication without unrestricted
transitive clustering, grouped and stratified 60/20/20 splitting with leakage
prevention ahead of exact proportions, partition-aware loading, offline tests
on synthetic fixtures, and no heavy ML dependency, LLM, GPU or paid service.

Details live in `docs/data/`: [source verification](../data/truthfulqa_source.md),
[schema](../data/dataset_schema.md), [deduplication](../data/deduplication.md)
and [split protocol](../data/split_protocol.md).

## Decisions

1. **One `cqdp.data` subpackage.** Modules: `adapters`, `artifacts`, `build`,
   `commands`, `config`, `dedup`, `fetch`, `leakage`, `loading`, `normalize`,
   `report`, `schema`, `split`. The CLI gains `cqdp data fetch | build | split |
   validate | report`; no command for a later phase is registered.
2. **PyArrow is the only new runtime dependency** (`pyarrow>=26,<27`, locked at
   26.0.1). It reads the Parquet source and has no required dependencies. The
   `datasets`, `huggingface_hub` and pandas packages are not used: the pinned
   file is fetched over HTTPS from its immutable revision URL and checked
   against its SHA-256, which needs neither. Artifacts are JSONL, because 817
   records are small and line-oriented text is easy to audit and checksum.
3. **Pinned source.** The data config fixes the Hub repository, a 40-character
   commit, the file path, its SHA-256 and its size. `cqdp data fetch` is the
   only command that uses the network; it honours `HF_HUB_OFFLINE` and
   `HF_DATASETS_OFFLINE`, streams to a temporary file, aborts past the pinned
   size and installs the file only if size and checksum match. Every other
   command runs offline.
4. **Adapter boundary.** Benchmark-specific reading and validation sit in one
   adapter class; identifiers, normalisation, deduplication and splitting are
   benchmark-independent. Only TruthfulQA (`generation`) is implemented.
5. **Record rules.** Original text is stored unchanged; unavailable fields are
   `null`; invalid rows are quarantined with every reason; blank and repeated
   answer strings are removed from otherwise valid rows and recorded per record
   (`source_cleaning`). The source has no record IDs, so the row position in
   the checksummed file is the source key.
6. **Conservative normalisation (`cqdp-qnorm-v1`).** Unicode NFC, quote
   variants, invisible characters, case folding and whitespace only. Nothing
   that can carry meaning (words, digits, punctuation, negation, symbols) is
   removed.
7. **Families are never merged automatically.** A family is an exact-duplicate
   cluster, merged with another only by a reviewer's `same_question` decision
   in a versioned review file.
8. **Leakage groups are a bounded transitive closure of candidate edges.**
   Every near-duplicate candidate pair (character 3-gram Jaccard >= 0.45),
   reviewed or not, must share a partition, so families linked by candidate
   edges form one group. This is a placement constraint, not a clustering of
   meaning: it never changes a family. It is bounded by
   `max_leakage_group_items` (25) at build time and `max_group_fraction`
   (5%) at split time; exceeding either stops the pipeline for a human
   decision. This is how the instruction not to apply *unrestricted*
   transitive clustering is met while still never letting a candidate pair
   cross partitions.
9. **Candidate threshold 0.45**, chosen from a sensitivity measurement on
   question text only, as the lowest grid value that keeps the largest group
   small (7 items). Pair counts at 0.40 to 0.60 are recorded in every build
   manifest.
10. **Split unit is the leakage group (deviation from P2's wording).** P2 names
    families as the unit. Leakage groups contain whole families, so the
    stricter unit keeps P2's guarantee and also keeps unreviewed candidates
    together. Ratios 60/20/20, partition roles and the absence of a separate
    development partition are unchanged.
11. **Stratification by majority category**, with categories under 10 items
    pooled and ties broken alphabetically; groups ordered by a seeded SHA-256
    key; deficit-based assignment. The split seed is the Phase 0 global seed.
    Category is used only for balance and is not a policy feature (R6).
12. **Immutable, content-addressed artifacts.** Builds and splits get IDs from
    their inputs and versions, are published atomically, and are never
    overwritten: an existing artifact with a different content hash is a
    conflict error. Manifests separate deterministic content (hashed) from run
    metadata (not hashed). Records and partition assignments are stored
    separately.
13. **Validation and loading.** `cqdp data validate` runs 18 checks (checksums,
    lineage, ID reconstruction, reproducibility and 12 leakage checks).
    `load_partition` reruns the leakage checks and refuses the test partition
    unless `allow_final_test=True`.
14. **Reports without benchmark text.** The tracked report bundle under
    `data/manifests/` holds counts, IDs and checksums only. Files with
    question text stay under the ignored data root.
15. **Configuration errors never echo values (Phase 0 closure).** YAML syntax
    and constructor errors are reported by kind and position only; keys that
    are not plain identifiers are withheld; no error is chained to the
    original parser exception.

## Consequences

- Changing any scheme or version string (`cqdp-item-v1`, `cqdp-qnorm-v1`,
  `cqdp-dedup-v1`, `cqdp-grouped-stratified-split-v1` and the others in
  `docs/data/dataset_schema.md`) changes IDs and hashes and needs a new version
  and an ADR.
- Until the 145 candidate pairs are reviewed, every family is a single item.
  Recording review decisions produces a new build and requires a new split.
- Grouped allocation makes item proportions approximate (60.1 / 20.2 / 19.7%
  on TruthfulQA), and small categories are not represented in every partition.
- Near-duplicate detection is lexical. It does not detect every semantic
  duplicate, so `validate` passing means no exact duplicate or candidate pair
  crosses partitions, not that no similar questions do.
- All-pairs comparison is capped at 5,000 distinct questions; larger
  benchmarks need a blocking index first.
