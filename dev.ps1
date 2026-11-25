# ConstructGraph Pro - Quick Launch Script for PowerShell
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "ConstructGraph Pro: Starting Unified Development Server..." -ForegroundColor Cyan

if (Test-Path "$Root\.venv\Scripts\python.exe") {
    & "$Root\.venv\Scripts\python.exe" "$Root\run.py"
} else {
    python "$Root\run.py"
}
