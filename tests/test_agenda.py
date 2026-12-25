import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import date, datetime, timedelta
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import MagicMock, patch

import agenda
import around
import briefing
from dialogue import Dialogue
import extras
import learning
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


class CalendarTests(Base):
    def test_adding_and_asking(self):
        self.assertIn("Nothing is coming up",self.say("when is my next event"))
        self.assertEqual(self.say("add an event tomorrow at 3 called dentist"),"It's on your calendar: Dentist, tomorrow at 15:00.")
        self.assertIn("close to Dentist",self.say("I have a call with Anna tomorrow at half past three"))
        self.assertEqual(self.say("what's on my calendar tomorrow"),"Tomorrow: Dentist at 15:00, Call with Anna at 15:30.")
        self.assertIn("Nothing is on your calendar today",self.say("what's on my calendar"))
        self.assertIn("Tomorrow: Dentist",self.say("what's on my calendar this week"))
        self.assertEqual(self.say("when is my next appointment"),"Dentist, tomorrow at 15:00.")
        self.assertEqual(self.say("cancel the dentist appointment"),"I took Dentist off your calendar.")
        self.assertIn("Call with Anna",self.say("what's next on my calendar"))

    def test_moving(self):
        self.say("add an event tomorrow at 3 called dentist")
        later = date.today()+timedelta(days=2)
        self.assertIn("at 15:00 now",self.say("move the dentist appointment to the day after tomorrow"))
        self.assertEqual(datetime.fromtimestamp(agenda.day_events(later)[0][2]).hour,15)
        self.say("move the dentist appointment to tomorrow at 9 am")
        self.assertEqual(agenda.day_events(later),[])

    def test_days_until(self):
        when = date.today()+timedelta(days=30)
        self.say(f"my exam is on {when:%B} {when.day}")
        self.assertIn("in 30 days",self.say("how many days until my exam"))
        self.assertIsNone(agenda.request("my exam is hard","my exam is hard"))
        self.assertIsNone(agenda.request("I have a headache today","i have a headache today"))

    def test_mentions_it_once_before_it_starts(self):
        agenda._look = 0
        with patch("agenda.time.time",return_value=time.time()):
            agenda.do_event_add("tea with Sam",time.time()+600,False)
        self.assertEqual(agenda.soon(),"Tea with Sam starts in 10 minutes.")
        agenda._look = 0
        self.assertEqual(agenda.soon(),"")

    def test_briefing_and_copy(self):
        noon = datetime.combine(date.today(),datetime.min.time())+timedelta(hours=12)
        agenda.do_event_add("lunch with Sam",noon.timestamp(),False) if noon>datetime.now() else None
        agenda.do_event_add("wedding",noon.replace(hour=0).timestamp(),True)
        said = briefing.today(False,noon.replace(hour=8))
        self.assertIn("On your calendar: Wedding.",said)
        self.assertIn("Wedding",tracker.export())


class LogTests(Base):
    def test_sleep_mood_and_weight(self):
        self.assertIn("Nothing yet",self.say("how much did I sleep this week"))
        yesterday = (date.today()-timedelta(days=1)).isoformat()
        tracker._change("INSERT INTO counted(what,day,amount) VALUES ('sleep',?,6)",yesterday)
        self.assertIn("average this week",self.say("I slept seven and a half hours"))
        self.assertIn("7 hours",self.say("I slept 8 hours"))  # Said again on the same day: only the last one counts.
        self.assertIn("from 2 nights",self.say("how much did I sleep this week"))
        self.say("log my mood as great")
        self.assertIn("great",self.say("how was my mood this week"))
        tracker._change("INSERT INTO counted(what,day,amount) VALUES ('weight kilos',?,72)",yesterday)
        self.assertIn("it was 72",self.say("I weigh 71 kilos"))
        self.assertIn("71 kilos",self.say("what's my weight"))
        self.assertEqual(tracker.water(),0)

    def test_links(self):
        with patch("writer._clipboard",return_value="just words"):
            self.assertIn("Copy the address first",self.say("save this link"))
        with patch("writer._clipboard",return_value="https://www.example.org/soup"):
            self.assertIn("recipes",self.say("save this link as recipes"))
        with patch("agenda.os.startfile") as opened:
            self.assertEqual(self.say("open my recipes link"),"Opening recipes.")
            self.assertIn("no link",self.say("open my travel link"))
        opened.assert_called_once_with("https://www.example.org/soup")
        self.assertIn("recipes",self.say("show my links"))


