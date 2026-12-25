"""Removing background noise from the microphone, and optionally everyone except the user. All on this PC.

DPDFNet (Ceva, Apache 2.0) removes noise from everything. VoxLock (Apache 2.0) keeps a single voice,
once the user has chosen to teach Pilot theirs, and CAM++ (3D-Speaker, Apache 2.0) checks that a
sentence was theirs. All run through sherpa-onnx (Apache 2.0) on the processor."""
from collections import deque
import hashlib
import logging
from pathlib import Path
import threading
import time
import wave

import numpy as np

import prefs

ROOT = Path(__file__).resolve().parent/"voices"/"hearing"
SOURCE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/speech-enhancement-models/"
SPEAKERS = "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx"
FILES = {"dpdfnet2.onnx":(10249356,"ce35d6025fc71df0ef10d1540e1b7916837bbfe5f6896deb744508d2cad487a9"),
         "who.onnx":(29596979,"98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5"),
         "enroll.onnx":(12476014,"5d06048c156bb8cd422d29848e6d38fb26a7b39f6f7fd92eccf2a6ed1ce003c6"),
         "chunk_int8.onnx":(66608910,"df61a9d0062b0adbcf1182302b1eb8b815f15ac47ea4923e8e164c1aff64121d")}
ARCHIVE = ("sherpa-onnx-voxlock-int8.tar.bz2",72508647,"bcb947f9e8676d3e963f6048b0088505c84f0843bfdc88cb26dde3264d81570b")
VOICE = "my-voice.wav"
NEEDED = 3.5  # Seconds of speech in a voice sample.
BLOCK = 4  # Frames of 30 ms that go to the voice filter at once. Single ones would cost three times as much.
STAY = 40  # Frames it keeps working after the last sign of speech.
ALIKE = .3  # Other people rarely reach this. The user nearly always does, even in noise.
SILENCE = np.zeros(480,dtype=np.float32)


def installed(*names, folder=None):
    folder = folder or ROOT
    return all((folder/n).is_file() and (folder/n).stat().st_size==FILES[n][0] for n in names or FILES)


def _download(name, target, size, digest):
    from urllib.error import HTTPError
    from urllib.request import Request
    from outside import urlopen
    part = target.with_name(target.name+".part")
    for _attempt in range(40):
        have = part.stat().st_size if part.is_file() else 0
        if have>=size:
            break
        try:
            with urlopen(Request(name if name.startswith("https:") else SOURCE+name,headers={"Range":f"bytes={have}-"} if have else {}),timeout=60) as source:
                with part.open("ab" if have and source.status==206 else "wb") as out:
                    while piece := source.read(1<<18):
                        out.write(piece)
        except HTTPError:
            raise
        except OSError:
            time.sleep(2)
    if not part.is_file():
        raise SystemExit(target.name+" could not be downloaded. Run Update-Pilot.cmd again.")
    with part.open("rb") as file:
        if hashlib.file_digest(file,"sha256").hexdigest()!=digest:
            part.unlink()
            raise SystemExit(target.name+" arrived damaged. Run Update-Pilot.cmd again.")
    part.replace(target)


def install(folder=None):
    """Download the parts once, about 115 MB. A broken connection continues where it stopped."""
    import shutil
    import tarfile
    folder = folder or ROOT
    folder.mkdir(parents=True,exist_ok=True)
    if not installed("dpdfnet2.onnx",folder=folder):
        _download("dpdfnet2.onnx",folder/"dpdfnet2.onnx",*FILES["dpdfnet2.onnx"])
    if not installed("who.onnx",folder=folder):
        _download(SPEAKERS,folder/"who.onnx",*FILES["who.onnx"])
    if not installed("enroll.onnx","chunk_int8.onnx",folder=folder):
        packed = folder/ARCHIVE[0]
        _download(ARCHIVE[0],packed,*ARCHIVE[1:])
        with tarfile.open(packed) as archive:
            for member in archive:
                name = Path(member.name).name
                if member.isfile() and name in FILES and name in ("enroll.onnx","chunk_int8.onnx"):  # Nothing else, and never outside this folder.
                    with archive.extractfile(member) as source, (folder/name).open("wb") as out:
                        shutil.copyfileobj(source,out)
        packed.unlink()
    print("Noise removal ready")


def _open(voice=None):
    import sherpa_onnx as so
    model = so.OfflineSpeechDenoiserModelConfig(num_threads=2 if voice else 1)
    if voice:
        model.voxlock.enroll_model, model.voxlock.chunk_model = str(ROOT/"enroll.onnx"), str(ROOT/"chunk_int8.onnx")
        model.voxlock.voice_sample = str(voice)
    else:
        model.dpdfnet.model = str(ROOT/"dpdfnet2.onnx")
    return so.OnlineSpeechDenoiser(so.OnlineSpeechDenoiserConfig(model=model))


class Sound(np.ndarray):
    """Clean sound that remembers how it was before."""
    raw = None
    early = None  # What was said, if that was worked out during the pause at the end.


