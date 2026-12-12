# CQDP: Controlled Query-Conditioned Decoding Policies

CQDP is a final-year research project on hallucination-resistant text generation with large language models. It studies how the linguistic form of a question interacts with the decoding strategy of a frozen language model, and what each strategy costs. This repository holds the reproducible research pipeline and the **CQDP Research Studio**, a local web application for exploring it.

> **Research preview (0.45.0).** The engineering of the pipeline and the Studio is complete. All recorded results are preliminary and exploratory: factuality and hallucination evaluation is pending, and no result shows that any decoding strategy is more truthful. See [Validation scope](#validation-scope).

## Problem statement

Language models answer some questions with confident but false statements. Decoding settings such as temperature, nucleus sampling or multi-sample voting change both the reliability and the compute cost of an answer, but they are usually fixed for all questions. It is not well understood whether properties of the question itself, such as syntactic complexity, rare vocabulary, ambiguous references or missing time constraints, change which decoding strategy is a good trade-off.

## Objective

1. Measure how controlled, single-factor changes to the form of a question interact with a fixed grid of decoding strategies on a frozen model, using audited interventions and clustered uncertainty.
2. Later, test whether a lightweight, constrained selector can use interpretable query features to choose a cheaper strategy that still meets a reliability target on unseen questions, against strong fixed and embedding-based baselines.

The second objective depends on the first. Negative and null results are valid outcomes, and publication novelty is not claimed ([literature audit](docs/literature/README.md)).

## Implemented capabilities

| Capability | What is implemented |
| --- | --- |
| Linguistic query analysis | Dependency parse, cue highlighting and named entities for any question, computed locally with a pinned spaCy model |
| Query features | 38 interpretable features in 10 categories (length, syntax, lexical, negation, entities, reference, time, intent, grounding, underspecification); 15 are marked as heuristic proxies |
| Query embeddings | 384-dimensional frozen MiniLM sentence embeddings |
| Controlled interventions | 6 rule-based operators: 4 intended to preserve meaning and 2 that deliberately alter it, with automated checks, governance roles and a quarantine; the human audit is pending |
| Decoding strategies | 10 strategies: Greedy; Temperature 0.2, 0.5 and 1.0; Top-P 0.90 and 0.95; Min-P 0.05 and 0.10; three- and five-sample consistency; plus 2 experimental semantic-agreement aggregation variants |
| Multi-sample generation | Seeded multi-sample generation with strict-majority exact-match voting and abstention |
| Preliminary automatic metrics | Answer coverage, abstention, truncation, generation failure and a provisional reference-agreement label, with 95% leakage-group cluster-bootstrap intervals |
| Computational measurement | Latency, input and output tokens, throughput and multi-sample overhead for every strategy |
| Reproducible infrastructure | Versioned and hashed configurations, pinned models and resources, content-addressed caching, resumable runs, 77 artifact integrity checks |
| Interactive environment | The Research Studio: Playground, Query Analyzer, Decoding Comparison, Experiments, Run Explorer and Methodology |

The counts are read from the versioned configurations and the feature registry; the Studio's Overview shows the same numbers from `GET /api/research/capabilities`.

## Architecture

```text
 TruthfulQA (training partition)
        │
        ├──► Controlled interventions (4 preserving · 2 altering) ──┐
        │                                                           ▼
        └──► Linguistic features (38) + MiniLM embedding ──► Strategy selection ──► Frozen LLM ──► Evaluation (provisional signals; factuality pending)
                                                              researcher-specified    10 strategies   Compute accounting (tokens, latency, samples)
                                                              (learned selector: planned, Phase 7)
```

- **Research pipeline** (`src/cqdp/`): dataset build and leakage-safe split, interventions and features, inference engine, evaluation and reports. Every stage writes immutable, content-addressed artifacts.
- **Studio backend** (`src/cqdp/api/`): a FastAPI service that reads the verified artifacts and runs the lightweight demonstration model on request. It never resumes experiments or writes research artifacts.
- **Studio frontend** (`frontend/`): a React application served by the backend.

Details: [Studio architecture](docs/dashboard/ARCHITECTURE.md), [API](docs/dashboard/API.md), [project specification](docs/research/PROJECT_SPEC.md).

## Tech stack

- **Pipeline:** Python 3.11, uv, Pydantic, spaCy, wordfreq, sentence-transformers, PyTorch (CPU) and Hugging Face Transformers.
- **Studio:** FastAPI and Uvicorn; React 19, TypeScript, Vite, Tailwind CSS, TanStack Query and Recharts.
- **Models:** Qwen2.5-0.5B-Instruct as the lightweight demonstration model (CPU, float32). Research-scale 7B models are configured but not downloaded or run yet.
- **Quality:** pytest, Ruff, mypy, Vitest, Playwright with axe accessibility checks, and GitHub Actions on Ubuntu and Windows.

## Screenshots

Taken from the Studio with custom, non-benchmark questions. Benchmark question text is never shown in the repository.

| | |
| --- | --- |
| ![Overview, light theme](docs/screenshots/overview-light.png) | ![Overview, dark theme](docs/screenshots/overview-dark.png) |
| Overview: capabilities, main metrics and guided demonstration | Dark theme |
| ![Query Analyzer](docs/screenshots/query-analyzer.png) | ![Original versus transformed question](docs/screenshots/original-vs-transformed.png) |
| Query Analyzer: summary and all 38 features | Decoding Comparison: original versus transformed question |
| ![Playground](docs/screenshots/playground.png) | ![Experiments](docs/screenshots/experiments-laptop.png) |
| Playground: one strategy, with the response source labelled | Experiments on a 1366 px laptop |
| ![Methodology](docs/screenshots/methodology.png) | ![Overview on a phone](docs/screenshots/overview-mobile.png) |
| Methodology: eight sections from objective to roadmap | Phone layout |

## Local setup

The Studio needs Python 3.11 with [uv](https://docs.astral.sh/uv/), Node.js 20.19 or newer, and the private data backup of the project (the data root is never stored in Git).

```bash
uv sync --locked --extra nlp --extra embeddings --extra inference --extra studio
uv run cqdp resources fetch     # pinned spaCy model and MiniLM encoder (about 105 MB)
uv run cqdp models fetch        # optional: the 0.5B demonstration model (1 GB) for live generation
scripts/studio.sh               # verify artifacts, build the frontend, serve http://127.0.0.1:8000
scripts/studio.sh --no-live     # recorded results only, no language model needed
```

On **Windows**, follow the [beginner Windows setup guide](docs/dashboard/WINDOWS_SETUP.md) and start with `powershell -ExecutionPolicy Bypass -File scripts\studio.ps1`. The [demo walkthrough](docs/dashboard/DEMO_WALKTHROUGH.md) gives a ten-minute presentation route, and the [pipeline reference](docs/PIPELINE.md) lists every command of the research pipeline and the checks (`ruff`, `mypy`, `pytest`).

## Validation scope

What the project has **not** established yet:

- **Factuality is not evaluated.** No factuality evaluator has been validated and no human annotation has been done, so truthfulness, informativeness and hallucination are shown as "Not evaluated", never as numbers.
- **Interventions are not human validated.** Meaning preservation is intended by design and checked automatically; the human semantic audit is the next step.
- **Results are preliminary.** The recorded pilot covers 17 training questions with a 0.5B model on a CPU. Intervals are wide, no significance test is implied, and nothing generalises to other models yet.
- **Agreement is not correctness.** Multi-sample agreement and the provisional reference-agreement label are consistency signals, not truth labels. The semantic-agreement variants are experimental.
- **No automatic strategy selection exists.** Every strategy is chosen by the researcher; the learned selector is planned for a later phase.

The full list, with the open items on reference ambiguity, experimental semantic agreement and factuality evaluator validation, is in the Studio's Methodology page and in [`docs/evaluation/`](docs/evaluation/README.md).

## Future direction

1. **Validation gate (next):** human audit of the interventions, adjudication of the leakage sheet, approval of a factuality evaluator and a confirmatory protocol.
2. **Phase 5:** statistical analysis of query × decoding interactions.
3. **Phase 6:** response-surface models of risk, quality and cost.
4. **Phase 7:** a learned, constrained decoding-strategy selector.
5. **Phases 8 and 9:** main experiments with research-scale models, ablations, generalisation, the final application and the paper.

Phase status and development history are in [`PLANS.md`](PLANS.md), [`harness/PROGRESS.md`](harness/PROGRESS.md) and the [decision log](docs/decisions/README.md).

## Team and responsibilities

| Member | Role and responsibilities |
| --- | --- |
| Rahul Mehta ([GitHub](https://github.com/rahulmehta7104)) | **Research & Technical Lead.** Research conceptualization and methodology; system architecture and technical decision-making; LLM decoding and hallucination mitigation research; AI-assisted implementation and development across project phases; experimental design and evaluation methodology; implementation reviews, quality assurance and scientific validation; end-to-end project planning and coordination. |

Other team members and their responsibilities will be added here once agreed by the team. Commit history records further contributions.

### AI assistance

The implementation was developed with AI coding assistants under the team's direction and review. Commits written with Anthropic Claude Code name it as author or co-author, and [`AGENTS.md`](AGENTS.md) holds the working rules for AI coding agents in this repository. Each phase was reviewed before it was merged; research decisions, scope and approvals belong to the team.
