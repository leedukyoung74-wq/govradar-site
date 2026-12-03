# WMM Local AutoCoder v0.10 — GitHub intake; no deployment or hidden schedules.
[CmdletBinding()]
param(
    [string]$RepoPath = "",
    [switch]$LocalInboxOnly,
    [switch]$InstallFreeModels,
    [switch]$AllowUnittest,
    [switch]$PilotOnce
)
$ErrorActionPreference = 'Stop'
# Terminating launch/approval/configuration errors are safety HOLDs, not crashes.
# The supervisor must not keep restarting a worker blocked by policy.
trap {
    Write-Host ('WMM_START_SAFETY_HOLD: ' + $_.Exception.GetType().Name) -ForegroundColor Red
    exit 2
}
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Engine = Join-Path $Root 'tools\wmm_local_autocoder.py'
$State = Join-Path $env:LOCALAPPDATA 'WMM\LocalAutoCoder'
$Config = Join-Path $State 'pc-config.json'
New-Item -ItemType Directory -Force -Path $State | Out-Null

function Get-PythonExecutable {
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $v = & python -c 'import sys; print(sys.version_info.major, sys.version_info.minor)'
        if ($LASTEXITCODE -eq 0 -and [int]($v -split ' ')[0] -eq 3 -and [int]($v -split ' ')[1] -ge 10) { return 'python' }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $v = & py -3 -c 'import sys; print(sys.version_info.major,sys.version_info.minor)'
        if ($LASTEXITCODE -eq 0 -and [int]($v -split ' ')[0] -eq 3 -and [int]($v -split ' ')[1] -ge 10) { return 'py' }
    }
    throw 'Python 3 not found. Install Python 3.10+ and retry.'
}

# Refuse to start a second coder when an existing WMM native/legacy
# Task Scheduler runner is enabled. Read-only inspection; never disable jobs.
if (Get-Command Get-ScheduledTask -ErrorAction SilentlyContinue) {
    try {
        $Competing = @(Get-ScheduledTask -ErrorAction Stop | Where-Object {
            $_.TaskName -match 'WMM.*(TURNKEY|Night Local AutoCode|Local AutoCoder)' -and
            $_.State -ne 'Disabled'
        })
        if ($Competing.Count -gt 0) {
            $Names = ($Competing | ForEach-Object { $_.TaskName }) -join ', '
            throw "NATIVE_OR_LEGACY_AUTOCODE_TASK_ENABLED: $Names. Avoid two queues."
        }
    } catch {
        if ($_.Exception.Message -match 'NATIVE_OR_LEGACY_AUTOCODE_TASK_ENABLED') { throw }
        Write-Warning 'Could not fully inspect Windows Scheduled Tasks. Check for existing TURNKEY workers before proceeding.'
    }
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Git not installed or missing from PATH.'
}
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    throw 'Ollama not installed or missing from PATH.'
}
$Python = Get-PythonExecutable
$Arguments = @()
if ($Python -eq 'py') { $Arguments += '-3' }
if (-not $RepoPath -and (Test-Path $Config)) {
    try { $RepoPath = (Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json).repo } catch { }
}
if (-not $RepoPath) {
    $Candidates = @(
        (Join-Path $env:USERPROFILE 'govradar-site'),
        (Join-Path $env:USERPROFILE 'Documents\govradar-site'),
        (Join-Path $env:USERPROFILE 'Desktop\govradar-site'),
        (Join-Path $env:USERPROFILE 'Downloads\govradar-site')
    )
    $RepoPath = $Candidates | Where-Object { Test-Path (Join-Path $_ '.git') } | Select-Object -First 1
}
if (-not $RepoPath) {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $FolderDialog = New-Object System.Windows.Forms.FolderBrowserDialog
        $FolderDialog.Description = 'Choose the LOCAL govradar-site Git repository folder (contains .git).'
        if ($FolderDialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
            $RepoPath = $FolderDialog.SelectedPath
        }
    } catch { }
}
if (-not $RepoPath) { throw 'No repository selected. Supply -RepoPath "C:\path\to\govradar-site".' }
if (-not (Test-Path (Join-Path $RepoPath '.git'))) {
    throw "Not a Git repository root: $RepoPath"
}
$RepoPath = (Resolve-Path $RepoPath).Path
if ($PilotOnce) {
    # Verify the exact offline code base and the intended official Git origin
    # BEFORE downloading model weights or creating a local Git worktree.
    $PilotBranch = (& git -C $RepoPath symbolic-ref --quiet --short HEAD | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $PilotBranch -ne 'src') {
        throw 'PILOT_REQUIRES_SRC_BRANCH: use the approved GOV RADAR src checkout; refusing model pulls.'
    }
    $PilotOrigin = (& git -C $RepoPath config --get remote.origin.url | Out-String).Trim().TrimEnd('/')
    $OfficialOrigins = @(
        'https://github.com/leedukyoung74-wq/govradar-site',
        'https://github.com/leedukyoung74-wq/govradar-site.git',
        'git@github.com:leedukyoung74-wq/govradar-site',
        'git@github.com:leedukyoung74-wq/govradar-site.git',
        'ssh://git@github.com/leedukyoung74-wq/govradar-site',
        'ssh://git@github.com/leedukyoung74-wq/govradar-site.git'
    )
    if ($LASTEXITCODE -ne 0 -or $OfficialOrigins -notcontains $PilotOrigin) {
        throw 'PILOT_ORIGIN_MISMATCH: no downloads or coding will be started.'
    }
}
# Check persistent queue/repository identity BEFORE overwriting pc-config.json
# or downloading model weights. Legacy queues require explicit, reviewed adoption.
& $Python @Arguments $Engine verify-state-repo --repo $RepoPath --state $State
if ($LASTEXITCODE -ne 0) { throw 'STATE_REPOSITORY_BINDING_HOLD: wrong repo or legacy queue; no model pull/coding.' }
@{ repo = $RepoPath; mode = $(if ($LocalInboxOnly) {'local_inbox_only'} else {'github_approved_issues'}) } |
    ConvertTo-Json | Set-Content -Path $Config -Encoding UTF8

