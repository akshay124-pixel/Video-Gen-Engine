@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not exist dist\index.html (
 echo Run setup.bat first
 exit /b 1
)
"%PY%" server.py
exit /b %errorlevel%
