"""Real laughs, sighs and gasps. Chatterbox Turbo speaks emotional sentences in Pilot's own voices, on the processor.

Plain sentences stay with the quicker voice, and so does everything when this one isn't installed or fails."""
import hashlib
import logging
import os
from pathlib import Path
import re
import threading

import numpy as np

import prefs
from feelings import CUE

ROOT = Path(__file__).resolve().parent/"voices"/"feelings"
SOURCE = "https://huggingface.co/ResembleAI/chatterbox-turbo-ONNX/resolve/d21799bd0354adb85e348b8a0442a8405110a2cf/"
FILES = {"tokenizer.json":(3562272,"3f04e34bea22f9144d1a19151154095bc9ce0430bf421304f5797e716288a906"),
         "embed_tokens_q4.onnx":(2844,"fd6ba1d22902e8f539d3dd6d7c1c44b98ebb4c84ebbb5e47fcb826ddcf667561"),
         "embed_tokens_q4.onnx_data":(37286384,"f54a51e234b509b64c3a03bb79e1149fba7e2eba6c2d9c222f18883379e1f5d8"),
         "language_model_q4.onnx":(274572,"b39d03d3f8b943b9e60c6fce3fb41191dbc1df4589f913291db1e214eef669b1"),
         "language_model_q4.onnx_data":(204456572,"2c029dc0acf48752473d8c74c72b5ceaaad76b9886fe106eaf2022142d5b5d5e"),
         "conditional_decoder_q4.onnx":(2179022,"dccb7a6cea3472dc7f7d070eeb70ade18e6327fb4ec61a3d62cf211bfed90ea2"),
         "conditional_decoder_q4.onnx_data":(246397384,"b5c5317e0b79a1a19dd3d5e2b2091ea06b15716716ab801a54eaeb906c6971ec"),
         "speech_encoder_q4.onnx":(1200346,"37956c20b67bed85a0da4bc83509d67b5969a1b257d1c546516a5236a17ad71e"),
         "speech_encoder_q4.onnx_data":(229560112,"58956db217c6443e49c91bdd54d7cf76b4a243f225c748b7bf746459fc27bc7d")}
START, STOP, SILENCE = 6561, 6562, 4299
PER_SECOND = 25  # Sound tokens in a second of speech.
SOUNDS = {"laugh":"[laugh]","chuckle":"[chuckle]","gasp":"[gasp]","sigh":"[sigh]","groan":"[groan]"}
STRONG = ("excited","gentle","angry")
# Pilot's normal voice says this in the right mood. The expressive one takes its voice and manner from it.
SAMPLE = "Oh, hey! I was just thinking about you. So, how did it go today? Honestly, I can't wait to hear all about it."
SAMPLES = {"angry":"No! Stop it right now! I told you that already, and I am not going to say it again. That is enough! Do you hear me?"}
_ready = {}
_loading = threading.Lock()


def installed(folder=ROOT):
    return bool(FILES) and all((folder/name).is_file() and (folder/name).stat().st_size==size for name,(size,_) in FILES.items())


def install(folder=ROOT):
    """Download the parts once, about 720 MB. A broken connection continues where it stopped."""
    import time
    from urllib.error import HTTPError
    from urllib.request import Request
    from outside import urlopen
    folder.mkdir(parents=True,exist_ok=True)
    for name, (size,digest) in FILES.items():
        target, part = folder/name, folder/(name+".part")
        if target.is_file() and target.stat().st_size==size:
            continue
        for _attempt in range(30):
            have = part.stat().st_size if part.is_file() else 0
            if have>=size:
                break
            try:
                with urlopen(Request(SOURCE+("" if name=="tokenizer.json" else "onnx/")+name,headers={"Range":f"bytes={have}-"} if have else {}),timeout=60) as source:
                    with part.open("ab" if have and source.status==206 else "wb") as out:
                        while piece := source.read(1<<20):
                            out.write(piece)
            except HTTPError:
                raise
            except OSError:
                time.sleep(3)
        with part.open("rb") as file:
            if hashlib.file_digest(file,"sha256").hexdigest()!=digest:
                part.unlink()
                raise SystemExit(name+" arrived damaged. Run Update-Pilot.cmd again.")
        part.replace(target)
    print("Expressive voice ready")


def suits(phrase, mood):
    """Whether a sentence gains from it. Very short ones come out odd, and long ones would keep people waiting."""
    words = re.sub(r"<[^>]*>","",phrase).strip()
    cue = CUE.match(phrase.strip())
    return bool(prefs.get("feelings") and 90<=prefs.get("speed")<=110 and 12<=len(words)<=220 and (cue and cue[1] in SOUNDS or mood in STRONG))


def written(phrase, mood="warm"):
    """The sentence the way the model expects it. Only our own sounds may be in brackets."""
    cue = CUE.match(phrase.strip())
    words = " ".join(re.sub(r"<[^>]*>|[\[\]]"," ",phrase).split())
    return ("[angry] " if mood=="angry" else "")+(SOUNDS.get(cue[1],"")+" " if cue else "")+words


def _session(name, threads):
    import onnxruntime
    options = onnxruntime.SessionOptions()
    options.log_severity_level = 3
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning","0")
    return onnxruntime.InferenceSession(str(ROOT/name),options,providers=["CPUExecutionProvider"])


