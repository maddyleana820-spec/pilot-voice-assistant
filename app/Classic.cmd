@echo off
cd /d "%~dp0"
set HF_HUB_OFFLINE=1
.venv\Scripts\python.exe pilot.py
if errorlevel 1 pause
