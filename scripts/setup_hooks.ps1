<#
One-command activation of local git guardrail hooks on Windows PowerShell.
Logs setup status in IST and returns non-zero if configuration fails.
#>
$ErrorActionPreference = "Stop"
$ist = [TimeZoneInfo]::FindSystemTimeZoneById("India Standard Time")
$timer = [Diagnostics.Stopwatch]::StartNew()

# Write one structured hook setup event using the process-local IST timezone.
function Write-Step([string]$status, [string]$message, [Nullable[long]]$durationMs = $null) {
    $timestamp = [TimeZoneInfo]::ConvertTime([DateTimeOffset]::UtcNow, $ist).ToString("yyyy-MM-ddTHH:mm:sszzz")
    $event = [ordered]@{ timestamp_ist = $timestamp; status = "[$status]"; step = "hooks.setup"; message = $message }
    if ($null -ne $durationMs) { $event.duration_ms = $durationMs }
    Write-Output ($event | ConvertTo-Json -Compress)
}

Write-Step "START" "validate_hook_files"

if (-not (Test-Path ".githooks/pre-commit") -or -not (Test-Path ".githooks/pre-push")) {
    Write-Step "FAIL" "required_hook_file_missing" $timer.ElapsedMilliseconds
    Write-Error "Missing .githooks/pre-commit or .githooks/pre-push. Run from the repository root."
    exit 1
}

git config core.hooksPath .githooks
if ($LASTEXITCODE -ne 0) {
    Write-Step "FAIL" "git_config_failed" $timer.ElapsedMilliseconds
    exit $LASTEXITCODE
}

Write-Step "OK" "hooks_activated" $timer.ElapsedMilliseconds
Write-Output "Activated repo git hooks: core.hooksPath = .githooks"
Write-Output "  - pre-commit: secrets, JSON syntax, retired Gemini IDs, doctor"
Write-Output "  - pre-push  : python -m pytest -q"
