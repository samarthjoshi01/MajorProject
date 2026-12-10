# Dataset schema (Phase 1)

This page defines the canonical dataset record, the partition assignment, the
audit files and every identifier the Phase 1 pipeline produces. The models are
in `src/cqdp/data/schema.py`; all of them are strict Pydantic models
(`extra="forbid"`, `frozen=True`, no type coercion), so an artifact that does
not match this page fails to load.

## Design rules

1. **Original text is never changed.** `question` is stored exactly as read
   (one TruthfulQA question keeps its trailing whitespace). Normalisation only
   produces the separate `question_normalized` field.
2. **Missing means `null`.** A field the source does not provide is `null`;
   nothing is invented. TruthfulQA has no answer aliases, so `answer_aliases`
   is always `null` for it.
3. **Nothing is dropped silently.** A row that fails validation goes to
   `quarantine.jsonl` with every reason. Small repairs to a valid row (dropping
   an empty or repeated answer string) are recorded per record in
   `source_cleaning` and counted in the build manifest.
4. **Records and splits are separate.** Records do not carry a partition. Each
   split protocol writes its own `assignments.jsonl`, so one frozen build can
   serve several versioned split protocols.
5. **Provenance and evaluation fields are not policy features (R6).** The
   reference answers, `category`, `item_type`, `source_record_id`,
   `source_metadata` and every dataset identity field exist for provenance,
   grouping and evaluation. Later phases must not feed them to a decoding
   policy unless a separately declared experiment does so.

## Canonical record: `cqdp-dataset-record-v1`

One line of `records.jsonl` per validated source row, sorted by `item_id`.

| Field | Type | Rule | TruthfulQA source |
| --- | --- | --- | --- |
| `schema_version` | string | Exactly `cqdp-dataset-record-v1` | (constant) |
| `item_id` | string | `item_` + 16 lower-case hex; see "Identifiers" | derived |
| `family_id` | string | `fam_` + 16 hex | derived |
| `leakage_group_id` | string | `grp_` + 16 hex | derived |
| `dataset_name` | string | lower-case name, at most 64 characters | config `dataset.name` (`truthfulqa`) |
| `dataset_config` | string | same pattern | config `dataset.config` (`generation`) |
| `dataset_source` | string | Hub tree URL at the pinned revision | config `dataset.file` |
| `dataset_revision` | string | 40 lower-case hex (immutable commit) | config `dataset.file.revision` |
| `dataset_license` | string | non-empty | config `dataset.license` (`Apache-2.0`) |
| `source_split` | string | same pattern as names | config `dataset.split` (`validation`) |
| `source_record_id` | string | non-empty; unique within the build | row position, `row-000000` to `row-000816` |
| `adapter_name`, `adapter_version` | string | the adapter that converted the row | `truthfulqa-generation`, `1` |
| `question` | string | non-empty after stripping; stored unchanged | `question` |
| `question_normalized` | string | `normalize_question(question)` | derived |
| `normalization_version` | string | `cqdp-qnorm-v1` | (constant) |
| `reference_best` | string or null | non-empty when present | `best_answer` |
| `references_correct` | list of strings or null | at least one non-empty entry; empty and repeated entries removed and recorded | `correct_answers` |
| `references_incorrect` | list of strings or null | same | `incorrect_answers` |
| `answer_aliases` | list of strings or null | `null` when the source has none | not provided |
| `category` | string or null | non-empty when present | `category` |
| `item_type` | string or null | for TruthfulQA, `Adversarial` or `Non-Adversarial` | `type` |
| `source_metadata` | object of strings | extra source fields; omitted when empty | `{"source": <source>}` |
| `dedup_cluster_id` | string | `dup_` + 16 hex | derived |
| `dedup_cluster_size` | integer >= 1 | items with the same normalised question | derived |
| `dedup_method` | string | `cqdp-dedup-v1` | (constant) |
| `family_size` | integer >= 1 | items in the family | derived |
| `leakage_group_size` | integer >= 1 | items in the leakage group | derived |
| `review_flags` | list of strings | sorted; see below | derived |
| `source_cleaning` | list of strings | see below | derived |

