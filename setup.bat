@echo off
setlocal
cd /d "%~dp0"
echo [1/5] Checking FFmpeg, Node.js and Python
ffmpeg -version >nul 2>&1 || goto media
ffprobe -version >nul 2>&1 || goto media
if not exist studio-data mkdir studio-data
node -v >nul 2>&1 || goto node
call npm -v >nul 2>&1 || goto node
if exist .venv\Scripts\python.exe goto packages
rem Prefer the signed python.org build: Smart App Control can block the unsigned uv build.
py -3.12 -c "import sqlite3" >nul 2>&1
if errorlevel 1 (
 uv venv --python 3.12 --seed .venv || goto python
) else (
 py -3.12 -m venv .venv || exit /b 1
)
:packages
echo [2/5] Installing Python packages
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt || exit /b 1
echo [3/5] Building the dashboard
call npm ci --no-audit --no-fund || exit /b 1
call npm run build || exit /b 1
echo [4/5] Downloading local models
.venv\Scripts\python.exe download_model.py --if-missing || exit /b 1
echo [5/5] Verifying the installation
call "%~dp0doctor.bat" || exit /b 1
echo.
echo Setup complete. Run start.bat to open the studio.
exit /b 0
:media
echo FFmpeg 8+ full build is missing. Run: winget install Gyan.FFmpeg
echo Then open a new terminal and run setup.bat again.
exit /b 1
:node
echo Node.js is missing. Run: winget install OpenJS.NodeJS.LTS
echo Then open a new terminal and run setup.bat again.
exit /b 1
:python
echo Python 3.12 is missing. Run: winget install Python.Python.3.12
echo Then open a new terminal and run setup.bat again.
exit /b 1
