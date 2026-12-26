"""Sticky notes, the Today and Routines pages, the welcome, and moving everything to another computer."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
from contextlib import closing
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import zipfile

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

import backup
import everyday
import extras
import home
import learning
import organizer
import prefs
import sticky
from test_agenda import Base
import test_settings
import tracker


class StickyTests(Base):
    def test_by_voice(self):
        for said, text in (("make a sticky note buy milk","Buy milk"),("Make a pink sticky note saying call Emma","Call Emma"),("add a post-it: water the plants","Water the plants"),("stick pay the rent on my desktop","Pay the rent")):
            self.assertEqual(self.say(said),"It's on your desktop.")
            self.assertEqual(sticky.notes()[-1][1],text)
        self.assertEqual(sticky.notes()[1][2],"#ffc9d6")
        self.assertIn("Call Emma",self.say("read my sticky notes"))
        self.assertEqual(self.say("remove the milk sticky note"),"Removed: Buy milk.")
        self.assertIn("don't see",self.say("remove the sticky note about cheese"))
        self.assertIn("out of the way",self.say("hide my sticky notes"))
        self.assertIn("All 3",self.say("remove all sticky notes"))
        for other in ("pin this window on the desktop","put it on the desktop","put the file ideas on my desktop"):
            self.assertNotEqual((extras.request(other) or ("",))[0],"sticky_add",other)

    def test_on_the_desktop(self):
        self.app = QApplication.instance() or QApplication([])
        board = sticky.Board()
        self.addCleanup(board.close)
        sticky.do_sticky_add("buy milk")
        sticky.do_sticky_add("far away")
        sticky.change("UPDATE stickies SET x=90000,y=90000 WHERE text='Far away'")
        board.refresh()
        first, second = board.open.values()
        self.assertLess(second.x(),20000)  # Never where nobody can reach it.
        first.edit.setPlainText("Buy bread")
        first.keep()
        self.assertEqual(sticky.notes()[0][1],"Buy bread")
        sticky.do_sticky_hide(True)
        board.refresh()
        self.assertEqual(board.open,{})
        sticky.do_sticky_hide(False)
        board.refresh()
        next(iter(board.open.values())).remove()
        self.assertEqual([n[1] for n in sticky.notes()],["Far away"])


class BackupTests(Base):
    def setUp(self):
        super().setUp()
        p = patch("folders.known_folder",lambda name:self.base)
        p.start()
        self.addCleanup(p.stop)

    def test_there_and_back(self):
        prefs.put("water",11)
        learning.teach("movie time",["mute"])
        tracker.do_water_add(3)
        self.assertIn("saved in Documents",self.say("back up everything you know"))
        path = next(self.base.glob("Pilot backup*.zip"))
        tracker.do_water_add(5)
        prefs.put("water",4)
        learning.change(lambda d:d["commands"].clear())
        self.assertEqual(backup.load(path),3)
        prefs._values = None
        self.assertEqual((prefs.get("water"),tracker.water()),(11,3))
        self.assertIn("movie time",learning.load()["commands"])
        self.assertTrue((self.base/"before-restore.zip").exists())

    def test_strange_files_change_nothing(self):
        tracker.do_water_add(2)
        bad = self.base/"bad.zip"
        bad.write_bytes(b"not a zip")
        with self.assertRaises(backup.Trouble):
            backup.load(bad)
        for name, data in (("../evil.py",b"x"),("settings.json",b"{broken"),("tasks.sqlite3",b"SQLite nonsense"*50)):
            with zipfile.ZipFile(bad,"w") as pack:
                pack.writestr(name,data)
            with self.assertRaises(backup.Trouble,msg=name):
                backup.load(bad)
        self.assertEqual(tracker.water(),2)
        self.assertFalse((self.base/"before-restore.zip").exists())

    def test_no_passwords(self):
        self.assertFalse([n for n in backup.FILES if any(word in n for word in ("mail","token","client","online.json"))])


class RoutineTests(Base):
    def test_every_ready_one_works(self):
        for phrase, steps in home.READY:
            self.assertEqual(home.make(phrase,", ".join(steps)),"",phrase)
            self.assertEqual(learning.load()["commands"][phrase],list(steps))

    def test_mistakes_are_explained(self):
        self.assertIn("short name",home.make("","mute"))
        self.assertIn("already does something",home.make("mute","open notepad"))
        self.assertIn("fly to the moon",home.make("holiday","mute, fly to the moon"))
        self.assertIn("one to eight",home.make("holiday"," , "))

    def test_every_day(self):
        home.make("study time","mute")
        home.plan("study time","07:30")
        home.plan("study time","08:00")
        self.assertEqual(home.timed("study time")[1],"08:00")
        with closing(organizer.db()) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM timers").fetchone()[0],1)
        home.plan("study time","")
        self.assertIsNone(home.timed("study time"))


class PageTests(Base):
    window = test_settings.SettingsTests.window

    def test_today_and_routines(self):
        from settings_window import PAGES
        self.folder = self.base
        with patch("pc._startup_link",lambda:self.base/"Pilot.lnk"):
            w = self.window()
        home.make("study time","mute")
        learning.add_fact("my name is Kim")
        w.rebuild(["Today","Routines"])
        w.todo.setText("water the plants")
        w.todo.returnPressed.emit()
        words = lambda name:[q.text() for q in w.pages.widget(PAGES.index(name)).findChildren(QLabel)]
        self.assertTrue(any(x.endswith(", Kim") for x in words("Today")))
        self.assertIn("Water the plants",words("Today"))
        self.assertIn("Study time",words("Routines"))
        w.edit_routine("study time")
        w.routine_steps.setText("mute, dance on the ceiling")
        w.save_routine()
        self.assertIn("dance on the ceiling",w.routine_said.text())
        w.drop_routine("study time")
        self.assertNotIn("Study time",words("Routines"))

    def test_every_media_button_is_understood(self):
        import errands
        import extras
        import prefs
        from dialogue import Dialogue
        from settings_window import PAGES
        self.folder = self.base
        with patch("pc._startup_link",lambda:self.base/"Pilot.lnk"):
            w = self.window()
        self.addCleanup(prefs.put,"listening",{})
        prefs.put("listening",{"kind":"book","name":"Island","items":[["One","https://a/1"]],"at":0,"place":60})
        extras.do_list_add(errands.FAVORITES,"Believer")
        said = []
        w.live.ask = said.append
        w.rebuild(["Media"])
        for name, box in w.wanted.items():
            box.setText({"Radio":"BBC Radio 4","Podcasts":"Science Friday","Audiobooks":"Treasure Island"}[name])
        for one in w.pages.widget(PAGES.index("Media")).findChildren(QPushButton):
            one.click()
        kinds = []
        for text in said:
            dialogue = Dialogue()
            dialogue.wake = False
            with patch("windows.windows",return_value=[]):
                kind, what = dialogue.accept(text)
            self.assertEqual(kind,"extra",text)
            kinds.append(what[0])
        self.assertEqual(kinds,["listen_on",*["radio"]*6,"podcast","audiobook",*["calm"]*4,"favorite"])
        with patch("home.on_air",return_value="Some FM"):
            w.wanted["Radio"].clear()
            w.media_tick()
            self.assertEqual(w.shown,"Some FM")

    def test_the_welcome_comes_once(self):
        self.app = QApplication.instance() or QApplication([])
        self.assertTrue(home.is_new())
        window = home.welcome(SimpleNamespace(default_icon=QIcon()))
        self.addCleanup(window.close)
        self.assertTrue(all(q.text() or q.accessibleName() for q in window.findChildren(QPushButton)))
        window.name.setText("Kim")
        window.finish()
        self.assertFalse(home.is_new())
        self.assertIn("my name is Kim",learning.load()["facts"])
        self.assertEqual(everyday._config(),{})


if __name__=="__main__":
    unittest.main()
