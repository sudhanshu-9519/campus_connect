# Start the backend (new window) and the frontend (this window) for local development.
#   powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
# Close the backend window (or press Ctrl+C in it) to stop the API.
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root "venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Error "Run scripts\setup.ps1 first."; exit 1 }

Start-Process -FilePath $py -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000" `
    -WorkingDirectory (Join-Path $root "backend")
Write-Host "Backend starting on http://127.0.0.1:8000 (separate window)."
Write-Host "Frontend: http://localhost:5173  - sign in with admin@campus.local / Admin@1234"
Set-Location (Join-Path $root "frontend")
npm run dev
