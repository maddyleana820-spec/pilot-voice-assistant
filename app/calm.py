"""Rain, waves, wind and other calm sounds, made on this computer while they play. Also a guided breathing exercise."""
import logging
import re
import threading
import time

import numpy as np

RATE = 24000
NAMES = {"rain":"rain","rainfall":"rain","rainy":"rain","storm":"storm","thunder":"storm","thunderstorm":"storm","ocean":"ocean","sea":"ocean","wave":"ocean","waves":"ocean","ocean waves":"ocean","beach":"ocean",
         "wind":"wind","fire":"fire","fireplace":"fire","campfire":"fire","white noise":"white","white":"white","brown noise":"brown","brown":"brown","pink noise":"pink","pink":"pink","fan":"fan",
         "night":"night","crickets":"night","cricket":"night","forest":"forest","birds":"forest","bird":"forest","stream":"stream","river":"stream","creek":"stream"}
SAID = {"rain":"rain","storm":"a thunderstorm","ocean":"ocean waves","wind":"wind","fire":"a fireplace","white":"white noise","brown":"brown noise","pink":"pink noise","fan":"a fan","night":"a summer night","forest":"forest birds","stream":"a stream"}


def _noise(rng, n, power, low=0, high=RATE/2):
    """Noise whose loudness falls with the pitch: 0 is white, 1 is pink, 2 is brown."""
    f = np.fft.rfftfreq(n,1/RATE)
    shape = np.where((f>=max(low,20)) & (f<=high),np.maximum(f,20)**(-power/2),0)
    wave = np.fft.irfft(np.fft.rfft(rng.standard_normal(n))*shape,n)
    return wave/(np.abs(wave).max()+1e-9)


def _swell(n, seconds, low, phase=0.):
    """A slow rise and fall that ends where it began."""
    turns = max(1,round(n/RATE/seconds))
    return low+(1-low)*(.5+.5*np.sin(2*np.pi*(turns*np.arange(n)/n+phase)))


def _drops(rng, n, each, length, pitch):
    """Short decaying clicks or tones at random moments. each is how many there are per second."""
    out = np.zeros(n)
    size = int(length*RATE)
    t = np.arange(size)/RATE
    for start in rng.integers(0,n,round(n/RATE*each)):
        tone = np.sin(2*np.pi*rng.uniform(*pitch)*t+rng.uniform(0,6)) if pitch else rng.standard_normal(size)
        where = (start+np.arange(size))%n  # Around the end, so that the loop has no seam.
        out[where] += tone*np.exp(-t*5/length)*rng.uniform(.2,1)
    return out


def _chirps(rng, n, birds):
    out = np.zeros(n)
    for _ in range(birds):
        base, at = rng.uniform(2200,4200), int(rng.integers(0,n))
        for note in range(int(rng.integers(2,6))):
            size = int(rng.uniform(.05,.14)*RATE)
            t = np.arange(size)/size
            pitch = base*(1+.25*np.sin(np.pi*t*rng.uniform(.5,2)))
            where = (at+note*int(.17*RATE)+np.arange(size))%n
            out[where] += np.sin(2*np.pi*np.cumsum(pitch)/RATE)*np.sin(np.pi*t)**2*rng.uniform(.15,.5)
    return out


def make(kind, seconds=24, seed=None):
    """One loop of a sound, from -1 to 1, that can repeat without a click."""
    rng = np.random.default_rng(seed)
    n = int(seconds*RATE)
    if kind in ("white","pink","brown"):
        wave = _noise(rng,n,("white","pink","brown").index(kind))
    elif kind=="fan":
        wave = _noise(rng,n,1.6,high=2500)*_swell(n,1.1,.93)+.05*np.sin(2*np.pi*120*np.arange(n)/RATE)
    elif kind=="rain":
        wave = .7*_noise(rng,n,.9,low=300)*_swell(n,9,.8)+.12*_drops(rng,n,60,.012,(1500,5000))
    elif kind=="storm":
        rumble = _noise(rng,n,2.4,high=180)
        loud = np.zeros(n)
        for start in rng.integers(0,n,3):
            size = int(6*RATE)
            t = np.arange(size)/RATE
            loud[(start+np.arange(size))%n] += np.minimum(1,t*3)*np.exp(-t/1.6)
        wave = .6*_noise(rng,n,1,low=200)+1.3*rumble*loud+.1*_drops(rng,n,80,.012,(1200,4500))
    elif kind=="ocean":
        wave = _noise(rng,n,1.3,high=5000)*_swell(n,8,.12)**1.6+.35*_noise(rng,n,.7,low=1200)*_swell(n,8,0,-.12)**3
    elif kind=="wind":
        wave = _noise(rng,n,1.8,low=60,high=900)*_swell(n,8,.25)+.5*_noise(rng,n,1,low=400,high=1400)*_swell(n,5,.05,.3)**2
    elif kind=="fire":
        wave = .5*_noise(rng,n,1.9,high=700)*_swell(n,3,.7)+.5*_drops(rng,n,7,.02,None)+.25*_drops(rng,n,1.2,.06,None)
    elif kind=="night":
        t = np.arange(n)/RATE
        beat = np.clip(np.sin(2*np.pi*24*t),0,1)*np.clip(np.sin(2*np.pi*round(seconds*1.5)/seconds*t),0,1)
        wave = .3*np.sin(2*np.pi*4300*t)*beat+.12*_noise(rng,n,1.2)
    elif kind=="forest":
        wave = .3*_noise(rng,n,1.3,high=3000)*_swell(n,7,.5)+_chirps(rng,n,max(4,round(seconds*.7)))
    else:  # A stream.
        wave = .5*_noise(rng,n,.8,low=400,high=6000)*_swell(n,4,.75)+.3*_drops(rng,n,45,.03,(500,1600))
    return (wave/(np.abs(wave).max()+1e-9)*.8).astype(np.float32)


