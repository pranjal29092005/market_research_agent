@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1"
if errorlevel 1 (
  echo Talent Market Scout did not start. Check the message above and logs\.
  exit /b 1
)
exit /b 0

