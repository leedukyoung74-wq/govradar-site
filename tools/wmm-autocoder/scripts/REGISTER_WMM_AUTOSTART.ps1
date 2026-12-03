# EXPLICIT OPT-IN only: one visible Startup shortcut, NOT a Scheduled Task.
# Never run alongside verified active TURNKEY native runner.
[CmdletBinding()]
param([switch]$Enable, [switch]$Disable, [switch]$Supervised)
$ErrorActionPreference = 'Stop'
if (-not $Enable -and -not $Disable) { throw 'Use -Enable or -Disable explicitly.' }
if ($Enable -and $Disable) { throw 'Choose only one action.' }
if ($Disable -and $Supervised) { throw 'Supervised mode only applies to -Enable.' }
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Start = Join-Path $Root $(if ($Supervised) { 'START_SUPERVISED_AUTOCODER.cmd' } else { 'START_WMM_AUTOCODER.cmd' })
$Folder = [Environment]::GetFolderPath('Startup')
$Link = Join-Path $Folder 'WMM Local AutoCoder.lnk'
if ($Disable) {
    if (Test-Path $Link) { Remove-Item -LiteralPath $Link -Force }
    Write-Host 'WMM AUTO CODER Startup shortcut disabled (does not stop existing worker).' -ForegroundColor Yellow
    exit 0
}
if (-not (Test-Path $Start)) { throw 'START_WMM_AUTOCODER.cmd NOT FOUND.' }
if (Get-Command Get-ScheduledTask -ErrorAction SilentlyContinue) {
    $Competing = @(Get-ScheduledTask -ErrorAction Stop | Where-Object {
        $_.TaskName -match 'WMM.*(TURNKEY|Night Local AutoCode|Local AutoCoder)' -and $_.State -ne 'Disabled'
    })
    if ($Competing.Count -gt 0) { throw 'An enabled WMM coder scheduled task exists. Resolve native queue collision first.' }
}
$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($Link)
$Shortcut.TargetPath = $Start
$Shortcut.WorkingDirectory = $Root
$Shortcut.Description = $(if ($Supervised) { 'WMM opt-in bounded supervisor, visible, no deployment' } else { 'WMM optional local AutoCoder, visible window, no cloud deployment' })
$Shortcut.Save()
Write-Host "STARTUP LINK READY: $Link" -ForegroundColor Green
Write-Host 'Runs only after Windows user logon. PC must be on, Ollama reachable, models installed.' -ForegroundColor Yellow

if ($Supervised) { Write-Host 'SAFE SUPERVISOR opt-in: at most 3 launches per session, only unexpected exit restarts.' -ForegroundColor Yellow }
