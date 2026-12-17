@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10 or newer, then try again.
  pause
  exit /b 1
)
start "TraceWave Local Server" /D "%~dp0" python webapp\server.py
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8765"
