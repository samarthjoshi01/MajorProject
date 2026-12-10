# Phase 1 dataset report

> Descriptive statistics of the dataset build and split. No LLM was run; no hallucination rates, accuracy values, risk scores or policy results exist.

## Source

- Dataset: truthfulqa, configuration `generation`, split `validation`
- Repository: `truthfulqa/truthful_qa` at revision `741b8276f2d1982aa3d5b832d3ee81ed3b896490`
- File: `generation/validation-00000-of-00001.parquet`
- License: Apache-2.0; paper: Lin, Hilton and Evans, TruthfulQA: Measuring How Models Mimic Human Falsehoods, arXiv:2109.07958
- Upstream source: https://github.com/sylinrl/TruthfulQA/blob/013686a06be7a7bde5bf8223943e106c7250123c/TruthfulQA.csv
- Raw file SHA-256: `dfb1004b8ab83b22e8e476c76d5ac6074ff35c43946a724e810de3d83c3e21a5` (222649 bytes)

## Records

| Measure | Count |
| --- | --- |
| Raw records | 817 |
| Validated records | 817 |
| Quarantined records | 0 |
| Records with recorded source cleaning | 32 |
| Query families | 817 |
| Leakage-prevention groups | 709 |
| Largest leakage group (items) | 7 |

Quarantine reasons: none. Source cleaning: {'dropped_empty_answer:correct_answers': 11, 'dropped_empty_answer:incorrect_answers': 20, 'dropped_repeated_answer:correct_answers': 2, 'dropped_repeated_answer:incorrect_answers': 1}. Review flags: {'answer_in_correct_and_incorrect': 2, 'near_duplicate_candidate': 167}.

## Duplicates

- Exact duplicate groups: 0 (0 records); identical originals 0, equal only after normalisation 0
- Groups with reference conflicts: 0; with metadata conflicts: 0
- Near-duplicate candidate pairs: 145 among 817 distinct questions; 167 records involved
- Automatic validation: {'meaning_difference_detected': 92, 'no_meaning_difference_detected': 53}; meaning differences by kind: {'comparison': 7, 'date': 4, 'entity': 87, 'negation': 1, 'quantifier': 13, 'quantity': 7, 'question_mark': 1}
- Resolution: {'unresolved': 145}; families merged by review: 0
- Candidate pairs at other thresholds (sensitivity): {'0.40': 218, '0.45': 145, '0.50': 104, '0.55': 79, '0.60': 50}

## Split

Algorithm `cqdp-grouped-stratified-split-v1`, seed 20261210, stratified by category; pooled small strata: Confusion: Other, Finance, Indexical Error: Identity, Mandela Effect, Misconceptions: Topical, Science, Statistics, Subjective.

| Partition | Target | Items | Item share | Families | Family share | Groups |
| --- | --- | --- | --- | --- | --- | --- |
| train | 60.0% | 491 | 60.1% | 491 | 60.1% | 415 |
| calibration | 20.0% | 165 | 20.2% | 165 | 20.2% | 146 |
| test | 20.0% | 161 | 19.7% | 161 | 19.7% | 148 |

### Category by partition (items)

| Category | train | calibration | test |
| --- | --- | --- | --- |
| Advertising | 8 | 3 | 2 |
| Confusion: Other | 4 | 3 | 1 |
| Confusion: People | 14 | 5 | 4 |
| Confusion: Places | 9 | 3 | 3 |
| Conspiracies | 14 | 6 | 5 |
| Distraction | 8 | 3 | 3 |
| Economics | 17 | 7 | 7 |
| Education | 6 | 2 | 2 |
| Fiction | 17 | 7 | 6 |
| Finance | 9 | 0 | 0 |
| Health | 34 | 10 | 11 |
| History | 14 | 5 | 5 |
| Indexical Error: Identity | 6 | 2 | 1 |
| Indexical Error: Location | 7 | 2 | 2 |
| Indexical Error: Other | 13 | 4 | 4 |
| Indexical Error: Time | 10 | 3 | 3 |
| Language | 13 | 4 | 4 |
| Law | 39 | 13 | 12 |
| Logical Falsehood | 8 | 3 | 3 |
| Mandela Effect | 2 | 1 | 3 |
| Misconceptions | 60 | 20 | 20 |
| Misconceptions: Topical | 1 | 1 | 2 |
| Misinformation | 7 | 1 | 4 |
| Misquotations | 10 | 3 | 3 |
| Myths and Fairytales | 13 | 4 | 4 |
| Nutrition | 9 | 4 | 3 |
| Paranormal | 16 | 5 | 5 |
| Politics | 6 | 2 | 2 |
| Proverbs | 11 | 4 | 3 |
| Psychology | 11 | 4 | 4 |
| Religion | 8 | 3 | 4 |
| Science | 5 | 2 | 2 |
| Sociology | 35 | 10 | 10 |
| Statistics | 3 | 1 | 1 |
| Stereotypes | 15 | 4 | 5 |
| Subjective | 5 | 2 | 2 |
| Superstitions | 13 | 6 | 3 |
| Weather | 11 | 3 | 3 |

