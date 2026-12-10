# Reference corrections for the proposal and synopsis

Status: applied to the working research documentation on 2026-12-10 (decision R10a, item 8). The original proposal, synopsis and viva guide PDFs are **not changed**: they stay untracked and unpublished, with the checksums recorded in [`docs/source/README.md`](../source/README.md). This file is the authoritative correction record. When a reference from the proposal or synopsis is cited in a CQDP document, report or paper draft, the corrected form below is the one to use.

Basis: the R10 literature audit, [r10_literature_audit_2026-12-10.md](r10_literature_audit_2026-12-10.md), sections "Reference corrections in the proposal and synopsis" and "Reference list". The proposal's own reference numbers are written P1 to P18, as in the audit.

| # | Where | Problem | Correction | Audit label |
| --- | --- | --- | --- | --- |
| 1 | Proposal reference 4 (P4), TAMPO | Cited as if it adapted temperature during inference-time decoding. TAMPO (Dang, Lan, Wan, Zhao, Lu, "Temperature as a Meta-Policy", ICLR 2026, arXiv 2602.11779) adapts temperature for reinforcement-learning training rollouts. | Cite it only as evidence that a temperature can be learned, never as an inference-time decoding selector or a CQDP baseline. | Verified |
| 2 | Proposal dataset table and section 6.6 | The dataset table cites AuthenHallu as reference 12, but reference 12 is SelfCheck-Eval and AuthenHallu is reference 13. Section 6.6 cites reference 9, a reasoning-intervention paper, for AuthenHallu and TRIVIA+. | AuthenHallu is P13: Ren, Gruhlke, Lauscher, "Detecting Hallucinations in Authentic LLM-Human Interactions", LREC 2026, pp. 5981-5995. TRIVIA+ is P10: Chen et al., "Rethinking Evaluation for LLM Hallucination Detection", ACL 2026, pp. 14912-14931. Do not cite reference 9 for either. | Verified |
| 3 | Synopsis section 2.4 | In-text numbers are shifted by one against the synopsis's own reference list (for example FactSelfCheck is cited as 10 but listed as 11). | Cite by author and title, or renumber every in-text citation in section 2.4 against the list. Do not copy section 2.4 numbers into any new document. | Verified |
| 4 | Proposal reference 2 (P2), Learning Adaptive LLM Decoding | Must not be described as an ICML 2026 main-track paper. It appeared as a poster at the ICML 2026 AdaptFM workshop. | Cite the arXiv version: Su, Ye, Tenka, Yang, Kong, Ghai, "Learning Adaptive LLM Decoding", arXiv 2603.09065. The first author's given name differs between arXiv and the workshop page; confirm it before a paper draft. | Verified (name difference open) |
| 5 | Proposal reference 7 (P7), Inference-Time Conformal Reasoning (ITCR) | Cited as a preprint. | Wang, Shi, Yan, Zhang, "Inference-Time Conformal Reasoning with Valid Factuality Control", ICML 2026, PMLR 306:129832-129850. | Verified |
| 6 | Proposal reference 12 (P12), SelfCheck-Eval | Cited as Patterns 7, 101569. Only the arXiv preprint 2502.01812 was found. | Cite the arXiv preprint (Muhammed et al., arXiv 2502.01812) until the journal record is confirmed on the publisher's page. | Venue Unverified |

## Still to confirm before a paper draft

These are not corrections yet; they are gaps the audit recorded.

- The page numbers the proposal gives for P11 and P14 to P17 were not checked.
- The first author's given name for P2 (item 4 above).
- The SelfCheck-Eval journal record (item 6 above).

## Claim wording that goes with these corrections

Decision R10a also narrows the claim. Any document that cites these references uses the wording recorded in the [decision log](../decisions/README.md) (R10a, item 1) and avoids "first", "novel interaction study" and "not directly established" unless qualified by "to our knowledge, as of the audit date".
