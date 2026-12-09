@echo off
REM PharmaCare DBMS - double-click to start the website.
REM First run: creates the .venv folder and installs Flask (needs internet once).
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv || (echo Python 3 is not installed or not on PATH. & pause & exit /b 1)
    ".venv\Scripts\python" -m pip install -r requirements.txt || (echo Package install failed. & pause & exit /b 1)
)

echo.
echo PharmaCare DBMS is starting at http://127.0.0.1:5000
echo First time? You will be asked to create the admin account.
echo Press Ctrl+C in this window to stop the server.
echo.
start "" http://127.0.0.1:5000
".venv\Scripts\python" app.py
pause
