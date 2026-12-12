# ADR 0006: Phase 3 frozen LLM inference and decoding engine

- Status: Engineering conditionally approved by the project owner and merged into `main` on 2026-12-12 (merge commit `d02e669`, pull request 4). Real CPU smoke test executed (see harness/PROGRESS.md). Scientific use of the engine starts in Phase 4.
- Date: 2026-12-12
- Scope: Phase 3 as authorised by the project owner on 2026-12-12 (decisions E1 to E14 in the [decision log](README.md)). No evaluation, surrogate or controller. Phase 4 is not started.

## Context

Phase 3 must load frozen open-weight models, render consistent prompts, run the approved
decoding actions reproducibly, measure cost, run multi-sample consistency actions, store
raw generations, resume interrupted runs, prevent invalid configurations and leakage, and
expose interfaces for the Phase 4.5 dashboard. The development machine has 4 CPU cores,
15 GiB RAM and no GPU.

## Decisions

1. **Backend**: Hugging Face Transformers 5.27.0 on PyTorch 2.15.0+cpu, through a new
   `inference` extra that adds no package beyond those already locked for embeddings.
   No vLLM, no quantisation library, no serving or agent framework.
2. **Models**: Qwen2.5-0.5B-Instruct pinned at `7ae55760` and fetched (approved);
   Qwen2.5-7B-Instruct (`a09a3545`) and Mistral-7B-Instruct-v0.3 (`c170c708`) pinned with
   all checksums but `download_approved: false`, so `models fetch` refuses them.
3. **Explicit decoding**: every action is a complete parameter set; checkpoint generation
   defaults are replaced by a neutral configuration; the effective processors are checked
   against the intent for every base action before its first generation and recorded.
4. **Prompt**: one user turn (`instruction + blank line + question`) through the native
   chat template; no system message is added by CQDP (Qwen's template adds its own default
   system text; recorded via the chat-template and prompt hashes). Context overflow fails;
   nothing is truncated.
5. **Seeds**: per draw, from the global seed, a seed namespace, model, query, action,
   action version, replicate and sample; set immediately before each batch-1 generation.
6. **Consistency**: `normalized_exact_strict_majority_v1` over A06 samples with a strict
   majority of the requested samples; abstention otherwise; failed samples are never
   replaced; consistency draws are independent of stand-alone A06 draws.
7. **Records and cache**: typed, versioned records; cache key = hash of every
   generation-affecting setting; one atomically written, checksummed file per
   generation; run artifacts immutable and content-hashed; cache hits never count as
   inference cost.
8. **Resumption**: state per run (plan hash, failures, sessions, verification);
   controlled partial runs (`--max-executions`), Ctrl+C handling (exit 130), explicit
   failure retry, finalisation only when complete (or explicitly with failures).
9. **Isolation**: queries come only from the verified training partition through the
   Phase 1 loader; experiments accept only `partition: train` and `query_source: original`;
   O19 items are excluded from selection; records have no reference, category or label
   fields; variants are not supported in Phase 3 runs and, when needed, must come from
   the governed loader (`cqdp.phase2.usable`).
10. **Mock backend** only for tests, separated by backend identity, cache namespace and
    the `synthetic` flag, and not reachable from the CLI.
11. **Measurement**: model load, warm-up, prompt rendering, tokenisation, generation
    latency, output tokens per second, resident and peak resident memory, peak GPU memory
    (CUDA only, with synchronisation), aggregation time and full deployment cost per action.
    No FLOPs and no prefill/decode split (not measured reliably by this backend).
12. **CI**: routine jobs never download a generative checkpoint; real-backend mechanics
    are tested on a tiny randomly initialised Qwen2 model built in memory; a manual
    `llm-smoke` job fetches the 0.5B model and runs the `llm` tests.

## Consequences

- The engine is ready for Phase 4 pilots on training questions and for the Phase 4.5
  playground. Research conclusions need the 7B models on approved GPU hardware.
- CPU throughput of the 0.5B model (about 10 output tokens per second here) makes large
  CPU sweeps impractical; Phase 4 sweeps need GPU time or small samples.
- Exact-match agreement is conservative; Phase 4 or later may justify a semantic method.
