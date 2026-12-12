# Resume after the university evaluation

Development is **frozen** from 2026-12-12 until after the university evaluation and the
owner's explicit authorisation. This note says where everything stands so work can
resume without guesswork. It authorises nothing and does not mark any scientific
validation as complete.

## Checkpoint

| Item | Value |
| --- | --- |
| Approved `main` commit | `504adbc731b07f636842815f62d194fe4282b66c` (merge of PR #10, regular merge commit) |
| Demonstration tag | `v0.4.5.1-demo` on that commit (stable university demonstration checkpoint) |
| Earlier tag | `v0.4.5-demo` on `5cda3dd` (Phase 4.5 merge), kept unchanged |
| Application version | 0.45.0, research preview |
| Artifact verification | `cqdp studio verify`: 77/77 |

## Completed engineering milestones

Phase 0 foundation; Phase 1 dataset engineering; Phase 2 controlled query interventions
and linguistic features (engineering; human audit pending); Phase 3 frozen LLM inference
and decoding engine; Phase 4 evaluation pipeline and preliminary pilot (paused); Phase
4.5 CQDP Research Studio; the final presentation refinement (PR #10). Details per phase
are in [PROGRESS.md](PROGRESS.md) and [../docs/decisions/](../docs/decisions/).

## Artifacts (private, never in Git)

| Artifact | Location | SHA-256 |
| --- | --- | --- |
| Data-root backup `cqdp_phase45_data_20261212_closure.tar.gz` (4,089,215 bytes) | project files, `CQDP/phase45/` | `c393b8926a44e3a62615ad25ef7ed95b0a47a80d4ad0f5f0864a25278baf36f9` |
| Phase 4.5 visual review screenshots (some show benchmark content) | project files, `CQDP/phase45/review/` | n/a |
| Presentation screenshots (before/after, 7 sizes) | project files, `CQDP/presentation/` | n/a |

The archive is compatible with `v0.4.5.1-demo`. Compared file by file with the current
data root, every research artifact is identical. The only differences are the refreshed
verification snapshot (timestamps only) and additional demonstration-cache and live-run
records from the presentation work, which are demonstration outputs, not research
artifacts. Model weights are not in the archive; their manifests are, and
`cqdp models fetch` / `scripts\studio.ps1 -FetchModel` recreate them.

Key IDs: completed pilot set `run_856e862e4fe29f3f` (evaluation `eva_1c5681afa642f791`,
17 questions); regenerated smoke run `run_ad14125cc708b04f` (`eva_587e3048c70980f8`);
paused pilot `run_eca914e8a7535f67.partial` (789/1,380); quarantined variant
`var_6778c3becb4c70cd`.

## Pending research work (none started)

Each item needs the owner's authorisation. Details, existing inputs and what is missing
are in [HUMAN_VALIDATION_HANDOFF.md](HUMAN_VALIDATION_HANDOFF.md).

1. **Phase 2 human annotation:** two reviewers on the preliminary audit
   (`aus_f26ef6be81db3a73`, 62 rows), adjudication, import; decision on the full package
   (`aus_ffbc56bb2f4174be`, 312 rows). No intervention operator is validated until then.
2. **Reference ambiguity (O19) and leakage adjudication:** decide each conflicting
   reference item; adjudicate the leakage sheet; decide the quarantine of
   `var_6778c3becb4c70cd`.
3. **Experimental semantic-agreement validation (O25):** validate or replace the
   threshold (τ 0.85) before semantic agreement is used for anything but display.
4. **Factuality evaluator approval (O26):** an approved judge with a validation protocol
   against human labels, or a human factuality annotation plan. Until then truthfulness,
   factual correctness and hallucination remain unmeasured.
5. **Remaining pilot experiments:** resume `run_eca914e8a7535f67` only after items 1-4
   settle what is measured.
6. **Statistical power analysis** for the confirmatory contrasts (pilot used only for
   variance estimates).
7. **GPU and larger-model planning:** budget, hardware and matched precision for the
   pinned 7B candidates; nothing downloaded or purchased yet.
8. **Confirmatory experimental protocol:** freeze and preregister
   `docs/research/EXPERIMENT_PROTOCOL.md` (currently a draft).
9. **Phases 5-9:** not started.

## Limitations that still hold

All recorded results are preliminary and exploratory: one 0.5B demonstration model on
CPU, 17 training questions, rule-based provisional labels, no validated factuality
evaluator, no significance claims, and no evidence that CQDP outperforms any baseline.
Strategy selection is researcher-specified; no learned selector exists.

## Open housekeeping for the owner

- Create the tag `v0.4.5.1-demo` if it is not on GitHub yet (the session's proxy
  refuses tag pushes):
  `git fetch origin && git tag -a v0.4.5.1-demo 504adbc731b07f636842815f62d194fe4282b66c -m "CQDP v0.4.5.1 stable university demonstration checkpoint" && git push origin v0.4.5.1-demo`.
- Twelve historical commit messages contain private Claude session links. History was
  deliberately not rewritten. Revoke sharing for those sessions in Claude if they were
  shared, and make the repository private after the evaluation as planned.

## How to resume

Read `AGENTS.md`, `PLANS.md`, this note, `HUMAN_VALIDATION_HANDOFF.md` and the latest
`PROGRESS.md` entry; restore the archive; run `cqdp studio verify` (expect 77/77); then
start only the item the owner authorises.
