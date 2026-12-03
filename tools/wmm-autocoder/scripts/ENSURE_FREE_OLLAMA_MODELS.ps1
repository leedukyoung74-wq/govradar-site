# WMM AutoCoder - download ONLY missing free local models.
# No paid API, no auto-start, no remote source changes. Explicit opt-in only.
[CmdletBinding()]
param([string]$OllamaCommand = 'ollama')
$ErrorActionPreference = 'Stop'
$RequiredModels = @('qwen2.5-coder:1.5b', 'granite3.3:2b')

function Get-LocalModelNames {
    $lines = @(& $OllamaCommand list)
    if ($LASTEXITCODE -ne 0) { throw 'OLLAMA_LOCAL_LIST_FAILED' }
    if ($lines.Count -eq 0 -or $lines[0] -notmatch '^\s*NAME\s+') {
        throw 'OLLAMA_LOCAL_LIST_UNRECOGNIZED'
    }
    $names = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    foreach ($line in $lines) {
        if ($line -match '^\s*NAME\s+' -or [string]::IsNullOrWhiteSpace($line)) { continue }
        $name = ($line.Trim() -split '\s+', 2)[0]
        if ($name -match '^[A-Za-z0-9_.:/-]+$') { [void]$names.Add($name) }
    }
    return ,$names
}

$present = Get-LocalModelNames
foreach ($model in $RequiredModels) {
    if ($present.Contains($model)) {
        Write-Host "FREE_MODEL_ALREADY_PRESENT: $model" -ForegroundColor Green
        continue
    }
    Write-Host "PULL_MISSING_FREE_MODEL: $model" -ForegroundColor Yellow
    & $OllamaCommand pull $model
    if ($LASTEXITCODE -ne 0) { throw "FREE_MODEL_PULL_FAILED: $model" }
    # Some Windows wrappers do not propagate a native exit code reliably.
    # Verify each pull before attempting a second download.
    $present = Get-LocalModelNames
    if (-not $present.Contains($model)) { throw "MODEL_NOT_PRESENT_AFTER_PULL: $model" }
}
$verified = Get-LocalModelNames
foreach ($model in $RequiredModels) {
    if (-not $verified.Contains($model)) { throw "MODEL_NOT_PRESENT_AFTER_PULL: $model" }
}
Write-Host 'LOCAL_MODELS_READY: 2/2' -ForegroundColor Green
