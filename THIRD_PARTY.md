# Third-party parts

The [MIT License](LICENSE) covers Pilot's own code and pictures. None of the parts below are stored in this repository. `Setup.cmd` and the optional scripts download them, and each keeps its own licence.

This is a summary, not legal advice. The licence that comes with each part is the one that counts.

## Libraries

| Part | Used for | Licence |
|---|---|---|
| [Piper](https://github.com/OHF-Voice/piper1-gpl) | Older voices | GPL 3 |
| phonemizer and espeak-ng, through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) (MIT) | Pronunciation | GPL 3 |
| MouseInfo and PyMsgBox, which come with [PyAutoGUI](https://github.com/asweigart/pyautogui) (BSD) | Mouse and keyboard | GPL 3 |
| [PySide6](https://doc.qt.io/qtforpython-6/) | Windows and robot | LGPL 3 |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Listening | MIT |
| [Silero VAD](https://github.com/snakers4/silero-vad), which comes with faster-whisper | Noticing when someone speaks | MIT |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | Noise removal, voice check | Apache 2.0 |
| [comtypes](https://github.com/enthought/comtypes) | Pressing buttons by name | MIT |
| [pycaw](https://github.com/AndreMiras/pycaw) | The volume of one app | MIT |
| [segno](https://github.com/heuer/segno) | QR codes | BSD |
| [websockets](https://github.com/python-websockets/websockets) | Phone calls | BSD |
| NVIDIA CUDA libraries | Graphics card support | NVIDIA's own terms |

**If you repackage Pilot** as an installer together with the GPL parts, the whole package has to follow the GPL, including offering the source. Remove those parts first if you don't want that.

## Add-ons

`Add-Features.cmd` downloads these only when you ask for them. Each has its own folder under `app/addons` and runs as a separate program.

| Part | Used for | Licence |
|---|---|---|
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) | Websites | Apache 2.0 |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) and its models | Text in pictures | Apache 2.0 |
| [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) and its models | Camera | **AGPL 3.0**, or a paid licence from Ultralytics |
| [CosyVoice](https://github.com/QwenAudio/CosyVoice) and Fun-CosyVoice3-0.5B, with [Matcha-TTS](https://github.com/shivammehta25/Matcha-TTS) (MIT) | Voices | Apache 2.0 |
| [cloudflared](https://github.com/cloudflare/cloudflared) | Carries phone calls | Apache 2.0 |
| [Home Assistant](https://github.com/home-assistant/core) | Smart home. Pilot only talks to the one you run | Apache 2.0 |

**The AGPL is strict.** `app/addon_camera.py` uses YOLO, so that file is under the [AGPL 3.0](https://www.gnu.org/licenses/agpl-3.0.html) too, unlike the rest of Pilot. If you offer something with YOLO in it to others, also over a network, you have to offer its source. For a closed product, leave the camera add-on out or buy a licence from Ultralytics.

## Models and voices

| Part | Licence |
|---|---|
| [Whisper](https://github.com/openai/whisper) | MIT |
| [Gemma 4](https://ollama.com/library/gemma4), [Qwen](https://huggingface.co/Qwen) | Apache 2.0. Check the page of the exact model you use |
| [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache 2.0 |
| [Chatterbox Turbo](https://huggingface.co/ResembleAI/chatterbox-turbo-ONNX) | MIT |
| [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) | OpenRAIL-M, with rules on use |
| [Piper voices](https://huggingface.co/rhasspy/piper-voices) | Different for each voice. See its model card |
| [DPDFNet](https://github.com/ceva-ip/DPDFNet), [VoxLock](https://huggingface.co/arbazsiddiqui/voxlock), CAM++ from [3D-Speaker](https://github.com/modelscope/3D-Speaker) | Apache 2.0 |

The user guide mentions a listening model with extra training on [SLURP](https://github.com/pswietojanski/slurp) recordings (CC BY-NC 4.0). It is for non-commercial use and is **not** part of this repository.

## Online services

| Service | Used for | Terms |
|---|---|---|
| [Open-Meteo](https://open-meteo.com/en/terms) | Weather, city times | Free for non-commercial use. Weather data by Open-Meteo.com, CC BY 4.0 |
| [Frankfurter](https://frankfurter.dev/) | Currency rates | Public service |
| [TheMealDB](https://www.themealdb.com/api.php) | Recipes | Uses the shared test key, which is for development and education. Get your own key before you publish an app with it |
| [Cloudflare speed test](https://speed.cloudflare.com/) | Internet speed | Only when you ask for a speed test |
| [Datamuse](https://www.datamuse.com/api/) | Word meanings and rhymes | Free within limits |
| [Twilio](https://www.twilio.com/en-us/legal/tos) and [Cloudflare quick tunnels](https://try.cloudflare.com/) | Phone calls | Your own paid Twilio account. Quick tunnels are meant for testing and come without a guarantee |
| Wikipedia, Wikivoyage | Facts | CC BY-SA |
| Google News, YouTube, Gmail | News, videos, email | Google's terms |

## Example sentences

Most of the sentences in `app/training.txt` were written by Gemma on a local computer, and the newer ones by Claude. `app/reflex.npz` is the small model trained from them.

## Ideas

Conversation notes and document writing were inspired by [LobsterAI](https://github.com/netease-youdao/LobsterAI) (MIT). No code was copied from it.
