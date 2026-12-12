<#
.SYNOPSIS
  CQDP Research Studio on Windows: check prerequisites, optionally restore the
  artifact backup, install locked dependencies, verify the restored artifacts, build
  the frontend, start the local server and open the browser.

.DESCRIPTION
  The simplest start, from the repository folder:

    powershell -ExecutionPolicy Bypass -File scripts\studio.ps1

  Recorded experiment mode never needs the language model. Live inference is used
  only when the verified Qwen2.5-0.5B-Instruct checkpoint is present; otherwise the
  script says so and starts in recorded mode. Press Ctrl+C to stop; the server and
  its child processes are stopped and the port is released.

  Exit codes: 0 success, 1 a check or step failed (the message says which and what
  to do), 2 invalid arguments.

.PARAMETER Port
  Port of the local server (default 8000). Bound to 127.0.0.1 only.
.PARAMETER DataRoot
  The restored data root (default: $env:CQDP_DATA_ROOT, else %USERPROFILE%\cqdp\cqdp-data).
.PARAMETER RestoreArchive
  Path of cqdp_phase45_data_*.tar.gz. Its .sha256 file is checked when present, and the
  archive is extracted to DataRoot. An existing data root is never overwritten.
.PARAMETER NoLive
  Recorded experiment mode only: never load the language model.
.PARAMETER Dev
  Also start the Vite dev server on port 5173 (frontend development).
.PARAMETER SkipInstall
  Do not run uv sync / npm ci (use the environment installed by an earlier run).
.PARAMETER SkipVerify
  Start even when artifact verification fails; pages then say what is missing.
.PARAMETER NoBrowser
  Do not open the browser.
.PARAMETER FetchModel
  Download the approved Qwen2.5-0.5B-Instruct checkpoint (about 1 GB, size and SHA-256
  verified) if it is missing, so that live inference is available.
.PARAMETER SmokeTest
  Start the server, check that it answers, stop it, check the port is released, exit.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -RestoreArchive "C:\Users\me\Downloads\cqdp_phase45_data_20261212.tar.gz"
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -NoLive -Port 8010
#>
[CmdletBinding()]
param(
  [int]$Port = 8000,
  [string]$DataRoot = "",
  [string]$RestoreArchive = "",
  [switch]$NoLive,
  [switch]$Dev,
  [switch]$SkipInstall,
  [switch]$SkipVerify,
  [switch]$NoBrowser,
  [switch]$FetchModel,
  [switch]$SmokeTest
)
# "Continue", not "Stop": Windows PowerShell 5.1 turns any stderr line of a native
# command (uv, npm, tar) into an error record, which "Stop" would make fatal. Every
# native step checks $LASTEXITCODE instead, and cmdlets that must succeed use
# -ErrorAction Stop.
$ErrorActionPreference = "Continue"
Set-StrictMode -Version 2

$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
[Environment]::CurrentDirectory = $Root
$OnWindows = ($PSVersionTable.PSVersion.Major -lt 6) -or $IsWindows
$script:Server = $null
$script:DevServer = $null

function Step([string]$m) { Write-Host ""; Write-Host "== $m" }
function Info([string]$m) { Write-Host "   $m" }
function Warn([string]$m) { Write-Host "warning: $m" -ForegroundColor Yellow }
function Fail([string]$m) {
  Write-Host "error: $m" -ForegroundColor Red
  Stop-Studio
  exit 1
}

function Test-PortFree([int]$p) {
  # Something already accepting connections on the port means it is taken.
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $pending = $client.BeginConnect("127.0.0.1", $p, $null, $null)
    if ($pending.AsyncWaitHandle.WaitOne(500) -and $client.Connected) { return $false }
  } catch { } finally { $client.Close() }
  # And the port must be bindable on the loopback address.
  $listener = New-Object System.Net.Sockets.TcpListener ([System.Net.IPAddress]::Loopback), $p
  try { $listener.Start(); return $true } catch { return $false } finally { try { $listener.Stop() } catch { } }
}

function Get-Url([string]$path) {
  try {
    $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 -Uri "http://127.0.0.1:$Port$path"
    return @{ Status = [int]$r.StatusCode; Body = [string]$r.Content }
  } catch {
    $resp = $null
    if ($_.Exception.PSObject.Properties["Response"]) { $resp = $_.Exception.Response }
    if ($resp) { return @{ Status = [int]$resp.StatusCode; Body = "" } }
    return @{ Status = 0; Body = "" }
  }
}

