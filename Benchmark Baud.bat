@echo off
setlocal
title Microcraft Baud Benchmark
cd /d "%~dp0" || exit /b 1
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start_microcraft.ps1" -Benchmark
set "result=%errorlevel%"
pause
exit /b %result%
