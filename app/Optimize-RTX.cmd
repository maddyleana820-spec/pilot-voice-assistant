@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto fail
.venv\Scripts\python.exe -m pip install coloredlogs sympy || goto fail
.venv\Scripts\python.exe -m pip install --target .gpu --upgrade --no-deps "nvidia-cuda-nvrtc-cu12>=12.8,<13" "nvidia-cuda-runtime-cu12>=12.8,<13" "nvidia-cufft-cu12>=11.3,<12" "nvidia-curand-cu12>=10.3,<11" "nvidia-cublas-cu12>=12.8,<13" "nvidia-cudnn-cu12>=9.8,<10" onnxruntime-gpu==1.23.2 || goto fail
.venv\Scripts\python.exe accelerator.py || goto fail
pause
exit /b 0
:fail
echo Optimization failed. Run Setup.cmd first. CPU mode is available through Start-CPU.cmd.
pause
exit /b 1
