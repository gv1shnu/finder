@echo off
REM Convenience launcher (Windows) — runs finder from the project venv.
REM Put this folder on your PATH, then call: finder "open up valorant"
setlocal
set "DIR=%~dp0"
set "PY=%DIR%.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m finderapp %*
endlocal
