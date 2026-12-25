import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import everyday
import organizer
import sound
from everyday import request, take_duration
from dialogue import Dialogue


class PhraseTests(unittest.TestCase):
    def check(self, cases, tool):
        for text, expected in cases.items():
            with self.subTest(text):
                name, args = request(text)
                self.assertEqual(name,tool)
                self.assertEqual({k:args[k] for k in expected},expected)

    def test_durations(self):
        for text, seconds in {"9 minutes":540,"an hour and a half":5400,"1 hour and 20 minutes":4800,"half an hour":1800,
                              "two and a half minutes":150,"forty-five seconds":45,"twenty five minutes":1500,"a minute":60,
                              "a quarter of an hour":900,"banana minutes":0}.items():
            self.assertEqual(take_duration(text)[0],seconds,text)

    def test_timers(self):
        self.check({"Set a pasta timer for 9 minutes.":{"label":"pasta","seconds":540},
                    "Set a timer for ten minutes":{"label":"","seconds":600},
                    "Start a 5-minute timer":{"label":"","seconds":300},
                    "Set a 20 minute timer for the pizza":{"label":"pizza","seconds":1200},
                    "Set a timer for 3 minutes called tea":{"label":"tea","seconds":180},
                    "Can you set a timer for an hour and 15 minutes please?":{"label":"","seconds":4500},
                    "timer 30 seconds":{"label":"","seconds":30}},"schedule")
        self.assertEqual(request("Set a timer")[0],"say")
        for text in ("What is a timer?","How does an egg timer work?"):
            self.assertIsNone(request(text))

    def test_alarms(self):
        with patch("organizer.datetime") as clock:
            clock.now.return_value = datetime(2026,3,10,22,0)
            for text, hours in {"Set an alarm for 7 AM.":9,"Wake me up at seven":9,"Set an alarm for 6:30 a.m.":8.5,
                                "Wake me up at half past seven":9.5,"Set an alarm for seven thirty":9.5,
                                "Set an alarm for tomorrow at 8 am":10,"Set an alarm for 8 am tomorrow":10,
                                "Set a gym alarm for 6 am":8,"Set an alarm for quarter to nine am":10.75}.items():
                with self.subTest(text):
                    name, args = request(text)
                    self.assertEqual(name,"schedule")
                    self.assertAlmostEqual(args["seconds"]/3600,hours)
        self.check({"Wake me up every weekday at 7":{"repeat":"01234","hour":7,"minute":0},
                    "Set an alarm for 6:45 am every Monday and Friday":{"repeat":"04","hour":6,"minute":45},
                    "Wake me up in 20 minutes":{"kind":"alarm","seconds":1200}},"schedule")
        self.assertEqual(request("Set an alarm")[0],"say")

    def test_repeating_reminders(self):
        self.check({"Every weekday at 9, remind me to check email.":{"label":"check email","repeat":"01234","hour":9},
                    "Remind me every day at 8 pm to take my pills":{"label":"take my pills","repeat":"0123456","hour":20},
                    "Remind me to water the plants every Sunday at five":{"label":"water the plants","repeat":"6","hour":17},
                    "Remind me every evening at eight to stretch":{"label":"stretch","repeat":"0123456","hour":20},
                    "Every weekday at 9. Remind me to check email.":{"label":"check email","repeat":"01234","hour":9},
                    "Every morning at 7:30 remind me to stretch":{"hour":7,"minute":30}},"schedule")
        self.assertIsNone(request("Remind me to stretch at 5 pm"))  # One-time reminders stay in the task list.
        self.assertIn("didn't catch when",Dialogue().accept("Remind me every day to stretch")[1])

    def test_manage(self):
        self.check({"Cancel the pasta timer":{"kind":"timer","label":"pasta","everything":False},
                    "Cancel all my timers":{"kind":"timer","label":"","everything":True},
                    "Turn off my alarm":{"kind":"alarm","label":""},
                    "Cancel the reminder to take my pills":{"kind":"reminder","label":"take my pills"}},"cancel_schedule")
        self.check({"How much time is left?":{"kind":"timer"},"How long is left on the pasta timer?":{"kind":"timer"},
                    "What alarms do I have?":{"kind":"alarm"},"List my timers":{"kind":"timer"}},"list_schedule")
        self.check({"Snooze":{"minutes":5},"Snooze for ten minutes.":{"minutes":10}},"snooze")

    def test_volume_and_music(self):
        self.check({"Set volume to 30":{"percent":30},"Set the volume to 30%.":{"percent":30},"Volume fifty percent":{"percent":50},
                    "Set the volume to max":{"percent":100},"Volume zero":{"percent":0},
                    "Turn the volume up to 60":{"percent":60},
                    "Turn the volume down by 10":{"percent":-10,"relative":True},"Volume up 20":{"percent":20,"relative":True}},"set_volume")
        for text in ("What song is this?","What's playing?","What is this song?"):
            self.assertEqual(request(text),("now_playing",{}),text)
        for text, cmd in {"volume up":"volume up","Turn down the volume":"volume down","mute":"mute","Next song":"next track",
                          "Pause the music":"play pause"}.items():
            self.assertEqual(Dialogue().accept(text),("auto",[cmd]),text)

    def test_weather_phrases(self):
        self.check({"What's the weather?":{"day":"today","city":""},"What's the weather like tomorrow?":{"day":"tomorrow","city":""},
                    "Will it rain today?":{"ask":"rain","day":"today"},"Do I need an umbrella tomorrow?":{"ask":"rain","day":"tomorrow"},
                    "What's the weather in Paris?":{"city":"Paris"},"Will it rain in New York on Friday?":{"city":"New York","day":"friday"},
                    "What's the weather in London tomorrow?":{"city":"London","day":"tomorrow"},
                    "How cold is it outside?":{"day":"today"},"What will the weather be like on Saturday?":{"day":"saturday"},
                    "weather":{"city":""}},"weather")
        self.assertEqual(request("Set my city to San José"),("set_city",{"city":"San José"}))

    def test_leaves_other_requests_alone(self):
        for text in ("What causes weather?","Tell me a story about an alarm clock","How do volcanoes erupt?","What song should I learn?",
                     "Open calculator","List my tasks","Add task buy a timer","What should I cook tonight?","Is it a good film?",
                     "Tell me about the temperature of the sun","Remind me in ten minutes to call Emma"):
            self.assertIsNone(request(text),text)


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, value in (("DATABASE",Path(folder.name)/"t.db"),("BASE",Path(folder.name))):
            fake = patch.object(organizer,name,value)
            fake.start()
            self.addCleanup(fake.stop)
        self.clock = patch("time.time",return_value=1_800_000_000.0).start()
        self.addCleanup(patch.stopall)

    def later(self, seconds):
        self.clock.return_value += seconds

    def test_timer_rings_once(self):
        self.assertEqual(everyday.schedule("timer","pasta",540),"Pasta timer set for 9 minutes.")
        self.later(300)
        self.assertIsNone(everyday.due())
        self.assertIn("4 minutes left",everyday.list_schedule("timer"))
        self.later(241)
        item = everyday.due()
        self.assertEqual((item.sentence,item.rings),("Your pasta timer is done.",True))
        self.assertIsNone(everyday.due())

    def test_snooze(self):
        self.assertIn("nothing",everyday.snooze())
        everyday.schedule("timer","tea",60)
        self.later(61)
        everyday.due()
        self.assertEqual(everyday.snooze(10),"Snoozed for 10 minutes.")
        self.assertIn("nothing",everyday.snooze())
        self.later(601)
        self.assertEqual(everyday.due().label,"tea")

    def test_one_time_reminder_can_be_snoozed(self):
        organizer.add_task("call Emma",60)
        self.later(61)
        self.assertFalse(everyday.due().rings)
        everyday.snooze(5)
        self.later(301)
        self.assertEqual(everyday.due().sentence,"Reminder. call Emma")

    def test_repeats_and_skips_missed_days(self):
        everyday.schedule("reminder","stretch",repeat="01234",hour=9)
        first = everyday._rows()[0][3]
        self.clock.return_value = first+1
        self.assertEqual(everyday.due().label,"stretch")
        self.clock.return_value = first+86400*10
        self.assertIsNotNone(everyday.due())
        self.assertIsNone(everyday.due())
        following = datetime.fromtimestamp(everyday._rows()[0][3])
        self.assertEqual((following.hour,following.minute),(9,0))
        self.assertLess(following.weekday(),5)

    def test_missed_while_closed(self):
        everyday.schedule("alarm","",60)
        self.later(7200)
        item = everyday.due()
        self.assertFalse(item.rings)
        self.assertIn("while I was away",item.sentence)

    def test_muted_check_leaves_reminders(self):
        everyday.schedule("reminder","stretch",60)
        everyday.schedule("alarm","",90)
        self.later(100)
        self.assertEqual(everyday.due(only_rings=True).kind,"alarm")
        self.assertIsNone(everyday.due(only_rings=True))
        self.assertEqual(everyday.due().kind,"reminder")

    def test_cancel(self):
        everyday.schedule("timer","pasta",60)
        everyday.schedule("timer","tea",90)
        self.assertIn("2 matching",everyday.cancel_schedule("timer"))
        self.assertEqual(everyday.cancel_schedule("timer","pasta"),"Cancelled the pasta timer.")
        self.assertEqual(everyday.cancel_schedule("timer"),"Cancelled the tea timer.")
        self.assertIn("couldn't find",everyday.cancel_schedule("timer"))

    def test_all_reminders_are_listed(self):
        self.assertEqual(request("List my reminders"),("list_reminders",{}))
        organizer.add_task("call Emma",60)
        self.assertNotIn("Repeating",everyday.list_reminders())
        everyday.schedule("reminder","stretch",repeat="0123456",hour=9)
        self.assertIn("call Emma",everyday.list_reminders())
        self.assertIn("Reminder to stretch every day at 09:00",everyday.list_reminders())

    def test_restore(self):
        everyday.schedule("alarm","",10)
        self.later(11)
        everyday.restore(everyday.due())
        self.later(6)
        self.assertTrue(everyday.due().rings)

    def test_rejects_bad_values(self):
        for args in (("bomb","",5),("timer","",0),("alarm","",5,"9"),("alarm","",0,"0",25)):
            self.assertIn("valid",everyday.schedule(*args))


class WeatherTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        fake = patch.object(organizer,"BASE",Path(folder.name))
        fake.start()
        self.addCleanup(fake.stop)

    def fetch(self, host, path, **params):
        self.params = params
        if host == "geocoding-api":
            return {"results":[{"name":"Paris","country":"United States","admin1":"Texas","country_code":"US","latitude":33.66,"longitude":-95.55},
                               {"name":"Paris","country":"France","country_code":"FR","latitude":48.853,"longitude":2.348}]} if params["name"]=="Paris" else {}
        return {"current":{"temperature_2m":12.6,"weather_code":3},
                "daily":{"time":["2026-03-10"]+["x"]*7,"weather_code":[61]*8,"temperature_2m_max":[14.2]*8,
                         "temperature_2m_min":[7.8]*8,"precipitation_probability_max":[70,10,0,0,40,0,0,0]}}

    def test_weather(self):
        with patch.object(everyday,"_fetch",self.fetch):
            self.assertIn("Which city",everyday.weather())
            self.assertEqual(everyday.set_city("Paris France"),"Your weather city is Paris, France.")
            self.assertEqual(everyday.weather(ask="rain"),"Probably. Paris. 13 degrees and cloudy now. High 14, low 8. 70 percent chance of rain or snow.")
            self.assertEqual(self.params["temperature_unit"],"celsius")
            self.assertIn("Probably not. Paris, tomorrow. Mostly dry.",everyday.weather("tomorrow",ask="rain"))
            self.assertIn("Maybe. Paris, Saturday. Light rain.",everyday.weather("saturday",ask="rain"))
            everyday.set_units("fahrenheit")
            everyday.weather()
            self.assertEqual(self.params["temperature_unit"],"fahrenheit")
            self.assertIn("couldn't find",everyday.weather(city="Nowhereville"))

    def test_offline(self):
        with patch.object(everyday,"urlopen",side_effect=OSError):
            self.assertIn("internet",everyday.set_city("Paris"))


class SongTests(unittest.TestCase):
    def test_song(self):
        for info, expected in (({"title":"Clair de Lune","artist":"Debussy","status":"Playing"},"This is Clair de Lune by Debussy."),
                               ({"title":"News","artist":"","status":"Paused"},"Paused on News."),({},"Nothing seems to be playing.")):
            with patch("sound.subprocess.run") as run:
                run.return_value.stdout = json.dumps(info).encode()
                self.assertEqual(sound.now_playing(),expected)
