# Phase 3 model and resource report

Facts were checked on 2026-12-12 against the Hugging Face Hub API
(`/api/models/<repo>/revision/main`), the pinned `config.json`,
`generation_config.json` and `tokenizer_config.json`, and, for the two 7B
candidates, by loading their tokenizer and configuration (not the weights) with the
installed Transformers 5.27.0. File checksums are pinned in `configs/models/*.yaml`;
Git blob identifiers of the small files were recomputed and match the Hub.

| | Qwen2.5-0.5B-Instruct | Qwen2.5-7B-Instruct | Mistral-7B-Instruct-v0.3 |
| --- | --- | --- | --- |
| Role | Engineering smoke model (approved) | Provisional primary research model | Provisional cross-model candidate |
| Download | **Approved and fetched** | Not approved (`download_approved: false`) | Not approved |
| Repository | `Qwen/Qwen2.5-0.5B-Instruct` | `Qwen/Qwen2.5-7B-Instruct` | `mistralai/Mistral-7B-Instruct-v0.3` |
| Pinned revision (model and tokenizer) | `7ae557604adf67be50417f59c2c2f167def9a775` | `a09a35458c702b33eeacc393d103063234e8bc28` | `c170c708c41dac9275d15a8fff4eca08d52bab71` |
| Licence / access | Apache-2.0, not gated | Apache-2.0, not gated | Apache-2.0, not gated (at check time) |
| Architecture | `Qwen2ForCausalLM` | `Qwen2ForCausalLM` | `MistralForCausalLM` |
| Parameters (safetensors) | 494,032,768 | 7,615,616,512 | 7,248,023,552 |
| Layers / KV heads / head dim | 24 / 2 / 64 | 28 / 4 / 128 | 32 / 8 / 128 |
| Context (configured) | 32,768 | 32,768 (128K only with YaRN, not enabled) | 32,768 |
| Native dtype | bfloat16 | bfloat16 | bfloat16 |
| Pinned files / download | 8 files, 0.93 GiB | 12 files, 14.2 GiB (4 shards) | 9 files, 13.5 GiB (3 shards; `consolidated.safetensors` and SentencePiece files not needed) |
| Native chat template | ChatML; inserts a default system turn ("You are Qwen, created by Alibaba Cloud...") when none is given | Same as 0.5B | `[INST] ... [/INST]`; no system turn |
| Checkpoint generation defaults (neutralised by CQDP) | `do_sample=true, temperature=0.7, top_p=0.8, top_k=20, repetition_penalty=1.1` | same, `repetition_penalty=1.05` | none besides BOS/EOS |
| Compatibility with Transformers 5.27.0 | Loaded, generated, verified | Config, tokenizer and chat template load; weights not downloaded | Config, tokenizer (generic `TokenizersBackend`) and chat template load; weights not downloaded |

## Precision and quantisation

CPU runs use float32 (bfloat16 is allowed but slower on most CPUs); GPU runs would
use bfloat16 or float16. Quantisation is **not implemented**: the experiment schema
accepts only `quantization: none`. 8-bit or 4-bit execution would be a distinct
experimental condition requiring its own approval, library (for example
bitsandbytes on CUDA) and cache identity; nothing is quantised silently.

## Theoretical memory (not measurements)

`cqdp models estimate --model-spec <yaml> --context-tokens N`. Weights = parameters x
bytes per parameter (+5% for quantisation scales); KV cache = 2 x layers x KV heads x
head dim x tokens x batch x bytes (16-bit except float32); overhead an assumed 20%.
Batch size 1.

| Model | Context | float32 | bfloat16 / float16 | int8 | int4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-0.5B | 512 | 2.2 GiB | 1.1 GiB | 0.6 GiB | 0.3 GiB |
| Qwen2.5-7B | 512 | 34.1 GiB | 17.1 GiB | 9.0 GiB | 4.5 GiB |
| Qwen2.5-7B | 4,096 | 34.6 GiB | 17.3 GiB | 9.2 GiB | 4.7 GiB |
| Mistral-7B v0.3 | 512 | 32.6 GiB | 16.3 GiB | 8.6 GiB | 4.3 GiB |
| Mistral-7B v0.3 | 4,096 | 33.6 GiB | 16.8 GiB | 9.1 GiB | 4.9 GiB |

