import test_isolated  # noqa: F401 (first, so nothing real is touched)
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import commands
from dialogue import Dialogue
import everyday
import extras
import learning
import organizer
import planner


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


class TimerTests(Base):
    def left(self):
        return round(everyday.next_timer()[1]-time.time())

    def test_more_and_less_time(self):
        self.assertIn("No timer",self.say("add 5 minutes to the timer"))
        everyday.schedule("timer","",300)
        self.assertEqual(self.say("add 5 minutes to the timer"),"10 minutes left now.")
        self.assertEqual(self.left(),600)
        self.assertIn("8 minutes",self.say("take 2 minutes off the timer"))
        self.assertIn("more than",self.say("shorten the timer by 20 minutes"))
        self.say("extend my timer by half an hour")
        self.assertEqual(self.left(),480+1800)
        self.assertNotEqual((learning.resolve("add 5 minutes to the timer") or ("",))[0],"tool")

    def test_pause_and_resume(self):
        everyday.schedule("timer","pasta",300)
        everyday.schedule("timer","tea",120)
        self.assertEqual(self.say("pause the pasta timer"),"Paused, with 5 minutes left. Say, resume the timer.")
        self.assertEqual(everyday.next_timer()[0],"tea")
        self.assertIn("No such",self.say("pause the rice timer"))
        self.assertEqual(self.say("resume the timer"),"Going on, with 5 minutes left.")
        self.assertEqual(len(everyday._rows("timer")),2)
        self.assertEqual(self.say("continue the timer"),"No timer is paused.")

    def test_cancelling_a_paused_timer(self):
        everyday.schedule("timer","",300)
        self.say("pause the timer")
        self.assertEqual(everyday.cancel_schedule("timer"),"Cancelled the timer.")
        self.assertEqual(self.say("resume the timer"),"No timer is paused.")


class TaskTests(Base):
    def due(self):
        return planner._tasks()[0][2]-time.time()

    def test_moving_a_reminder(self):
        organizer.add_task("call the dentist",3600)
        organizer.add_task("water the plants",7200)
        self.assertIn("call the dentist",self.say("move my dentist reminder by an hour"))
        self.assertAlmostEqual(self.due(),7200,delta=3)
        with patch("organizer.request",return_value=("add_task",{"title":"x","delay_seconds":500})):
            self.assertEqual(extras.request("move my dentist reminder to 5 pm"),("move_reminder",("dentist",500)))
        self.say("change the reminder about the plants to tomorrow at 9 am")
        self.assertIn("couldn't find",self.say("move the haircut reminder to 5 pm"))
        self.assertIsNone(extras.request("move the window to the left"))

    def test_ticking_off(self):
        organizer.add_task("buy milk")
        organizer.add_task("write the report")
        self.assertIn("buy milk",self.say("what's on my to do list"))
        self.assertEqual(self.say("mark buy milk as done"),"Done: buy milk. 1 to go.")
        self.assertIsNone(extras.request("I finished my lunch"))
        self.assertIsNone(extras.request("I finished the book report about whales"))
        self.assertEqual(self.say("cross write the report off my list"),"Done: write the report. That was the last one.")

    def test_name(self):
        self.assertIn("haven't told me",self.say("What's my name?"))
        self.say("set my name to rosa")
        self.assertEqual(self.say("What's my name?"),"You're Rosa.")


class FileTests(Base):
    def test_rename_and_copy(self):
        for name in ("docs","music"):
            (self.base/name).mkdir()
        file = self.base/"docs"/"Budget 2026.txt"
        file.write_text("numbers")
        (self.base/"docs"/"taken.txt").write_text("other")
        with patch("pc._files",lambda *a:[p for p in (self.base/"docs").iterdir()]), patch("pc.known_folder",lambda name:self.base/name):
            self.assertIn("already",self.say("rename the file budget to taken"))
            self.assertEqual(self.say("rename the file budget to House money.txt"),"Budget 2026.txt is called House money.txt now.")
            self.assertEqual((self.base/"docs"/"House money.txt").read_text(),"numbers")
            self.assertIn("different name",planner.do_rename("house money","///"))
            self.assertEqual(self.say("copy the file house money to music"),"Copied House money.txt to music.")
            self.assertIn("already",self.say("copy the file house money to music"))
            self.assertIn("couldn't find",self.say("rename the file holiday to trip"))


