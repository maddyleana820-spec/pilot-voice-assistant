@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe soft.py || goto fail
.venv\Scripts\python.exe hearing.py || echo Noise removal is missing. Run Update-Pilot.cmd again later.
.venv\Scripts\python.exe emotive.py || echo The expressive voice is missing. Run this file again later.
set MODEL=qwen3.5:9b
for /f %%m in ('.venv\Scripts\python.exe -c "import commands; print(commands.order()[0])"') do set MODEL=%%m
where ollama >nul 2>nul && ollama pull %MODEL%
.venv\Scripts\python.exe -c "import win32crypt, msal, google_auth_oauthlib, companion; from avatar import Avatar; Avatar()" || goto fail
echo Ready. Double-click Start.cmd.
pause
exit /b 0
:setup
echo No existing installation found. Run Setup.cmd instead.
pause
exit /b 1
:fail
echo Check your network and that all files were extracted.
pause
exit /b 1
