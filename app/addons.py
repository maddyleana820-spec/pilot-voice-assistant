"""Bigger open-source projects that Pilot can use. Each has its own folder and its own process.

A helper starts when it is needed first, answers one request at a time and goes away after a few quiet minutes.
Whatever goes wrong in there can't take Pilot down with it.
"""
import atexit
import json
import logging
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parent/"addons"
APP = Path(__file__).resolve().parent
TORCH = "https://download.pytorch.org/whl/"
# name: (what it is for, size, project, license)
ALL = {"web":("Controls websites","about 20 MB","Playwright MCP","Apache 2.0"),
       "reader":("Copies text out of pictures and scans","about 1 GB","PaddleOCR","Apache 2.0"),
       "camera":("Sees things and people through the camera","about 1 GB","Ultralytics YOLO","AGPL 3.0"),
       "cosyvoice":("Speaks with more feeling. Needs an NVIDIA card with 8 GB or more","about 10 GB","CosyVoice 3","Apache 2.0"),
       "phone":("Carries calls to your phone","55 MB","cloudflared","Apache 2.0")}


class Trouble(Exception):
    """Something to tell the user as it is."""


def python(name):
    return ROOT/name/".venv"/"Scripts"/"python.exe"


def installed(name):
    return (ROOT/name/"ready.txt").is_file()


def missing(name):
    return f"That needs {ALL[name][2]}, which isn't installed yet. Open my settings, then {'Phone' if name=='phone' else 'Add-ons'}, to add it."


