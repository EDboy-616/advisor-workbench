@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pwsh >nul 2>nul
if not errorlevel 1 (
  pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0core\stop.ps1"
  timeout /t 2 >nul
  exit /b 0
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0core\stop.ps1"
timeout /t 2 >nul
