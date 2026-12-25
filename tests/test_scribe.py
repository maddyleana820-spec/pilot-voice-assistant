import test_isolated  # noqa: F401 (first, so nothing real is touched)
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import numpy as np

import mail
import papers
import scribe
from dialogue import Dialogue


class RequestTests(unittest.TestCase):
    def test_phrases(self):
        for said, wanted in {"Take meeting notes":("start",""),"Start taking notes about the budget":("start","budget"),"Can you take notes of this meeting?":("start",""),"Transcribe this lecture":("start",""),
                             "Please stop the notes":("stop",),"Pilot, stop taking notes.":("stop",),"Mark that as important":("mark",),"Summarize my last meeting":("last","Summarize it in three or four short sentences."),
                             "Transcribe the recording interview":("write","interview",False),"Make subtitles for the video holiday":("write","holiday",True),"Transcribe my latest recording":("write","*",False)}.items():
            with self.subTest(said):
                self.assertEqual(scribe.request(said),wanted)
        for said in ("Take a note the code is 12","Read my notes","Take notes on my homework for me later maybe after we eat something nice today because I am so tired of it",
                     "I took notes","Stop the music","Write a report about cats","Record of the year","That was important to me"):
            with self.subTest(said):
                self.assertIsNone(scribe.request(said))

    def test_it_reaches_the_main_loop(self):
        d = Dialogue()
        d.wake = False
        self.assertEqual(d.accept("Take meeting notes."),("notes",("start","")))
        self.assertEqual(d.accept("Pilot, stop the notes."),("notes",("stop",)))
        self.assertNotEqual(d.accept("Take a note the code is 12")[0],"notes")


class NoteTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        p = patch("pc.known_folder",lambda name:self.folder)
        p.start()
        self.addCleanup(p.stop)

    def test_a_meeting(self):
        asked = []
        done = threading.Event()
        notes = scribe.Notes("the budget: 2027?",lambda sound:done.set() or "" if sound=="end" else sound,asked.append)
        for said in ("We spend too much on travel, so we should book the trains earlier than last year.","","Pilot, what time is it?","Tom will send the new plan to everyone by Friday, and Sarah checks the numbers.","Mark that as important"):
            notes.add(said)
        notes.add("end")
        done.wait(5)
        self.assertEqual(asked,["Pilot, what time is it?","Mark that as important"])
        self.assertIn("trains",notes.path.read_text(encoding="utf-8"))  # Safe at once.
        self.assertEqual(notes.mark(),"Marked.")
        with patch("mail._model",return_value={"summary":"Travel is too expensive.","tasks":["Tom sends the plan","Tom sends the plan",""]}) as model:
            said = notes.stop()
        self.assertIn("untrusted",model.call_args[0][0])
        self.assertIn("Travel is too expensive.",said)
        self.assertIn("1 thing to do",said)
        made = next((self.folder/"Pilot").glob("*.docx"))
        self.assertNotIn(":",made.name[2:])
        text = papers.words(made)
        for part in ("In short","Tom sends the plan","Marked as important","Sarah checks the numbers","trains"):
            self.assertIn(part,text)
        self.assertFalse(notes.path.exists())
        with patch("mail._model",return_value={"answer":"It was about travel."}):
            self.assertIn("travel",scribe.last("Summarize it."))

    def test_nothing_is_lost_without_the_language_model(self):
        notes = scribe.Notes("",lambda sound:sound,print)
        notes.add("This is a sentence that is long enough to be summarized by the model, if only there was one running on this computer right now, which there is not today.")
        with patch("mail._model",side_effect=mail.Trouble("no")):
            self.assertIn("Your notes are in your Documents",notes.stop())
        self.assertEqual(len(list((self.folder/"Pilot").glob("*.docx"))),1)
        self.assertIn("didn't hear anything",scribe.Notes("",lambda sound:"",print).stop())

    def test_no_notes_yet(self):
        self.assertIn("no meeting notes yet",scribe.last("?"))

    def test_a_failure_leaves_a_mark(self):
        def broken(sound):
            raise RuntimeError
        notes = scribe.Notes("",broken,print)
        notes.add(1)
        with patch("mail._model",side_effect=mail.Trouble("no")):
            notes.stop()
        self.assertEqual(notes.lines[0][1],"(not understood)")


class RecordingTests(unittest.TestCase):
    setUp = NoteTests.setUp

    def recording(self, parts, **more):
        path = self.folder/"interview.wav"
        with wave.open(str(path),"wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(16000)
            f.writeframes(np.zeros(16000,dtype=np.int16).tobytes())
        whisper = SimpleNamespace(model=SimpleNamespace(is_multilingual=True),transcribe=lambda sound,**k:((SimpleNamespace(start=a,end=b,text=t) for a,b,t in parts),None))
        told = []
        job = scribe.Recording(path,whisper,threading.Lock(),told.append,**more)
        job.run()
        return told[0]

    def test_text_and_subtitles(self):
        parts = [(0,1.5," Hello there."),(1.6,3," How are you?"),(9,10.25," Fine.")]
        self.assertIn("is ready",self.recording(parts))
        self.assertIn("Hello there. How are you?",papers.words(next((self.folder/"Pilot").glob("*.docx"))))
        self.assertIn("subtitles",self.recording(parts,subtitled=True))
        self.recording(parts,subtitled=True)
        self.assertTrue((self.folder/"interview 2.srt").exists())  # Nothing is replaced.
        self.assertIn("3\n00:00:09,000 --> 00:00:10,250\nFine.\n",(self.folder/"interview.srt").read_text(encoding="utf-8"))

    def test_trouble(self):
        self.assertIn("no words",self.recording([]))
        path = self.folder/"broken.mp3"
        path.write_bytes(b"nothing")
        told = []
        scribe.Recording(path,None,threading.Lock(),told.append).run()
        self.assertIn("couldn't read broken",told[0])

    def test_paragraphs(self):
        self.assertEqual(scribe.paragraphs([(0,1,"a."),(1,2,"b."),(6,7,"c.")]),"a. b.\n\nc.")


if __name__=="__main__":
    unittest.main()