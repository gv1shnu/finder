@echo off
REM Launcher (Windows): runs finder from the installer's Python or the project venv.
REM Put this folder on your PATH, then call: finder "open up valorant"
setlocal
set "DIR=%~dp0"
set "PYTHONPATH=%DIR%"
set "PY=%DIR%runtime\python\python.exe"
if not exist "%PY%" set "PY=%DIR%.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m finderapp %*
exit /b %ERRORLEVEL%
