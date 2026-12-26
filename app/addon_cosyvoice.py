"""Runs in CosyVoice's own folder and speaks one sentence per JSON request, on the graphics card.

It takes its sound from a short recording of one of Pilot's own computer voices, never from a person.
"""
import base64
import json
import os
import sys
import types

out = os.fdopen(os.dup(1),"w",encoding="utf-8")
os.dup2(2,1)
HERE = os.environ.get("PILOT_ADDON",".")
sys.path[:0] = [os.path.join(HERE,"repo"),os.path.join(HERE,"repo","third_party","Matcha-TTS")]
sys.modules.setdefault("modelscope",types.SimpleNamespace(snapshot_download=None))  # It would only download the model, which is here already.
START = "You are a helpful assistant."
END = "<|endofprompt|>"
# The manners it was trained on, in its own words: happily, angrily, sadly, softly.
MOODS = {"excited":"请非常开心地说一句话。","angry":"请非常生气地说一句话。","sad":"请非常伤心地说一句话。","gentle":"Please say a sentence in a very soft voice."}


def tell(**answer):
    out.write(json.dumps(answer)+"\n")
    out.flush()


def load():
    import soundfile
    import torch
    import torchaudio
    if not torch.cuda.is_available():
        raise RuntimeError("No NVIDIA card")

    def read(path, *_, **__):  # Newer versions of torchaudio need another download just to read a file.
        sound, rate = soundfile.read(path,dtype="float32",always_2d=True)
        return torch.from_numpy(sound.T.copy()), rate
    torchaudio.load = read
    from cosyvoice.cli.cosyvoice import AutoModel
    return AutoModel(model_dir=os.path.join(HERE,"model"))


def speak(model, request, known):
    import numpy as np
    import torch
    sample, mood = request["sample"], MOODS.get(request.get("mood"))
    voice = request["voice"]+(" "+request["mood"] if mood else "")
    with torch.inference_mode():
        if voice not in known:
            model.add_zero_shot_spk(f"{START} {mood}{END}" if mood else START+END+request["words"],sample,voice)
            known.add(voice)
        if mood:
            parts = model.inference_instruct2(request["text"],"",sample,zero_shot_spk_id=voice,stream=False,speed=request.get("speed",1.))
        else:
            parts = model.inference_zero_shot(request["text"],"","",zero_shot_spk_id=voice,stream=False,speed=request.get("speed",1.))
        sound = torch.cat([part["tts_speech"].cpu() for part in parts],1)[0].numpy()
    if model.sample_rate!=24000:
        sound = np.interp(np.arange(0,len(sound),model.sample_rate/24000),np.arange(len(sound)),sound)
    return base64.b64encode((np.clip(sound,-1,1)*32767).astype("<i2").tobytes()).decode()


if __name__ == "__main__":
    if "--prepare" in sys.argv:
        import cosyvoice.cli.cosyvoice  # noqa: F401 (only checks that everything is there)
        sys.exit()
    try:
        engine, voices = load(), set()
    except Exception as problem:
        print(type(problem).__name__,problem,file=sys.stderr)
        sys.exit(1)
    tell(ready=True)
    for line in sys.stdin:
        try:
            tell(sound=speak(engine,json.loads(line),voices))
        except Exception as error:
            tell(error=f"{type(error).__name__}: {error}")
