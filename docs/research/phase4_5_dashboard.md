# Phase 4.5 milestone: Research Demonstration Dashboard (Streamlit)

Status: approved milestone (roadmap of 2026-12-12). **Superseded in its technology choice**:
on 2026-12-12 the project owner specified a React frontend and FastAPI backend instead of
Streamlit; that implementation is the [CQDP Research Studio](../dashboard/README.md)
([ADR 0008](../decisions/0008-phase45-research-studio.md)). The purpose, views and rules
below still apply.

## Purpose

A local, read-mostly demonstration of the research pipeline for the project team,
mentor and viva: real model outputs, real measurements and real Phase 4 evaluation
results, each labelled with its status. It is not a product and not an evaluation tool.

## Views and their data sources

| View | Shows | Source (already available unless noted) |
| --- | --- | --- |
| Inference playground | User question, model, action (A01-A10) and its parameters, every sample, tokens, latency, agreement | `cqdp.inference.engine.InferenceEngine.answer()` with a loaded backend |
| Linguistic query analysis | The 38 Phase 2 features (syntactic complexity, lexical rarity, negation, entities, referential and temporal proxies) for the entered question | Phase 2 feature extractor (`nlp` extra, pinned spaCy model) |
| Controlled intervention demo | Original and transformed query, operator, feature changes, automated status, human-validation status | Phase 2 operators and the governed loader `cqdp.phase2.usable` (quarantine and roles enforced); human status "pending" until the gate |
| Decoding comparison | Side-by-side outputs, greedy versus sampled, core versus extended, cost | `InferenceEngine` per action, or a finalised Phase 3/4 run (`generations.jsonl`, `outcomes.jsonl`) |
| Benchmark results | Correctness, hallucination, informativeness and abstention per action; run summaries | Phase 4 evaluation artifacts via `cqdp.evaluation.api` (available; correctness, hallucination and informativeness are *pending*; only provisional reference agreement, abstention and coverage exist) |
| Research transparency | Model and resource revisions, configurations, dataset partitions, exploratory versus validated status, limitations | Run manifests, model specs, decision log |

## Rules

- Never fabricate risk scores, factuality labels, hallucination rates or results; show
  "not available" instead.
- An arbitrary user question gets no correctness label unless a valid evaluation
  mechanism exists for it (it does not in Phase 3 or for open questions).
- State clearly that automatic CQDP decoding selection becomes available in Phase 7. No
  simulated controller presented as the trained CQDP policy.
- Unaudited variants are labelled "pending human validation"; quarantined variants are
  never shown as usable.
- Calibration and final-test items are never displayed or run.
- Reuse the Phase 3 engine; no generation code is duplicated in the dashboard.
