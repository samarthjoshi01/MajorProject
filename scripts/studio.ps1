<#
.SYNOPSIS
  CQDP Research Studio on Windows: verify artifacts, check dependencies, build the
  frontend, start the API (which also serves the built frontend) and open the browser.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\studio.ps1
  powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -Dev
  powershell -ExecutionPolicy Bypass -File scripts\studio.ps1 -NoLive

  Requires uv 0.11+, Node.js 20.19+ (22 recommended) and the restored Phase 1-4 data
  root in CQDP_DATA_ROOT (default %USERPROFILE%\cqdp\cqdp-data).
#>
param([switch]$Dev, [switch]$NoLive, [int]$Port = 8000)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Step($m) { Write-Host "`n== $m" }
function Fail($m) { Write-Error $m; exit 1 }

Step "Checking tools"
foreach ($tool in "uv", "node", "npm") {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { Fail "$tool is not installed" }
}
Write-Host ("uv " + (uv --version) + " | node " + (node --version))

if (-not $env:CQDP_DATA_ROOT) { $env:CQDP_DATA_ROOT = Join-Path $HOME "cqdp\cqdp-data" }
if (-not (Test-Path $env:CQDP_DATA_ROOT)) { Fail "data root $($env:CQDP_DATA_ROOT) not found: restore the backup archive first (docs\dashboard\README.md)" }
Write-Host "data root: $($env:CQDP_DATA_ROOT)"
$env:PYTHONUTF8 = "1"

Step "Installing locked Python dependencies"
uv sync --locked --extra nlp --extra embeddings --extra inference --extra studio
if ($LASTEXITCODE -ne 0) { Fail "uv sync failed" }

Step "Verifying restored artifacts (no inference)"
uv run cqdp studio verify
if ($LASTEXITCODE -ne 0) { Fail "artifact verification failed; see the output above" }

Step "Installing locked frontend dependencies"
if (-not (Test-Path "frontend\node_modules")) { Push-Location frontend; npm ci; $code = $LASTEXITCODE; Pop-Location; if ($code -ne 0) { Fail "npm ci failed" } }

$serveArgs = @("run", "cqdp", "studio", "serve", "--port", "$Port")
if ($NoLive) { $serveArgs += "--no-live" }

function Wait-Api {
  for ($i = 0; $i -lt 60; $i++) {
    try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/api/health" | Out-Null; return $true } catch { Start-Sleep -Seconds 1 }
  }
  return $false
}

if (-not $Dev) {
  Step "Building the frontend"
  Push-Location frontend; npm run build; $code = $LASTEXITCODE; Pop-Location
  if ($code -ne 0) { Fail "frontend build failed" }
}

Step "Starting the API on http://127.0.0.1:$Port"
$api = Start-Process -FilePath "uv" -ArgumentList $serveArgs -NoNewWindow -PassThru
try {
  if (-not (Wait-Api)) { Fail "the API did not start" }
  if ($Dev) {
    $env:CQDP_API_URL = "http://127.0.0.1:$Port"
    Start-Process "http://127.0.0.1:5173"
    Push-Location frontend; npm run dev; Pop-Location
  } else {
    Start-Process "http://127.0.0.1:$Port"
    Write-Host "Studio running. Press Ctrl+C to stop."
    Wait-Process -Id $api.Id
  }
} finally {
  if (-not $api.HasExited) { Stop-Process -Id $api.Id -Force }
}
