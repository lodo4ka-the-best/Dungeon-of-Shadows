@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Create it first:
    echo    uv venv --python 3.13 .venv
    echo    uv pip install --python .venv\Scripts\python.exe -r requirements.txt
    pause
    exit /b 1
)
".venv\Scripts\python.exe" main.py
if errorlevel 1 pause
