# One-command activation of local git guardrail hooks on Windows PowerShell
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".githooks/pre-commit") -or -not (Test-Path ".githooks/pre-push")) {
    Write-Error "Missing .githooks/pre-commit or .githooks/pre-push. Run from the repository root."
    exit 1
}

git config core.hooksPath .githooks
Write-Host "Activated repo git hooks: core.hooksPath = .githooks" -ForegroundColor Green
Write-Host "  - pre-commit: secrets, JSON syntax, retired Gemini IDs, doctor"
Write-Host "  - pre-push  : python -m pytest -q"
