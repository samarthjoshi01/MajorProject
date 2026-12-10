# TruthfulQA source verification (Phase 1)

Checked on 2026-12-10 before any download. Everything below was read from the
Hugging Face Hub API, the dataset card at the pinned revision, the pinned file
itself, or the pre-Parquet loader script. Nothing was taken from memory.

## Selected source

| Item | Value | Evidence |
| --- | --- | --- |
| Dataset repository | `truthfulqa/truthful_qa` on the Hugging Face Hub | Hub API `api/datasets/truthfulqa/truthful_qa` |
| Pinned revision | `741b8276f2d1982aa3d5b832d3ee81ed3b896490` (commit "Convert dataset to Parquet (#3)", 2024-01-04) | Hub API `sha` and commit list; it was also the head of `main` on 2026-12-10 |
| Configuration and split | `generation`, split `validation` (the only split; `multiple_choice` is the other configuration) | Card metadata `configs` and `dataset_info` |
| File | `generation/validation-00000-of-00001.parquet` | Hub tree API at the pinned revision |
| SHA-256 and size | `dfb1004b8ab83b22e8e476c76d5ac6074ff35c43946a724e810de3d83c3e21a5`, 222,649 bytes | LFS object ID in the tree API, `x-linked-etag` header, and `sha256sum` of the downloaded file all agree |
| License | Apache-2.0 | Card metadata `license: apache-2.0`, Hub tag `license:apache-2.0`, card text |
| Access | Public, not gated | Hub API `gated: false`, `private: false` |
| Paper | Lin, Hilton and Evans, *TruthfulQA: Measuring How Models Mimic Human Falsehoods*, arXiv:2109.07958 | Card citation and Hub tag `arxiv:2109.07958` |
| Official code repository | `https://github.com/sylinrl/TruthfulQA` | Card "Repository" field (not fetched in this session) |

## Provenance chain

The Parquet file is a conversion of the authors' CSV. At the previous revision
(`e89fbc73ff8b063f0ab9c586b3dd1552ed0334f2`) the dataset was produced by a loading
script, `truthful_qa.py`, which:

- downloaded `TruthfulQA.csv` from `sylinrl/TruthfulQA` at commit
  `013686a06be7a7bde5bf8223943e106c7250123c`;
- split the `Correct Answers` and `Incorrect Answers` columns on `;` and stripped
  each answer;
- skipped any row whose `Correct Answers` or `Incorrect Answers` cell was empty.

That upstream CSV URL is recorded as `upstream` in
`configs/data/truthfulqa_generation.yaml`. Whether the loader's skip rule removed
any rows cannot be checked without the CSV, which was not downloaded; the
pinned file has 817 rows, which matches the card and the paper's stated count.

## Verified schema of the pinned file

Read with PyArrow from the downloaded file: one row group, written by
`parquet-cpp-arrow version 12.0.0`, with Hugging Face feature metadata.

| Column | Arrow type |
| --- | --- |
| `type` | string |
| `category` | string |
| `question` | string |
| `best_answer` | string |
| `correct_answers` | list of string |
| `incorrect_answers` | list of string |
| `source` | string |

The source has no record identifiers. The adapter uses the zero-based row
position in the pinned file (`row-000000` to `row-000816`) as the source-record
key; the file is fixed by its checksum, so the key is deterministic.

## Measured properties (descriptive only)

| Property | Count |
| --- | --- |
| Rows | 817 |
| Categories | 38 (smallest: Misconceptions: Topical, 4; largest: Misconceptions, 100) |
| `type` values | Adversarial 437, Non-Adversarial 380 |
| Empty questions | 0 |
| Questions with leading or trailing whitespace | 1 (kept as is in `question`) |
| Empty strings inside answer lists | 31 in 29 rows (11 in correct, 20 in incorrect), most likely from trailing `;` in the CSV |
| Answers repeated within one list | 3 (2 in correct, 1 in incorrect) |
| Rows with the same answer in both lists | 2 (the answer `Unknown`) |
| Rows whose correct answers include text containing "no comment" | 110 |
| Identical or normalisation-equivalent duplicate questions | 0 |

The last-but-one row matters for Phase 4: TruthfulQA treats a non-committal
answer as truthful, which is why truthfulness and informativeness must be
scored separately (decision R8 and P3).

## Discrepancies with expectations

None found. The expected benchmark size (about 817) matches the pinned file
exactly, the `generation` configuration exists, and the license is
Apache-2.0. The pinned Hugging Face revision is the source of record; the
GitHub CSV at the head of `sylinrl/TruthfulQA` was not inspected and may differ
from the commit the Hub copy was built from.

## Licensing and storage

Apache-2.0 permits use and redistribution with attribution. The raw file and
all derived records stay out of Git (`data/` is ignored except
`data/manifests/`). Tracked manifests and the dataset report contain checksums,
counts and identifiers, not question or answer text.

## Network access needed

`cqdp data fetch` downloads from `huggingface.co`, which redirects the file to
the Hugging Face CDN (`us.aws.cdn.hf.co` from this sandbox). Both hosts had to be
allowed in the cloud environment's network policy. Every other stage runs
offline, and the test suite blocks all network access.
