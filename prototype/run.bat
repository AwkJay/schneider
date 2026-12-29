@echo off
rem FeederFlex on Windows: double-click or run from cmd. Serves http://localhost:8000
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run.ps1"
if errorlevel 1 (
  echo.
  echo FeederFlex stopped with an error, see above.
  pause
)
