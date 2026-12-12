# CQDP — repository instructions for Codex

## Mission
Build a reproducible research pipeline for Controlled Query-Conditioned Decoding Policies for Hallucination-Resistant Large Language Model Generation. Study query × decoding interactions before claiming that a controller improves reliability. Keep the generator LLM frozen.

## Context and authority
Read `docs/research/PROJECT_SPEC.md` and the relevant section of `PLANS.md` for each task. The original research proposal and university synopsis in `docs/source/` are the source of research intent; the viva guide is explanatory, not a binding experimental protocol. `docs/research/EXPERIMENT_PROTOCOL.md` is a draft, not an approved preregistration. If instructions conflict or a scientific decision is unresolved, document it and request approval before implementing the affected experiment. Do not silently change hypotheses, metrics, datasets or evaluation budgets.

## Workflow
- Work only on the requested phase. Inspect existing files, plan changes, implement the smallest coherent slice, run appropriate tests and record evidence. Do not jump to later phases or build a UI before the research pipeline is validated.
- Update `harness/PROGRESS.md` with files changed, commands actually run, results, blockers, decisions and the next step. Distinguish completed work from proposed work.
- Do not launch paid jobs, large downloads or full GPU sweeps without explicit approval. Keep credentials out of source and logs. Do not publish or push without approval.
- Keep code modular, typed where useful, and testable; use small functions, explicit configs, informative errors and dependency locking. No hard-coded local absolute paths.

## Research integrity
- Never invent data, metrics, plots, citations, benchmark results or successful test runs. Label synthetic fixtures and demo values clearly.
- Split by base query family before generating variants or fitting models; keep held-out test families and external datasets out of tuning/calibration. Check duplicates across splits.
- Validate semantic preservation; answer match alone is insufficient. Record transformation IDs, rejected variants and audit status. Treat genuine answerability changes as a separate experiment.
- Keep the same frozen model revision, prompt template, generation limits, precision and hardware/runtime conditions for matched comparisons where possible. Record seeds and actual settings. Greedy uses sampling disabled, not temperature=0 sampling. For stochastic sweeps record repetitions.
- Log exact model/dataset revisions, evaluator version, prompt, decoding config, generated answer, token counts, latency and outcome labels. Distinguish incorrect answers, unsupported claims, and abstentions.
- Do not equate low temperature, model confidence or agreement with factual truth. Do not imply a predicted risk threshold guarantees individual factuality. Evaluate calibration and realized risk at the aggregate level.
- Compare strong fixed and feasible adaptive baselines at matched budgets, including controller/verification overhead. Report negative results, uncertainty, coverage, and quality.

## Verification
Use CPU-friendly mocked/unit tests and a small real-generation smoke test when resources allow. A phase is complete only when its acceptance criteria are satisfied or unresolved blockers are explicitly recorded. Never claim GPU or live model tests ran if only mocks ran.

## Attribution
- Commits record their real authors. Keep existing author and co-author credits; never rewrite history, amend published commits, force-push or change the Git identity to alter attribution. Keep using the existing connected GitHub account.
- From Phase 4.5 onwards, add `Co-authored-by: Rahul Mehta <206420210+rahulmehta7104@users.noreply.github.com>` to commits that Rahul Mehta genuinely contributed to, alongside any other co-author trailers. Rahul directs the research methodology, architecture, technical decisions, implementation requirements, AI-assisted development and phase reviews; substantive design, implementation direction, problem-solving and technical review are genuine contributions, and typing the code is not required.
- Do not add the trailer to unrelated autonomous maintenance or dependency updates he did not contribute to, and never create artificial contributions.
- The trailer needs the angle brackets around the e-mail address for GitHub to link the account. Commits pushed before this policy (`bd885cd`, `500a404`, `9d9153b`, `b927ae8` on `phase-45-research-studio`) stay as they are.
- Merge pull requests with regular merge commits (not squash or rebase) so that trailers survive on `main`.
- Team roles in the README are added only with the team's agreement and in the member's own wording.
