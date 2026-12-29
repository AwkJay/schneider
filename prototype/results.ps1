# Regenerates docs\feeder_results.txt on Windows (about 3 minutes), written as UTF-8 with LF line endings
# so git shows only the lines whose numbers changed.
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Join-Path $PSScriptRoot "backend")
$env:PYTHONPATH = "."
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)   # read Python's output as UTF-8
$out = & ..\.venv\Scripts\python.exe scripts\results_feeder.py
if ($LASTEXITCODE -ne 0) { throw "results_feeder.py failed" }
$text = ($out -join "`n") + "`n"
[System.IO.File]::WriteAllText((Join-Path $PSScriptRoot "docs\feeder_results.txt"), $text, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Wrote docs\feeder_results.txt. 'git diff docs\feeder_results.txt' shows what moved."
