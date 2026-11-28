@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call setup.bat
.venv\Scripts\python.exe -m mineimator_mcp.desktop
