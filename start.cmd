@echo off
rem Start Clipr Studio (API, worker and web interface). Extra arguments pass through, e.g. start.cmd --check
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m studio %*
) else (
  python -m studio %*
)
exit /b %ERRORLEVEL%
