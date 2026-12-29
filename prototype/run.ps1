# FeederFlex on Windows (PowerShell 5.1 or 7). Sets up Python, builds the frontend when its
# source is newer than the last build, then serves http://localhost:8000
# Needs Python 3.11 to 3.13 ("py" launcher or python on PATH) and Node.js 20+ for the build.
# Run:  powershell -ExecutionPolicy Bypass -File run.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" } }

$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$marker = Join-Path $PSScriptRoot ".venv\feederflex-installed.txt"
$lock = Join-Path $PSScriptRoot "backend\requirements.lock"
if (-not (Test-Path $marker) -or ((Get-Item $lock).LastWriteTime -gt (Get-Item $marker).LastWriteTime)) {
    if (-not (Test-Path $venvPy)) {
        if (Get-Command py -ErrorAction SilentlyContinue) { & py -3 -m venv .venv }
        elseif (Get-Command python -ErrorAction SilentlyContinue) { & python -m venv .venv }
        else { throw "Python not found. Install Python 3.12 from python.org (tick 'Add to PATH')." }
        Check "Creating .venv"
    }
    & $venvPy -m pip install -q -r $lock
    Check "pip install"
    Set-Content -Path $marker -Value (Get-Date).ToString("s") -Encoding ascii
}

$dist = Join-Path $PSScriptRoot "frontend\dist\index.html"
$src = Get-ChildItem -Path (Join-Path $PSScriptRoot "frontend\src") -Recurse -File |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not (Test-Path $dist) -or ($src.LastWriteTime -gt (Get-Item $dist).LastWriteTime)) {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw "The screens need building and npm was not found. Install Node.js 20+ from nodejs.org."
    }
    Push-Location frontend
    try {
        npm install --silent; Check "npm install"
        npm run build; Check "npm run build"
    } finally { Pop-Location }
}

Set-Location backend
Write-Host "FeederFlex: open http://localhost:8000 (Ctrl+C to stop)"
& $venvPy run.py
