# Source documents

The three original documents below are the primary sources of research intent (proposal and synopsis) and background (viva guide). They sit in this folder on the working machine but are **not tracked by Git** (`docs/source/*.pdf` is in `.gitignore`).

Reason: the remote configured for this project is a public GitHub repository, and the starter kit says not to distribute the university documents publicly without checking permissions. Once the repository is private, remove the `docs/source/*.pdf` line from `.gitignore` and commit them.

| File | Pages | SHA-256 |
| --- | --- | --- |
| `CQDP_Research_Proposal.pdf` | 8 | `023d9956c26df94808e8ff32546a5b6d0d2d24ac1a2938f5175587f32cd7de3f` |
| `CQDP_Major_Project_Synopsis.pdf` | 10 | `36f7dfbd2cc36616079d1d61008ab868940f497c754642f0ed8a7878104a6201` |
| `CQDP_Evaluator_Viva_Study_Guide.pdf` | 22 | `d32908900a3ec591bbf6181a29f4287e26973ea32099ba839980f59ce961685d` |

Check a local copy with `sha256sum docs/source/*.pdf` (Linux or macOS) or `Get-FileHash docs\source\*.pdf` (PowerShell).
