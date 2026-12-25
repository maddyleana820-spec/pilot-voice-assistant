"""The settings window, typed requests, dictation, briefing and quick answers."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import briefing
import everyday
import extras
import learning
import organizer
import prefs
from companion import Companion, QApplication
from dialogue import Dialogue
from everyday import Due
from live import Live, device, loudness


class SettingsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for target, value in (("prefs.FILE",self.folder/"settings.json"),("prefs._values",None),("learning.BASE",self.folder),("organizer.BASE",self.folder),
                              ("organizer.DATABASE",self.folder/"tasks.sqlite3"),("pc._startup_link",lambda:self.folder/"Pilot.lnk")):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)

    def test_searching_the_examples(self):
        from PySide6.QtWidgets import QLabel, QLineEdit
        from settings_window import PAGES
        w = self.window()
        w.side.setCurrentRow(PAGES.index("Help"))
        page = w.pages.currentWidget()
        box = next(e for e in page.findChildren(QLineEdit) if e.accessibleName()=="Search the examples")
        shown = lambda: [q.text() for q in page.findChildren(QLabel) if q.isVisibleTo(page)]
        everything = len(shown())
        box.setText("pause timer")
        self.assertIn("Pause the timer",shown())
        self.assertLess(len(shown()),12)
        box.setText("zzzz")
        self.assertTrue(any("Nothing here" in x for x in shown()))
        box.clear()
        self.assertEqual(len(shown()),everything)

    def window(self):
        self.app = QApplication.instance() or QApplication([])
        self.live = Live()
        self.robot = Companion(self.live,self.folder/"robot-position.json")
        self.addCleanup(self.robot.close)
        with patch("settings_window.Settings.devices",return_value=[("Windows default",""),("Headset","Headset")]):
            self.robot.open_settings()
        return self.robot.settings

    def test_choices_are_saved_and_checked(self):
        prefs.put("speed",90)
        prefs._values = None
        self.assertEqual(prefs.get("speed"),90)
        for name, value in (("speed",500),("pause","never"),("briefing","25:00"),("night","yes"),("unknown",1)):
            with self.assertRaises(ValueError):
                prefs.put(name,value)
        prefs.FILE.write_text('{"speed":"fast","keep":5}')
        prefs._values = None
        self.assertEqual((prefs.get("speed"),prefs.keep()),(100,"5m"))
        prefs.FILE.write_text("broken")
        prefs._values = None
        self.assertEqual(prefs.get("keep"),30)

    def test_every_page_opens_and_menu_stays_in_step(self):
        from settings_window import PAGES, Switch
        window = self.window()
        for i in range(len(PAGES)):
            window.side.setCurrentRow(i)
            window.tick()
            self.assertFalse(window.grab().isNull())
        privacy = window.pages.widget(PAGES.index("Privacy"))
        online = next(s for s in privacy.findChildren(Switch) if s.accessibleName()=="Look things up online")
        online.click()
        self.assertFalse(self.live.dialogue.online)
        self.assertFalse(self.robot.switches["online"].isChecked())
        self.robot.switches["online"].trigger()
        self.assertTrue(online.isChecked())
        with patch("settings_window.Settings.devices",return_value=[("Windows default","")]):
            window.rebuild()
        self.robot.switches["online"].trigger()  # The old page is gone and must not be used.
        window.close()
        self.assertFalse(self.live.stop.is_set())

    def test_opens_by_voice(self):
        for text, page in (("open your settings","General"),("settings","General"),("show me your voice settings","Voice"),("voice settings","Voice")):
            self.assertEqual(Dialogue().accept(text),("settings",page),text)
        self.assertEqual(Dialogue().accept("open sound settings"),("auto",["open sound settings"]))
        self.assertEqual(Dialogue().accept("open windows settings")[0],"auto")

    def test_microphone_change_and_fallback(self):
        sd = SimpleNamespace(query_hostapis=lambda:[dict(name="Windows WASAPI",default_input_device=1,default_output_device=0)],
            query_devices=lambda:[dict(name="S",hostapi=0,max_input_channels=0,max_output_channels=2),dict(name="A",hostapi=0,max_input_channels=1,max_output_channels=0),dict(name="B",hostapi=0,max_input_channels=1,max_output_channels=0)],
            WasapiSettings=lambda **k:None,check_input_settings=lambda **k:None,check_output_settings=lambda **k:None)
        self.assertEqual(device(sd,"input")["device"],1)
        prefs.put("mic","B")
        self.assertEqual(device(sd,"input")["device"],2)
        prefs.put("mic","Unplugged")
        self.assertEqual(device(sd,"input")["device"],1)

    def test_volume_at_night(self):
        self.assertEqual(loudness(23),1)
        prefs.put("night",True)
        self.assertLess(loudness(23),.5)
        self.assertEqual(loudness(12),1)

    def test_click_before_speaking_does_not_cut_the_answer(self):
        live = Live()
        live.call()
        live.typed.put("hello")
        with patch("live.due",return_value=None):
            self.assertIsNone(live.listen())
        self.assertFalse(live.summon.is_set())

    def test_dictation(self):
        d = Dialogue(wake=True)
        self.assertEqual(d.accept("Pilot, start dictation")[0],"say")
        self.assertEqual(d.accept("Close the window, please."),("dictate","Close the window, please."))
        self.assertEqual(d.accept("New line."),("dictate","\n"))
        self.assertEqual(d.accept("Scratch that"),("dictate",None))
        self.assertEqual(d.accept("Stop dictation.")[0],"say")
        d.awake_until = 0
        self.assertEqual(d.accept("Dear Emma")[0],"ignore")
        live = Live()
        with patch("commands.type_unicode") as keys, patch("pyautogui.press") as press, patch("live.ctypes.windll",create=True):
            live.write("Dear  Emma,")
            keys.assert_called_with("Dear Emma, ")
            live.write(None)
            self.assertEqual(press.call_args.kwargs["presses"],11)
            live.write(None)
            self.assertEqual(press.call_count,1)

    def test_briefing(self):
        for text in ("Brief me","What's my day look like?","Give me my briefing"):
            self.assertEqual(Dialogue().accept(text)[0],"briefing",text)
        learning.add_fact("my name is Sam")
        organizer.add_task("call Emma",1)
        organizer.add_task("buy paint")
        with patch("skills.news",return_value="25 December 2026: Snow falls - in May - The Times\n25 December 2026: Snow falls - in May - The Times"):
            said = briefing.today(True,datetime.now().replace(hour=8))
            self.assertIn("Good morning, Sam.",said)
            self.assertIn("call Emma at",said)
            self.assertIn("buy paint",said)
            self.assertEqual(said.count("Snow falls - in May"),1)
        with patch("skills.news") as news:
            briefing.today(False)
            news.assert_not_called()

    def test_briefing_comes_once_a_day(self):
        live = Live()
        live.battery_check = 1e18
        prefs.put("briefing",time.strftime("%H:%M"))
        self.assertEqual(live.upcoming().kind,"briefing")
        self.assertIsNone(live.upcoming())

    def test_battery_warning_comes_once(self):
        live, state = Live(), SimpleNamespace(percent=12,power_plugged=False)
        with patch("psutil.sensors_battery",return_value=state):
            self.assertIn("12 percent",live.battery().sentence)
            self.assertIsNone(live.battery())
            state.power_plugged = True
            self.assertIsNone(live.battery())
            state.power_plugged = False
            self.assertIsInstance(live.battery(),Due)

    def test_quick_answers(self):
        for text, want in {"What's 15% of 80?":"That's 12.","twelve times seven":"That's 84.","what's 1,250 divided by 5":"That's 250.","5 divided by 0":"You can't divide by zero.",
                           "convert 5 miles to kilometers":"That's 8.0467 kilometers.","how many ounces are in a pound":"That's 16 ounces.","what's 70 degrees fahrenheit in celsius":"That's 21.11 degrees Celsius."}.items():
            self.assertEqual(extras.run(Dialogue().accept(text)[1]),want,text)
        for text in ("what's 9/11","is it 24/7","focus on spotify","add task buy milk","add milk to my list","time to go","9 to the power of 9 to the power of 99999"):
            found = extras.request(text)
            self.assertTrue(found is None or "too much" in extras.run(found),text)

    def test_lists(self):
        say = lambda text:extras.run(Dialogue().accept(text)[1])
        self.assertEqual(say("Add milk, eggs and bread to my shopping list"),"Added milk, eggs and bread to your shopping list.")
        self.assertIn("already",say("put milk on my grocery list"))
        self.assertIn("Took eggs",say("remove eggs from my shopping list"))
        self.assertEqual(say("What's on my shopping list?"),"On your shopping list: milk and bread.")
        self.assertIn("empty",say("clear my shopping list"))

    def test_focus_and_games(self):
        self.assertIn("25 minutes",extras.run(extras.request("start a focus session")))
        self.assertIn("focus",everyday.list_schedule("timer").lower())
        self.assertIn(extras.run(extras.request("flip a coin")),("Heads.","Tails."))
        self.assertEqual(extras.request("choose between pizza and pasta"),("luck",("choice","pizza","pasta")))

    def test_internet_switch_covers_money_and_time(self):
        d = Dialogue()
        d.online = False
        for text in ("convert 50 dollars to euros","what time is it in Tokyo"):
            self.assertIn("turned off",d.accept(text)[1])

    def test_quick_answers_can_be_taught(self):
        self.assertEqual(learning.split_steps("start a focus session and open youtube")[0],["start a focus session","open youtube"])
        self.assertFalse(learning.risky(["start a focus session"]))


class TypedTests(unittest.IsolatedAsyncioTestCase):
    async def test_typed_request_is_answered_while_muted(self):
        live, said = Live(), []
        live.muted.set()
        live.ask("what's 2 plus 2")
        def speak(text, *a, **k):
            said.append((text,live.by_hand))
            live.stop.set()
        with patch.object(live,"speak",speak), patch("live.due",return_value=None):
            await live.loop(None)
        self.assertEqual(said,[("That's 4.",True)])
        self.assertTrue(live.muted.is_set())


if __name__ == "__main__":
    unittest.main()
