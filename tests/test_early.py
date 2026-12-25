"""Hearing the end of a request sooner, without cutting anyone off."""
import test_isolated  # noqa: F401  Keeps tests away from the real settings.
from pathlib import Path
import queue
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import live
import streaming
from dialogue import finished
from live import Live
from streaming import boundary


class FinishedTests(unittest.TestCase):
    def test_complete_requests(self):
        for said in ("Close Spotify.","Pilot, open the calculator","Set volume to 30.","What time is it?","Pause."):
            self.assertIs(finished(said),True,said)

    def test_middle_of_a_sentence(self):
        for said in ("Remind me to","Set a timer for","Search for","I was thinking that,","Hello...","Open",""):
            self.assertIs(finished(said),False,said)

    def test_anything_else_waits_as_usual(self):
        for said in ("Play Believer","Tell me a story.","Where are you from?","Set a timer for 10 minutes."):
            self.assertIsNone(finished(said),said)


class EarlyTests(unittest.TestCase):
    def listen(self, words, quiet=80, pending=False):
        """How many quiet frames it takes until the sentence counts as finished, and what was heard."""
        one = Live()
        one.dialogue.pending = ["shut down computer"] if pending else []
        said = [np.full(480,.1,dtype="float32")]*40+[np.zeros(480,dtype="float32")]*quiet
        used = []
        class Feed:
            def empty(self): return True
            def get(self, timeout):
                if len(used)==len(said):
                    one.stop.set()
                    raise queue.Empty
                used.append(1)
                return said[len(used)-1]
        class Now:  # Works at once, so that the test doesn't depend on timing.
            def submit(self, work, *a):
                value = work(*a)
                return SimpleNamespace(done=lambda:True,exception=lambda:None,result=lambda timeout=None:value)
        one.frames, one.early = Feed(), Now()
        one.voiced = lambda frame: bool(frame.any())
        reads = []
        one.read = lambda sound: reads.append(len(sound)) or words
        with patch("live.due",return_value=None):
            sound = one.listen()
        return len(used)-40, one.hear(sound) if sound is not None else None, len(reads)

    def test_a_finished_command_ends_sooner_than_an_unfinished_one(self):
        command, heard, reads = self.listen("Close Spotify.")
        self.assertEqual((heard,reads),("Close Spotify.",1))  # Not worked out twice.
        chat = self.listen("Tell me a nice story.")[0]
        open_end = self.listen("Remind me to")[0]
        self.assertLess(command,chat)
        self.assertLess(chat,open_end)

    def test_approval_is_never_rushed(self):
        waited, heard, reads = self.listen("Yes.",pending=True)
        self.assertGreater(waited,self.listen("Close Spotify.")[0])
        self.assertEqual((heard,reads),("Yes.",1))

    def test_a_failed_early_attempt_is_repeated(self):
        one = Live()
        one.read = lambda sound: "Hello."
        sound = np.zeros(1600,dtype="float32").view(live.hearing.Sound)
        def fail(timeout): raise RuntimeError
        sound.early = SimpleNamespace(result=fail)
        with self.assertLogs(level="WARNING"):
            self.assertEqual(one.hear(sound),"Hello.")


class ModelTests(unittest.TestCase):
    def load(self, root, broken=()):
        tried = []
        class Model:
            def __init__(self, name, **options):
                tried.append(name)
                if Path(name).name in broken:
                    raise RuntimeError
            def transcribe(self, *a, **k): return [], None
        with patch("live.ROOT",Path(root)):
            live.load_whisper(Model)
        return [Path(t).name for t in tried]

    def test_the_practiced_model_comes_first_and_has_a_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(self.load(root),["large-v3-turbo"])
            folder = Path(root)/"voices/hearing/listening"
            folder.mkdir(parents=True)
            (folder/"model.bin").write_bytes(b"x")
            self.assertEqual(self.load(root),["listening"])
            with patch("live.ROOT",Path(root)):
                practiced = live.load_whisper(lambda *a,**k: SimpleNamespace(transcribe=lambda *a,**k: ([],None)))
            self.assertLess(practiced.doubt,-.4)
            self.assertEqual(self.load(root,["listening"]),["listening","large-v3-turbo"])
            self.assertEqual(self.load(root,["listening","large-v3-turbo"]),["listening","large-v3-turbo","base.en"])


class LookupTests(unittest.TestCase):
    def reply(self):
        one = streaming.Reply("What is the capital of Italy?",[],"","auto",notes="",online=True)
        one.topic = "Italy"
        return one

    def test_a_stalled_connection_does_not_keep_anyone_waiting(self):
        done = threading.Event()
        with patch("streaming.LOOKUP",.05), patch("learning.research",lambda *a: done.wait(5)):
            with self.assertRaises(streaming.learning.Unreachable):
                self.reply().look_up()
            done.set()

    def test_results_and_errors_are_passed_on(self):
        with patch("learning.research",return_value="Rome"):
            self.assertEqual(self.reply().look_up(),"Rome")
        with patch("learning.research",side_effect=ValueError), self.assertRaises(ValueError):
            self.reply().look_up()


class PhraseTests(unittest.TestCase):
    def test_first_words_stop_at_a_natural_breath(self):
        text = "Portugal is stunning in early May because the weather is perfect"
        self.assertEqual(text[:boundary(text,True)],"Portugal is stunning in early May")
        self.assertEqual(boundary(text,False),0)


if __name__ == "__main__":
    unittest.main()