class Player(threading.Thread):
    """Plays one loop until it is stopped, softly while Pilot listens or speaks."""
    def __init__(self, kind, minutes=0, wave=None):
        super().__init__(daemon=True)
        self.wave = wave
        self.kind, self.until = kind, time.monotonic()+minutes*60 if minutes else 0
        self.done, self.level = threading.Event(), .0

    def run(self):
        import sounddevice as sd
        wave, at, block = make(self.kind) if self.wave is None else self.wave, 0, 1200
        try:
            with sd.OutputStream(samplerate=RATE,channels=1,dtype="float32") as out:
                while self.level>.001 or not self.done.is_set():
                    ending = self.done.is_set() or self.until and time.monotonic()>self.until
                    if ending:
                        self.done.set()
                    goal = 0 if ending else VOLUME*(.25 if quiet() else 1)
                    step = max(-.02,min(.01,goal-self.level))  # Fades, so nothing starts or ends with a click.
                    ramp = np.linspace(self.level,self.level+step,block,dtype=np.float32)
                    self.level += step
                    out.write((np.take(wave,range(at,at+block),mode="wrap")*ramp).reshape(-1,1))
                    at = (at+block)%len(wave)
        except (OSError,sd.PortAudioError) as error:
            logging.warning("The sound stopped (%s)",type(error).__name__)
        finally:
            self.done.set()


VOLUME = .35
LOCK = threading.Lock()
_player = None
_hushed = _spoke = 0.


def hush(seconds=1.5, pilot=False):
    """Someone is speaking. The robot calls this again as long as it lasts."""
    global _hushed, _spoke
    _hushed = time.monotonic()+seconds
    if pilot:
        _spoke = _hushed


def speaking():
    """Whether Pilot speaks, or was just called. The voices on the radio don't count, or they would turn themselves down."""
    return time.monotonic()<_spoke


def quiet():
    return time.monotonic()<_hushed


def playing():
    return _player.kind if _player and not _player.done.is_set() else ""


def stop():
    global _player
    with LOCK:
        was = playing()
        if _player:
            _player.done.set()
        _player = None
    return was


def start(player):
    global _player
    stop()
    with LOCK:
        _player = player
        player.start()


def do_calm(kind, minutes=0):
    import everyday
    start(Player(kind,minutes))
    return f"Here's {SAID[kind]}"+(f" for {everyday.duration(minutes*60)}." if minutes else ". Say, stop the sound, when you've had enough.")


def do_calm_stop():
    return "Okay." if stop() else "No calming sound is playing."


# Breathing -------------------------------------------------------------------------

def do_breathe(rounds=3):
    """Said slowly. The dots make the voice pause."""
    one = "Breathe in, two, three, four. Hold, two, three, four. And out, two, three, four, five, six. "
    return "Sit comfortably and let your shoulders drop. "+one*max(1,min(5,rounds))+"Well done. How do you feel?"


# Requests --------------------------------------------------------------------------

def request(t, key):
    names = "|".join(sorted(NAMES,key=len,reverse=True))
    m = re.fullmatch(rf"(?:play|start|turn on|put on|i want|give me|make)(?: me)?(?: some| the| a| calm| calming| relaxing| soothing| soft)* ({names})(?: (?:sounds?|noises?|ambien(?:ce|t)))*(?: (?:for|to) (?:me|sleep|relax|study|focus|help me (?:sleep|relax|focus)))?(?: for (.+))?",key)
    if m and (re.search(r"sound|noise|ambien|waves|rain|crickets|fireplace|campfire|thunder",key)):
        import everyday
        seconds = everyday.take_duration(m[2])[0] if m[2] else 0
        if m[2] and not seconds:
            return None
        return "calm",(NAMES[m[1]],min(720,max(1,round(seconds/60))) if seconds else 0)
    m = re.fullmatch(r"(?:play|start|turn on|put on)(?: me)?(?: some| a| the)? (?:sleep|sleeping|calm|calming|relaxing|relaxation|soothing|nature|background|ambient) (?:sounds?|noises?)(?: for (.+))?|help me (?:fall asleep|sleep)",key)
    if m:
        import everyday
        seconds = everyday.take_duration(m[1])[0] if m[1] else 0
        return "calm",("rain",min(720,max(1,round(seconds/60))) if seconds else (45 if key.startswith("help") else 0))
    if re.fullmatch(rf"(?:stop|turn off|end|switch off|no more) (?:the |that |this |these )?(?:(?:{names}|sleep|calm|calming|relaxing|nature|background|ambient)(?: sounds?| noises?)?|sounds?|noises?)|(?:turn|switch) the (?:{names}|sounds?|noises?)(?: sounds?| noises?)? off",key):
        return "calm_stop",()
    if re.fullmatch(r"(?:let's |help me |can we |guide me through )?(?:start |do )?(?:a |an |some )?(?:breathing|breath)(?: (?:exercise|exercises|session))?|(?:help me|let's|guide me to) (?:breathe|calm down|relax)|breathe with me|(?:i need to|i want to) (?:calm down|breathe)",key):
        return "breathe",()