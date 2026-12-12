# CQDP Research Studio on Windows: beginner setup guide

This guide takes a Windows 10 or 11 laptop (16 GB RAM is plenty, no GPU needed) with
nothing installed to a running Studio. Every command is typed into **Windows
PowerShell** (Start menu, type `PowerShell`, open "Windows PowerShell"). No paid service,
GPU or administrator-only step is needed except installing the three tools in step 1.

The simplest start, once set up:

```powershell
cd C:\cqdp\MajorProject
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1
```

It checks everything, starts the Studio and opens it in your browser at
<http://127.0.0.1:8000>. Press **Ctrl+C** in that window to stop it.

> **What was verified where.** The startup script runs on Windows PowerShell 5.1 in CI
> (`studio-windows` job: install, restore, error reporting, port conflict, recorded-mode
> start and clean shutdown, from a folder with spaces) on a synthetic placeholder
> archive. Restoring the real private archive, the 77/77 verification, browser opening
> and live generation on Windows were verified on Linux only; run the checklist at the
> end of this guide once on the demonstration laptop.

## 1. Install the prerequisites (once)

You need Git, uv (installs Python 3.11 and the Python packages) and Node.js 22 LTS
(builds the web interface). With `winget` (built into Windows 10 2004+ and Windows 11):

```powershell
winget install --id Git.Git -e
winget install --id astral-sh.uv -e
winget install --id OpenJS.NodeJS.LTS -e
```

Without winget, use the installers: Git from <https://git-scm.com/download/win>, uv with
`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
(<https://docs.astral.sh/uv/>), Node.js 22 LTS from <https://nodejs.org/>.

**Close PowerShell and open a new window**, then check:

```powershell
git --version      # any recent version
uv --version       # 0.11 or newer
node --version     # v22.x (v20.19 is the minimum)
```

You do not need to install Python yourself: uv downloads Python 3.11 for this project.

## 2. Clone the repository

The repository is private: your GitHub account needs access, and Git opens a browser
window to sign in the first time. Use a short folder without special characters; spaces
work, but a short path avoids Windows path-length limits in Python packages.

```powershell
mkdir C:\cqdp
cd C:\cqdp
git clone https://github.com/samarthjoshi01/MajorProject.git
cd MajorProject
git checkout v0.4.5.1-demo               # the stable university demonstration checkpoint
```

`v0.4.5.1-demo` is the approved presentation release, merge commit
`504adbc731b07f636842815f62d194fe4282b66c`. If the tag is not there yet, use
`git checkout 504adbc731b07f636842815f62d194fe4282b66c`, which is the same code. Git
reports a "detached HEAD", which is expected. The earlier checkpoint `v0.4.5-demo`
(`5cda3dd`) is kept unchanged. Both use the same archive,
`cqdp_phase45_data_20261212_closure.tar.gz`: the research artifacts did not change.

## 3. Get the artifact backup (private)

Download `cqdp_phase45_data_20261212_closure.tar.gz` and `cqdp_phase45_data_20261212_closure.tar.gz.sha256`
from the project's private files (folder `CQDP/phase45/`) into your `Downloads` folder.
The archive holds the Phase 1-4 research artifacts (benchmark questions, generated
answers, evaluations). It is private: never commit it, upload it or share it publicly.

## 4-6. Install, restore and start (one command)

The first run installs the locked Python and frontend dependencies (several minutes and
about 2-3 GB of packages, including CPU-only PyTorch), checks the archive's SHA-256,
extracts it to `%USERPROFILE%\cqdp\cqdp-data`, downloads the pinned analysis resources
(spaCy model and MiniLM encoder, about 100 MB, checksum-verified), verifies all
artifacts, builds the interface and starts the Studio:

```powershell
cd C:\cqdp\MajorProject
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -RestoreArchive "$HOME\Downloads\cqdp_phase45_data_20261212_closure.tar.gz"
```

Expected output, in order: the tool versions and `port 8000 is free`, `SHA-256 OK`,
`restored to ...`, the installs, `resources verified` (or the download), then

```
PASS dataset: 19/19 ...
PASS resources: 5/5 ...
PASS runs: 22/22 ...
PASS cache: 1/1 ...
PASS evaluations: 30/30 ...
77/77 checks passed
```

then a warning that the model checkpoint is not installed (live inference off), the
frontend build, `recorded experiment mode: available`, and the browser opens.

`-RestoreArchive` is only for the first run; it refuses to overwrite an existing data
root. To restore elsewhere add `-DataRoot "D:\some folder\cqdp-data"` (and pass the same
`-DataRoot` on later runs, or set the `CQDP_DATA_ROOT` environment variable).

## 7. Recorded experiment mode (no model needed)

Recorded mode reads the finalised Phase 3 runs and Phase 4 evaluations: Overview,
Experiments, Run Explorer, recorded Decoding Comparison, Query Analyzer and Methodology
all work without the language model. To guarantee the model is never loaded:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -NoLive
```

