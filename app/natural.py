"""Resident Supertonic 3 engine, shared across five female speakers."""
from functools import lru_cache
from pathlib import Path
import re
import statistics
import threading
import time
import sys

import numpy as np
from accelerator import activate
import prefs

activate()

MODEL = Path(__file__).resolve().parent/"voices"/"supertonic-3"
PRESETS = {"Nova":"F1", "Mia":"F2", "Lily":"F3", "Zoe":"F4", "Eva":"F5"}
SPEED = {"warm":1.03,"gentle":.95,"calm":.98,"excited":1.10,"curious":1.05,"neutral":1.04,"angry":1.09}
LOCK = threading.Lock()


def install():
    from huggingface_hub import snapshot_download
    snapshot_download("Supertone/supertonic-3", revision="3cadd1ee6394adea1bd021217a0e650ede09a323",
                      local_dir=MODEL, allow_patterns=["onnx/*","voice_styles/*","LICENSE*"])


@lru_cache(maxsize=1)
def engine(folder):
    from supertonic import TTS
    return TTS(model="supertonic-3", model_dir=folder, auto_download=False,
               intra_op_num_threads=4, inter_op_num_threads=1)


def phrases(text):
    # Short first phrase reduces the time until playback. Keep whole words.
    for sentence in re.split(r"(?<=[.!?])\s+",text.strip()):
        while len(sentence)>125:
            cut = max(sentence.rfind(sep,40,114) for sep in (", ","; ",": "," — "))
            if cut < 0:
                cut = sentence.rfind(" ",1,114)-1
            if cut<0:
                break
            yield sentence[:cut+1]
            sentence = sentence[cut+1:].lstrip()
        if sentence:
            yield sentence


class Natural:
    def __init__(self, folder, name):
        self.tts = engine(folder)
        self.style = self.tts.get_voice_style(voice_name=PRESETS[name])

    def render(self,text,mood):
        import soxr
        for phrase in phrases(text):
            with LOCK:
                audio, _ = self.tts.synthesize(text=phrase,voice_style=self.style,lang="en",
                                              speed=SPEED.get(mood,1.03)*prefs.get("speed")/100,total_steps=5)
            data = soxr.resample(np.asarray(audio,dtype=np.float32).reshape(-1),
                                 self.tts.sample_rate,24000)
            if not len(data) or not np.isfinite(data).all():
                raise ValueError("Invalid Supertonic output")
            yield np.pad(np.clip(data,-1,1),(0,2400 if mood!="gentle" else 4200))


def benchmark(folder=MODEL):
    t = time.perf_counter()
    voice = Natural(folder,"Nova")
    next(voice.render("Hey, I'm here.","warm"))
    providers = [session.get_providers()[0] for session in
                 (voice.tts.model.vector_est_ort, voice.tts.model.vocoder_ort)]
    print("Vector estimator and vocoder:", *providers)
    print(f"Model load and warmup: {time.perf_counter()-t:.2f} s")
    times = []
    for phrase in ("Hey, how did it go?", "I'm so happy for you!",
                   "We can take it one step at a time."):
        t = time.perf_counter()
        block = next(voice.render(phrase,"warm"))
        times.append(time.perf_counter()-t)
        print(f"{times[-1]*1000:.0f} ms to synthesize {len(block)/24000:.2f} s of audio")
    print(f"Median warm synthesis: {statistics.median(times)*1000:.0f} ms. Excludes mic, Ollama and playback.")


    if "--result" in sys.argv:
        import json
        print("RESULT "+json.dumps({"median":statistics.median(times),
                                   "dml":providers==["DmlExecutionProvider"]*2,
                                   "cuda":providers==["CUDAExecutionProvider"]*2}))


if __name__ == "__main__":
    if "--install" in sys.argv:
        install()
    benchmark()
