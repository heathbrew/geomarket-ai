@echo off
setlocal
cd /d "%~dp0"
rem Previews the static site exactly as GitHub Pages will serve it (frontend + Models), without any API server.
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Run 1.start.bat first.
  exit /b 1
)
if exist "_site" rmdir /s /q "_site"
mkdir "_site"
xcopy /e /i /q /y "Deployments" "_site" >nul
xcopy /e /i /q /y "Models" "_site\Models" >nul
if exist "_site\tests" rmdir /s /q "_site\tests"
echo Static site: http://127.0.0.1:8080/   (Ctrl+C to stop)
start "" "http://127.0.0.1:8080/"
".venv\Scripts\python.exe" -m http.server 8080 --bind 127.0.0.1 --directory _site
endlocal
