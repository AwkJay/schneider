# Regenerates docs\feeder_results.txt on Windows (about 2 minutes), written as UTF-8.
$ErrorActionPreference = "Stop"
Set-Location -Path (Join-Path $PSScriptRoot "backend")
$env:PYTHONPATH = "."
$out = & ..\.venv\Scripts\python.exe scripts\results_feeder.py
if ($LASTEXITCODE -ne 0) { throw "results_feeder.py failed" }
[System.IO.File]::WriteAllLines((Join-Path $PSScriptRoot "docs\feeder_results.txt"), $out, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Wrote docs\feeder_results.txt"
