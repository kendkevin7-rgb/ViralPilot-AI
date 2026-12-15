$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $root "frontend")

if (-not (Test-Path "node_modules")) {
    throw "Frontend dependencies are not installed. Run 'npm install' in frontend/ first."
}

npm run dev
