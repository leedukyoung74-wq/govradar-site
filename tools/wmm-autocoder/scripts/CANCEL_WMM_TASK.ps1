# WMM LOCAL AUTOCODER v0.8 — explicit user-requested cooperative cancellation.
# No remote Git changes, no Windows scheduled tasks, no forced process kill.
[CmdletBinding()]
param(
    [string]$TaskId = '',
    [string]$RepoPath = ''
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Engine = Join-Path $Root 'tools\wmm_local_autocoder.py'
$State = Join-Path $env:LOCALAPPDATA 'WMM\LocalAutoCoder'
$Config = Join-Path $State 'pc-config.json'
if (-not $TaskId) { $TaskId = Read-Host 'Enter work ID (example GH-000487)' }
if ($TaskId -cnotmatch '^[A-Za-z0-9_-]{6,64}$') { throw 'INVALID_WORK_ID' }
if (-not $RepoPath -and (Test-Path $Config)) {
    try { $RepoPath = (Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json).repo } catch { }
}
if (-not $RepoPath) { throw 'LOCAL_REPO_NOT_CONFIGURED. Run START_WMM_AUTOCODER.cmd once.' }
if (-not (Test-Path (Join-Path $RepoPath '.git'))) { throw 'NOT_GIT_REPOSITORY_ROOT' }
$PyExe = $null; $PyArgs = @()
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python -c 'import sys; raise SystemExit(sys.version_info < (3,10))'
    if ($LASTEXITCODE -eq 0) { $PyExe = 'python' }
}
if (-not $PyExe -and (Get-Command py -ErrorAction SilentlyContinue)) {
    & py -3 -c 'import sys; raise SystemExit(sys.version_info < (3,10))'
    if ($LASTEXITCODE -eq 0) { $PyExe = 'py'; $PyArgs = @('-3') }
}
if (-not $PyExe) { throw 'Python 3.10+ is required' }
& $PyExe @PyArgs $Engine cancel --repo $RepoPath --state $State --task-id $TaskId
if ($LASTEXITCODE -ne 0) { throw 'CANCEL_REQUEST_FAILED' }
