@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating local Python environment...
  py -m venv .venv || exit /b 1
)
".venv\Scripts\python.exe" -c "import mineimator_mcp" >nul 2>nul
if errorlevel 1 (
  echo Installing Mine-imator AI Bridge dependencies. This may take a minute...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip || exit /b 1
  ".venv\Scripts\python.exe" -m pip install --no-cache-dir --retries 5 --timeout 60 -e ".[dev]" || (
    echo.
    echo Setup failed. Check your internet connection, then run start.bat again.
    exit /b 1
  )
)
.venv\Scripts\python.exe -m mineimator_mcp.cli serve
