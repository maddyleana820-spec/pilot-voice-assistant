# Contributing

Bug reports, ideas and pull requests are welcome.

## Report a problem

Open an [issue](https://github.com/maddyleana820-spec/pilot-voice-assistant/issues) and say what you said, what Pilot heard or did, and what you expected. Add your Windows version and graphics card. Read `app\diagnostics.log` before you attach it, and remove anything private.

For security problems see [SECURITY.md](SECURITY.md) instead.

## Work on the code

Run `app\Setup.cmd` once, or install only the libraries if you don't need the voices and models:

```powershell
py -3.12 -m venv app\.venv
app\.venv\Scripts\python.exe -m pip install -r app\requirements.txt ruff
```

Before you open a pull request, run both of these from the project folder:

```powershell
app\.venv\Scripts\python.exe -m unittest discover -s tests
```

```powershell
app\.venv\Scripts\python.exe -m ruff check .
```

## Ground rules

- **Add a test** for what you change. Start each test file with `import test_isolated`, so that it never touches real settings.
- **Ask before anything risky.** New features that delete, send, buy or shut down must wait for a clear yes.
- **Stay local.** If something has to go online, use `outside.py`, so that it shows up in the privacy list.
- **Don't commit** voices, models, recordings or personal files.
