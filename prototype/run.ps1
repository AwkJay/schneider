# FeederFlex on Windows (PowerShell). Builds the frontend if needed, then serves http://localhost:8000
# Needs Python 3.11+ ("py" launcher or python on PATH) and, only for the first build, Node.js 20+.
# Run:  powershell -ExecutionPolicy Bypass -File run.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$py = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    & $py -m venv .venv
    & .venv\Scripts\python.exe -m pip install -q -r backend\requirements.txt
}
if (-not (Test-Path "frontend\dist\index.html")) {
    Push-Location frontend
    npm install --silent
    npm run build
    Pop-Location
}
Set-Location backend
& ..\.venv\Scripts\python.exe run.py
