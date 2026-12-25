@echo off
cd /d "%~dp0"
py -3.12 -c "import os,sys; sys.exit(len(os.getcwd())>120)" || goto location
py -3.12 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install --upgrade pip || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('base.en',device='cpu',compute_type='int8')" || goto fail
where nvidia-smi >nul 2>nul && .venv\Scripts\python.exe -m pip install nvidia-cublas-cu12==12.9.2.10 && .venv\Scripts\python.exe -c "from faster_whisper.utils import download_model; download_model('large-v3-turbo')"
if not exist voices mkdir voices
if not exist Library mkdir Library
.venv\Scripts\python.exe soft.py || goto fail
.venv\Scripts\python.exe hearing.py || echo Noise removal is missing. Run Update-Pilot.cmd again later.
.venv\Scripts\python.exe emotive.py || echo The expressive voice is missing. Run Update-Pilot.cmd later to try again.
.venv\Scripts\python.exe natural.py --install || goto fail
.venv\Scripts\python.exe install_voices.py || goto fail
.venv\Scripts\python.exe -c "from piper import PiperVoice; PiperVoice.load('voices/en_US-amy-medium.onnx'); import sounddevice, PySide6.QtWidgets, mcp" || goto fail
where ollama >nul 2>nul || goto missing
set MODEL=qwen3.5:9b
for /f %%m in ('.venv\Scripts\python.exe -c "import commands; print(commands.order()[0])"') do set MODEL=%%m
ollama pull %MODEL% || goto missing
echo Ready. Double-click Start.cmd to launch Pilot.
pause
exit /b 0
:missing
echo Install and open Ollama from https://ollama.com/download/windows and rerun Setup.cmd.
echo Voice commands work without Ollama, but conversations need it.
pause
exit /b 1
:location
echo Python 3.12 is missing, or this folder's path is too long for the robot window to load.
echo Install Python 3.12 x64 with the py launcher, or move Pilot to a short path such as %USERPROFILE%\Pilot.
pause
exit /b 1
:fail
echo Setup failed. Check the error above and install Python 3.12 x64 with the py launcher.
pause
exit /b 1