if ($InstallFreeModels) {
    # Installed local models should also work when the PC is offline.
    # Never pull multi-GB weights unless a required model is genuinely missing.
    & (Join-Path $PSScriptRoot 'ENSURE_FREE_OLLAMA_MODELS.ps1')
    if ($LASTEXITCODE -ne 0) { throw 'LOCAL_MODEL_CHECK_OR_INSTALL_FAILED' }
}
Write-Host 'Checking Python / Git / Ollama local models...' -ForegroundColor Cyan
& $Python @Arguments $Engine doctor --repo $RepoPath --state $State
if ($LASTEXITCODE -ne 0) { throw 'Doctor failed. Start Ollama and install the free local models.' }
if ($PilotOnce) {
    Write-Host 'PILOT: testing BOTH REAL local Ollama models (not a mock)...' -ForegroundColor Cyan
    & $Python @Arguments $Engine probe --repo $RepoPath --state $State
    if ($LASTEXITCODE -ne 0) { throw 'REAL_OLLAMA_MODEL_PROBE_FAILED' }
    Write-Host 'PILOT: claiming only GitHub #487, never other queue work...' -ForegroundColor Cyan
    & $Python @Arguments $Engine once --repo $RepoPath --state $State --github-repo 'leedukyoung74-wq/govradar-site' --task-id 'GH-000487'
    if ($LASTEXITCODE -ne 0) { throw 'REAL_AUTOCODE_PILOT_FAILED_OR_HELD' }
    Write-Host 'PILOT: auditing the real local Git commit and changed file scope...' -ForegroundColor Cyan
    & $Python @Arguments $Engine audit --repo $RepoPath --state $State --task-id 'GH-000487'
    if ($LASTEXITCODE -ne 0) { throw 'REAL_AUTOCODE_PILOT_COMMIT_AUDIT_HOLD' }
    Write-Host 'LOCAL E2E PILOT AUDIT SUCCESS. NO REMOTE PUSH OR DEPLOY.' -ForegroundColor Green
    return
}
Write-Host "WMM Local AutoCoder starting. Repo: $RepoPath" -ForegroundColor Green
Write-Host "Queue/Reports: $State" -ForegroundColor Cyan
Write-Host 'No automatic push, merge, DNS, payments, hosting or deployment. Ctrl+C to stop.' -ForegroundColor Yellow
$Cmd = @($Engine, 'watch', '--repo', $RepoPath, '--state', $State, '--interval', '30')
if ($AllowUnittest) {
    Write-Warning 'UNSAFE OPT-IN: unittest executes repository Python code as your Windows user. No OS sandbox.'
    $Cmd += '--allow-unittest'
}
if (-not $LocalInboxOnly) {
    $Cmd += @('--github-repo', 'leedukyoung74-wq/govradar-site')
    Write-Host 'READ ONLY Github issue intake enabled for owner-authored approved JSON orders.' -ForegroundColor Cyan
}
& $Python @Arguments @Cmd
# 0 = normal operator stop. 2 = known safety HOLD; NEVER restart.
# 1 = worker's genuinely unhandled exception; supervisor may try a bounded restart.
$WorkerExitCode = [int]$LASTEXITCODE
if ($WorkerExitCode -eq 1) {
    Write-Host 'WMM_WORKER_UNEXPECTED_EXIT_1' -ForegroundColor Red
    exit 1
}
if ($WorkerExitCode -ne 0) { throw "WMM_WORKER_HOLD_EXIT_$WorkerExitCode" }