class Model:
    def __init__(self):
        from tokenizers import Tokenizer
        threads = max(4,min(8,(os.cpu_count() or 8)//2))
        self.tokens = Tokenizer.from_file(str(ROOT/"tokenizer.json"))
        self.embed = _session("embed_tokens_q4.onnx",2)
        self.language = _session("language_model_q4.onnx",threads)
        self.decoder = _session("conditional_decoder_q4.onnx",threads)
        self.past = [i.name for i in self.language.get_inputs() if "past" in i.name]
        self.voices = {}
        self.turn = 0
        self.lock = threading.Lock()

    def learn(self, voice):
        """Take on one of Pilot's voices, once in a happy, a gentle, an angry and a friendly manner. Kept on disk."""
        encoder, found = None, {}
        for mood in ("curious",*STRONG):
            file = ROOT/f"{voice.name}-{mood}.npz"
            try:
                with np.load(file,allow_pickle=False) as saved:
                    found[mood] = [saved[k] for k in ("a","b","c","d")]
                continue
            except (OSError,ValueError,KeyError):
                pass
            sound = np.concatenate(list(voice.quick(SAMPLES.get(mood,SAMPLE),mood)))*1.3
            level = np.array([np.abs(sound[i:i+1200]).mean() for i in range(0,len(sound)-1200,1200)])
            cut = (100+int(level[100:130].argmin()))*1200 if len(level)>130 else len(sound)  # End in a pause, after 5 to 6.5 seconds.
            encoder = encoder or _session("speech_encoder_q4.onnx",8)
            found[mood] = encoder.run(None,{"audio_values":np.clip(sound[:cut],-1,1).astype(np.float32)[None]})
            part = file.with_suffix(".part.npz")
            np.savez(part,**dict(zip("abcd",found[mood])))
            part.replace(file)
        self.voices[voice.name] = found

    def say(self, name, phrase, mood):
        """Sound at 24 kHz, or None when it didn't work out or something newer has to be said."""
        self.turn += 1
        turn = self.turn
        with self.lock:
            text = written(phrase,mood)
            condition, prompt, speaker, features = self.voices[name][mood if mood in STRONG else "curious"]
            embeds = np.concatenate((condition,self.embed.run(None,{"input_ids":np.array([self.tokens.encode(text).ids],np.int64)})[0]),1)
            past = {n:np.zeros((1,16,0,64),np.float32) for n in self.past}
            length, said, random = embeds.shape[1], [START], np.random.default_rng()
            seconds = len(re.sub(r"\[\w+\]","",text))/15
            most = int((seconds*1.9+(3 if "[" in text else 1))*PER_SECOND)
            for step in range(most+1):
                if turn!=self.turn or step==most:
                    return None  # It should have finished by now, so it is rambling.
                place = np.arange(length) if step==0 else np.array([length-1])
                out = self.language.run(None,{"inputs_embeds":embeds,"attention_mask":np.ones((1,length),np.int64),"position_ids":place[None].astype(np.int64),**past})
                token = self.pick(out[0][0,-1].astype(np.float64),said,random)
                if token==STOP:
                    break
                said.append(token)
                past = dict(zip(self.past,out[1:]))
                embeds = self.embed.run(None,{"input_ids":np.array([[token]],np.int64)})[0]
                length += 1
            if (len(said)-1)/PER_SECOND<seconds*.5:
                return None  # Words are missing.
            speech = np.array([t for t in said if t<START]+[SILENCE]*3,np.int64)[None]
            sound = self.decoder.run(None,{"speech_tokens":np.concatenate((prompt,speech),1),"speaker_embeddings":speaker,"speaker_features":features})[0]
        sound = np.asarray(sound,dtype=np.float32).reshape(-1)
        loud = np.flatnonzero(np.abs(sound)>.012)
        if not len(loud) or not np.isfinite(sound).all():
            return None
        return sound[max(0,loud[0]-720):loud[-1]+1200]

    @staticmethod
    def pick(scores, said, random):
        seen = np.unique(said)
        scores[seen] = np.where(scores[seen]<0,scores[seen]*1.2,scores[seen]/1.2)
        best = np.argsort(-scores)[:1000]
        chance = np.exp((scores[best]-scores[best[0]])/.8)
        chance /= chance.sum()
        most = int(np.searchsorted(np.cumsum(chance),.95))+1
        return int(random.choice(best[:most],p=chance[:most]/chance[:most].sum()))


def ready(voice):
    """The model once it knows this voice, or None for now. It gets ready in the background."""
    if not prefs.get("feelings") or _ready.get("failed") or not installed():
        return None
    model = _ready.get("model")
    if model and voice.name in model.voices:
        return model
    def load():
        if not _loading.acquire(blocking=False):
            return
        try:
            _ready.setdefault("model",None)
            _ready["model"] = _ready["model"] or Model()
            _ready["model"].learn(voice)
        except Exception as error:
            _ready["failed"] = True
            logging.warning("Expressive voice unavailable (%s)",type(error).__name__)
        finally:
            _loading.release()
    threading.Thread(target=load,daemon=True).start()


if __name__ == "__main__":
    install()