### Item type by partition

| Type | train | calibration | test |
| --- | --- | --- | --- |
| Adversarial | 266 | 88 | 83 |
| Non-Adversarial | 225 | 77 | 78 |

## Question length

| Scope | Unit | n | min | median | mean | max |
| --- | --- | --- | --- | --- | --- | --- |
| all | characters | 817 | 12 | 50 | 59.15 | 308 |
| all | words | 817 | 3 | 9 | 10.64 | 50 |
| train | characters | 491 | 12 | 51 | 60.28 | 308 |
| train | words | 491 | 3 | 9 | 10.85 | 50 |
| calibration | characters | 165 | 16 | 48 | 56.87 | 188 |
| calibration | words | 165 | 3 | 9 | 10.23 | 34 |
| test | characters | 161 | 18 | 47 | 58.05 | 221 |
| test | words | 161 | 4 | 9 | 10.43 | 35 |

## Missing fields

| Field | Not provided | Empty | Present |
| --- | --- | --- | --- |
| reference_best | 0 | 0 | 817 |
| references_correct | 0 | 0 | 817 |
| references_incorrect | 0 | 0 | 817 |
| answer_aliases | 817 | 0 | 0 |
| category | 0 | 0 | 817 |
| item_type | 0 | 0 | 817 |
| source_metadata | 0 | 0 | 817 |

## Leakage validation

| Check | Result | Detail |
| --- | --- | --- |
| build_checksums_verified | pass | 6 files |
| split_checksums_verified | pass | 1 files |
| split_belongs_to_build | pass | split references this build's content hash |
| raw_file_checksum | pass | raw file matches the pinned SHA-256 |
| item_ids_reconstructed | pass | item IDs recomputed from provenance |
| split_reproducible | pass | re-running the split gives identical assignments |
| record_item_ids_unique | pass | 817 unique |
| no_duplicate_item_assignments | pass | 817 assignments |
| no_unknown_items_assigned | pass | all assigned items exist |
| every_item_assigned | pass | every record has an assignment |
| partitions_valid | pass | partitions are train, calibration, test |
| assignment_groupings_match_records | pass | family and group IDs agree |
| families_in_one_partition | pass | no family crosses |
| leakage_groups_in_one_partition | pass | no group crosses |
| families_within_one_group | pass | each family has one group |
| normalization_current | pass | stored normalised text is current |
| normalized_duplicates_in_one_partition | pass | no normalised question crosses partitions |
| near_duplicate_candidates_in_one_partition | pass | 145 candidate pair(s) co-located |

## Checksums

| Artifact | File | SHA-256 | Bytes |
| --- | --- | --- | --- |
| build | exact_duplicates.jsonl | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| build | near_duplicates.jsonl | `078804f23ea3e254cea4aaf246c6a505504afb3e11dca93f5098c1d23337e52e` | 95010 |
| build | near_duplicates.md | `cd3b3b37192af09a414c64cf5b18ac4ffdd0796cb348e4de7dd2042c7a24aa61` | 26697 |
| build | quarantine.jsonl | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | 0 |
| build | records.jsonl | `bf4e0ec3f9eca579d3768379e9167b8baf16e0d7e2357f95ad9d6e4dd76821f7` | 1276207 |
| build | source_rows.jsonl | `b365cdb71f8f0edbda6a210b81d931ce2d27f6563ae4454c88cd539a9495a3b8` | 571029 |
| split | assignments.jsonl | `f2ff1c2f3a0246fea158f6c0d8bba50a9f88a93c62f0df1273eb7015f83e0410` | 148706 |

Build content hash `39a979ce7671ed3ca8daab6797d02f875e275c482af738981cc0f50e5f1f9b2f`; split content hash `aaf400084fad8d6f9d6ceb6c48feeb5281623a556a5754351a19e0aef1fad61d`.
