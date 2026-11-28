@echo off
setlocal
cd /d "%~dp0backend"

if not exist ".venv\Scripts\python.exe" (
  echo CyberShield virtual environment was not found.
  echo Run the setup command from README.md first.
  pause
  exit /b 1
)

echo Starting CyberShield at http://127.0.0.1:5055
echo Keep this window open while using the website.
echo Press Ctrl+C to stop the server.
echo.
".venv\Scripts\python.exe" -m flask --app app run --host 127.0.0.1 --port 5055

echo.
echo CyberShield server stopped.
pause