class PhraseTests(Base):
    def test_keys_and_pages(self):
        d = Dialogue()
        d.wake = False
        for said, cmd in {"open a new tab":"new tab","scroll to the top":"go to top","reload the page":"refresh","open an incognito window":"private window","print this page":"print page","open task manager":"task manager","open netflix":"open netflix"}.items():
            self.assertEqual(d.accept(said),("auto",[cmd]),said)
        self.assertEqual(d.accept("press control s")[0],"routine")
        self.assertEqual(d.accept("increase the brightness"),("pc",("brightness","+")))
        self.assertEqual(d.accept("lower the brightness"),("pc",("brightness","-")))
        self.assertEqual(d.accept("find the file budget"),("tool",("find_files",{"query":"budget"})))
        with patch("planner.os.startfile") as opened:
            self.assertIn("Bluetooth",self.say("turn off bluetooth"))
            self.assertIn("background",self.say("change my wallpaper"))
        self.assertEqual([c.args[0] for c in opened.call_args_list],["ms-settings:bluetooth","ms-settings:personalization-background"])

    def test_every_new_command_is_checked(self):
        """The language model may only choose a command that the user's words ask for."""
        for cmd in commands.KEYS:
            self.assertIn(cmd,learning._WORDS)

    def test_installed_apps_before_websites(self):
        with TemporaryDirectory() as folder:
            menu = Path(folder)/"Microsoft/Windows/Start Menu/Programs"
            menu.mkdir(parents=True)
            for name in ("Netflix.lnk","YouTube.lnk"):
                (menu/name).touch()
            with patch.dict("os.environ",{"ProgramData":folder,"APPDATA":folder}), patch.dict("commands.SHORTCUTS",{},clear=True), patch("commands.os.startfile",create=True) as opened:
                commands.load_shortcuts()
                commands.execute("open netflix",None)
                commands.execute("open youtube",None)
        self.assertTrue(opened.call_args_list[0].args[0].endswith("Netflix.lnk"))
        self.assertEqual(opened.call_args_list[1].args[0],"https://www.youtube.com/")


class AppReminderTests(Base):
    def setUp(self):
        super().setUp()
        planner._front = planner._any = None
        self.addCleanup(setattr,planner,"_any",False)

    def test_waiting_for_an_app(self):
        self.assertFalse(planner.waiting())
        for said in ("when I open chrome, remind me to check mail","remind me when I open Chrome to check mail","remind me to check mail the next time I open chrome"):
            what = extras.request(said)
            self.assertEqual((what[0],what[1][0].lower(),what[1][1]),("when_open","chrome","check mail"),said)
        self.say("when I open chrome, remind me to check mail")
        self.assertTrue(planner.waiting())
        self.assertIn("check mail",self.say("list my app reminders"))
        self.assertEqual(planner.opened("Chrome"),[])  # It was already open.
        self.assertEqual(planner.opened("Notepad"),[])
        self.assertEqual(planner.opened("Chrome"),["Reminder. You wanted to check mail."])
        self.assertFalse(planner.waiting())

    def test_quiet_time(self):
        self.addCleanup(planner.do_hush,0)
        self.assertIn("1 hour",self.say("be quiet for an hour"))
        self.assertTrue(planner.hushed())
        self.say("you can talk again")
        self.assertFalse(planner.hushed())

    def test_quiet_time_holds_news_but_not_timers(self):
        from live import Live
        self.addCleanup(planner.do_hush,0)
        live = Live()
        live.battery_check = float("inf")
        live.news.append("Something new.")
        planner.do_hush(600)
        self.assertIsNone(live.upcoming())
        everyday._add("timer","tea",time.time()-1)
        self.assertEqual(live.upcoming().kind,"timer")
        planner.do_hush(0)
        self.assertEqual(live.upcoming().sentence,"Something new.")


class DeleteTests(Base):
    def setUp(self):
        super().setUp()
        self.file = self.base/"ideas.txt"
        self.file.write_text("x")
        p = patch("pc._files",lambda *a:[self.file])
        p.start()
        self.addCleanup(p.stop)

    def test_asks_first(self):
        for answer, kind in (("yes","extra"),("no","say")):
            d = Dialogue()
            d.wake = False
            kind_, asked = d.accept("delete the file ideas")
            self.assertEqual(kind_,"say")
            self.assertIn("ideas.txt",asked)
            found = d.accept(answer)
            self.assertEqual(found[0],kind)
            if answer=="yes":
                self.assertEqual(found[1],("recycle",(str(self.file),)))
        self.assertTrue(self.file.exists())

    def test_no_way_around_the_question(self):
        self.say("delete the file ideas")
        self.assertTrue(self.file.exists())

    def test_uses_the_recycle_bin(self):
        with patch("win32com.shell.shell.SHFileOperation",return_value=(0,False)) as call:
            self.assertIn("couldn't",planner.do_recycle(str(self.file)))  # Still there.
        flags = call.call_args.args[0][4]
        self.assertTrue(flags & 0x40 and flags & 0x4000)


if __name__=="__main__":
    unittest.main()