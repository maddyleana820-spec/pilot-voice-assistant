"""Local expressive speech and near-end speech detection."""
from collections import deque
import re
import threading
import numpy as np
import prefs

# Duration multiplier, pitch ratio, volume, final inflection, sentence gap (ms).
STYLES = {
    "warm": (1.02, 1.009, .91, -.026, 145),
    "excited": (.94, 1.046, .99, .019, 95),
    "gentle": (1.13, .975, .78, -.039, 245),
    "curious": (1.01, 1.018, .92, .065, 155),
    "calm": (1.09, .982, .84, -.021, 195),
    "neutral": (1., 1., .92, 0., 130),
}


def render(voice, text, mood):
    if hasattr(voice,"render"):
        yield from voice.render(text,mood)
        return
    text = re.sub(r"<(?:laugh|sigh|breath)>\s*", "", text)
    from piper import SynthesisConfig
    # Keep voice-specific phoneme timing. Vary emphasis across the sentence,
    # then render every voice at a single rate so playback stays open.
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        style = mood if mood in STYLES else "warm"
        if style == "warm" and sentence.endswith("?"):
            style = "curious"
        length, pitch, gain, end, gap = STYLES[style]
        config = SynthesisConfig(length_scale=voice.config.length_scale*length*100/prefs.get("speed"),
                                 noise_w_scale=min(.85,voice.config.noise_w_scale*1.1),
                                 volume=gain)
        for chunk in voice.synthesize(sentence, syn_config=config):
            data = chunk.audio_float_array
            if not data.size:
                continue
            t = np.linspace(0,1,len(data))
            contour = pitch + end*np.clip((t-.69)/.23,0,1)
            if style != "neutral":
                contour += (.032 if style=="excited" else .016)*np.sin(2*np.pi*t)
            positions = np.cumsum(24000/(chunk.sample_rate*contour))
            samples = np.interp(np.arange(1,positions[-1]+1),positions,data).astype("float32")
            yield np.pad(samples,(0,24*gap))


class Cleaner:
    """Echo removal, noise suppression and automatic gain, the same processing video calls use.

    What Pilot plays goes in as the reference, so its own voice is removed from the
    microphone and the user can be heard while Pilot is talking."""
    def __init__(self):
        from livekit.rtc import AudioFrame
        from livekit.rtc.apm import AudioProcessingModule
        self.frame = AudioFrame
        self.apm = AudioProcessingModule(echo_cancellation=True,noise_suppression=True,high_pass_filter=True,auto_gain_control=True)
        self.lock = threading.Lock()
        self.playing = deque(maxlen=50)  # 10 ms pieces that were sent to the speakers.
        self.practice = 0  # Seconds of its own voice heard so far. Echo removal needs a moment to learn the room.

    def _wrap(self, part):
        return self.frame((np.clip(part,-1,1)*32767).astype("<i2").tobytes(),16000,1,160)

    def played(self, block):
        """Add 20 ms at 24 kHz."""
        part = np.interp(np.arange(0,480,1.5),np.arange(480),block).astype(np.float32)
        if np.any(np.abs(block)>.01):
            self.practice += .02
        with self.lock:
            self.playing.extend((part[:160],part[160:]))

    def clean(self, frame):
        """Return 30 ms from the microphone without echo and noise."""
        out = np.empty(480,dtype=np.float32)
        with self.lock:
            for i in range(0,480,160):
                reference = self.playing.popleft() if self.playing else np.zeros(160,dtype=np.float32)
                self.apm.process_reverse_stream(self._wrap(reference))
                self.apm.set_stream_delay_ms(60)  # Only a starting point, it measures the real delay.
                heard = self._wrap(frame[i:i+160])
                self.apm.process_stream(heard)
                out[i:i+160] = np.frombuffer(heard.data,dtype="<i2").astype(np.float32)/32768
        return out


class SpeechSense:
    """How likely each 30 ms frame is speech, from the small neural detector that ships with Whisper."""
    def __init__(self):
        from faster_whisper.vad import get_vad_model
        self.session = get_vad_model().session
        self.reset()

    def reset(self):
        self.h = np.zeros((1,1,128),dtype=np.float32)
        self.c = np.zeros((1,1,128),dtype=np.float32)
        self.context = np.zeros(64,dtype=np.float32)
        self.waiting = np.zeros(0,dtype=np.float32)
        self.last = 0.

    def __call__(self, frame):
        self.waiting = np.concatenate([self.waiting,frame])
        while len(self.waiting)>=512:
            part, self.waiting = self.waiting[:512], self.waiting[512:]
            out, self.h, self.c = self.session.run(None,{"input":np.concatenate([self.context,part])[None].astype(np.float32),"h":self.h,"c":self.c})
            self.context = part[-64:]
            self.last = float(np.asarray(out).reshape(-1)[-1])
        return self.last


class Interrupt:
    """Notice the user talking over a reply, from microphone frames that no longer contain it."""
    def __init__(self, sense=None, cleaner=None):
        self.sense = sense or SpeechSense()
        self.cleaner = cleaner
        self.sense.reset()
        self.recent = deque(maxlen=34)
        self.votes = deque(maxlen=7)
        self.needed = 3
        self.heard = 0
        self.duck = 0  # Frames left to play quietly after a hint of speech, so that the user is easier to hear.

    @property
    def careful(self):
        """Until echo removal has learned the room, and in the first moment of each reply."""
        return self.cleaner is not None and (self.cleaner.practice<2.5 or self.heard<20)

    def speech(self, frame):
        return self.sense(frame)>(.6 if self.careful else .4) and frame@frame > len(frame)*.002**2

    def microphone(self, frame):
        """True once someone probably started talking. Playback should pause at once."""
        self.recent.append(frame)
        self.heard += 1
        self.votes.append(self.speech(frame))
        self.duck = 16 if self.sense.last>.12 and self.heard>=20 and frame@frame>len(frame)*.0015**2 else max(0,self.duck-1)
        return sum(self.votes)>=self.needed+2*self.careful

    def talking(self, frame):
        """Whether someone speaks while playback is paused."""
        self.recent.append(frame)
        return self.speech(frame)

    def false_alarm(self):
        self.votes.clear()
        self.needed = min(6,self.needed+1)

    def certain(self, paused):
        """Enough speech around the pause. A quick "stop" may be over before the pause ends."""
        return sum(paused[2:])>=5 if self.careful else sum(self.votes)+sum(paused)>=6