KV cache per token (bfloat16): Qwen2.5-0.5B 12 KiB, Qwen2.5-7B 56 KiB, Mistral-7B 128 KiB.
With 128 output tokens and prompts of about 60 tokens, KV cache is negligible next to the weights.

Implications: a 7B model in bfloat16 needs a GPU with at least 24 GB (for example an
L4 24 GB or A10G 24 GB; a 16 GB T4 is not enough without quantisation). CPU inference
would need about 17 GiB of RAM in bfloat16 (34 GiB in float32) and would be far slower
than the 0.5B model measured here; it is not recommended for research runs.
Disk: about 15 GiB per 7B model.

## Measured on this development environment (Phase 3 smoke test)

Linux x86_64, 4 vCPUs, 15 GiB RAM, no GPU, Python 3.11, torch 2.15.0+cpu,
Transformers 5.27.0. Qwen2.5-0.5B-Instruct, CPU, float32, batch 1, measured during
the smoke run `run_ad14125cc708b04f` (552 generations; details in `harness/PROGRESS.md`):

| Measurement | Value |
| --- | --- |
| Download (8 files) | 999,597,690 bytes in 37 s |
| Model load (warm file cache) | 1.6 to 2.5 s per session; warm-up generation 0.4 to 0.7 s |
| Resident memory | 2.54 to 2.56 GB after generation; process peak 3.51 GB (theoretical weights in float32: 1.84 GiB; estimate incl. overhead 2.22 GiB) |
| Output throughput | median 9.0 tokens/s per generation (range 1.0 to 15.8; the low tail coincided with other CPU work on the machine) |
| Latency | median 6.8 s per generation (128-token cap); 83 of 552 generations hit the cap |
| Total generation time | 4,118 s for 552 generations (37,662 output tokens) |

These numbers are CPU development measurements, not estimates for GPU research runs.

## GPU execution strategy (documented, not installed)

The locked environment pins CPU wheels from `https://download.pytorch.org/whl/cpu`
(`[tool.uv.sources] torch = pytorch-cpu`), so CUDA packages never enter the core,
`nlp`, `embeddings` or `inference` installs. For a Linux GPU machine:

1. Use a separate environment (not this lockfile's CPU sources). Install the project
   with `uv pip install -e . --no-deps`, then `uv pip install "torch==2.15.*"
   --index-url https://download.pytorch.org/whl/cu<version>` matching the driver, then
   `uv pip install "transformers==5.27.0" "safetensors==0.8.0" "tokenizers==0.23.3"
   pyyaml pydantic pyarrow numpy`.
2. Record the environment with `cqdp env --probe-gpu`.
3. `cqdp models fetch` (after the 7B download is approved), then
   `cqdp models validate --load --device cuda --dtype bfloat16` and
   `cqdp decoding validate --model-spec ... --device cuda --dtype bfloat16`.
4. Use an experiment config with `device: cuda`, `dtype: bfloat16`. Device, dtype and
   library versions are part of every cache key, so GPU generations never mix with CPU ones.

The backend synchronises CUDA around each timed generation, resets and records peak
allocated memory per generation, and performs the configured warm-up generations
before the first measured draw. No cloud credits, paid GPU jobs or paid inference APIs
have been used; any of them needs explicit approval.

## Reproducibility limits

Seeds make draws repeatable on the same hardware, software and precision. Results can
differ across CPU and GPU, CPU instruction sets, PyTorch or Transformers versions,
precision, quantisation, batch size and backend, because floating-point reductions and
sampling kernels differ. CQDP records all of these in the cache key and does not claim
bitwise reproducibility across environments. `torch.use_deterministic_algorithms(True,
warn_only=True)` is enabled; operations without a deterministic implementation warn
rather than fail, and the setting is recorded.
