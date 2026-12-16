@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  GeoMarket AI - one-time setup (Windows)
echo ============================================================

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python 3.11 or newer was not found on PATH.
  exit /b 1
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
  echo [ERROR] Python 3.11 or newer is required.
  exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js 24 or newer was not found on PATH.
  exit /b 1
)
for /f %%v in ('node -p "process.versions.node.split('.')[0]"') do set NODE_MAJOR=%%v
if %NODE_MAJOR% LSS 24 (
  echo [ERROR] Node.js 24 or newer is required, found %NODE_MAJOR%.
  exit /b 1
)

echo.
echo [1/4] Creating the Python virtual environment in .venv ...
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 exit /b 1
)

echo.
echo [2/4] Installing Python requirements ...
call ".venv\Scripts\python.exe" -m pip install --upgrade pip
call ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

echo.
echo [3/4] Installing God's Eye View dependencies ...
pushd gods-eye-view
call npm ci --ignore-scripts --no-audit --no-fund
if errorlevel 1 ( popd & exit /b 1 )

echo.
echo [4/4] Building God's Eye View for production ...
call npm run build
if errorlevel 1 ( popd & exit /b 1 )
popd

echo.
echo ============================================================
echo  Setup complete. Start the project with 2.run.bat
echo ============================================================
endlocal
