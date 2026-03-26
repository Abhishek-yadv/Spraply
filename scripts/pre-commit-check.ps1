Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host 'Running pre-commit checks for both backend and frontend...' -ForegroundColor Cyan

Write-Host 'Running backend checks via pre-commit...' -ForegroundColor Cyan
pre-commit run --all-files

Write-Host 'Running frontend linting...' -ForegroundColor Cyan
Set-Location (Join-Path $ProjectRoot 'frontend')
pnpm run lint

Write-Host 'All linting checks passed!' -ForegroundColor Green