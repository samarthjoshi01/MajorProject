# Phase 2 resources: provenance, licences and resource use

Status: recorded 2026-12-10 during Phase 2 development. Pins live in [`configs/resources/resources_v1.yaml`](../../configs/resources/resources_v1.yaml); decisions C1, C2 and C9 in the [decision log](../decisions/README.md).

## Python packages (the `nlp` extra)

Installed with `uv sync --locked --extra nlp`. Core installs (`uv sync --locked`) stay PyArrow, Pydantic and PyYAML only.

| Package | Locked version | Licence (package metadata) | Installed size | Used for |
| --- | --- | --- | --- | --- |
| spaCy | 3.8.21 | MIT | about 25 MB | tokenisation, sentences, POS tags, dependency parse, lemmas, named entities |
| thinc (spaCy dependency) | 10.0.0 | MIT | about 17 MB | spaCy's model runtime |
| wordfreq | 3.1.1 | Apache-2.0 for the code; its word-frequency data include sources under Creative Commons Attribution-ShareAlike 4.0 (stated in the package README) | about 58 MB | Zipf frequencies for the lexical features and MP02 |
| NumPy | 2.4.6 | BSD-3-Clause and others | about 33 MB | statistics, embedding matrices |

The whole virtual environment with the `nlp` extra and the dev tools is about 512 MB.

Cite wordfreq as Speer, *wordfreq v3.0*, Zenodo 2022, DOI 10.5281/zenodo.7199437, with the pinned version 3.1.1 (R10a audit recommendation).

## Pinned model resources

Fetched only by `cqdp resources fetch`, the one Phase 2 command that uses the network. Each file is accepted only if its size and SHA-256 match the pin.

| Resource | Pin | Licence | Download | On disk |
| --- | --- | --- | --- | --- |
| spaCy `en_core_web_sm` | 3.8.0 wheel from the spacy-models GitHub release, SHA-256 `1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85` | MIT | 12,806,118 bytes, one file; 36 package files after extraction | about 28 MB |
| `sentence-transformers/all-MiniLM-L6-v2` | revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; 11 files, safetensors weights only | Apache-2.0 | 91,578,415 bytes (weights 90,868,376) | about 92 MB |

MiniLM settings read from its own configuration files: 384 dimensions, mean pooling followed by L2 normalisation, maximum sequence length 256 word pieces. The model card notes training at 128 tokens; CQDP records truncation per query anyway. PyTorch `.bin`, TensorFlow, ONNX, OpenVINO and Rust weights in the same repository are not downloaded.

Measured fetch in the development sandbox: the spaCy wheel and the 11 encoder files downloaded and verified; the encoder took 7.4 s.

## Measured run time and memory (training partition, CPU)

Development sandbox: 4 logical CPUs, about 16 GB RAM, no GPU. Wall time and peak resident memory per command, from the final runs on 2026-12-10.

| Command | Sample | Wall time | Peak memory |
| --- | --- | --- | --- |
| `cqdp interventions generate` | pilot (40 items) | 1.3 s | 206 MB |
| `cqdp interventions generate` | train (491 items) | 4.6 s | 221 MB |
| `cqdp features extract` | train (827 distinct queries) | 4.0 s | 261 MB |
| `cqdp interventions validate` | train | 1.6 s | 236 MB |
| `cqdp features validate` | train (18 checks) | 1.6 s | 276 MB |
| `cqdp interventions report` | train | 2.1 s | 303 MB |

## The `embeddings` extra (resolved 2026-12-10, O22 closed)

Installed with `uv sync --locked --extra nlp --extra embeddings`. PyTorch comes from the official CPU-only index `https://download.pytorch.org/whl/cpu` (declared as an explicit uv index in `pyproject.toml`, used for `torch` only); its wheel files are served from `download-r2.pytorch.org`, so both hosts must be reachable. Everything else comes from PyPI. The lockfile contains no `nvidia-*` or `triton` package; a test enforces this.

| Package | Locked version | Licence (package metadata) | Installed size |
| --- | --- | --- | --- |
| torch | 2.15.0+cpu (2.15.0 on macOS) | BSD-3-Clause with bundled third-party licences (Apache-2.0, MIT, BSL-1.0 and others, per metadata) | about 778 MB |
| transformers | 5.27.0 | Apache-2.0 | about 69 MB |
| sentence-transformers | 5.7.0 | Apache-2.0 | about 5 MB |
| tokenizers | 0.23.3 | Apache-2.0 (project licence) | small |
| safetensors | 0.8.0 | Apache-2.0 (project licence) | small |
| huggingface-hub | 2.6.0 | Apache-2.0 | small |
| scikit-learn, scipy (sentence-transformers dependencies) | 1.9.1, 1.17.1 | BSD-3-Clause | about 35 MB, 95 MB |

With every extra and the dev tools the virtual environment is about 1.6 GB.

History: on the first attempt `download.pytorch.org` returned HTTP 403 through the environment's proxy. After the project owner allowed it, `uv lock` failed with a 403 on `download-r2.pytorch.org` (the wheel file host); after that host was also allowed, locking and installation succeeded in the same session.

### Real embedding runs (CPU, 4 logical CPUs, 1 torch thread, batch 32)

| Sample | Artifact | Queries | Shape | Truncated | Max word pieces | `embeddings.npy` SHA-256 | Encode wall time | Validate wall time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pilot | `emb_bc84e5c319ddedec` | 60 | 60 x 384 | 0 | 48 | `f59ceccbc17492af...` | 7.4 s | 8.4 s |
| train | `emb_25bc12410816bb7a` | 827 | 827 x 384 | 0 | 62 | `4e4efc5c4e132edf...` | 10.8 s (3.8 s encoding) | 10.7 s |

Wall times include loading the model. `cqdp embeddings validate` passed 6 of 6 checks on both samples: verified artifact, shape, one row per distinct query (the same query keys as the feature set), finite and L2-normalised rows, recorded truncation, and repeatability. Repeatability re-encodes every stored query in a fresh pass: maximum absolute difference 0.0 on 60 and 827 rows. An independent cross-check with plain `SentenceTransformer(...).encode(normalize_embeddings=True)` on the same local files gave a maximum absolute difference of 3.0e-8 over all 827 training queries. Re-running `encode` reports `unchanged` (content-addressed). Library versions are recorded in each manifest.

### Running it on a local Windows machine

The same commands work on Windows with Python 3.11 and uv, from the repository root in PowerShell, with network access to PyPI, `download.pytorch.org`, `download-r2.pytorch.org`, `github.com` and `huggingface.co`:

```powershell
uv sync --locked --extra nlp --extra embeddings
$env:CQDP_DATA_ROOT = "D:\cqdp-data"        # any folder outside the repository
uv run cqdp data fetch; uv run cqdp data build; uv run cqdp data split; uv run cqdp data validate
uv run cqdp resources fetch; uv run cqdp resources validate      # expect 5/5
uv run cqdp interventions generate --sample train
uv run cqdp features extract --sample train
uv run cqdp embeddings encode --sample train
uv run cqdp embeddings validate --sample train                    # expect 6/6
```

The artifact IDs should match the table above. Embedding values can differ in the last bits across CPUs and operating systems; compare the manifest's `content_hash` and `embeddings.npy` SHA-256 with the table. A difference there is a platform difference to record, not an error, and an existing artifact is never overwritten.
