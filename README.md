<div align="center">

<img src="docs/images/banner.png" alt="Pilot: four of the robot designs" width="820">

# Pilot

**A voice assistant for Windows that runs on your own computer.**

Talk to a small robot on your desktop. It opens apps, plays music, writes emails, keeps your lists and answers questions, without sending your voice to a company.

[![Tests](https://github.com/maddyleana820-spec/pilot-voice-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/maddyleana820-spec/pilot-voice-assistant/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-1c6b78.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-1c6b78.svg)
![Windows 10 and 11](https://img.shields.io/badge/windows-10%20%7C%2011-1c6b78.svg)

[Install](#install) · [What it can do](#what-it-can-do) · [Privacy](#privacy) · [User guide](docs/USER-GUIDE.md) · [Contributing](CONTRIBUTING.md)

</div>

## What it can do

| | Try saying |
|---|---|
| **Control the computer** | "Open Spotify" · "Put Word on the left" · "Set volume to 30" · "Gaming mode" |
| **Music and videos** | "Play Believer by Imagine Dragons" · "Next video" · "Skip ahead 30 seconds" |
| **Radio, podcasts, books** | "Play jazz radio" · "Play the podcast Science Friday" · "Continue my book" |
| **Out and about** | "Find a restaurant near me" · "When is the next train to Berlin?" · "How's the traffic?" |
| **Your day** | "Brief me" · "Remind me at 5 PM to call Emma" · "Add milk to my shopping list" |
| **Writing** | "Start dictation" · "Make this more polite" · "Translate this to Spanish" |
| **Email** | "Anything important in my inbox?" · "Reply saying thanks" |
| **Meetings** | "Take meeting notes" · "Summarize my last meeting" · "Make subtitles for the video holiday" |
| **Keeping track** | "I drank a glass of water" · "I spent 12 euros on lunch" · "Track reading as a habit" |
| **Cooking and moving** | "Give me a recipe for pancakes" · "Next step" · "Start a 10 minute workout" |
| **Finding out** | "Look into electric cars and tell me when you're done" · "What does this error mean?" |
| **By phone** (needs Twilio) | "Call me" · "Call me at 5 PM" · "Call me and tell me the weather" |
| **Websites** (add-on) | "Go to wikipedia.org and find out how tall the Eiffel Tower is" |
| **Seeing and reading** (add-ons) | "What am I holding?" · "Copy the text from this window" |
| **Smart home** | "Turn off the kitchen lights" · "Set the heating to 21 degrees" · "Is the front door locked?" |
| **Teaching it** | "When I say movie time, open Netflix and set volume to 40" |

You don't need exact commands. "It's way too loud" and "We're out of milk" work too.

It also has:

- **A voice with feelings.** It laughs, sighs and changes tone, and you can interrupt it at any time.
- **Learning from mistakes.** Say "That's not what I said", and it remembers the right words.
- **Accessibility settings.** Large text, high contrast, less movement, subtitles, and full use without a voice or a mouse.
- **Chess by voice.** Say "knight to f3", and Pilot answers with its own move.
- **A desktop cat, eleven small games and voice quizzes**, because why not.

<p align="center">
  <img src="docs/images/talk.png" alt="The Talk page, with a text box and a place to correct what Pilot misheard" width="49%">
  <img src="docs/images/practice.png" alt="The Practice page, asking the user to read a sentence aloud" width="49%">
  <img src="docs/images/today.png" alt="The Today page, with weather, calendar, to-do list, water and habits" width="49%">
  <img src="docs/images/media.png" alt="The Media page, with radio, podcasts, audiobooks and calm sounds" width="49%">
  <img src="docs/images/tracker.png" alt="The Tracker page, with water, habits, focus time and spending" width="49%">
  <img src="docs/images/games.png" alt="The games 2048, Bricks, Four in a Row, Mines and Echo" width="49%">
  <img src="docs/images/chess.png" alt="A chess game and a Solitaire game" width="98%">
</p>

## Install

**You need:** Windows 10 or 11 (64-bit), [Python 3.12](https://www.python.org/downloads/release/python-31210/) with the `py` launcher, [Ollama](https://ollama.com/download/windows), a microphone, and about 25 GB of free space for the AI models.

| Graphics card | What to expect |
|---|---|
| NVIDIA with 12 GB | Best. The most accurate listening and the largest language model. This is what Pilot was tested on. |
| NVIDIA with less memory | Uses a smaller language model. Not tested. |
| None | Commands work, using a simpler listening model. Conversation is slow. |

1. Get the code. Use a short folder path, because the robot window can't load from a very long one.

   ```powershell
   git clone https://github.com/maddyleana820-spec/pilot-voice-assistant C:\Pilot
   ```

2. Open Ollama, then double-click `app\Setup.cmd`. It downloads the voices and models, which can take a while.
3. Double-click `app\Start.cmd`, wait for the robot's eyes to turn blue, and say **"Pilot, open calculator"**.

4. Optional: double-click `app\Add-Features.cmd` for the add-ons. Each one is a separate project with its own licence.

   | Add-on | Adds | Needs |
   |---|---|---|
   | [Playwright MCP](https://github.com/microsoft/playwright-mcp) | Doing things on websites | [Node.js](https://nodejs.org), Microsoft Edge |
   | [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | Exact text from windows, pictures and scans | About 1 GB |
   | [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) | Seeing things and people through the camera | About 1 GB and a camera |
   | [CosyVoice](https://github.com/QwenAudio/CosyVoice) | Two more expressive voices | About 10 GB, [Git](https://git-scm.com), an NVIDIA card with 8 GB or more |

   Lamps, heating and locks work through your own [Home Assistant](https://www.home-assistant.io). Connect it in Settings, under Smart home. Calls to your phone need your own paid [Twilio](https://www.twilio.com) account. See [Phone calls](docs/USER-GUIDE.md#phone-calls).

More detail, tuning and troubleshooting are in the [user guide](docs/USER-GUIDE.md).

## Privacy

- Listening, thinking, speaking and looking at the screen all happen on your computer.
- The exception is phone calls, if you set them up: what is said during a call passes through Twilio and Cloudflare.
- Pilot goes online only for things that need it, such as weather, news, radio, podcasts, looking up facts, videos and email you connect. Ask "What did you send online?" and it tells you which websites it contacted.
- It asks before anything risky: sending email, shutting down, erasing data, opening a website it hasn't opened before, using the camera for the first time, unlocking a door, or pressing a button that buys or sends something on a website.
- Settings, lists, memories and voice recordings are plain files in the `app` folder. They are listed in `.gitignore`, so they aren't committed by accident.

Speech is not a password. Anyone near the microphone can give commands. See [SECURITY.md](SECURITY.md).

## How it works

```mermaid
flowchart TB
    mic([Microphone]) --> clean[Noise and echo removal]
    clean --> whisper[Whisper<br>speech to text]
    whisper --> rules{Known request?}
    rules -- yes --> act[Do it]
    rules -- no --> llm[Gemma or Qwen<br>through Ollama]
    llm --> check[Check against<br>what was said]
    check --> act
    llm --> voice[Kokoro or Chatterbox<br>text to speech]
    act --> voice
    voice --> robot([Speakers and robot])
```

A small model trained on about 8,600 example sentences handles common requests straight away. Everything else goes to a language model on the same computer, and its plan is checked against what you said before anything runs.

## Project layout

| Folder | What is in it |
|---|---|
| [`app`](app) | The program, its launchers and pictures. Start reading at `live.py` (the main loop) and `dialogue.py` (what a sentence means). |
| [`tests`](tests) | 606 automatic tests. They need no microphone, models or internet. |
| [`docs`](docs) | The user guide, connecting accounts, and the older push-to-talk mode. |

## Limits

- English only. Translations are spoken in some other languages.
- Tested on one computer, mostly with recorded and computer-made speech. Expect rough edges.
- The add-ons are new. Website jobs can go wrong on complicated pages, and the camera only knows about 80 everyday things.
- It can mishear you, and its answers can be wrong. Check anything important.

## License

Pilot's own code and pictures are under the [MIT License](LICENSE). The libraries, voices and models that Setup downloads have their own licences, and some are stricter, including GPL parts and services for non-commercial use only. One small file, `app/addon_camera.py`, is under the AGPL 3.0, like the YOLO library it runs. It is a separate program that Pilot works without. Read [THIRD_PARTY.md](THIRD_PARTY.md) before you sell or repackage it.

Built with the help of [Claude Code](https://claude.com/claude-code).
