# Draft experiment protocol — NOT frozen or preregistered

## Pilot (suggested, adjustable)
CPU tests with synthetic fixtures, then a real smoke run on 10–20 factual questions. A small open-weight instruct model (roughly 0.5–3B if compatible with available hardware) is suitable for engineering validation only. Suggested next pilot: 50–100 base families, original plus 1–2 audited variants, greedy and 3 sampled temperatures; 2–3 seeds per sampled action if budget allows. Estimate throughput/cost before scaling. The proposal targets at least two 7B–14B model families for the main study; exact checkpoints and precision are pending hardware and literature review. No pilot sample size implies statistical power.

## Data integrity
Freeze and version model-independent query families and split assignments. Fit/train, tune and calibrate only on designated development partitions; hold out final test families and external test datasets. Group variants by family for resampling. Record dataset revision/license, source record ID, variant ID, transformation type, reference answers, validation status and audit decisions. Do not give reference answers to the generator unless a separate grounded task explicitly requires context. Ambiguity or grounding changes can change meaning; reject invalid variants or place them in a distinct analysis.

## Generation and labels
Fix prompt format, max new tokens, stopping rules, model revision, precision and runtime. Greedy: do_sample=false. Sampling: do_sample=true, explicit temperature and truncation configuration, repeated seeds. Compare action effects under controlled settings. Record run ID, config hash, family/variant ID, model revision, seed, answer, input/output tokens, wall latency and failure status; log evaluation rubric/version and raw labels separately. Distinguish factual error, unsupported detail, correct answer, refusal and unanswerable cases; missing outputs are not successes. Exact match alone is not hallucination scoring. Start with reference-based checks and human-reviewed labels; any judge model needs a rubric and agreement audit.

## Scientific analysis and policy
Predefine interaction analysis, effect size, uncertainty and multiple-comparison handling before confirmatory runs. Use paired/family-clustered inference. Compare against the best fixed action selected on development data, query-agnostic, random and embedding-only selectors; feasible adaptive baselines from prior art should be independently verified. Fit separate risk/quality/cost predictors, calibrate risk without test leakage, and use finite constrained selection. Report predicted feasibility, realized group risk with intervals, coverage, usefulness, regret (define loss and oracle protocol), and compute including controller overhead. Treat oracle as diagnostic upper bound, not deployable baseline. Record cost measurement conditions and abstention utility.

## Decisions to approve before main experiments
- Hardware/GPU budget, model checkpoints/revisions and dataset licenses.
- Final action grid, seeds, family split protocol, sample size and power/precision goal.
- Annotation rubric, audit sampling and handling of semantic drift or unanswerable cases.
- Quality/cost definitions, thresholds, fallback behavior, baseline availability and statistical test plan.
- Updated literature audit and final hypotheses, including reconciliation of H4.