function Stop-Tree($proc) {
  if ($null -eq $proc) { return }
  try { if ($proc.HasExited) { return } } catch { return }
  if ($OnWindows) {
    # uv starts Python as a child process: stop the whole tree.
    & taskkill.exe /PID $proc.Id /T /F 2>&1 | Out-Null
  } else {
    # uv forwards SIGTERM to Python, which shuts uvicorn down gracefully.
    & kill -s TERM $proc.Id 2>&1 | Out-Null
  }
  try { if (-not $proc.WaitForExit(15000)) { Stop-Process -Id $proc.Id -Force } } catch { }
}

function Stop-Studio {
  if ($script:DevServer) { Stop-Tree $script:DevServer; $script:DevServer = $null }
  if ($script:Server) {
    Stop-Tree $script:Server
    $script:Server = $null
    for ($i = 0; $i -lt 30; $i++) { if (Test-PortFree $Port) { break }; Start-Sleep -Milliseconds 500 }
  }
}

function Invoke-Checked([string]$what, [scriptblock]$block) {
  & $block
  if ($LASTEXITCODE -ne 0) { Fail "$what failed (exit code $LASTEXITCODE); see the output above" }
}

# --- 1. prerequisites ------------------------------------------------------------
Step "Checking prerequisites"
if ($Port -lt 1024 -or $Port -gt 65535) { Write-Host "error: -Port must be between 1024 and 65535"; exit 2 }
if ($SmokeTest) { $NoBrowser = [switch]$true }
foreach ($tool in "uv", "node", "npm") {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
    Fail "$tool is not installed or not on PATH. Install it (docs\dashboard\WINDOWS_SETUP.md, step 1), then open a NEW PowerShell window."
  }
}
$nodeVersion = (& node --version).Trim().TrimStart("v")
$nodeParts = $nodeVersion.Split(".")
if ([int]$nodeParts[0] -lt 20 -or ([int]$nodeParts[0] -eq 20 -and [int]$nodeParts[1] -lt 19)) {
  Fail "Node.js $nodeVersion is too old; install Node.js 22 LTS (20.19 is the minimum)."
}
Info ("PowerShell " + $PSVersionTable.PSVersion + " | " + (& uv --version) + " | node v$nodeVersion")
Info "repository: $Root"

if (-not (Test-PortFree $Port)) {
  $health = Get-Url "/api/health"
  if ($health.Status -eq 200 -and $health.Body -like "*CQDP Research Studio*") {
    Fail "the Studio is already running on http://127.0.0.1:$Port. Open that address, or stop the other window (Ctrl+C) first."
  }
  Fail "port $Port is already in use by another program. Close it or choose another port, for example: -Port 8010"
}
if ($Dev -and -not (Test-PortFree 5173)) { Fail "port 5173 (Vite dev server) is already in use." }
Info "port $Port is free"

# --- 2. data root (and optional restore) -------------------------------------------
if (-not $DataRoot) { $DataRoot = $env:CQDP_DATA_ROOT }
if (-not $DataRoot) { $DataRoot = Join-Path (Join-Path $HOME "cqdp") "cqdp-data" }
$DataRoot = [System.IO.Path]::GetFullPath($DataRoot)

