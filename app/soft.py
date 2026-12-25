"""Soft, human-sounding Kokoro voices. They run on the processor, so games keep the graphics card."""
from functools import lru_cache
import os
from pathlib import Path
import re
import threading

import numpy as np

import emotive
import prefs

# Blends of the model's own speakers. A little of the whispery one makes a voice softer.
VOICES = {"Luna":{"af_heart":.72,"af_nicole":.28}, "Hazel":{"af_heart":1.}, "Ivy":{"af_bella":.6,"af_heart":.4},
          "Emma":{"bf_emma":.7,"af_heart":.3}, "Leo":{"am_michael":.7,"am_fenrir":.3}, "George":{"bm_george":1.}}
GENDER = {name:"male" if name in ("Leo","George") else "female" for name in VOICES}
SPEED = {"warm":.97,"gentle":.88,"calm":.92,"excited":1.06,"curious":1.0,"neutral":.97,"angry":1.05}
LOUDNESS = .075
# Feelings: other speakers mixed in, pitch, volume and speed. The settings make all of it stronger or weaker.
FEEL = {"female":{"excited":({"af_bella":.4},1.035,1.15),"gentle":({"af_nicole":.3},.975,.8),"calm":({"af_nicole":.16},.985,.9),"curious":({"af_nova":.2},1.018,1.),"angry":({"af_kore":.3,"af_bella":.2},.985,1.3),"warm":({},1.,1.),"neutral":({},1.,1.)},
        "male":{"excited":({"am_puck":.4},1.035,1.15),"gentle":({"am_michael":.35},.975,.8),"calm":({"am_michael":.2},.985,.9),"curious":({"am_puck":.2},1.018,1.),"angry":({"am_onyx":.25,"am_fenrir":.25},.975,1.3),"warm":({},1.,1.),"neutral":({},1.,1.)}}
STRENGTH = {"subtle":.45,"natural":1.,"strong":1.5}
LOCK = threading.Lock()
SOURCE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
FILES = {"kokoro-v1.0.onnx":"beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a","voices-v1.0.bin":"bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}


def install(folder=Path(__file__).resolve().parent/"voices"/"kokoro"):
    """Download the voice model once, about 340 MB, and check that it arrived unchanged."""
    import hashlib
    import shutil
    from outside import urlopen
    folder.mkdir(parents=True,exist_ok=True)
    for name, digest in FILES.items():
        target, part = folder/name, folder/(name+".part")
        if target.is_file():
            continue
        with urlopen(SOURCE+name,timeout=90) as source, part.open("wb") as out:
            shutil.copyfileobj(source,out)
        with part.open("rb") as file:
            if hashlib.file_digest(file,"sha256").hexdigest()!=digest:
                raise SystemExit(name+" arrived damaged. Run Setup.cmd again.")
        part.replace(target)
    print("Soft voices ready")


def installed(folder):
    return all((Path(folder)/name).is_file() for name in ("kokoro-v1.0.onnx","voices-v1.0.bin"))


@lru_cache(maxsize=1)
def engine(folder):
    import onnxruntime
    from kokoro_onnx import Kokoro
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = max(4,min(8,(os.cpu_count() or 8)//2))
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning","0")  # Leave the processor alone between phrases.
    session = onnxruntime.InferenceSession(str(Path(folder)/"kokoro-v1.0.onnx"),options,providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session,str(Path(folder)/"voices-v1.0.bin"))


def warm(sound):
    """Take the edge off the highest tones and keep an even, gentle volume."""
    spectrum = np.fft.rfft(sound)
    pitch = np.fft.rfftfreq(len(sound),1/24000)
    curve = 1-.38*np.clip((pitch-4500)/4500,0,1)
    sound = np.fft.irfft(spectrum*curve,len(sound)).astype(np.float32)
    loud = sound[np.abs(sound)>.01]
    level = float(np.sqrt(np.mean(loud**2))) if len(loud) else 0
    if level:
        sound = sound*min(2.5,LOUDNESS/level)
    sound = np.tanh(sound/.9)*.9
    edge = min(120,len(sound)//2)
    sound[:edge] *= np.linspace(0,1,edge,dtype=np.float32)
    sound[len(sound)-edge:] *= np.linspace(1,0,edge,dtype=np.float32)
    return sound


def lively(phrase):
    """An exclamation mark makes the voice model sound happier."""
    return re.sub(r"\.$","!",phrase.rstrip())


class Soft:
    def __init__(self, folder, name, lang=None):
        self.engine = engine(str(folder))
        self.name = name if name in VOICES and not lang else None
        self.style = self.mix(VOICES.get(name) or {name:1.})
        self.lang = lang or ("en-gb" if name in ("Emma","George") else "en-us")
        self.feel = {} if lang else FEEL[GENDER[name]]  # A foreign voice keeps its own accent.

    def mix(self, shares):
        return sum(self.engine.get_voice_style(code)*share for code,share in shares.items()).astype(np.float32)

    def manner(self, mood):
        """(voice, pitch, volume, speed) for a feeling."""
        much = STRENGTH[prefs.get("expression")]
        extra, pitch, volume = self.feel.get(mood,({},1.,1.))
        share = min(.6,sum(extra.values())*much)
        style = self.style*(1-share)+self.mix(extra)*(share/sum(extra.values())) if extra else self.style
        return style.astype(np.float32), 1+(pitch-1)*much, 1+(volume-1)*much, .97+(SPEED.get(mood,.97)-.97)*much

    def render(self, text, mood):
        """Emotional sentences go to the expressive voice, plain ones to the quick one."""
        model = emotive.ready(self) if self.name else None
        if model and emotive.suits(text,mood):
            try:
                sound = model.say(self.name,text,mood)
            except Exception as error:
                import logging
                logging.warning("Expressive voice stumbled (%s)",type(error).__name__)
                sound = None
            if sound is not None:
                yield np.pad(warm(sound)*self.manner(mood)[2],(0,int(24000*.2)))
                return
        yield from self.quick(text,mood)

    def quick(self, text, mood):
        from natural import phrases
        style, pitch, volume, speed = self.manner(mood)
        for phrase in phrases(re.sub(r"<[^>]*>","",text)):
            if not re.search(r"\w",phrase):
                continue
            with LOCK:
                sound, _ = self.engine.create(lively(phrase) if mood in ("excited","angry") and self.feel else phrase,voice=style,speed=max(.5,min(2.,speed/pitch*prefs.get("speed")/100)),lang=self.lang)
            sound = np.asarray(sound,dtype=np.float32).reshape(-1)
            if not len(sound) or not np.isfinite(sound).all():
                raise ValueError("Invalid voice output")
            if pitch!=1:
                sound = np.interp(np.arange(0,len(sound)-1,pitch),np.arange(len(sound)),sound).astype(np.float32)
            # People breathe between sentences, a little longer when they are being gentle.
            pause = {"gentle":.32,"calm":.28,"excited":.14,"angry":.16}.get(mood,.22) if phrase.rstrip()[-1:] in ".!?" else .08
            yield np.pad(warm(sound)*volume,(0,int(24000*pause)))


if __name__ == "__main__":
    install()
