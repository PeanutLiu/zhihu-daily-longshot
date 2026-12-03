@echo off
rem ============================================================
rem  Zhihu Daily Collector - launcher for Grok Bot / any agent
rem  Runs run_daily.ps1 in background and returns immediately.
rem  Usage:  double-click this file, or run it from any agent shell.
rem  Logs:   D:\zibmeiti\zhihu-shot\logs\run_YYYYMMDD_HHMM.log
rem ============================================================
setlocal
set "PS1=%~dp0run_daily.ps1"
if not exist "%PS1%" (
  echo [zhihu] run_daily.ps1 not found at %PS1%
  exit /b 1
)
start "" powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%PS1%"
echo [zhihu] started in background
echo [zhihu] log dir: %~dp0logs
exit /b 0
