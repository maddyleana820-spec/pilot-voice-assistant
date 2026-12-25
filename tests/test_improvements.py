import test_isolated  # noqa: F401 (first, so nothing real is touched)
import asyncio
from contextlib import nullcontext
from datetime import datetime
import itertools
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

import commands
from dialogue import Dialogue, FOLLOW_UP
from folders import IDS, known_folder
from everyday import Due
from live import Live, bell, only_instance
from organizer import CLOCK, clock_delay, number, request


class WakeTests(unittest.TestCase):
    def test_ignores_background_speech(self):
        d = Dialogue(wake=True)
        for text in ("open calculator","What a lovely day","confirm","stop listening","she wants to be a pilot"):
            self.assertEqual(d.accept(text),("ignore",""))
        self.assertEqual(d.accept("Pilot, open calculator"),("auto",["open calculator"]))

    def test_name_last(self):
        self.assertEqual(Dialogue(wake=True).accept("Open calculator, Pilot."),("auto",["open calculator"]))

    def test_follow_up_window(self):
        d = Dialogue(wake=True)
        with patch("dialogue.time.monotonic") as clock:
            clock.return_value = 100
            d.accept("Pilot, how are you?")
            clock.return_value = 150  # A long spoken reply just ended.
            d.extend()
            clock.return_value = 150+FOLLOW_UP-1
            self.assertEqual(d.accept("And tomorrow?")[0],"ask")
            d.extend()
            clock.return_value += FOLLOW_UP+5
            self.assertEqual(d.accept("too late")[0],"ignore")
            # Speech that began inside the window counts even if it ended later.
            self.assertEqual(d.accept("Long question",clock.return_value-10)[0],"ask")

    def test_goodbye_closes_window(self):
        d = Dialogue(wake=True)
        d.accept("Pilot, goodbye")
        d.extend()
        self.assertEqual(d.accept("open calculator")[0],"ignore")

    def test_confirmation_needs_no_name(self):
        d = Dialogue(wake=True)
        d.accept("Pilot, hello")
        d.offer(["close window"])
        d.awake_until = 0
        self.assertEqual(d.accept("confirm"),("run",["close window"]))


class AnswerTests(unittest.TestCase):
    def test_time_and_date_without_model(self):
        for text in ("What time is it?","What’s the date?","Pilot, what day is it?"):
            self.assertEqual(Dialogue().accept(text)[0],"say")

    def test_unclear_reminder_never_reaches_model(self):
        self.assertEqual(Dialogue().accept("Remind me to call mom"),("say","When should I remind you?"))
        self.assertEqual(Dialogue().accept("Remind me what we discussed")[0],"ask")

    def test_numbers(self):
        self.assertEqual([number(w) for w in ("forty five","forty-five","ninety","a","12","banana")],[45,45,90,1,12,0])

    def test_relative(self):
        for text,delay in (("remind me in forty five minutes to eat",2700),("remind me in half an hour to eat",1800),
                           ("remind me to eat in 2 hours",7200)):
            self.assertEqual(request(text),("add_task",{"title":"eat","delay_seconds":delay}))

    def test_clock(self):
        now = datetime(2026,3,10,14,0)
        for text,hours in (("at 5 pm",3),("at 5:30 p.m.",3.5),("at five",3),("at 1 pm",23),("at noon",22),
                           ("tomorrow at nine",19),("tomorrow at 3",25),("at 9 am tomorrow",19),("today at 1 pm",0),
                           ("at midnight",10),("at 25",0),("at banana",0)):
            m = re.fullmatch(CLOCK,text,re.I)
            self.assertAlmostEqual(clock_delay(m,now)/3600 if m else -1,hours,msg=text)

    def test_clock_phrases(self):
        for text in ("Remind me at 5 pm to call Emma.","Remind me to call Emma at 5 p.m.",
                     "Remind me tomorrow at nine to call Emma","Remind me to call Emma tomorrow at nine"):
            name,args = request(text)
            self.assertEqual((name,args["title"]),("add_task","call Emma"),text)
            self.assertGreater(args["delay_seconds"],0)


class FolderTests(unittest.TestCase):
    def test_real_folders(self):
        for name in IDS:
            self.assertTrue(known_folder(name).is_absolute())

    def test_moved_folder_opens(self):
        with patch("commands.known_folder",return_value=Path("X:/Moved/Desktop")), \
                patch("commands.os.startfile",create=True) as start:
            commands.execute("open desktop",None)
        start.assert_called_once_with(str(Path("X:/Moved/Desktop")))


