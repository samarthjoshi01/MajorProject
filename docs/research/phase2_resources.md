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

## Blocked: CPU PyTorch and sentence-transformers

The frozen encoder needs CPU-only PyTorch and sentence-transformers. CPU wheels of PyTorch are served from `download.pytorch.org`, which the development environment's network proxy refuses (HTTP 403), so PyTorch cannot be installed or locked there, and no `embeddings` extra exists in `pyproject.toml` yet. The default PyPI PyTorch wheel for Linux pulls CUDA packages, which the dependency policy forbids. Consequences:

- `cqdp embeddings encode` and `cqdp embeddings validate` are implemented and tested with a labelled mock encoder only. `cqdp resources validate` reports 3 of 5 checks passing (spaCy model, spaCy version, encoder files) and the two package checks failing.
- Real embeddings for the pilot and training sets are open item O22. To close it, an environment that can reach the PyTorch CPU index adds an `embeddings` extra pinned to CPU wheels, locks it, and runs `cqdp embeddings encode --sample pilot`, `--sample train` and `cqdp embeddings validate`.
