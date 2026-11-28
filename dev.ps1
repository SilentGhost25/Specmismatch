# ConstructGraph Pro - Quick Launch Script for PowerShell
[CmdletBinding()]
param(
    [switch]$Rebuild,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArgs
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "ConstructGraph Pro: Starting Unified Development Server..." -ForegroundColor Cyan

$PythonBin = "python"
if (Test-Path "$Root\.venv\Scripts\python.exe") {
    $PythonBin = "$Root\.venv\Scripts\python.exe"
} elseif (Test-Path "C:\Python314\python.exe") {
    $PythonBin = "C:\Python314\python.exe"
}

$AllArgs = @()
if ($Rebuild) { $AllArgs += "--rebuild" }
if ($RemainingArgs) { $AllArgs += $RemainingArgs }

& $PythonBin "$Root\run.py" @AllArgs
