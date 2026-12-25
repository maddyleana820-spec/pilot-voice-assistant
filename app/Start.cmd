@echo off
cd /d "%~dp0"
set HF_HUB_OFFLINE=1
if not exist "voices\en_US-amy-medium.onnx" goto setup
if not exist ".venv\Scripts\pythonw.exe" goto setup
start "" ".venv\Scripts\pythonw.exe" live.py
exit /b
:setup
echo Run Setup.cmd first.
pause
