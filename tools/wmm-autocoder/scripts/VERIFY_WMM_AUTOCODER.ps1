# WMM v0.8 read-only live model probe / local Git commit verification.
# This does NOT start a worker or install a scheduler, and never deploys.
[CmdletBinding()]
param(
    [ValidateSet('probe','audit')][string]$Mode='probe',
    [string]$TaskId='',
    [string]$RepoPath=''
)
$ErrorActionPreference='Stop'
$Root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Engine=Join-Path $Root 'tools\wmm_local_autocoder.py'
$State=Join-Path $env:LOCALAPPDATA 'WMM\LocalAutoCoder'
$Config=Join-Path $State 'pc-config.json'
if (-not $RepoPath -and (Test-Path $Config)) {
    try { $RepoPath=(Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json).repo } catch { }
}
if (-not $RepoPath) {
    Write-Host 'NO LOCAL REPO CONFIG: run START_WMM_AUTOCODER.cmd once to select repo.' -ForegroundColor Red
    exit 2
}
if (-not (Test-Path (Join-Path $RepoPath '.git'))) {
    Write-Host "NOT A LOCAL GIT REPO: $RepoPath" -ForegroundColor Red
    exit 2
}
$PyExe='';$PyArgs=@()
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python -c 'import sys; raise SystemExit(sys.version_info < (3,10))'
    if ($LASTEXITCODE -eq 0) { $PyExe='python' }
}
if (-not $PyExe -and (Get-Command py -ErrorAction SilentlyContinue)) {
    & py -3 -c 'import sys; raise SystemExit(sys.version_info < (3,10))'
    if ($LASTEXITCODE -eq 0) { $PyExe='py'; $PyArgs=@('-3') }
}
if (-not $PyExe) { throw 'Python 3.10+ required.' }
$ArgsList=@($Engine, $Mode, '--repo', $RepoPath, '--state', $State)
if ($Mode -eq 'audit' -and $TaskId) { $ArgsList+=@('--task-id',$TaskId) }
Write-Host "WMM v0.8 verification: $Mode (never publishes)." -ForegroundColor Cyan
& $PyExe @PyArgs @ArgsList
exit $LASTEXITCODE
