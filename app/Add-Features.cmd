@echo off
cd /d "%~dp0"
if not defined PILOT_PYTHON set "PILOT_PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PILOT_PYTHON%" goto setup
echo This adds bigger open-source projects to Pilot. Each gets its own folder in addons.
echo Names: web, reader, camera, cosyvoice, phone. Without a name, the first three are added.
"%PILOT_PYTHON%" -B addons.py %* || goto fail
echo Done. Close Pilot from its menu and start it again.
pause
exit /b 0
:setup
echo Run Setup.cmd first.
pause
exit /b 1
:fail
echo That didn't finish. Run this again, it continues where it stopped.
pause
exit /b 1
