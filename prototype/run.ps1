# FeederFlex on Windows (PowerShell 5.1 or 7). Sets up Python, builds the frontend when its
# source is newer than the last build, then serves http://localhost:8000
# Needs Python 3.12 or 3.13 ("py" launcher or python on PATH) and Node.js 20.19+ or 22.12+ for the build.
# Run:  powershell -ExecutionPolicy Bypass -File run.ps1
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" } }

$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$marker = Join-Path $PSScriptRoot ".venv\feederflex-installed.txt"
$lock = Join-Path $PSScriptRoot "backend\requirements.lock"
if (-not (Test-Path $marker) -or ((Get-Item $lock).LastWriteTime -gt (Get-Item $marker).LastWriteTime)) {
    if (-not (Test-Path $venvPy)) {
        $made = $false
        if (Get-Command py -ErrorAction SilentlyContinue) {
            foreach ($v in @("3.13", "3.12")) {
                $ErrorActionPreference = "Continue"      # the probe writes to stderr when that version is missing
                & py "-$v" -c "import sys" *> $null
                $ok = ($LASTEXITCODE -eq 0)
                $ErrorActionPreference = "Stop"
                if ($ok) { & py "-$v" -m venv .venv; Check "Creating .venv"; $made = $true; break }
            }
        }
        if (-not $made -and (Get-Command python -ErrorAction SilentlyContinue)) {
            $ver = & python -c "import sys; print('%d.%d' % sys.version_info[:2])"
            if ($ver -in @("3.12", "3.13")) { & python -m venv .venv; Check "Creating .venv"; $made = $true }
        }
        if (-not $made) { throw "Python 3.12 or 3.13 not found. Install Python 3.13 from python.org (tick 'Add to PATH')." }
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
        npm ci --silent; Check "npm ci"
        npm run build; Check "npm run build"
    } finally { Pop-Location }
}

Set-Location backend
Write-Host "FeederFlex: open http://localhost:8000 (Ctrl+C to stop)"
& $venvPy run.py
exit $LASTEXITCODE
