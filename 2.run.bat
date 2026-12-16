@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] No virtual environment found. Run 1.start.bat first.
  exit /b 1
)
if not exist "gods-eye-view\dist\index.html" (
  echo [ERROR] God's Eye View is not built. Run 1.start.bat first.
  exit /b 1
)
if not exist "GeoMarket-AI\data\processed\grid_features.csv" (
  echo [ERROR] The real dataset is missing: GeoMarket-AI\data\processed\grid_features.csv
  exit /b 1
)

rem Real data only: the API loads data\processed and never falls back to synthetic data.
set GEOMARKET_BOOT_SOURCE=processed

echo Starting GeoMarket AI API on http://127.0.0.1:8000 ...
start "GeoMarket AI API (port 8000)" /min cmd /c ".venv\Scripts\python.exe -m uvicorn --app-dir GeoMarket-AI api.main:app --host 127.0.0.1 --port 8000"

echo Starting God's Eye View (production build) on http://127.0.0.1:4173 ...
pushd gods-eye-view
start "God's Eye View (port 4173)" /min cmd /c "npm run preview -- --host 127.0.0.1 --port 4173 --strictPort"
popd

echo Waiting for both servers ...
timeout /t 10 /nobreak >nul

start "" "http://127.0.0.1:4173/#v=2&lat=20.2961&lon=85.8245&alt=22000&heading=360&pitch=-90&roll=0&map=esri-imagery&l=03"
start "" "http://127.0.0.1:8000/ui/"

echo.
echo ============================================================
echo  Globe:      http://127.0.0.1:4173   (GeoMarket layer is on)
echo  Web app:    http://127.0.0.1:8000/ui/
echo  API docs:   http://127.0.0.1:8000/docs
echo  Stop: close the two minimised server windows.
echo ============================================================
endlocal
