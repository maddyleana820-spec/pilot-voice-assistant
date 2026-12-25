@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto fail
.venv\Scripts\python.exe -m pip install --target .dml --upgrade --no-deps onnxruntime-directml==1.24.4 || goto fail
.venv\Scripts\python.exe accelerator.py dml || goto fail
pause
exit /b 0
:fail
echo Check AMD graphics drivers and run Setup.cmd first. Start-CPU.cmd remains available.
pause
exit /b 1
