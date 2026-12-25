# Pilot for Windows 10 and 11

Pilot turns English voice commands into desktop actions. It uses pretrained models. No training, API key or cloud inference is required.

## First run

1. Download the project into a writable folder and open its **app** folder. Install [Python 3.12 for Windows x64](https://www.python.org/downloads/release/python-31210/) with the Python launcher and Tcl/Tk enabled. Use the standard installer defaults.
2. Double-click **Setup.cmd** with an internet connection. It installs packages in a private .venv and downloads Whisper base.en into your user cache. Keep the window open until it says Ready. Run as a normal user.
3. Double-click **Classic.cmd**. Leave **Preview only** checked. Hold **F8**, wait for Listening, say “open calculator” and release. Check that the preview matches. You can also type into the box and press Enter.
4. Uncheck **Preview only** and repeat. Check the plan and tap **F9** within 30 seconds. Calculator should open. Press **Esc** to cancel a pending plan or stop between actions. Already sent inputs cannot be undone.
5. For typing, open a blank Notepad document and click in it. Hold F8 and say “type this is a test”. Release, review and tap F9 with Notepad focused. Pilot sends one line without pressing Enter.

## Optional local AI

Install [Ollama for Windows](https://ollama.com/download/windows) and open it. Run the following in PowerShell while online.

    ollama pull qwen2.5:7b

Check **Use Ollama for other requests**. Try “Could you bring up my calculator?” or “What is a GPU?” Answers appear as text. Ollama receives only unrecognized command transcripts or typed requests via 127.0.0.1. AI plans have up to five built-in actions and always need F9 outside preview. Start menu shortcuts, pointer moves and dictation use direct commands only.

Whisper runs locally on the CPU in INT8 mode. Exact commands skip the language model. Ollama can use an NVIDIA graphics card automatically with current NVIDIA drivers. After an AI request, run `ollama ps` and check the PROCESSOR column. The first request may be slower as the model loads. Pilot requests a 15-minute keep-alive. No recordings are saved by Pilot. Apps you open can still use the internet.

## Controls and limits

- **Command list** shows exact phrases including installed Start menu .lnk names. Only approve trusted shortcuts. “Open browser” opens Edge. Folder commands assume standard home folders.
- Try “switch windows”, “volume up”, “move right 200”, “scroll down”, “double click”, “new tab”, “select all” or “save”. Movement takes 1–1500 pixels in one direction.
- **Run simple voice controls immediately** skips F9 for exact built-in open, media, scroll and basic window commands when preview is off. Leave it off until recognition is reliable.
- Pilot cannot see your screen, check which control has focus, or verify success. Keyboard actions go to the active window and clicks go to the pointer. Review every step. Multi-action plans wait about 0.75 seconds between actions and can outpace an app. Use single steps for sensitive work. Avoid terminals, password fields and payment screens.
- F8, F9 and Esc are monitored while Pilot runs and can also trigger shortcuts in the focused app, even in preview. Use a blank desktop for initial testing. Some laptops need Fn or Fn Lock. Close Pilot to stop monitoring.
- Recognition uses the default microphone for up to 15 seconds. Enable microphone access for desktop apps in Windows privacy settings. If the microphone cannot open at 16 kHz, try another input device. Text commands work without a mic.
- If a DLL is missing install the [Microsoft Visual C++ x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe) and rerun Setup.cmd. If Ollama is unavailable, uncheck its box. If desktop input fails, check that the target app is active, the pointer is away from screen corners and the target is running without elevation.
- Pilot cannot bypass Windows security prompts or control the lock screen. It provides no arbitrary shell execution. 