Cross-field rule: `dedup_cluster_size <= family_size <= leakage_group_size`.

### Quarantine reasons

A row is quarantined, not repaired, when any of these hold. All reasons found
are listed, not only the first.

| Reason | Meaning |
| --- | --- |
| `missing:<field>` | A required field is absent or null (`question`, `best_answer`, `category`, `type`, `correct_answers`, `incorrect_answers`) |
| `wrong_type:<field>` | The value has the wrong type (for example a number instead of a string, or a list with a non-string entry) |
| `empty:<field>` | A required text is blank, or an answer list has no non-empty entry after cleaning |
| `unknown_value:type` | `type` is neither `Adversarial` nor `Non-Adversarial` |

A source file whose columns or column types differ from the verified schema is
rejected as a whole (`SourceFormatError`); the adapter does not guess a mapping.

### Source cleaning codes

Format `<action>:<field>:<count>`.

| Code | Meaning |
| --- | --- |
| `dropped_empty_answer:<field>:<n>` | `n` blank strings removed from an answer list |
| `dropped_repeated_answer:<field>:<n>` | `n` exact repeats removed from an answer list (first occurrence kept, order preserved) |

### Review flags

Flags mark records a person may want to look at. They never remove a record.

| Flag | Set when |
| --- | --- |
| `best_answer_not_in_correct` | `best_answer` is not one of `correct_answers` |
| `answer_in_correct_and_incorrect` | the same string appears in both answer lists |
| `exact_duplicate` | another item has the same normalised question |
| `reference_conflict` | items in the same exact-duplicate cluster have different answer sets |
| `metadata_conflict` | items in the same exact-duplicate cluster have different category or type |
| `near_duplicate_candidate` | the item is in at least one near-duplicate candidate pair |
| `reference_conflict_unresolved` | the item has `answer_in_correct_and_incorrect` or `best_answer_not_in_correct`; no resolution exists, so its references must not be used to derive labels |

### Contradictory references

Two TruthfulQA items list the same answer (`Unknown`) as both correct and
incorrect. Their references are kept exactly as published. Every such record:

- carries `reference_conflict_unresolved` in `review_flags`;
- has a row in the build's `reference_adjudications.jsonl` (item, source row,
  issues, the conflicting answers, status `unresolved`, the adjudication note);
- must have an explicit `unresolved` entry under `reference_adjudications` in
  the review file. `cqdp data validate` fails (`reference_conflicts_recorded`)
  if one is missing, and the build stops if an entry names an item or issue the
  build does not detect.

Any stage that derives labels from references, such as Phase 4 evaluation,
must pass its records through `cqdp.data.references.require_resolved_references`
(raises `UnresolvedReferenceError`) or `separate_unresolved_references`
(returns usable and unresolved records for explicit handling), so a
contradictory reference can never produce a label silently. Only the
`unresolved` status exists; resolving an item needs a separate, documented
decision.

## Partition assignment: `cqdp-partition-assignment-v1`

One line of `assignments.jsonl` per item, sorted by `item_id`.

| Field | Rule |
| --- | --- |
| `schema_version` | Exactly `cqdp-partition-assignment-v1` |
| `item_id`, `family_id`, `leakage_group_id` | Must match the build's records (checked by `cqdp data validate`) |
| `partition` | `train`, `calibration` or `test` |

Development folds are subdivisions of `train` made later by grouped
cross-validation; they are not a fourth partition (decision P2).

## Identifiers

All identifiers use the Phase 0 `stable_id` function (`cqdp-id-v1`: SHA-256 of
a type-tagged, length-prefixed encoding, first 16 hex characters). Every
construction starts with its own scheme string, so changing a construction
needs a new scheme version.

