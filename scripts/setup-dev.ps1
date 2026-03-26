Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $PSScriptRoot

function Write-Info([string]$Message) {
    Write-Host $Message -ForegroundColor Cyan
}

function Write-Ok([string]$Message) {
    Write-Host $Message -ForegroundColor Green
}

function Write-Warn([string]$Message) {
    Write-Host $Message -ForegroundColor Yellow
}

function Require-Command([string]$Command, [string]$InstallMessage) {
    if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) {
        throw $InstallMessage
    }
}

function Ensure-EnvFile([string]$TargetPath, [string]$ExamplePath) {
    if (Test-Path $TargetPath) {
        Write-Ok "Found $(Split-Path -Leaf $TargetPath)"
        return
    }

    if (Test-Path $ExamplePath) {
        Copy-Item $ExamplePath $TargetPath
        Write-Ok "Created $(Split-Path -Leaf $TargetPath) from $(Split-Path -Leaf $ExamplePath)"
        return
    }

    Write-Warn "$(Split-Path -Leaf $ExamplePath) not found. Create $(Split-Path -Leaf $TargetPath) manually if needed."
}

Write-Info 'Spraply Development Setup'
Write-Host ''
Write-Info 'Checking prerequisites...'

Require-Command py "Python launcher 'py' was not found. Install Python 3.13 first."
& py -3.13 --version | Out-Null
Write-Ok 'Python 3.13 detected'

Require-Command node 'Node.js 20+ was not found. Install Node.js first.'
Write-Ok "Node.js $(& node --version)"

if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) {
    Write-Warn 'pnpm not found. Installing via Corepack...'
    corepack enable
    corepack prepare pnpm@latest --activate
}
Write-Ok "pnpm $(& pnpm --version)"

if (Get-Command docker -ErrorAction SilentlyContinue) {
    Write-Ok "$(& docker --version)"
} else {
    Write-Warn 'Docker not found. Docker is required for local infrastructure services.'
}

Write-Host ''
Write-Info 'Setting up FastAPI backend...'
Set-Location (Join-Path $ProjectRoot 'backend')
Ensure-EnvFile -TargetPath '.env' -ExamplePath '.env.example'
Write-Info 'Installing backend dependencies...'
& py -3.13 -m pip install -e .
Write-Ok 'FastAPI backend setup complete'

Write-Host ''
Write-Info 'Setting up frontend...'
Set-Location (Join-Path $ProjectRoot 'frontend')
Ensure-EnvFile -TargetPath '.env' -ExamplePath '.env.example'
Write-Info 'Installing frontend dependencies...'
pnpm install
Write-Ok 'Frontend setup complete'

Write-Host ''
Write-Info 'Setting up Docker services...'
Set-Location (Join-Path $ProjectRoot 'docker')
Ensure-EnvFile -TargetPath '.env.local' -ExamplePath '.env.example'

Write-Host ''
Write-Ok 'Development environment setup complete'
Write-Host ''
Write-Info 'Next steps:'
Write-Host '1. Start Docker services: cd docker; docker compose -f docker-compose.local.yml up -d'
Write-Host '2. Run database migrations: cd backend; alembic upgrade head'
Write-Host '3. Start backend: cd backend; uvicorn app.main:app --reload --host 0.0.0.0 --port 8000'
Write-Host '4. Start frontend: cd frontend; pnpm run dev'