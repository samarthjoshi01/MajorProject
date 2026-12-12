<#
.SYNOPSIS
  Integration checks of scripts\studio.ps1 (run by the studio-windows CI job).

.DESCRIPTION
  Runs the real startup script in a child Windows PowerShell and checks its exit codes
  and messages: missing data root, checksum mismatch, archive restore into folders with
  spaces, the refusal to overwrite a data root, failed artifact verification, a port
  conflict, an invalid port, a recorded-mode smoke start and shutdown, and the fallback
  to recorded mode when the model checkpoint is missing.

  The data root used here is a SYNTHETIC placeholder archive (one text file). The real
  research archive is private and is never available to CI, so the recorded pages are
  expected to report "unavailable"; restoring and verifying the real archive is part
  of the local checklist in docs\dashboard\WINDOWS_SETUP.md.

.PARAMETER RepoPath
  The repository checkout to test (use a path containing spaces).
.PARAMETER WorkDir
  Scratch folder (use a path containing spaces).
#>
param(
  [Parameter(Mandatory = $true)][string]$RepoPath,
  [Parameter(Mandatory = $true)][string]$WorkDir,
  [string]$Shell = "powershell"
)
$ErrorActionPreference = "Continue"
Set-StrictMode -Version 2
$script:Failures = 0
$Studio = Join-Path $RepoPath "scripts\studio.ps1"
if (-not (Test-Path -LiteralPath $Studio)) { $Studio = Join-Path (Join-Path $RepoPath "scripts") "studio.ps1" }

function Invoke-Studio([string[]]$StudioArgs) {
  $all = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $Studio) + $StudioArgs
  $output = & $Shell @all 2>&1 | Out-String
  return @{ Code = $LASTEXITCODE; Out = $output }
}

function Check([string]$name, $result, [int]$code, [string[]]$expect) {
  $ok = $result.Code -eq $code
  foreach ($e in $expect) { if ($result.Out -notlike "*$e*") { $ok = $false; Write-Host "   missing text: $e" } }
  if ($ok) { Write-Host "PASS $name" -ForegroundColor Green }
  else {
    $script:Failures++
    Write-Host "FAIL $name (exit $($result.Code), expected $code)" -ForegroundColor Red
    Write-Host $result.Out
  }
}

New-Item -ItemType Directory -Force -Path $WorkDir -ErrorAction Stop | Out-Null
$downloads = Join-Path $WorkDir "Downloads folder"
$dataHome = Join-Path $WorkDir "cqdp home"
$dataRoot = Join-Path $dataHome "cqdp-data"
New-Item -ItemType Directory -Force -Path $downloads, $dataHome -ErrorAction Stop | Out-Null

# SYNTHETIC placeholder archive with the same layout as the real backup (cqdp-data/).
$src = Join-Path $WorkDir "archive source"
New-Item -ItemType Directory -Force -Path (Join-Path $src "cqdp-data") -ErrorAction Stop | Out-Null
Set-Content -LiteralPath (Join-Path $src "cqdp-data\SYNTHETIC-CI-PLACEHOLDER.txt") -Value "synthetic CI placeholder; not research data"
$archive = Join-Path $downloads "cqdp_ci_placeholder.tar.gz"
& tar -czf $archive -C $src cqdp-data
$hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath "$archive.sha256" -Value "$hash  cqdp_ci_placeholder.tar.gz"
$badArchive = Join-Path $downloads "cqdp_ci_bad.tar.gz"
Copy-Item -LiteralPath $archive -Destination $badArchive
Set-Content -LiteralPath "$badArchive.sha256" -Value ("0" * 64 + "  cqdp_ci_bad.tar.gz")

Check "invalid port is rejected" (Invoke-Studio @("-Port", "80")) 2 @("between 1024 and 65535")

Check "missing data root is reported with the restore hint" `
  (Invoke-Studio @("-Port", "8765", "-DataRoot", (Join-Path $WorkDir "no such root"))) 1 @("not found", "-RestoreArchive")

Check "checksum mismatch stops the restore" `
  (Invoke-Studio @("-Port", "8765", "-DataRoot", $dataRoot, "-RestoreArchive", $badArchive)) 1 @("SHA-256 mismatch")
if (Test-Path -LiteralPath $dataRoot) { $script:Failures++; Write-Host "FAIL a failed restore left a data root behind" -ForegroundColor Red }

# Restores, installs every locked dependency, fetches the analysis resources, then
# verification fails because the placeholder holds no research artifacts.
Check "restore into a folder with spaces, install, then report failed verification" `
  (Invoke-Studio @("-Port", "8765", "-DataRoot", $dataRoot, "-RestoreArchive", $archive)) 1 @("SHA-256 OK", "restored to", "artifact verification failed")
if (-not (Test-Path -LiteralPath (Join-Path $dataRoot "SYNTHETIC-CI-PLACEHOLDER.txt"))) {
  $script:Failures++; Write-Host "FAIL the archive was not restored into $dataRoot" -ForegroundColor Red
}

Check "an existing data root is never overwritten" `
  (Invoke-Studio @("-Port", "8765", "-DataRoot", $dataRoot, "-RestoreArchive", $archive, "-SkipInstall")) 1 @("never overwritten")

$listener = New-Object System.Net.Sockets.TcpListener ([System.Net.IPAddress]::Loopback), 8766
$listener.Start()
try {
  Check "port conflict is reported" `
    (Invoke-Studio @("-Port", "8766", "-DataRoot", $dataRoot, "-SkipInstall", "-SkipVerify", "-SmokeTest")) 1 @("already in use", "-Port")
} finally { $listener.Stop() }

Check "recorded mode starts, serves the API and the frontend, and shuts down cleanly" `
  (Invoke-Studio @("-Port", "8767", "-DataRoot", $dataRoot, "-SkipInstall", "-SkipVerify", "-NoLive", "-SmokeTest")) 0 @("recorded experiment mode unavailable", "PASS smoke test")

Check "a missing model checkpoint falls back to recorded mode" `
  (Invoke-Studio @("-Port", "8768", "-DataRoot", $dataRoot, "-SkipInstall", "-SkipVerify", "-SmokeTest")) 0 @("live inference is off", "PASS smoke test")

if ($script:Failures -gt 0) { Write-Host "$($script:Failures) startup check(s) failed" -ForegroundColor Red; exit 1 }
Write-Host "all startup checks passed" -ForegroundColor Green
exit 0