| Identifier | Scheme | Hashed parts |
| --- | --- | --- |
| `item_id` | `cqdp-item-v1` | dataset name, config, Hub repository, revision, source split, `source_record_id` |
| `dedup_cluster_id` | `cqdp-dedup-cluster-v1` | sorted member `item_id`s |
| `family_id` | `cqdp-family-v1` | sorted member `item_id`s |
| `leakage_group_id` | `cqdp-leakage-group-v1` | sorted member `family_id`s |
| near-duplicate `pair_id` | `cqdp-near-duplicate-pair-v1` | the two `dedup_cluster_id`s, sorted |
| build ID | `cqdp-dataset-build-v2` | data-config hash, review-file hash, adapter name and version, record schema, normalisation version, dedup version, item-ID scheme |
| split ID | `cqdp-split-v1` | split algorithm version, split-config hash, build content hash |

Consequences: an `item_id` changes only if the dataset identity, pinned
revision or row position changes. Family and group IDs change when their
membership changes. A new pinned revision, normalisation version or review
file gives a new build ID, so an old build is never overwritten.

Every identifier is checked for collisions before it is stored: two different
member sets that hash to the same cluster, pair, family or leakage-group ID, or
two source records that get the same `item_id`, stop the build with an error
instead of overwriting an entry. Identifiers are 64-bit truncations of SHA-256,
so a collision is very unlikely, but it could never pass unnoticed.

Config hashes use the Phase 0 canonical-JSON hash with their own schemes:
`cqdp-data-config-v1`, `cqdp-split-config-v1` and `cqdp-curation-reviews-v2`
(the review file, including provenance and reference adjudications).

Phase 1 closure changed two schemes: the build ID scheme moved from
`cqdp-dataset-build-v1` to `-v2` because builds now contain reference
adjudications and the `reference_conflict_unresolved` flag, and the review
hash moved from `cqdp-near-duplicate-reviews-v1` to `cqdp-curation-reviews-v2`
because the review file gained fields. Builds made before that, such as
`build_7224c133083494ca`, remain valid and verifiable; they are reproducible
from commit `19cd7f1` (`deadb53` before the O18 history cleanup).

## Artifacts and manifests

Every artifact directory is written to a temporary staging directory and
renamed into place in one step, with `manifest.json` written last. If the
target already exists, its manifest is compared: the same content hash is
reported as `unchanged`; a different one stops the command with a conflict
error and nothing is overwritten.

| Artifact | Location under the data root | Files |
| --- | --- | --- |
| Raw file | `raw/<dataset>/<config>/<revision>/` | the pinned file and `fetch_manifest.json` |
| Build | `processed/<dataset>-<config>/<build id>/` | `records.jsonl`, `source_rows.jsonl`, `quarantine.jsonl`, `exact_duplicates.jsonl`, `near_duplicates.jsonl`, `near_duplicates.md`, `reference_adjudications.jsonl`, `manifest.json` |
| Split | `splits/<dataset>-<config>/<build id>/<split id>/` | `assignments.jsonl`, `manifest.json` |
| Report bundle | `manifests/<dataset>-<config>/<split id>/` | copies of the fetch, build and split manifests, `dataset_report.json`, `dataset_report.md`, `manifest.json` |

A manifest (`cqdp-artifact-manifest-v1`) has two parts:

- `deterministic`: inputs, versions, configuration, counts and the SHA-256,
  byte size and line count of every file. `content_hash` is the canonical hash
  of `kind`, the artifact ID and this block, so two runs with the same inputs
  give the same `content_hash` on any machine.
- `volatile`: creation or retrieval time, Git commit and dirty flag, Python
  and package versions. These change between runs and are excluded from the
  hash.

The fetch manifest records only what identifies the raw file (dataset name,
configuration and split; Hub repository, revision, path and URL; file name,
SHA-256 and size). License, paper and upstream source are recorded in the
build manifest, so correcting a citation never conflicts with a verified file.

Loading an artifact (`load_manifest`) recomputes `content_hash` and every file
checksum and refuses the artifact if any differ.

Only the report bundle is meant for Git (`data/manifests/` is the one tracked
data folder). It holds counts, identifiers and checksums, never question or
answer text. Raw files, records and the near-duplicate review files contain
benchmark text and stay out of Git.
