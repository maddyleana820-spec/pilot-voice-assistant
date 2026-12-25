@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
.venv\Scripts\python.exe -m pip install "PySide6-Essentials>=6.7,<7" || goto fail
.venv\Scripts\python.exe -c "from companion import Companion; from avatar import Avatar; Avatar()" || goto fail
echo Ready. Double-click Start.cmd.
pause
exit /b 0
:setup
echo No existing installation found. Run Setup.cmd instead.
pause
exit /b 1
:fail
echo Check your internet connection and make sure the robot folder was extracted.
pause
exit /b 1