def pair(clean, raw):
    clean = np.asarray(clean,dtype=np.float32).view(Sound)
    clean.raw = np.asarray(raw,dtype=np.float32)
    return clean


def joined(frames):
    """Frames in one piece, with their originals if every one has it."""
    raws = [getattr(f,"raw",None) for f in frames]
    whole = np.concatenate([np.asarray(f) for f in frames])
    return pair(whole,np.concatenate(raws)) if all(r is not None for r in raws) else whole


class _Filter:
    """Any number of samples in. Whole frames come out as soon as they are finished, with what went in."""
    def __init__(self, voice=None):
        self.model = _open(voice)
        self.done = self.before = np.zeros(0,dtype=np.float32)

    def __call__(self, sound, raw=None):
        out = np.asarray(self.model.run(sound,16000).samples,dtype=np.float32)
        self.done, self.before = np.concatenate([self.done,out]), np.concatenate([self.before,sound if raw is None else raw])
        n = len(self.done)//480*480
        frames = [(self.done[i:i+480],self.before[i:i+480]) for i in range(0,n,480)]
        self.done, self.before = self.done[n:], self.before[n:]
        return frames


class _Voice:
    """Tells the user from other people."""
    def __init__(self, sample):
        import sherpa_onnx as so
        self.model = so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(model=str(ROOT/"who.onnx"),num_threads=2))
        self.own = self.print(sample)

    def print(self, sound):
        stream = self.model.create_stream()
        stream.accept_waveform(16000,np.ascontiguousarray(sound,dtype=np.float32))
        stream.input_finished()
        found = np.asarray(self.model.compute(stream))
        return found/max(float(np.linalg.norm(found)),1e-6)

    def alike(self, sound):
        return float(self.own@self.print(sound))


class Hearing:
    """Turns frames from the microphone into clean ones. A frame can give none or several, a little later."""
    def __init__(self, sense=None):
        from speech import SpeechSense
        self.noise = _Filter()
        self.only = self.voice = None
        self.sense = sense or SpeechSense()
        self.waiting, self.before = [], deque(maxlen=12)  # Heard just before it noticed speech.
        self.active = 0
        self.lock = threading.Lock()
        self.learn()

    def learn(self):
        """Use the voice sample, or stop using it."""
        only = voice = None
        if known() and prefs.get("myvoice") and installed():
            only = _Filter(ROOT/VOICE)
            with wave.open(str(ROOT/VOICE)) as file:
                voice = _Voice(np.frombuffer(file.readframes(file.getnframes()),dtype="<i2").astype(np.float32)/32768)
        with self.lock:
            self.voice = voice
            self.only, self.waiting, self.active = only, [], 0

    def __call__(self, frame):
        with self.lock:
            clean = self.noise(frame)
            frames = [pair(c,r) for c,r in clean]
            return frames if self.only is None else [f for c in frames for f in self.mine(c)]

    def theirs(self, sound):
        """Whether a whole sentence came from someone else. Unsure counts as the user."""
        voice = self.voice
        if voice is None or len(sound)<8000:
            return False
        return max(voice.alike(s) for s in (sound,getattr(sound,"raw",None)) if s is not None)<ALIKE

    def mine(self, frame):
        """Only the user's voice. Costs nothing while the room is quiet."""
        voiced = self.sense(frame)>.25 and frame@frame>480*.0008**2
        if voiced and not self.active:
            self.waiting = list(self.before)
            self.before.clear()
        self.active = STAY if voiced else max(0,self.active-1)
        if not self.active and not self.waiting:
            self.before.append(frame)
            return [pair(frame*.1,frame.raw)]
        self.waiting.append(frame)
        if len(self.waiting)<BLOCK and self.active:
            return []
        sound, self.waiting = joined(self.waiting), []
        return [pair(c+.1*r,r) for c,r in self.only(np.asarray(sound),sound.raw)]  # A trace of the rest sounds more natural and is understood better.


def load():
    """Ready to use, or None when a part is missing. Pilot then listens the way it did before."""
    try:
        if installed("dpdfnet2.onnx"):
            return Hearing()
    except Exception as error:
        logging.warning("Noise removal unavailable (%s)",type(error).__name__)


# The user's voice ----------------------------------------------------------------


def known():
    return (ROOT/VOICE).is_file()


def remember(sound):
    """Keep a sample of the user's voice. It never leaves this PC."""
    ROOT.mkdir(parents=True,exist_ok=True)
    sound = sound/max(float(np.abs(sound).max()),1e-4)*.7
    part = ROOT/(VOICE+".part")
    with wave.open(str(part),"wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(16000)
        file.writeframes((sound*32767).astype("<i2").tobytes())
    part.replace(ROOT/VOICE)


def forget():
    (ROOT/VOICE).unlink(missing_ok=True)


def enough(sound):
    """Seconds of actual speech in a recording."""
    frames = sound[:len(sound)//480*480].reshape(-1,480)
    if not len(frames):
        return 0.
    power = np.sqrt((frames**2).mean(1))
    return float((power>max(.002,np.percentile(power,95)*.12)).sum()*.03)


if __name__ == "__main__":
    install()
