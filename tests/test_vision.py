import test_isolated  # noqa: F401 (first, so nothing real is touched)
import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtGui import QColor, QImage

import numpy as np
import vision
from dialogue import Dialogue
from live import Live


def packets(*parts):
    return [json.dumps({"message":{"content":p},"done":i==len(parts)-1}) for i,p in enumerate(parts)]


class ScreenTests(unittest.TestCase):
    def test_phrases(self):
        for text in ("What does this error mean?","What's on my screen?","Read this page","Summarize this document.","How do I fix this error?",
                     "What am I looking at?","Look at my screen and tell me what's wrong","Explain this chart","Can you see my screen?"):
            self.assertEqual(Dialogue().accept(text),("screen",text))
        for text in ("Why is my screen flickering?","Close this window","How do I clean my screen?","Take a screenshot","What's the weather?",
                     "Save this page","Maximize window","What is an error message?","Lock the screen","Tell me a story"):
            self.assertNotEqual(Dialogue().accept(text)[0],"screen",text)

    def test_needs_name_and_permission(self):
        d = Dialogue(wake=True)
        self.assertEqual(d.accept("What's on my screen?")[0],"ignore")
        d.look = False
        self.assertIn("turned off",d.accept("Pilot, what's on my screen?")[1])

    def test_answer_is_spoken_and_marked_untrusted(self):
        reply = vision.ScreenReply("What does this error mean?","")
        reply.read(packets("The **printer** can't ","connect. Restart it",", then try again."))
        spoken = [phrase for phrase,_ in reply.queue.queue]
        self.assertEqual(" ".join(spoken),"Let me look. The printer can't connect. Restart it, then try again.")
        d = Dialogue()
        reply.played = spoken
        self.assertIsNone(reply.finish(d,False))
        self.assertNotIn("Let me look",d.history[-1]["content"])
        self.assertIn("Untrusted",d.history[-1]["content"])

    def test_screen_text_cannot_act(self):
        reply = vision.ScreenReply("Summarize this page","")
        reply.read(packets('{"actions":["open calculator"],"affect":"warm","answer":""}'))
        reply.played = ["x"]
        d = Dialogue()
        self.assertIsNone(reply.finish(d,False))
        self.assertFalse(d.pending)
        self.assertNotIn("format",reply.payload)

    def test_missing_model_explains_itself(self):
        reply = vision.ScreenReply("What's on my screen?","")
        with patch("streaming.http.client.HTTPConnection") as conn, self.assertLogs(level="WARNING"):
            conn.return_value.getresponse.return_value.__enter__.return_value.status = 404
            reply.run()
        self.assertTrue(any(item and "extra download" in item[0] for item in reply.queue.queue))

    def test_spoken_question_reaches_the_screen(self):
        live, spoken = Live(), []
        def speak(value,*args):
            spoken.append(value)
            live.stop.set()
            return False
        reply = vision.ScreenReply("What does this error mean?","")
        with patch.object(live,"listen",return_value=np.zeros(480)), patch.object(live,"speak",speak), \
                patch.object(live,"hear",return_value="Pilot, what does this error mean?"), \
                patch("live.vision.look",return_value=reply) as look:
            asyncio.run(live.loop(None))
        self.assertEqual(look.call_args.args[0],"what does this error mean?")
        self.assertEqual(spoken,[reply])

    def test_large_pictures_shrink(self):
        import base64
        image = QImage(3840,2160,QImage.Format_RGB32)
        image.fill(QColor("red"))
        small = QImage.fromData(base64.b64decode(vision.encode(image)))
        self.assertEqual((small.width(),small.height()),(vision.LONGEST,vision.LONGEST*9//16))

    def test_menu_switch_is_remembered(self):
        from companion import Companion, QApplication
        self.app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as folder:
            bot = Companion(Live(),Path(folder)/"layout.json")
            self.assertTrue(bot.live.dialogue.look)
            bot.look.trigger()
            other = Companion(Live(),Path(folder)/"layout.json")
            self.assertFalse(other.live.dialogue.look)
            bot.close()
            other.close()
