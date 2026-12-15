$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $root "backend")

$python = Join-Path (Get-Location) ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Backend virtualenv not found. Run the backend setup steps in README.md first."
}

& $python -m uvicorn app.main:app --reload --port 8000
