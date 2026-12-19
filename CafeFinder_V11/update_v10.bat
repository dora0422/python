@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=%USERPROFILE%\Downloads\CafeFinder\.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"
set "TARGET=%USERPROFILE%\Downloads\CafeFinder_V7\CafeFinder"
if not exist "%TARGET%\source_cache.py" (
  echo Existing V10 folder not found.
  set /p "TARGET=Enter your existing CafeFinder V10 project folder: "
)
"%PYTHON_EXE%" "%~dp0update_v10.py" "%TARGET%"
if errorlevel 1 (
  pause
  exit /b 1
)
cd /d "%TARGET%"
"%PYTHON_EXE%" -m streamlit run app.py
pause
