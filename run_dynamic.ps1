<#
.SYNOPSIS
    SpecMismatch / ConstructGraph Pro — Dynamic Port Windows Runner (PowerShell)
.DESCRIPTION
    Dynamically allocates free ports for both FastAPI backend and Vite frontend,
    starts both services, streams telemetry, and terminates cleanly on Ctrl+C.
#>

[CmdletBinding()]
param(
    [switch]$Rebuild,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArgs
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Resolve Python interpreter
$PythonBin = "python"
if (Test-Path "$ScriptDir\.venv\Scripts\python.exe") {
    $PythonBin = "$ScriptDir\.venv\Scripts\python.exe"
} elseif (Test-Path "C:\Python314\python.exe") {
    $PythonBin = "C:\Python314\python.exe"
}

$AllArgs = @()
if ($Rebuild) { $AllArgs += "--rebuild" }
if ($RemainingArgs) { $AllArgs += $RemainingArgs }

Write-Host ">>> Starting SpecMismatch from $ScriptDir with $PythonBin" -ForegroundColor Cyan
Set-Location $ScriptDir
& $PythonBin "$ScriptDir\run.py" @AllArgs
