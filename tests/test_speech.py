import test_isolated  # noqa: F401 (first, so nothing real is touched)
import asyncio
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock

import numpy as np

from live import Live
from dialogue import Dialogue
from speech import Cleaner, Interrupt, SpeechSense


class SpeechTests(unittest.TestCase):
    def test_echo_is_removed(self):
        cleaner, rng = Cleaner(), np.random.default_rng(17)
        said = rng.normal(0,.08,24000*6).astype("float32")*np.repeat(rng.uniform(.2,1,60),2400).astype("float32")
        heard = np.concatenate([np.zeros(1600),np.interp(np.arange(0,len(said),1.5),np.arange(len(said)),said)*.4]).astype("float32")
        left = []
        for i in range(190):
            block = said[i*720:i*720+720]
            cleaner.playing.extend(np.interp(np.arange(0,720,1.5),np.arange(720),block).astype("float32").reshape(3,160))
            left.append(cleaner.clean(heard[i*480:i*480+480]))
        before, after = heard[480*120:480*190], np.concatenate(left[120:])
        self.assertLess(np.sqrt(np.mean(after**2)),np.sqrt(np.mean(before**2))*.2)

    def test_short_noise_does_not_interrupt(self):
        sense = lambda frame: float(frame.max()>.01)
        gate = Interrupt(type("Sense",(),{"last":0.,"reset":lambda s:None,"__call__":lambda s,f:sense(f)})())
        loud = np.full(480,.05,dtype="float32")
        self.assertFalse(gate.microphone(loud))
        self.assertFalse(gate.microphone(loud))
        for _ in range(7):
            self.assertFalse(gate.microphone(loud*0))

    def test_real_detector_ignores_noise(self):
        sense, rng = SpeechSense(), np.random.default_rng(1)
        self.assertLess(max(sense(rng.normal(0,.02,480).astype("float32")) for _ in range(40)),.4)

    def test_playback_aborts_and_first_word_is_kept(self):
        assistant = Live()
        frame = np.full((480,1),.05,dtype="float32")
        class Device:
            aborted = False
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def write(self,block):
                assistant.microphone(frame)
            def abort(self):
                self.aborted = True
        device = Device()
        fake = SimpleNamespace(OutputStream=lambda **kw: device)
        with patch.dict(sys.modules,sounddevice=fake), patch("live.render",return_value=[np.zeros(48000)]), \
                patch("speech.SpeechSense.__call__", return_value=1.):
            self.assertTrue(assistant.speak("Test",0,object()))
        self.assertTrue(device.aborted)
        self.assertTrue(assistant.capture)
        for _ in range(24):
            assistant.microphone(frame*0)
        recording = assistant.listen()
        np.testing.assert_allclose(recording[:480*4],.05)
        self.assertFalse(assistant.capture)

    def test_tone_override_and_auto(self):
        d=Dialogue()
        with patch("dialogue.tool",new=AsyncMock(return_value="")), \
                patch("dialogue.plan",return_value=([], "[excited]That's wonderful!",False)):
            self.assertEqual(d.accept("use a gentle tone")[0],"say")
            self.assertEqual(asyncio.run(d.ask(None,"Good news")),("say","That's wonderful!"))
            self.assertEqual(d.mood,"gentle")
            d.accept("automatic tone")
            asyncio.run(d.ask(None,"Good news"))
            self.assertEqual(d.mood,"excited")
            self.assertNotIn("[excited]",d.history[-1]["content"])
