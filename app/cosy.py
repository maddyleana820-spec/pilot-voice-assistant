"""Cosy and Cosmo: CosyVoice 3 speaks with more feeling, on the graphics card, as an add-on.

Until it is ready, and whenever it stumbles, the soft voice it learned its sound from speaks instead.
"""
import base64
import logging
import re
import threading
import time
import wave

import numpy as np

import addons
import prefs

VOICES = {"Cosy":"Luna","Cosmo":"Leo"}
WORDS = "Hey, it's good to hear from you. I had a quiet morning, and now I'm ready to help with anything you like."
SLOW = 20  # Seconds for one sentence. Longer means the graphics card is busy with something else.


def available(folder):
    from soft import installed
    return addons.installed("cosyvoice") and installed(folder/"kokoro")


def helper():
    return addons.helper("cosyvoice","addon_cosyvoice.py",idle=900,starting=150)


class Cosy:
    def __init__(self, soft, name):
        self.soft, self.name, self.failed, self.practised = soft, name, 0., None
        self.loading = threading.Lock()
        self.warm_up()

    def warm_up(self):
        def load():
            if not self.loading.acquire(blocking=False):
                return
            try:
                sample = str(self.sample())
                helper().ask(150,text="Hello there.",voice=self.name,sample=sample,words=WORDS)  # The first sentence takes half a minute.
                self.practised = helper().process
            except Exception as error:
                self.failed = time.monotonic()
                logging.warning("CosyVoice unavailable (%s)",type(error).__name__)
            finally:
                self.loading.release()
        threading.Thread(target=load,daemon=True).start()

    def sample(self):
        """A few seconds of the soft voice, made once."""
        path = addons.ROOT/"cosyvoice"/"voices"/(self.name+".wav")
        if not path.is_file():
            path.parent.mkdir(exist_ok=True)
            sound = np.concatenate(list(self.soft.quick(WORDS,"warm")))
            part = path.with_suffix(".part")
            with wave.open(str(part),"wb") as file:
                file.setnchannels(1)
                file.setsampwidth(2)
                file.setframerate(24000)
                file.writeframes((np.clip(sound,-1,1)*32767).astype("<i2").tobytes())
            part.replace(path)
        return path

    def quick(self, text, mood):
        yield from self.soft.quick(text,mood)

    def render(self, text, mood):
        from soft import warm
        words = " ".join(re.sub(r"<[^>]*>|[\[\]|]"," ",text).split())
        rest = time.monotonic()-self.failed<120 and self.failed
        if rest or not helper().ready() or self.practised is not helper().process:
            if not rest:
                self.warm_up()
            yield from self.soft.render(text,mood)
            return
        if not re.search(r"\w",words):
            return
        try:
            answer = helper().ask(SLOW,text=words,voice=self.name,sample=str(self.sample()),words=WORDS,mood=mood if prefs.get("expression")!="subtle" else "",speed=round(prefs.get("speed")/100,2))
            sound = np.frombuffer(base64.b64decode(answer["sound"]),"<i2").astype(np.float32)/32767
            if not len(sound) or len(sound)>24000*(4+len(words)/6):
                raise ValueError("Unusable sound")
        except (addons.Trouble,ValueError,KeyError) as error:
            self.failed = time.monotonic()
            logging.warning("CosyVoice stumbled (%s)",type(error).__name__)
            yield from self.soft.render(text,mood)
            return
        yield np.pad(warm(sound),(0,int(24000*.2)))