if ($RestoreArchive) {
  Step "Restoring the artifact backup"
  if (-not (Test-Path -LiteralPath $RestoreArchive -PathType Leaf)) { Fail "archive not found: $RestoreArchive" }
  $archive = (Resolve-Path -LiteralPath $RestoreArchive -ErrorAction Stop).ProviderPath
  if ((Test-Path -LiteralPath $DataRoot) -and @(Get-ChildItem -LiteralPath $DataRoot -Force).Count -gt 0) {
    Fail "the data root $DataRoot already exists and is not empty; it is never overwritten. Remove or rename it first, or omit -RestoreArchive."
  }
  $sumFile = "$archive.sha256"
  if (Test-Path -LiteralPath $sumFile) {
    $expected = ((Get-Content -LiteralPath $sumFile -TotalCount 1) -split "\s+")[0].ToLowerInvariant()
    Info "checking SHA-256 (this takes a moment)"
    $actual = (Get-FileHash -LiteralPath $archive -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
    if ($actual -ne $expected) { Fail "SHA-256 mismatch for $archive (expected $expected, got $actual). Download it again." }
    Info "SHA-256 OK: $actual"
  } else {
    Warn "no $([System.IO.Path]::GetFileName($sumFile)) next to the archive; the checksum was not checked"
  }
  $parent = Split-Path -Parent $DataRoot
  $staging = Join-Path $parent (".cqdp-restore-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
  New-Item -ItemType Directory -Force -Path $staging -ErrorAction Stop | Out-Null
  $tar = "tar"
  if ($OnWindows -and (Test-Path "$env:SystemRoot\System32\tar.exe")) { $tar = "$env:SystemRoot\System32\tar.exe" }
  Info "extracting to $parent"
  & $tar -xzf $archive -C $staging
  if ($LASTEXITCODE -ne 0) { Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue; Fail "extraction failed; the archive may be incomplete. Download it again." }
  $extracted = Join-Path $staging "cqdp-data"
  if (-not (Test-Path -LiteralPath $extracted)) { Remove-Item -LiteralPath $staging -Recurse -Force; Fail "the archive has no cqdp-data folder; is it the CQDP backup?" }
  if (Test-Path -LiteralPath $DataRoot) { Remove-Item -LiteralPath $DataRoot -Force }
  Move-Item -LiteralPath $extracted -Destination $DataRoot -ErrorAction Stop
  Remove-Item -LiteralPath $staging -Recurse -Force
  Info "restored to $DataRoot"
}

if (-not (Test-Path -LiteralPath $DataRoot -PathType Container)) {
  Fail "data root $DataRoot not found. Restore the backup first: add -RestoreArchive <path to cqdp_phase45_data_*.tar.gz> (docs\dashboard\WINDOWS_SETUP.md, step 5)."
}
$env:CQDP_DATA_ROOT = $DataRoot
$env:PYTHONUTF8 = "1"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
Info "data root: $DataRoot"

# --- 3. dependencies -------------------------------------------------------------
if ($SkipInstall) {
  if (-not (Test-Path -LiteralPath (Join-Path $Root ".venv"))) { Fail "no Python environment yet: run once without -SkipInstall" }
  if (-not (Test-Path -LiteralPath (Join-Path $Root "frontend\node_modules"))) { Fail "no frontend dependencies yet: run once without -SkipInstall" }
} else {
  Step "Installing locked Python dependencies (first run: several minutes)"
  Invoke-Checked "uv sync" { uv sync --locked --extra nlp --extra embeddings --extra inference --extra studio }
  Step "Installing locked frontend dependencies"
  Push-Location -LiteralPath (Join-Path $Root "frontend")
  try { Invoke-Checked "npm ci" { npm ci --no-audit --no-fund } } finally { Pop-Location }
}

# --- 4. analysis resources and artifact verification -------------------------------
Step "Checking the analysis resources (spaCy model, MiniLM encoder)"
& uv run --no-sync cqdp resources validate *> $null
if ($LASTEXITCODE -ne 0) {
  Info "missing or incomplete: downloading the pinned files (about 100 MB, SHA-256 verified)"
  $env:HF_HUB_OFFLINE = "0"
  & uv run --no-sync cqdp resources fetch
  $code = $LASTEXITCODE
  $env:HF_HUB_OFFLINE = "1"
  if ($code -ne 0) { Fail "resource download failed (check the internet connection, then run the script again)" }
} else {
  Info "resources verified"
}

if ($SkipVerify) {
  Warn "artifact verification skipped (-SkipVerify); pages report anything missing"
} else {
  Step "Verifying the restored artifacts (no inference)"
  & uv run --no-sync cqdp studio verify
  if ($LASTEXITCODE -ne 0) {
    Fail "artifact verification failed (see the FAIL lines above). Check -DataRoot, run 'uv run --no-sync cqdp resources fetch' if resources are missing, or add -SkipVerify to start anyway."
  }
}

# --- 5. live-inference model -------------------------------------------------------
if ($NoLive) {
  Info "recorded experiment mode only (-NoLive)"
} else {
  Step "Checking the live-inference model (Qwen2.5-0.5B-Instruct)"
  & uv run --no-sync cqdp models validate *> $null
  if ($LASTEXITCODE -ne 0 -and $FetchModel) {
    Info "downloading the approved checkpoint (about 1 GB, size and SHA-256 verified)"
    $env:HF_HUB_OFFLINE = "0"
    & uv run --no-sync cqdp models fetch
    $env:HF_HUB_OFFLINE = "1"
    & uv run --no-sync cqdp models validate *> $null
  }
  if ($LASTEXITCODE -ne 0) {
    Warn "the verified model checkpoint is not installed, so live inference is off. Recorded experiment mode works without it. To enable live mode, run the script once with -FetchModel (about 1 GB download)"
    $NoLive = [switch]$true
  } else {
    Info "checkpoint verified; it loads on the first live request"
  }
}

# --- 6. frontend build -------------------------------------------------------------
$dist = Join-Path $Root "frontend\dist\index.html"
if (-not $Dev -and (-not $SkipInstall -or -not (Test-Path -LiteralPath $dist))) {
  Step "Building the frontend"
  Push-Location -LiteralPath (Join-Path $Root "frontend")
  try { Invoke-Checked "frontend build" { npm run build } } finally { Pop-Location }
}

# --- 7. start ----------------------------------------------------------------------
$serveArgs = @("run", "--no-sync", "cqdp", "studio", "serve", "--port", "$Port")
if ($NoLive) { $serveArgs += "--no-live" }
$logDir = Join-Path ([System.IO.Path]::GetTempPath()) "cqdp-studio"
New-Item -ItemType Directory -Force -Path $logDir -ErrorAction Stop | Out-Null
$outLog = Join-Path $logDir "server.out.log"
$errLog = Join-Path $logDir "server.err.log"

Step "Starting the Studio on http://127.0.0.1:$Port"
$start = @{ FilePath = "uv"; ArgumentList = $serveArgs; WorkingDirectory = $Root; PassThru = $true }
if ($OnWindows) { $start.NoNewWindow = $true }
if ($SmokeTest) { $start.RedirectStandardOutput = $outLog; $start.RedirectStandardError = $errLog }
$script:Server = Start-Process @start -ErrorAction Stop
$null = $script:Server.Handle  # keeps the exit code readable after the process ends

try {
  $ready = $false
  for ($i = 0; $i -lt 120; $i++) {
    if ($script:Server.HasExited) { break }
    if ((Get-Url "/api/health").Status -eq 200) { $ready = $true; break }
    Start-Sleep -Milliseconds 500
  }
  if (-not $ready) {
    if ($SmokeTest) { Get-Content -LiteralPath $outLog, $errLog -ErrorAction SilentlyContinue | Write-Host }
    Fail "the server did not start within 60 s; see the output above"
  }
  $health = Get-Url "/api/health"
  $state = $health.Body | ConvertFrom-Json
  if ($state.recorded.available) { Info "recorded experiment mode: available" }
  else { Warn ("recorded experiment mode unavailable: " + $state.recorded.reason) }
  if ($NoLive) { Info "live inference: off" } else { Info "live inference: on (local checkpoint)" }

  if ($SmokeTest) {
    Step "Smoke test"
    $failures = @()
    if ($state.product -ne "CQDP Research Studio") { $failures += "/api/health did not identify the Studio" }
    $page = Get-Url "/"
    if ($page.Status -ne 200 -or $page.Body -notlike '*id="root"*') { $failures += "the frontend was not served at / (status $($page.Status))" }
    $live = Get-Url "/api/inference/status"
    if ($NoLive -and $live.Status -ne 503) { $failures += "live inference should be off, got status $($live.Status)" }
    if (-not $NoLive -and ($live.Status -ne 200 -or $live.Body -notlike '*"installed":true*')) { $failures += "live inference should report the installed model, got status $($live.Status)" }
    if ($state.recorded.available) {
      $q = Get-Url "/api/questions?page_size=1"
      if ($q.Status -ne 200) { $failures += "/api/questions answered $($q.Status)" }
    } else {
      $q = Get-Url "/api/questions?page_size=1"
      if ($q.Status -ne 503) { $failures += "missing artifacts should answer 503, got $($q.Status)" }
    }
    $pid0 = $script:Server.Id
    Stop-Studio
    if (-not (Test-PortFree $Port)) { $failures += "port $Port was not released after shutdown" }
    if (Get-Process -Id $pid0 -ErrorAction SilentlyContinue) { $failures += "server process $pid0 is still running" }
    if ($failures.Count -gt 0) { foreach ($f in $failures) { Write-Host "FAIL $f" -ForegroundColor Red }; exit 1 }
    Write-Host "PASS smoke test: started, served the API and the frontend, stopped cleanly, port $Port released" -ForegroundColor Green
    exit 0
  }

  if ($Dev) {
    $env:CQDP_API_URL = "http://127.0.0.1:$Port"
    if (-not $NoBrowser) { Start-Process "http://127.0.0.1:5173" }
    Write-Host "Dev server on http://127.0.0.1:5173. Press Ctrl+C to stop both servers."
    Push-Location -LiteralPath (Join-Path $Root "frontend")
    try { npm run dev } finally { Pop-Location }
  } else {
    if (-not $NoBrowser) { Start-Process "http://127.0.0.1:$Port" }
    Write-Host ""
    Write-Host "Studio running at http://127.0.0.1:$Port . Press Ctrl+C in this window to stop it." -ForegroundColor Green
    Wait-Process -Id $script:Server.Id
    if ($script:Server.ExitCode -ne 0) { Fail "the server stopped with exit code $($script:Server.ExitCode)" }
  }
} finally {
  # Runs on Ctrl+C as well: stop the server tree and release the port.
  Stop-Studio
  Write-Host "Studio stopped."
}