class AroundTests(Base):
    def test_one_apps_volume(self):
        voice = MagicMock()
        voice.GetMasterVolume.return_value = .5
        with patch("around._voices",return_value=[voice]):
            self.assertEqual(self.say("mute chrome"),"Chrome is muted.")
            voice.SetMute.assert_called_with(True,None)
            self.assertEqual(self.say("turn down spotify"),"Spotify is at 30 percent.")
            self.assertEqual(self.say("set chrome volume to 80"),"Chrome is at 80 percent.")
        with patch("around._voices",return_value=[]):
            self.assertIn("isn't making any sound",self.say("mute chrome"))
        for other in ("mute","turn down the music","mute my microphone","set the volume to 30","turn up the heat"):
            self.assertNotEqual((extras.request(other) or ("",))[0],"app_volume",other)

    def test_closing_everything_asks_first(self):
        d = Dialogue()
        d.wake = False
        self.assertIn("except chrome",d.accept("close everything except chrome")[1])
        self.assertEqual(d.accept("yes"),("extra",("close_all",("chrome",True))))
        with patch("around.windows.close") as close:
            self.assertIn("I ask before",self.say("close all windows"))
            close.assert_not_called()
            listing = [(1,"chrome","Mail"),(2,"notepad","a"),(3,"notepad","b")]
            with patch("around.windows.windows",side_effect=[listing,listing[:1]]):
                self.assertEqual(around.do_close_all("chrome",True),"Closed 1 app.")
            self.assertEqual([c.args[0] for c in close.call_args_list],["notepad"])
            with patch("around.windows.windows",return_value=listing):
                self.assertIn("isn't open",around.do_close_all("spotify",True))

    def test_repeats(self):
        with patch("pyautogui.press") as press:
            self.say("press enter twice")
        self.assertEqual(press.call_args.kwargs["presses"],2)
        self.assertRegex(self.say("flip a coin ten times"),r"^\d+ heads and \d+ tails\.$")
        self.assertIsNone(extras.request("press enter 900 times"))

    def test_places_and_prices(self):
        with patch("around.os.startfile") as opened:
            self.say("directions to the train station")
            self.say("find a pharmacy nearby")
        self.assertIn("destination=the%20train%20station",opened.call_args_list[0].args[0])
        self.assertIn("query=pharmacy%20near%20me",opened.call_args_list[1].args[0])
        with patch("outside.urlopen",return_value=io.BytesIO(b'{"data":{"amount":"50123.4"}}')):
            self.assertEqual(self.say("what's the bitcoin price in euros"),"One bitcoin is 50,123 euros.")

    def test_sky(self):
        days = [(date.today()+timedelta(days=n)).isoformat() for n in range(8)]
        data = {"current":{"wind_speed_10m":20,"wind_gusts_10m":45},"daily":{"time":days,"weather_code":[0]*8,"temperature_2m_max":[21]*8,"temperature_2m_min":[10]*8,"precipitation_probability_max":[5]*7+[60],"uv_index_max":[8.2]*8}}
        self.assertIn("Which city",self.say("how windy is it"))
        with patch("everyday._config",return_value={"lat":1,"lon":2}), patch("everyday._fetch",return_value=data):
            self.assertTrue(self.say("how windy is it").startswith("Windy. 20 kilometers"))
            self.assertIn("up to 8",self.say("what's the uv index"))
            said = self.say("will it rain this weekend")
            self.assertIn("Saturday",said)
            self.assertIn("Sunday",said)
            self.assertIn("60 percent",self.say("what's the weather this week"))

    def test_two_apps_at_once(self):
        self.assertEqual(learning.split_steps("open notepad and calculator")[0],["open notepad","open calculator"])
        self.assertEqual(learning.split_steps("open notepad and mute")[0],["open notepad","mute"])


if __name__=="__main__":
    unittest.main()