import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

import clever
import everyday
import extras
import handy
import prefs
import tracker


class Base(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        for target, value in (("prefs.FILE",base/"settings.json"),("prefs._values",None),("organizer.BASE",base),("learning.BASE",base),("organizer.DATABASE",base/"tasks.sqlite3")):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)


class CleverTests(Base):
    def test_equations(self):
        for said, answer in {"Solve 2x plus 5 equals 15":"X is 5.","solve 2x + 5 = 15":"X is 5.","Solve the equation 3(x - 2) = 9":"X is 5.","solve x squared minus 5x plus 6 equals 0":"X is 2 or 3.","solve x^2 = 2":"X is about -1.414 or about 1.414.",
                             "solve x squared plus 1 equals 0":"That has no solution among the real numbers.","solve for y: 3y = 1":"Y is 1 over 3, or 0.3333.","what is x if two x plus three equals eleven":"X is 4.","solve x = x":"That's true for every x.","solve x + 1 = x":"That has no solution.",
                             "solve x times x times x = 8":"I can only solve equations with x or x squared.","solve 1/x = 2":"I can only solve equations with x or x squared."}.items():
            with self.subTest(said):
                self.assertEqual(extras.run(extras.request(said)),answer)
        for said in ("Solve this puzzle","solve the crossword for me","solve x + y = 3","solve __import__('os') = x"):
            self.assertIsNone(extras.request(said),said)

    def test_figures_and_teams(self):
        self.assertEqual(extras.run(extras.request("What's the average of 4, 8 and 15?")),"The average is 9.")
        self.assertEqual(extras.run(extras.request("find the median of 1 5 100")),"The median is 5.")
        self.assertEqual(extras.run(extras.request("what's the total of 1.5, 2 and 100")),"The total is 103.50.".replace("0.","."))
        what = extras.request("Split Anna, Ben, Cara and Dan into two teams")
        self.assertEqual(what,("teams",(["Anna","Ben","Cara","Dan"],2)))
        said = extras.run(what)
        self.assertTrue(all(n in said for n in ("Anna","Ben","Cara","Dan","Team 2")))
        self.assertIn("only 3",clever.do_teams(["A","B","C"],4))
        self.assertIsNone(extras.request("split the bill into two teams"))

    def test_time_elsewhere(self):
        self.assertEqual(extras.request("When it's 5 PM in London, what time is it here?"),("their_time",(17,0,"london",True)))
        self.assertEqual(extras.request("What time is 5:30 pm London time here"),("their_time",(17,30,"london",True)))
        self.assertEqual(extras.request("what time is it in Tokyo when it's 9 am here"),("their_time",(9,0,"tokyo",False)))
        here = datetime.now().astimezone().utcoffset().total_seconds()
        with patch("clever.everyday.find_city",return_value={"city":"Tokyo","lat":1,"lon":1}), patch("clever.everyday._fetch",return_value={"utc_offset_seconds":here+4*3600}):
            self.assertEqual(clever.do_their_time(2,0,"tokyo"),"Then it's 22:00 the day before here.")
            self.assertEqual(clever.do_their_time(21,30,"tokyo",False),"Then it's 01:30 the next day in Tokyo.")

    def test_packing_list(self):
        self.assertEqual(extras.request("Make a packing list for a beach trip"),("pack",("beach",)))
        self.assertEqual(extras.request("What should I pack for a ski trip?"),("pack",("winter",)))
        self.assertEqual(extras.request("make a packing list"),("pack",("",)))
        self.assertIn("beach trip",clever.do_pack("beach"))
        self.assertIn("sunscreen",extras.do_list_read("packing"))

    def test_good_night(self):
        self.assertEqual(extras.request("Good night, Pilot"),("night",()))
        self.assertIn("no alarm",clever.do_night())
        evening = datetime.now().replace(hour=22,minute=0,second=0,microsecond=0)
        with everyday.db() as con:
            tomorrow = (evening+timedelta(hours=9)).timestamp()
            con.executemany("INSERT INTO timers(kind,label,due,repeat) VALUES (?,?,?,?)",[("alarm","",tomorrow,""),("reminder","call Emma",tomorrow+3600,""),("reminder","drink a glass of water",tomorrow+60,"m120")])
        con.close()
        day = evening.date()+timedelta(days=1)
        tracker.do_birthday_add("Tom",f"{day:%B} {day.day}".lower())
        said = clever.do_night(evening)
        self.assertIn("alarm is set for 07:00",said)
        self.assertIn("Tomorrow: call Emma at 08:00.",said)
        self.assertNotIn("water",said)
        self.assertIn("Tom's birthday is then",said)

    def test_week(self):
        self.assertIn("nothing to look back",clever.do_week())
        tracker.do_water_add(14)
        tracker.do_habit_add("reading")
        tracker.do_habit_done("reading")
        handy.focused(90)
        tracker.do_spend(12.,"euros","lunch")
        tracker._change("INSERT INTO counted(what,day,amount) VALUES('focus',?,500)",(date.today()-timedelta(days=9)).isoformat())
        said = extras.run(extras.request("How was my week?"))
        for part in ("14 glasses","2.0 a day","reading on 1 day","1 hour and 30 minutes","12 euros"):
            self.assertIn(part,said)


class RobotTests(Base):
    def test_a_weak_charger_is_mentioned_once(self):
        from live import Live
        live, state = Live(), SimpleNamespace(percent=80,power_plugged=True)
        with patch("psutil.sensors_battery",return_value=state):
            self.assertIsNone(live.battery())
            state.percent = 76
            self.assertIsNone(live.battery())
            state.percent = 75
            self.assertIn("too weak",live.battery().sentence)
            state.percent = 60
            self.assertIsNone(live.battery())
            state.power_plugged = False
            self.assertIsNone(live.battery())
            state.power_plugged = True  # Another charger, from here on.
            self.assertIsNone(live.battery())
            state.percent = 54
            self.assertIn("54 percent",live.battery().sentence)

    def test_countdown_beside_the_robot(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from companion import Companion
        from live import Live
        with TemporaryDirectory() as folder:
            robot = Companion(Live(),Path(folder)/"layout.json")
            robot.show()
            robot.show_timer()
            self.assertFalse(robot.countdown.isVisible())
            everyday.schedule("timer","tea",300)
            robot.looked = 0
            robot.show_timer()
            self.assertTrue(robot.countdown.isVisible())
            self.assertRegex(robot.countdown.text(),r"⏱ (5:00|4:5\d)  tea")
            prefs.put("countdown",False)
            robot.looked = 0
            robot.show_timer()
            self.assertFalse(robot.countdown.isVisible())
            prefs.put("countdown",True)
            robot.next_timer, robot.looked = ("",time.time()+3700), time.monotonic()+99
            robot.show_timer()
            self.assertTrue(robot.countdown.text().startswith("⏱ 1:01:"))
            robot.close()
            self.assertFalse(robot.countdown.isVisible())
            app.processEvents()


if __name__=="__main__":
    unittest.main()