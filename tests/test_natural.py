import test_isolated  # noqa: F401 (first, so nothing real is touched)
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import numpy as np

from voice_menu import Voices, command
from natural import Natural, PRESETS, phrases
from speech import render


class TestNatural(unittest.TestCase):
    def test_new_default_and_saved_choice(self):
        with TemporaryDirectory() as temp, patch("voice_menu.Natural", side_effect=lambda _,n:n):
            path = Path(temp)
            model = path/"supertonic-3"
            (model/"onnx").mkdir(parents=True)
            (model/"onnx"/"vocoder.onnx").touch()
            (model/"voice_styles").mkdir()
            for style in PRESETS.values():
                (model/"voice_styles"/(style+".json")).touch()
            bank = Voices(path,None)
            self.assertEqual(bank.name,"Nova")
            self.assertEqual(bank.respond(command("Preview Zoe"))[0],"Zoe")
            self.assertEqual(bank.name,"Nova")
            bank.respond(command("Switch to Mia"))
            self.assertEqual(Voices(path,None).name,"Mia")

    def test_native_cue_and_sample_rate(self):
        with patch("natural.engine") as engine:
            tts = engine.return_value
            tts.sample_rate = 44100
            tts.synthesize.return_value = (np.zeros((1,44100),dtype=np.float32),1)
            data = next(render(Natural(None,"Nova"),"<breath> Take your time.","gentle"))
            self.assertEqual(len(data),24000+4200)
            self.assertEqual(tts.synthesize.call_args.kwargs["text"],"<breath> Take your time.")
            self.assertLess(tts.synthesize.call_args.kwargs["speed"],1)

    def test_early_phrase(self):
        text="Absolutely! "+("We can work through this together, "*8).strip()
        parts=list(phrases(text))
        self.assertEqual(parts[0],"Absolutely!")
        self.assertEqual(" ".join(parts),text)
        self.assertLessEqual(max(map(len,parts)),125)
