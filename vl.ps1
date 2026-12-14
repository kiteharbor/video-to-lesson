# Runs vl.py in the tool's own venv: `pwsh vl.ps1 fetch <url>` (Windows, or PowerShell anywhere).
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    $python = Join-Path $PSScriptRoot '.venv/bin/python'
}
if (-not (Test-Path $python)) {
    Write-Error "No venv yet. Set it up first: see README.md, 'Setup'."
}
$env:PYTHONUTF8 = '1'
& $python (Join-Path $PSScriptRoot 'vl.py') @args
exit $LASTEXITCODE
