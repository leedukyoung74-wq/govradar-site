# Read-only local status. Never starts worker, alters scheduler or calls paid APIs.
$ErrorActionPreference = 'Stop'
$Path = Join-Path $env:LOCALAPPDATA 'WMM\LocalAutoCoder\health.json'
$DB = Join-Path $env:LOCALAPPDATA 'WMM\LocalAutoCoder\orders.sqlite'
Write-Host '=== WMM AUTO CODER STATUS (READ ONLY) ===' -ForegroundColor Cyan
if (-not (Test-Path $Path)) {
    Write-Host 'NOT STARTED: no heartbeat yet. START_WMM_AUTOCODER.cmd is not verified running.' -ForegroundColor Yellow
    exit 2
}
try { $Record = Get-Content $Path -Encoding UTF8 -Raw | ConvertFrom-Json }
catch { Write-Host 'HEALTH FILE INVALID' -ForegroundColor Red; exit 2 }
$Age = 0
try { $Age = ([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($Record.checked_at_utc)).TotalSeconds }
catch { $Age = 999999 }
$Verdict = $Record.worker_state
if ($Record.worker_state -eq 'RUNNING' -and $Age -gt 660) { $Verdict = 'UNKNOWN_STALE_HEARTBEAT' }
# PID existence offers an extra signal; the PID alone can be reused by Windows,
# so this is NOT proof of a genuine WMM worker.
if ($Record.worker_state -eq 'RUNNING' -and $Record.pid) {
    try {
        $ProcessInfo = Get-Process -Id ([int]$Record.pid) -ErrorAction SilentlyContinue
        if (-not $ProcessInfo) { $Verdict = 'NOT_RUNNING_PID_MISSING' }
    } catch { $Verdict = 'UNKNOWN_PID_CHECK' }
}
# A live PID does not mean approvals arrive from GitHub. Fail the status
# check when the configured intake is awaiting its first successful poll,
# rate-limited or offline.
if ($Verdict -eq 'RUNNING' -and $Record.github_source -and $Record.remote_poll_status -ne 'OK') {
    $Verdict = 'GITHUB_INGEST_' + [string]$Record.remote_poll_status
}
# v0.10 liveness gate: PID + heartbeat can look healthy after a crash (PID
# reuse is possible). The Python worker verifies the actual OS lock, the
# engine version, and any configured GitHub intake. Fail closed when the
# package, pc-config, or Python executable cannot be verified.
if ($Verdict -eq 'RUNNING') {
    try {
        $LocalState = Join-Path $env:LOCALAPPDATA 'WMM\LocalAutoCoder'
        $ConfigFile = Join-Path $LocalState 'pc-config.json'
        $Engine = Join-Path (Join-Path $PSScriptRoot '..') 'tools\wmm_local_autocoder.py'
        if (-not (Test-Path $ConfigFile) -or -not (Test-Path $Engine)) {
            throw 'PYTHON_HEALTH_PREREQUISITES_NOT_FOUND'
        }
        $LocalRepo = [string]((Get-Content $ConfigFile -Raw -Encoding UTF8 | ConvertFrom-Json).repo)
        if (-not $LocalRepo -or -not (Test-Path $LocalRepo)) {
            throw 'LOCAL_REPO_NOT_CONFIGURED'
        }
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $PythonHealth = & py -3 $Engine health --repo $LocalRepo --state $LocalState 2>$null
        } elseif (Get-Command python -ErrorAction SilentlyContinue) {
            $PythonHealth = & python $Engine health --repo $LocalRepo --state $LocalState 2>$null
        } else {
            throw 'PYTHON_NOT_INSTALLED'
        }
        if ($LASTEXITCODE -ne 0) { throw 'WORKER_LOCK_OR_REMOTE_HEALTH_NOT_VERIFIED' }
        $Actual = ($PythonHealth | Out-String | ConvertFrom-Json)
        if ($Actual.worker_and_github_ingest_healthy -ne $true -or $Actual.worker_lock_held -ne $true) {
            throw 'WORKER_HEALTH_NOT_VERIFIED'
        }
    } catch {
        $Verdict = 'PYTHON_WORKER_LOCK_CHECK_FAILED'
        Write-Host "Health verification detail: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}
Write-Host "State: $Verdict" -ForegroundColor $(if($Verdict -eq 'RUNNING'){'Green'}else{'Yellow'})
Write-Host "Engine: $($Record.engine) / PID: $($Record.pid) / Last UTC: $($Record.checked_at_utc)"
Write-Host 'Queue counts:'
$Record.queue_counts | Format-List
Write-Host "GitHub intake: $($Record.github_source) / $($Record.remote_poll_status)"
Write-Host "GitHub last checked UTC: $($Record.remote_checked_at_utc) / next poll (seconds): $($Record.remote_next_poll_seconds)"
if ($Record.remote_error) { Write-Host "Remote intake warning: $($Record.remote_error)" -ForegroundColor Yellow }
Write-Host "Last task: $($Record.last_task)"
Write-Host "Local database: $DB"
Write-Host 'Long inference may take up to 11 minutes; heartbeat liveness is NOT proof of an AI coding completion.' -ForegroundColor Yellow

if ($Verdict -eq 'RUNNING') { exit 0 }
exit 2
