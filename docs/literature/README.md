# Literature

| File | What it is |
| --- | --- |
| [r10_literature_audit_2026-12-10.md](r10_literature_audit_2026-12-10.md) | The R10 literature and novelty audit of 2026-12-10, accepted by the project owner as an initial literature review. Prior art by area, prior-art matrix, operator and feature traceability, novelty risks N1 to N10, recommendations, a reference list with verification labels, and the search log for the re-runs. |
| [reference_corrections.md](reference_corrections.md) | The six reference corrections for the proposal and synopsis, applied to the working documentation. The original PDFs are not changed. |

## Status (decision R10a)

- The initial R10 audit is **complete**. Publication novelty is **not established** and is not claimed.
- The audit is re-run, starting from its search log, **before the confirmatory protocol is frozen** and **again before paper submission**. The independent review should also check the three high-severity overlaps (N1 to N3) against full texts, because several were read from abstracts or partial HTML.
- The audit read the private proposal, synopsis and viva guide only to extract the claims being audited and quotes none of them. Those PDFs stay untracked ([`docs/source/README.md`](../source/README.md)).

## Where the audit is applied

- Every Phase 2 operator carries `literature_basis`, `cqdp_difference` and `construct_validity` in its specification (`src/cqdp/interventions/`, rendered in [`docs/interventions/operators.md`](../interventions/operators.md)).
- Every feature group carries its precedents and a measurement note (`GROUP_LITERATURE` in `src/cqdp/features/registry.py`, rendered in [`docs/features/feature_registry.md`](../features/feature_registry.md)). Both are part of the hashed specifications, so changing them changes the artifact IDs.
- CQDP features share construct names with Watson et al. and QueryBandits but are measured differently, by deterministic rules rather than LLM tagging. Effect directions reported in those papers are **not** CQDP hypotheses.
- Research decisions taken from the audit are recorded as R10a in the [decision log](../decisions/README.md).
