import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import date, timedelta
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import basics
from dialogue import Dialogue
import everyday
import extras
import scribe
import tracker


class Base(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        for target, value in (("prefs.FILE",self.base/"settings.json"),("prefs._values",None),("organizer.BASE",self.base),("learning.BASE",self.base),("organizer.DATABASE",self.base/"tasks.sqlite3")):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)

    def say(self, text):
        what = extras.request(text)
        self.assertIsNotNone(what,text)
        return extras.run(what)


class NumberTests(Base):
    def test_numbers(self):
        for said, answer in {"What is 255 in binary?":"255 is 11111111 in binary.","convert 200 to hexadecimal":"200 is C8 in hexadecimal.","what's 1010 binary in decimal":"That's 10.","convert hex ff to decimal":"That's 255.",
                             "What is XIV in numbers?":"XIV is 14.","what's the roman numeral MMXXVI in digits":"MMXXVI is 2026.","What are the factors of 60?":"The factors of 60 are 1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30 and 60.","factors of 97":"97 is a prime number, so only 1 and 97.",
                             "What's the tip on 48 dollars?":"A 15 percent tip is 7.2 dollars, so 55.2 in all.","20 percent tip on $50":"The tip is 10, which makes 60 together.","split 90 euros between 4 people with 10 percent tip":"A 10 percent tip is 9 euros, so 99 in all, and 24.75 for each of the 4.",
                             "Split 90 euros between three people":"That's 30 each.","what's the sales tax on 80 at 19 percent":"The tax is 15.2, so 95.2 with it.","what's the area of a circle with radius 5":"The area is about 78.54, and the way around it about 31.42.",
                             "what's the volume of a box 2 by 3 by 4":"The volume is 24.","area of a triangle 3 by 4":"The area is 6.","volume of a cube with side 3":"The volume is 27.","count to three":"1, 2, 3.","count down from five":"5, 4, 3, 2, 1. Go!","how many cups in a liter":"That's 4.2268 cups."}.items():
            with self.subTest(said):
                self.assertEqual(self.say(said),answer)
        for said in ("what is mix","convert mild to numbers","split the bill between 3 people","count me in","how many people in France","what's the volume","i was born ready"):
            self.assertIsNone(extras.request(said),said)

    def test_age(self):
        age = date.today().year-1994
        self.assertEqual(self.say("How old am I if I was born in 1994?"),f"You'd be {age}, or {age-1} if your birthday is still to come this year.")

    def test_picks_and_stopwatch(self):
        self.assertRegex(self.say("Pick a random name from Anna, Ben and Cara"),"Anna|Ben|Cara")
        self.assertEqual(extras.request("how long has the stopwatch been running"),("stopwatch",("check",)))


class ComputerTests(Base):
    def setUp(self):
        super().setUp()
        p = patch("basics.known_folder",lambda name:str(self.base/name))
        p.start()
        self.addCleanup(p.stop)
        for name in ("desktop","downloads"):
            (self.base/name).mkdir()

    def test_folders_and_files(self):
        self.assertEqual(self.say("Create a folder called Holiday 2027"),"I made the folder Holiday 2027 on your desktop.")
        self.assertTrue((self.base/"desktop"/"Holiday 2027").is_dir())
        self.assertIn("already",self.say("make a folder called Holiday 2027 on my desktop"))
        self.assertEqual(self.say("make a text file called ideas in downloads"),"I made the file ideas in downloads.")
        (self.base/"downloads"/"ideas.txt").write_text("keep me")
        self.assertIn("already",self.say("make a text file called ideas in downloads"))
        self.assertEqual((self.base/"downloads"/"ideas.txt").read_text(),"keep me")
        self.assertIsNone(extras.request("make a folder for my photos"))

    def test_names_stay_inside_the_folder(self):
        up = "."*2
        for name in (up,"con","///"):
            self.assertIn("can't use",basics.do_new("folder",name,"desktop"))
        for sign in ("/","\\"):
            basics.do_new("folder",f"{up}{sign}{up}{sign}secret{sign}","desktop")
        self.assertFalse((self.base/"secret").exists() or (self.base.parent/"secret").exists())

    def test_folder_size(self):
        self.assertIn("empty",self.say("how big is my downloads folder"))
        (self.base/"downloads"/"a.bin").write_bytes(b"x"*2048)
        self.assertEqual(self.say("how big is my downloads folder"),"Your downloads folder has 1 file, 2 kilobytes in all.")

    def test_dark_mode(self):
        self.assertEqual(extras.request("switch to dark mode"),("theme",(True,)))
        self.assertEqual(extras.request("turn off dark mode"),("theme",(False,)))
        self.assertEqual(extras.request("turn on the light"),("no_device",("light",)))  # A lamp, not the light theme.
        with patch("winreg.OpenKey"), patch("winreg.SetValueEx") as written, patch("basics.ctypes.windll.user32.SendMessageTimeoutW"):
            self.assertEqual(basics.do_theme(True),"Dark mode is on.")
        self.assertEqual([c.args[4] for c in written.call_args_list],[0,0])

    def test_speed(self):
        self.assertIn("speed",extras.ONLINE)
        with patch("basics.urlopen",side_effect=lambda *a,**k:io.BytesIO(b"x"*2_000_000)):
            self.assertIn("megabits per second",self.say("How fast is my internet?"))
        with patch("basics.urlopen",side_effect=OSError):
            self.assertIn("couldn't reach",self.say("run a speed test"))

    def test_pictures(self):
        with patch("basics.webbrowser.open") as opened:
            self.assertEqual(self.say("Show me a picture of a red panda"),"Here are pictures of red panda.")
        self.assertTrue(opened.call_args[0][0].endswith("q=red+panda"))
        self.assertIsNone(extras.request("show me pictures of my dog"))


