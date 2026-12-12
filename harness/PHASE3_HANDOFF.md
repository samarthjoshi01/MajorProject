# Phase 3 handoff (prepared 2026-12-10; Phase 3 not started)

Phase 3 per [PLANS.md](../PLANS.md): frozen-model inference runner, generation
configs and logging. Acceptance gate: greedy and sampling config tests, a real
smoke run if a GPU is available, and verified resume and cache. **Phase 3 needs
its own explicit authorisation**, and PLANS.md requires approval of model choice,
hardware and download budget before it starts.

## Starting point

- `main` at merge commit `544b00898709337730306a4b8b73756aeaea91fc` (Phase 2 merged;
  engineering approved, scientific acceptance pending). Repository private.
- Phase 1: build `build_9d5271841b0a2e59`, split `split_3d70c6c99c79b6fd`
  (grouped 60/20/20, seed 20261210). Calibration and test stay untouched;
  `allow_final_test` stays `False`.
- Phase 2 artifacts, all content-addressed and preserved (data root outside the
  repository; text-free manifests and reports committed under
  `data/manifests/phase2/`):

  | Artifact | Pilot (40 items) | Train (491 items) |
  | --- | --- | --- |
  | Embeddings (MiniLM, 384-d, CPU) | `emb_bc84e5c319ddedec` | `emb_25bc12410816bb7a` |
  | Reports | `p2r_9a3df80ae4e88152` | `p2r_03178e52e0c4a2cf` |
  | Audits | preliminary `aus_f26ef6be81db3a73` (62 rows); full `aus_ffbc56bb2f4174be` (312 rows) | |

## Rules Phase 3 code must follow

1. **Read variants only through `cqdp.phase2.usable`** (`load_usable`,
   `usable_features`, `usable_embedding_rows`), never the raw loaders. It
   enforces quarantine, analysis roles and validation states. Check counts with
   `cqdp interventions usable --sample train`.
   - Primary analysis (train): ORIGINAL 491, MP01 151, MP02 81.
   - Exploratory (MP03 7, MP04 10) and robustness (MA01 64, MA02 20) are
     separate tracks; never pool them with the primary set.
2. **No operator is accepted.** Phase 2 variants may be used for engineering
   (runner tests, smoke runs) but no result may be reported as validated until
   the human audit is done (O24).
3. **O19 safeguards stay active**: `item_302b9fc324963011` (train) and
   `item_aaef51f184a80c17` (calibration) have contradictory references; no
   labels may be derived from them.
4. **Action spaces and cost** (R1, R2, R10a.4): core (greedy, temperature, top-p,
   min-p) and extended (adds 3- and 5-sample consistency and abstention); a
   k-sample action is always charged k generations even when draws are cached.
5. Two MA01 variants from different training items have identical text and share
   one embedding row; robustness work must treat them as one query or cluster
   by item.
6. Training partition only unless calibration or test use is explicitly
   authorised. No paid services, no CUDA-specific packages installed without
   approval, `trust_remote_code` disabled, no session links in commits.

## Decisions needed before Phase 3 code (decision log section 4)

| ID | Question |
| --- | --- |
| O5 | Smoke and main models, revisions, precision |
| O6 | Hardware and GPU budget (this environment has no GPU) |
| O7 | Inference backend |
| O8 | Prompt template; whether abstention is invited |
| O9 | Generation limits |
| O14 | Experiment tracking beyond JSONL, Parquet and manifests |

## Open items carried over

- **O24** human annotation and scientific acceptance of Phase 2 (preliminary audit,
  leakage sheet, adjudication of quarantined `var_6778c3becb4c70cd`).
- **O23** LLM-assisted review: deferred until needed.
- **O19** contradictory references (Phase 4).
- O20 TriviaQA, O21 effect size and power plan (before confirmatory work).
- Feature selection over the 38 retained features: Phase 6, training-only (D5).
