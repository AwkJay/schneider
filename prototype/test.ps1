# Runs the backend tests on Windows (after run.ps1 has set up .venv once).
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py)) { Write-Error "No .venv yet: run run.ps1 once first."; exit 1 }
Set-Location -LiteralPath (Join-Path $PSScriptRoot "backend")
& $py -m pytest -q
exit $LASTEXITCODE