class Helper:
    def __init__(self, name, script, idle=300, starting=90):
        self.name, self.script, self.idle, self.starting = name, script, idle, starting
        self.process = self.timer = None
        self.up = False
        self.lock = threading.Lock()

    def _start(self):
        if not installed(self.name):
            raise Trouble(missing(self.name))
        environment = {**os.environ,"PYTHONIOENCODING":"utf-8","PYTHONUTF8":"1","PILOT_ADDON":str(ROOT/self.name)}
        self.process = subprocess.Popen([str(python(self.name)),"-B","-u",str(APP/self.script)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                        cwd=str(ROOT/self.name),env=environment,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        self.lines = queue.Queue()
        threading.Thread(target=self._read,args=(self.process,self.lines),daemon=True).start()
        self._answer(self.starting)
        self.up = True

    @staticmethod
    def _read(process, lines):
        for line in process.stdout:
            lines.put(line)
        lines.put(None)

    def _answer(self, seconds):
        try:
            line = self.lines.get(timeout=seconds)
            if line is None:
                raise ValueError("It stopped")
            return json.loads(line)
        except (queue.Empty,ValueError) as error:
            logging.warning("Add-on %s failed (%s)",self.name,type(error).__name__)
            self._end()
            raise Trouble(f"{ALL[self.name][2]} isn't answering. Try again in a moment.") from None

    def ask(self, seconds=60, **request):
        """The helper's answer as a dictionary."""
        with self.lock:
            if self.timer:
                self.timer.cancel()
            if not self.process or self.process.poll() is not None:
                self._start()
            try:
                self.process.stdin.write((json.dumps(request)+"\n").encode())
                self.process.stdin.flush()
            except OSError:
                self._end()
                raise Trouble(f"{ALL[self.name][2]} stopped. Try again in a moment.") from None
            answer = self._answer(seconds)
            self.timer = threading.Timer(self.idle,self.close)
            self.timer.daemon = True
            self.timer.start()
        if "error" in answer:
            logging.warning("Add-on %s: %s",self.name,str(answer["error"])[:200])
            raise Trouble(answer.get("tell") or "That didn't work.")
        return answer

    def ready(self):
        """Whether it would answer at once."""
        return self.up and self.process is not None and self.process.poll() is None

    def warm(self):
        """Get ready in the background, for something that will be needed soon."""
        with self.lock:
            if not self.process or self.process.poll() is not None:
                self._start()

    def _end(self):
        process, self.process, self.up = self.process, None, False
        if process and process.poll() is None:
            process.kill()

    def close(self):
        with self.lock:
            self._end()


HELPERS = {}


def helper(name, script, **options):
    if name not in HELPERS:
        HELPERS[name] = Helper(name,script,**options)
    return HELPERS[name]


@atexit.register
def close_all():
    for one in HELPERS.values():
        one._end()


# Installing ------------------------------------------------------------------------------

def _run(*command, folder):
    done = subprocess.run([str(c) for c in command],cwd=str(folder),stdin=subprocess.DEVNULL,env={**os.environ,"PILOT_ADDON":str(folder)})
    if done.returncode:
        raise SystemExit("That step failed. Check your internet connection and run this again. It continues where it stopped.")


def _pip(name, *what):
    _run(python(name),"-m","pip","install","--disable-pip-version-check","--timeout","60","--retries","15",*what,folder=ROOT/name)


TUNNEL = ("https://github.com/cloudflare/cloudflared/releases/download/2026.12.2/cloudflared-windows-amd64.exe","6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264")


def _tunnel(folder):
    """Download Cloudflare's program and keep it only if it is exactly the expected one."""
    import hashlib
    import urllib.request
    part, total = folder/"cloudflared.part", hashlib.sha256()
    try:
        with urllib.request.urlopen(TUNNEL[0],timeout=60) as source, part.open("wb") as target:
            while block := source.read(1<<20):
                target.write(block)
                total.update(block)
    except OSError:
        raise SystemExit("The download stopped. Check your internet connection and run this again.") from None
    if total.hexdigest()!=TUNNEL[1]:
        part.unlink()
        raise SystemExit("The downloaded file isn't the expected one, so it was deleted.")
    part.replace(folder/"cloudflared.exe")


def install(name):
    """Download one project into its own folder. Pilot itself isn't touched."""
    folder = ROOT/name
    folder.mkdir(parents=True,exist_ok=True)
    print(f"Adding {ALL[name][2]} ({ALL[name][3]}), {ALL[name][1]}")
    if name=="phone":
        _tunnel(folder)
    elif name=="web":
        npm = shutil.which("npm.cmd")
        if not npm:
            raise SystemExit("This one needs Node.js. Get the LTS version from https://nodejs.org, then run this again.")
        (folder/"package.json").write_text('{"name":"pilot-web","private":true}',encoding="utf-8")
        _run(npm,"install","@playwright/mcp@0.0.88","--no-fund","--no-audit",folder=folder)
    else:
        if not python(name).is_file():
            _run(getattr(sys,"_base_executable",sys.executable),"-m","venv",".venv",folder=folder)
        if name=="reader":
            _pip(name,"paddlepaddle==3.3.1","paddleocr==3.8.0")
        elif name=="camera":
            _pip(name,"torch","torchvision","--index-url",TORCH+"cpu")
            _pip(name,"ultralytics")
        elif name=="cosyvoice":
            _cosyvoice(folder)
        _run(python(name),"-B",APP/SCRIPTS[name],"--prepare",folder=folder)
    (folder/"ready.txt").write_text(ALL[name][2],encoding="utf-8")
    print(ALL[name][2]+" is ready.\n")


SCRIPTS = {"reader":"addon_reader.py","camera":"addon_camera.py","cosyvoice":"addon_cosyvoice.py"}
COSY_CODE = ("https://github.com/QwenAudio/CosyVoice.git","06becc8476ae40d1cb9afe8143e7311e650a301c")
COSY_MODEL = ("FunAudioLLM/Fun-CosyVoice3-0.5B-2512","29e01c4e8d000f4bcd70751be16fa94bf3d85a18")
COSY_PARTS = ("conformer","diffusers","hydra-core","HyperPyYAML","inflect","librosa","lightning","matplotlib","networkx","omegaconf","onnx","onnxruntime","protobuf","pyarrow",
              "pyworld","rich","soundfile","transformers==4.51.3","x-transformers","wetext","gdown","wget","einops")


def _cosyvoice(folder):
    from huggingface_hub import snapshot_download
    git = shutil.which("git")
    if not git:
        raise SystemExit("This one needs Git. Get it from https://git-scm.com, then run this again.")
    _pip("cosyvoice","torch==2.11.0","torchaudio==2.11.0","--index-url",TORCH+"cu128")
    _pip("cosyvoice","setuptools<81","wheel",*COSY_PARTS)
    _pip("cosyvoice","--no-build-isolation","openai-whisper")
    if not (folder/"repo"/".git").is_dir():
        _run(git,"clone",COSY_CODE[0],"repo",folder=folder)
    _run(git,"-C","repo","checkout","--quiet",COSY_CODE[1],folder=folder)
    _run(git,"-C","repo","submodule","update","--init","--recursive","--depth","1",folder=folder)
    snapshot_download(COSY_MODEL[0],revision=COSY_MODEL[1],local_dir=str(folder/"model"),ignore_patterns=["*.rl.pt","asset/*","*.batch.onnx","flow.decoder.estimator*"])


if __name__ == "__main__":
    wanted = [n for n in sys.argv[1:] if n in ALL] or [n for n in ALL if n not in ("cosyvoice","phone")]
    for one in wanted:
        install(one)