class NameTests(unittest.TestCase):
    def test_every_request_has_one_meaning(self):
        """Two parts with a function of the same name would hide one of them."""
        found = {}
        for part in (extras,*extras.PARTS):
            for name, thing in vars(part).items():
                if name.startswith("do_") and getattr(thing,"__module__","")==part.__name__:
                    found.setdefault(name,[]).append(part.__name__)
        self.assertEqual({n:p for n,p in found.items() if len(p)>1},{})


class PlaceTests(Base):
    def test_where_things_are(self):
        self.assertEqual(self.say("I put my car keys in the drawer by my bed"),"Got it. Ask me, where are my car keys, when you need them.")
        self.assertEqual(self.say("Where are my keys?"),"Your car keys are in the drawer by your bed. You told me today.")
        self.say("I parked on level 3")
        self.assertEqual(self.say("where did I park"),"Your car is on level 3. You told me today.")
        tracker._change("UPDATE places SET day=? WHERE name='car'",(date.today()-timedelta(days=4)).isoformat())
        self.assertIn("4 days ago",self.say("where is my car"))
        self.assertIn("haven't told me",self.say("where did I put my passport"))
        for said in ("I put my trust in you","I left my job in May","where is the Eiffel Tower","I left my phone at 5 pm"):
            self.assertIsNone(extras.request(said),said)
        self.assertIn("places",tracker.export())


class WordingTests(Base):
    def test_notes_and_habits(self):
        self.assertEqual(scribe.request("write down what we say in this meeting"),("start",""))
        self.assertEqual(scribe.request("write down everything that's said about the budget"),("start","the budget"))
        self.assertIn("meditate",self.say("track whether I meditate every day").lower())
        self.assertIsNone(extras.request("I read my book today, tick it off"))
        self.say("track reading my book as a habit")
        self.assertEqual(extras.request("I read my book today, tick it off"),("habit_done",("reading my book",)))

    def test_other_wordings(self):
        d = Dialogue()
        d.wake = False
        self.assertEqual(d.accept("start my morning routine")[0],"briefing")
        self.assertEqual(d.accept("minimize everything"),("auto",["show desktop"]))
        self.assertEqual(d.accept("spell check this")[0],"marked")
        self.assertEqual(d.accept("switch to dark mode"),("extra",("theme",(True,))))
        self.assertEqual(extras.request("give me some courage"),("quote",()))

    def test_weather_every_morning(self):
        self.assertEqual(everyday.later("every day at 7 am tell me the weather")[3:],(7,0))
        self.assertIsNone(everyday.later("tell me the weather in 10 minutes"))
        self.assertIsNone(everyday.later("what's the weather at 7"))


if __name__=="__main__":
    unittest.main()
