@echo off
if not exist "%~dp0runtime\python\python.exe" (
  echo Run "Install Finder (Windows).bat" first.
  pause
  exit /b 1
)
call "%~dp0finder.bat" --interactive
pause
