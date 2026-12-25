"""Easier to see and use, and the record of websites Pilot contacted."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import access
import outside
import prefs
from companion import Companion, QApplication
from dialogue import Dialogue
from live import Live


def light(color):
    parts = [int(color[i:i+2],16)/255 for i in (1,3,5)]
    r, g, b = (x/12.92 if x<=.03928 else ((x+.055)/1.055)**2.4 for x in parts)
    return .2126*r+.7152*g+.0722*b


def contrast(a, b):
    low, high = sorted((light(access.color(a)),light(access.color(b))))
    return (high+.05)/(low+.05)


class Isolated(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for target, value in (("prefs.FILE",self.folder/"settings.json"),("prefs._values",None),("learning.BASE",self.folder),("organizer.BASE",self.folder),
                              ("organizer.DATABASE",self.folder/"tasks.sqlite3"),("outside.FILE",self.folder/"online.json"),("pc._startup_link",lambda:self.folder/"Pilot.lnk")):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)

    def window(self):
        self.app = QApplication.instance() or QApplication([])
        self.live = Live()
        self.robot = Companion(self.live,self.folder/"robot-position.json")
        self.addCleanup(self.robot.close)
        with patch("settings_window.Settings.devices",return_value=[("Windows default","")]):
            self.robot.open_settings()
        return self.robot.settings


class AccessTests(Isolated):
    def test_colors_are_readable(self):
        from settings_window import STYLE
        used = set(re.findall(r"#[0-9a-f]{6}\b",STYLE))
        for on in (False,True):
            prefs.put("contrast",on)
            for text, back in (("#e3ecfc","#131c2f"),("#93a2bd","#131c2f"),("#b9c6de","#0a0f1b"),("#77f8fa","#1d3350"),("#e3ecfc","#1c6b78"),("#e3ecfc","#1e717e"),("#93a2bd","#101727")):
                self.assertGreaterEqual(contrast(text,back),7 if on else 4.5,(on,text,back))
            for edge in ("#6681ad","#6a7ea3","#51f5ff"):  # Parts to find and use need 3 to 1.
                self.assertIn(edge,used)
                self.assertGreaterEqual(contrast(edge,"#131c2f"),3,(on,edge))

    def test_by_voice(self):
        d = Dialogue()
        for text, name, want in (("make your text bigger","textsize",115),("larger text","textsize",130),("make your text smaller","textsize",115),("turn on high contrast","contrast",True),("high contrast off","contrast",False),
                                 ("keep still","still",True),("you can move again","still",False),("use simple words","plain",True),("stop using simple words","plain",False)):
            self.assertEqual(d.accept(text)[0],"say",text)
            self.assertEqual(prefs.get(name),want,text)
        for text in ("the text in my book is bigger","move the window to the left","i like simple words","why do people keep still"):
            self.assertIsNone(access.request(text),text)

    def test_simple_words_reach_the_model(self):
        import commands
        with patch("commands.model",return_value="m"):
            self.assertNotIn("short, common words",str(commands.chat_payload("hi",[],"",streaming=True)))
            prefs.put("plain",True)
            self.assertIn("short, common words",commands.chat_payload("hi",[],"",streaming=True)["messages"][-1]["content"])

    def test_window_follows_and_works_with_keys(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QShortcut
        from PySide6.QtWidgets import QAbstractButton, QComboBox, QLineEdit, QPushButton, QSlider
        from settings_window import PAGES
        window = self.window()
        before = window.styleSheet()
        prefs.put("textsize",150)
        prefs.put("contrast",True)
        window.tick()
        self.assertNotEqual(before,window.styleSheet())
        self.assertIn("15pt",window.styleSheet())
        self.assertNotIn("#93a2bd",window.styleSheet())
        for i, name in enumerate(PAGES):
            for kind in (QAbstractButton,QComboBox,QLineEdit,QSlider):
                for control in window.pages.widget(i).findChildren(kind):
                    if control.objectName().startswith("qt_"):  # Inside a time field, which has a name itself.
                        continue
                    self.assertTrue(control.accessibleName() or isinstance(control,QPushButton) and control.text(),(name,control))
                    self.assertNotEqual(control.focusPolicy(),Qt.NoFocus,(name,control.accessibleName()))
        spoken = [b.accessibleName() for b in window.pages.widget(PAGES.index("General")).findChildren(QPushButton)]
        self.assertIn("Save, City",spoken)
        keys = {k.key().toString():k for k in window.findChildren(QShortcut)}  # Pressing them needs a focused window, which a test can't count on.
        start = window.side.currentRow()
        keys["Ctrl+PgDown"].activated.emit()
        self.assertEqual(window.side.currentRow(),(start+1)%len(PAGES))
        keys["Ctrl+PgUp"].activated.emit()
        self.assertEqual(window.side.currentRow(),start)
        keys["Esc"].activated.emit()
        self.assertFalse(window.isVisible())

    def test_robot_keeps_still_and_alarms_are_shown(self):
        self.window()
        prefs.put("still",True)
        self.live.trick = ("dance",0)
        self.robot.perform()
        self.assertEqual(self.live.trick[0],"")
        self.robot.show()
        self.robot.captions = False
        self.live.show("alarm","It's 7 o'clock.")
        self.robot.show_caption()
        self.assertTrue(self.robot.bubble.isVisible())
        self.assertIn("7 o'clock",self.robot.bubble.text())
        self.live.show("you","hello")
        self.robot.show_caption()
        self.assertFalse(self.robot.bubble.isVisible())
        self.robot.write()
        self.assertEqual(self.live.page,"Talk")


class OutsideTests(Isolated):
    def test_counts_sites_but_never_what_was_asked(self):
        self.assertIn("haven't been online",outside.report())
        with patch("outside._urlopen",return_value="page") as web:
            self.assertEqual(outside.urlopen("https://en.wikipedia.org/w/api.php?search=secret+topic",timeout=6),"page")
            outside.urlopen(SimpleNamespace(full_url="https://en.wikipedia.org/w/x"))
            outside.urlopen("https://api.open-meteo.com/v1/forecast?latitude=59")
            outside.urlopen("http://127.0.0.1:11434/api/ps")
        self.assertEqual(web.call_count,4)
        self.assertEqual({site:v[:2] for site,v in outside.today().items()},{"en.wikipedia.org":[2,"facts"],"api.open-meteo.com":[1,"the weather"]})
        saved = outside.FILE.read_text()
        self.assertNotIn("secret",saved)
        self.assertNotIn("latitude",saved)
        self.assertIn("2 sites: facts, 2 times; the weather",outside.report())
        outside.clear()
        self.assertEqual(outside.today(),{})

    def test_old_and_broken_records(self):
        outside.FILE.write_text('{"2020-01-01":{"a.com":[1,"x","10:00"]}}')
        self.assertEqual(outside.days(),{})
        for text in ("broken","[1]"):
            outside.FILE.write_text(text)
            outside.note("https://a.com/x")
            self.assertEqual(list(outside.today()),["a.com"])
        with patch("outside.FILE",self.folder/"missing"/"online.json"), self.assertLogs(level="WARNING"):
            outside.note("https://a.com")  # A full disk must not stop the answer.

    def test_asked_by_voice(self):
        for text in ("What did you send online?","which websites did you contact today","did you go online","what have you been doing online"):
            self.assertIn("online",Dialogue().accept(text)[1],text)
        for text in ("what should i do online","go online","who did you talk to about dinner"):
            self.assertIsNone(outside.request(text),text)

    def test_everything_that_goes_online_is_counted(self):
        """A new module that opens web addresses by itself would be missing from the record."""
        root = Path(outside.__file__).parent
        for path in root.glob("*.py"):
            if path.name.startswith("test_") or path.name in ("outside.py","install_voices.py"):
                continue
            code = path.read_text(encoding="utf-8")
            for line in code.splitlines():
                if re.search(r"from urllib\.request import .*\burlopen\b|requests\.(?:get|post)\(|build_opener\(_|SMTP_SSL\(|IMAP4_SSL\(",line):
                    self.assertIn("outside.note(",code,(path.name,line))


if __name__=="__main__":
    unittest.main()
