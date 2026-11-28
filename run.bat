@echo off
setlocal enabledelayedexpansion
title SpecMismatch / ConstructGraph Pro - Unified Development Runner

echo ======================================================================
echo  SpecMismatch / ConstructGraph Pro - Launching Dual Unified Server
echo ======================================================================

set "SCRIPT_DIR=%~dp0"

:: Resolve Python binary
set "PYTHON_BIN=python"
if exist "%SCRIPT_DIR%.venv\Scripts\python.exe" (
    set "PYTHON_BIN=%SCRIPT_DIR%.venv\Scripts\python.exe"
) else if exist "C:\Python314\python.exe" (
    set "PYTHON_BIN=C:\Python314\python.exe"
)

echo Python: %PYTHON_BIN%
cd /d "%SCRIPT_DIR%"
"%PYTHON_BIN%" "%SCRIPT_DIR%run.py" %*

if %ERRORLEVEL% neq 0 (
    echo.
    echo [Server terminated with code %ERRORLEVEL%]
    pause
)
