@echo off
chcp 65001 >nul
cd /d "%~dp0..\.."
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3 not found. Install it from https://www.python.org/downloads/
  pause
  exit /b 1
)
py -3 -m ios6box gui
if errorlevel 1 pause
