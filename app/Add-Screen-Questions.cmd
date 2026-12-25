@echo off
echo This downloads the Qwen3-VL 4B vision model, about 3.3 GB. Open Ollama first.
where ollama >nul 2>nul || goto fail
ollama pull qwen3-vl:4b-instruct || goto fail
echo Ready. Ask Pilot, what does this error mean?
pause
exit /b 0
:fail
echo Download failed. Open Ollama, check your internet connection and try again.
pause
exit /b 1
