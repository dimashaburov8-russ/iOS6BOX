# Launch the iOS 6 Box activator (Windows x86-64).
# Run: powershell -ExecutionPolicy Bypass -File .\Start-iOS6.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { throw "Python 3 is required: https://www.python.org/downloads/" }

& py -3 -m ios6box gui
if ($LASTEXITCODE -ne 0) { throw "iOS 6 Box exited with code $LASTEXITCODE" }
