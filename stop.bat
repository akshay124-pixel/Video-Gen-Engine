@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import http.client as h;c=h.HTTPConnection('127.0.0.1',8765,timeout=5);c.request('POST','/api/shutdown',headers={'x-studio':'local'});r=c.getresponse();print(r.read());exit(r.status!=200)"
