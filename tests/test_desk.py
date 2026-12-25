import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch

import desk
import extras
import prefs
import writer


class DeskTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        for target, value in (("prefs.FILE",base/"settings.json"),("prefs._values",None),("organizer.BASE",base),("organizer.DATABASE",base/"tasks.sqlite3")):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)
        desk.CLIPS.clear()

    def test_phrases(self):
        for said, wanted in {"What color is under my mouse?":("color",()),"Copy this color":("color",()),"Keep this window on top":("pin",(True,)),"Unpin this window":("pin",(False,)),"Make this window see-through":("glass",(70,)),
                             "Make this window solid again":("glass",(100,)),"Turn on clipboard history":("keep",("clips",True)),"Turn screen time off":("keep",("apptime",False)),"What did I copy before?":("clips_read",()),
                             "Bring back the text I copied before":("clip",(2,)),"Copy the third last copied text":("clip",(3,)),"How long did I use Chrome today?":("apptime",("chrome",1)),"What's my screen time this week?":("apptime",("",7)),
                             "How long have I been on the computer?":("apptime",("",1)),"Delete my screen time":("apptime_drop",())}.items():
            with self.subTest(said):
                self.assertEqual(extras.request(said),wanted)
        for said in ("What color is the sky?","What color is this car?","How long is the Nile?","Copy that","Open the window","How long did I sleep?"):
            with self.subTest(said):
                self.assertNotIn((extras.request(said) or ("",))[0],("color","pin","glass","clip","clips_read","apptime"))

    def test_color_names(self):
        for rgb, name in {(255,0,0):"red",(0,0,0):"black",(250,250,250):"white",(30,60,240):"blue",(255,165,0):"orange",(20,150,40):"green",(130,130,130):"gray",(120,30,160):"purple"}.items():
            self.assertEqual(desk.color_name(*rgb),name)

    def test_clipboard_history(self):
        self.assertIn("don't keep",desk.do_clips_read())
        desk.do_keep("clips",True)
        marks, number, text = set(), [1], [""]
        board = SimpleNamespace(GetClipboardSequenceNumber=lambda:number[0],RegisterClipboardFormat=lambda n:n,IsClipboardFormatAvailable=lambda n:n in marks)
        watch = desk.Watch(threading.Event())
        def copy(value):
            text[0] = value
            number[0] += 1
            watch.clip()
        with patch.dict("sys.modules",{"win32clipboard":board}), patch("writer._clipboard",lambda *_:text[0]), patch("writer.touched",-9.):
            watch.clip()  # What was there before is not Pilot's business.
            self.assertFalse(desk.CLIPS)
            for value in ("one","two","one"," "):
                copy(value)
            self.assertEqual(list(desk.CLIPS),["one","two"])
            marks.add("ExcludeClipboardContentFromMonitorProcessing")
            copy("from a password manager")
            marks.clear()
            with patch("writer.touched",desk.time.monotonic()):
                copy("borrowed by Pilot")
            self.assertEqual(list(desk.CLIPS),["one","two"])
            self.assertIn("back on your clipboard: two",desk.do_clip(2))
            self.assertIn("only have 2",desk.do_clip(5))
            self.assertIn("1: one",desk.do_clips_read())
        desk.do_keep("clips",False)
        self.assertFalse(desk.CLIPS)

    def test_screen_time(self):
        self.assertIn("don't count",desk.do_apptime())
        desk.do_keep("apptime",True)
        self.assertIn("Nothing counted",desk.do_apptime())
        desk.count("Chrome",3600)
        desk.count("Chrome",300)
        desk.count("Word",120)
        desk.count("Word",7200,date.today()-timedelta(days=3))
        desk.count("Old",7200,date.today()-timedelta(days=9))
        self.assertEqual(desk.do_apptime(),"1 hour and 7 minutes today. 1 hour and 5 minutes in Chrome and 2 minutes in Word.")
        self.assertEqual(desk.do_apptime("word",7),"2 hours and 2 minutes in Word in the last seven days.")
        self.assertIn("haven't seen paint",desk.do_apptime("paint"))
        self.assertNotIn("Old",dict(desk.used(7)))
        desk.do_apptime_drop()
        self.assertFalse(desk.used(30))
        self.assertTrue(prefs.get("apptime"))


class TextTests(unittest.TestCase):
    def test_phrases(self):
        for said, name in {"Make this uppercase":"upper","Put this in capital letters":"upper","Turn this into lowercase":"lower","Capitalize this":"title","Sort these lines alphabetically":"sort","Remove duplicate lines":"once",
                           "Remove the line breaks":"join","Number these lines":"number","Turn this into bullet points":"bullets","How many words are in this text?":"count"}.items():
            with self.subTest(said):
                self.assertEqual(writer.request(said),("turn",name))
        self.assertEqual(writer.request("Fix the grammar of this")[0],"write")
        self.assertIsNone(writer.request("Sort my downloads"))

    def test_changes(self):
        do = {name:change for name,_,change in writer.CHANGES}
        self.assertEqual(do["title"]("the lord of THE rings"),"The Lord of the Rings")
        self.assertEqual(do["sort"]("pear\r\napple\r\n\r\nFig"),"apple\r\nFig\r\npear")
        self.assertEqual(do["once"]("a\nb\na"),"a\r\nb")
        self.assertEqual(do["join"]("one\r\n  two\n\nthree"),"one two three")
        self.assertEqual(do["number"]("milk\n\neggs"),"1. milk\r\n\r\n2. eggs")
        self.assertEqual(do["bullets"]("milk"),"• milk")

    def test_it_replaces_only_in_the_same_window(self):
        kept, pressed = [], []
        with patch("writer.selected",return_value=(5,"b\na\n")), patch("writer._clipboard",kept.append), patch("writer._front",return_value=(5,"Edit")), patch("pyautogui.hotkey",lambda *k:pressed.append(k)):
            self.assertIn("Done",writer.run(("turn","sort")))
            self.assertEqual((kept,pressed),(["a\r\nb\n"],[("ctrl","v")]))
            with patch("writer._front",return_value=(6,"Edit")):
                self.assertIn("clipboard",writer.run(("turn","upper")))
            self.assertEqual(len(pressed),1)
            self.assertEqual(writer.run(("turn","count")),"2 words, 4 characters and about 1 sentence.")
            self.assertIn("nothing to change",writer.run(("turn","lower")))


if __name__=="__main__":
    unittest.main()