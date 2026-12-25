@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto setup
set "PILOT_HOME=%CD%"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $h=$env:PILOT_HOME; $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Pilot.lnk')); $s.TargetPath=Join-Path $h '.venv\Scripts\pythonw.exe'; $s.Arguments='live.py'; $s.WorkingDirectory=$h; $s.IconLocation=(Join-Path $h 'pilot.ico')+',0'; $s.Description='Pilot voice assistant'; $s.Save()" || goto fail
echo Ready. Double-click Pilot on your desktop.
pause
exit /b 0
:setup
echo Run Setup.cmd first.
pause
exit /b 1
:fail
echo The shortcut could not be created.
pause
exit /b 1
