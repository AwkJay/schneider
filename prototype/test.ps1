# Runs the backend tests on Windows (after run.ps1 has set up .venv once).
Set-Location -Path (Join-Path $PSScriptRoot "backend")
& ..\.venv\Scripts\python.exe -m pytest -q
exit $LASTEXITCODE
