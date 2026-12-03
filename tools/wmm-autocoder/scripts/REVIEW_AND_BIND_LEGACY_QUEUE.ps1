# Explicit one-time migration: preserve historical records, quarantine work.
# Never launch models, run a pending job, install schedules or publish.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Engine = Join-Path $Root 'tools\wmm_local_autocoder.py'
$State = Join-Path $env:LOCALAPPDATA 'WMM\LocalAutoCoder'
$Config = Join-Path $State 'pc-config.json'
if (-not (Test-Path -LiteralPath $Config -PathType Leaf)) {
    throw 'LEGACY_CONFIG_NOT_FOUND: cannot safely identify original repository'
}
$Saved = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $Saved.repo -or -not (Test-Path -LiteralPath (Join-Path $Saved.repo '.git'))) {
    throw 'LEGACY_REPOSITORY_MISSING: restore the original checkout first'
}
$RepoPath = (Resolve-Path -LiteralPath $Saved.repo).Path
Write-Host 'WMM explicit LEGACY queue binding only. NO JOB EXECUTION.' -ForegroundColor Yellow
Write-Host "Saved repository: $RepoPath"
Write-Host "State directory: $State"
Write-Host 'This permanently quarantines ALL old PENDING, RUNNING and interrupted jobs.' -ForegroundColor Yellow
Write-Host 'Do not continue if this is not the original WMM repository.' -ForegroundColor Red
$Answer = Read-Host 'Type exactly ADOPT to bind and quarantine (other input cancels)'
if ($Answer -cne 'ADOPT') { throw 'OPERATOR_DID_NOT_APPROVE_LEGACY_ADOPTION' }
$Python = $null
$Args = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    $Python = 'py'; $Args = @('-3')
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $Python = 'python'
} else { throw 'PYTHON_REQUIRED' }
& $Python @Args $Engine adopt-legacy-state --repo $RepoPath --state $State --confirm-legacy-state-adoption
if ($LASTEXITCODE -ne 0) { throw 'LEGACY_ADOPTION_FAILED_NO_WORK_AUTORUN' }
Write-Host 'Legacy queue bound; old unfinished jobs held for individual review.' -ForegroundColor Green