class AudioTests(unittest.TestCase):
    def setUp(self):
        fake = patch('live.due',return_value=None)  # Leave real tasks alone.
        fake.start()
        self.addCleanup(fake.stop)

    def play(self, live, blocks):
        """Feed 30 ms blocks through the listener without waiting in real time."""
        blocks = iter(blocks)
        class Feed:
            def empty(self): return True
            def get(self,timeout):
                try:
                    return next(blocks)
                except StopIteration:
                    live.stop.set()
                    raise __import__("queue").Empty from None
        live.frames = Feed()
        return live.listen()

    def test_steady_noise_is_not_transcribed(self):
        live = Live()
        noise = np.random.default_rng(3).normal(0,.012,(900,480)).astype("float32")
        self.assertIsNone(self.play(live,noise))
        self.assertGreater(live.floor,.008)

    def test_speech_is_returned(self):
        live = Live()
        with patch.object(live,"voiced",side_effect=lambda f:float(np.abs(f).max())>.02):
            loud,silent = np.full((20,480),.05,dtype="float32"),np.zeros((40,480),dtype="float32")
            self.assertIsNotNone(self.play(live,[*silent,*loud,*silent]))

    def test_pause_after_name_keeps_one_turn(self):
        live = Live()
        with patch.object(live,"voiced",side_effect=lambda f:float(np.abs(f).max())>.02):
            loud,silent = np.full((14,480),.05,dtype="float32"),np.zeros((40,480),dtype="float32")
            heard = self.play(live,[*silent,*loud,*silent[:18],*loud,*loud,*silent])
        self.assertEqual(int((np.abs(heard)>.01).sum()),42*480)

    def test_dead_microphone_is_noticed(self):
        live = Live()
        live.last_frame = time.monotonic()-6
        with self.assertRaises(OSError):
            live.listen()

    def test_audio_recovers(self):
        live = Live()
        attempts, restarts = [], []
        def device(**_):
            attempts.append(1)
            if len(attempts)==1:
                raise OSError("unplugged")
            return nullcontext()
        async def loop(_):
            live.stop.set()
        fake = SimpleNamespace(InputStream=device,_terminate=lambda:None,_initialize=lambda:restarts.append(1))
        with patch.object(live,"loop",loop), self.assertLogs(level="WARNING"):
            asyncio.run(live.converse(None,fake,pause=0))
        self.assertEqual((len(attempts),len(restarts)),(2,1))


class RingTests(unittest.TestCase):
    ALARM = Due("alarm","","This is your alarm.",True)

    def ring(self, heard, muted=False):
        """Ring with someone talking over every bell."""
        live, played = Live(), []
        if muted:
            live.muted.set()
        def speak(sound,*args):
            played.append(sound)
            return bool(heard)
        with patch.object(live,"speak",speak), patch.object(live,"listen",return_value=np.zeros(480)), \
                patch.object(live,"hear",side_effect=heard), \
                patch("live.time.monotonic",side_effect=itertools.count(0,3)):
            return asyncio.run(live.ring(self.ALARM,0)), played

    def test_only_an_answer_stops_it(self):
        text, played = self.ring(["and now the news","la la la","Okay, stop."])
        self.assertIsNone(text)
        self.assertEqual(len(played),3)

    def test_snooze_is_passed_on(self):
        self.assertEqual(self.ring(["Snooze for ten minutes."])[0],"Snooze for ten minutes.")

    def test_gives_up_after_a_minute(self):
        text, played = self.ring([])
        self.assertIsNone(text)
        self.assertIn("This is your alarm.",[p for p in played if isinstance(p,str)])
        self.assertLess(len(played),25)

    def test_sounds_while_muted(self):
        live, written = Live(), []
        live.muted.set()
        class Output:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def abort(self): pass
            def write(self,data): written.append(float(np.abs(data).max()))
        with patch.dict(sys.modules,sounddevice=SimpleNamespace(OutputStream=lambda **_:Output())):
            live.speak(bell(),0,object())
            self.assertFalse(written)
            live.speak(bell(),0,object(),True)
        self.assertGreater(max(written),.1)
        self.assertLessEqual(max(written),1)

    def test_failed_speaker_keeps_the_alarm(self):
        live = Live()
        with patch.object(live,"speak",side_effect=OSError), patch("live.restore") as restore:
            with self.assertRaises(OSError):
                asyncio.run(live.deliver(self.ALARM,0))
        restore.assert_called_once_with(self.ALARM)


@unittest.skipUnless(sys.platform=="win32","Windows only")
class InstanceTests(unittest.TestCase):
    def test_second_copy_is_refused(self):
        name = f"Local\\PilotTest{time.time_ns()}"
        self.assertTrue(only_instance(name))
        self.assertIsNone(only_instance(name))


class MenuTests(unittest.TestCase):
    def test_choice_is_remembered(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from companion import Companion, QApplication
        self.app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"layout.json"
            bot = Companion(Live(),path)
            self.assertTrue(bot.live.dialogue.wake)
            bot.wake.trigger()
            self.assertFalse(bot.live.dialogue.wake)
            other = Companion(Live(),path)
            self.assertFalse(other.live.dialogue.wake)
            other.close()
            bot.close()
