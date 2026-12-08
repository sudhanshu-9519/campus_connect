# One-time local setup on Windows (PowerShell). Run from the project root:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
# Safe to re-run: it reuses the venv, migrates, and re-seeds without duplicates.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path "venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv venv
}
$py = Join-Path $root "venv\Scripts\python.exe"

Write-Host "Installing backend dependencies..."
& $py -m pip install --disable-pip-version-check -q -r backend\requirements.txt
if ($LASTEXITCODE) { throw "pip install failed" }

if (-not (Test-Path "backend\.env")) { Copy-Item backend\.env.example backend\.env; Write-Host "Created backend\.env from .env.example" }

Push-Location backend
try {
    Write-Host "Migrating database..."
    & $py -m alembic upgrade head
    if ($LASTEXITCODE) { throw "migration failed" }
    Write-Host "Seeding demo data..."
    & $py -m app.seed --demo-docs
    if ($LASTEXITCODE) { throw "seed failed" }
} finally { Pop-Location }

Write-Host "Installing frontend dependencies..."
Push-Location frontend
try {
    npm ci --no-audit --no-fund
    if ($LASTEXITCODE) { throw "npm ci failed" }
} finally { Pop-Location }

Write-Host "`nSetup complete. Start the app with:  powershell -ExecutionPolicy Bypass -File scripts\dev.ps1"