## 8. Live inference (optional, about 1 GB once)

Live mode generates new answers on the laptop's CPU with the approved engineering model
Qwen2.5-0.5B-Instruct (pinned revision, size and SHA-256 verified). Download it once:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -FetchModel
```

The output then says `checkpoint verified; it loads on the first live request`. The
first live request loads the model (expect several seconds); each answer then takes a
few seconds on a typical laptop CPU. Live outputs are labelled as demonstrations, are
stored only under `cqdp-data\studio\`, and are never evaluated or mixed with the
research runs. The 7B research models are not used and must not be downloaded.

## 9. Everyday use

```powershell
cd C:\cqdp\MajorProject
powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -SkipInstall
```

`-SkipInstall` skips the dependency installation (faster restarts). Other options:
`-Port 8010` (another port), `-NoBrowser`, `-SkipVerify` (start even if verification
fails; the pages then say what is missing). Full help:
`Get-Help .\scripts\studio.ps1 -Detailed`.

## 10. Shut down

Press **Ctrl+C** in the PowerShell window. The script stops the server and its child
processes, waits until the port is released and prints `Studio stopped.` Closing the
window also stops it. Nothing keeps running in the background.

## Troubleshooting

| Message | What to do |
| --- | --- |
| `uv is not installed or not on PATH` (or node, npm) | Install it (step 1), then open a **new** PowerShell window. |
| `running scripts is disabled on this system` | Start the script exactly as shown, with `powershell -ExecutionPolicy Bypass -File ...`. |
| `port 8000 is already in use by another program` | Close that program or add `-Port 8010`. |
| `the Studio is already running on http://127.0.0.1:8000` | Open that address, or press Ctrl+C in the other window first. |
| `data root ... not found` | Run once with `-RestoreArchive` (step 4-6), or pass `-DataRoot`. |
| `SHA-256 mismatch` | The download is incomplete or damaged: download the archive again. |
| `already exists and is not empty; it is never overwritten` | The backup is already restored: drop `-RestoreArchive`. To restore fresh, rename the old folder first. |
| `artifact verification failed` | Read the `FAIL` lines. Usually a wrong `-DataRoot`, or resources that could not be downloaded (check the internet connection and rerun). |
| `resource download failed` | Internet access to huggingface.co and github.com is needed once; retry on another network. |
| `live inference is off` | Expected without the model. Run once with `-FetchModel` to enable it. |
| `uv sync failed` / `npm ci failed` | Check the internet connection and rerun. Behind a university proxy, set `HTTPS_PROXY` first. |
| The header shows "Artifacts unavailable" or a page says the recorded artifacts are unavailable | The server started with `-SkipVerify` on an incomplete data root; restore the archive. |
| Browser did not open | Open <http://127.0.0.1:8000> yourself. |

The server log of a `-SmokeTest` run is in `%TEMP%\cqdp-studio\`.

## Local verification checklist (run once on the demonstration laptop)

CI cannot open a browser on Windows or use the private archive, so check these by hand
and note the results in `harness/PROGRESS.md`:

1. [ ] Step 1 versions printed (`git`, `uv`, `node` v22).
2. [ ] First run with `-RestoreArchive`: `SHA-256 OK`, `restored to`, `77/77 checks passed`.
3. [ ] Browser opens at <http://127.0.0.1:8000>; the Overview shows 17 evaluated questions,
       782 generation records and pilot progress 789 / 1,380 (paused).
4. [ ] All seven pages open from the sidebar without an error message; dark mode toggles.
5. [ ] Decoding Comparison, mode "Original vs transformed": a training question with MP01
       shows the difference, changed features and "Not human-validated yet".
6. [ ] Ctrl+C prints `Studio stopped.`; <http://127.0.0.1:8000> no longer answers.
7. [ ] Second start with `-SkipInstall -NoLive` starts in under a minute.
8. [ ] A second window with the same command reports "already running".
9. [ ] Optional: `-FetchModel`, then one Playground answer with A01 shows "Live" and
       "Not evaluated".
10. [ ] Optional smoke test: `powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -SkipInstall -SmokeTest`
        ends with `PASS smoke test`.
