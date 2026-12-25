"""Mistakes found by sending every training sentence through Pilot."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

from dialogue import Dialogue
import everyday
from test_agenda import Base


class WordingTests(Base):
    def ask(self, text):
        d = Dialogue()
        d.wake = False
        with patch("windows.windows",return_value=[(1,"spotify","Spotify")]):
            return d.accept(text)

    def test_for_me_is_not_a_place(self):
        self.assertEqual(self.ask("check the weather for me"),("tool",("weather",{"day":"today","city":"","ask":""})))
        self.assertEqual(self.ask("open the downloads folder for me please"),("auto",["open downloads"]))
        self.assertEqual(self.ask("How is the weather looking for this afternoon?")[1][1]["city"],"")

    def test_things_that_are_not_apps(self):
        self.assertEqual(self.ask("kill the timer")[1][0],"cancel_schedule")
        self.assertEqual(self.ask("mute the whole system"),("auto",["mute"]))
        self.assertEqual(self.ask("kill the screen"),self.ask("turn off the screen"))
        self.assertEqual(self.ask("close the cat window"),self.ask("hide the cat"))
        self.assertEqual(self.ask("close spotify"),("close","spotify"))
        self.assertEqual(self.ask("close photoshop"),("close","photoshop"))

    def test_songs_stay_songs(self):
        for song in ("back in black","next to me","notes to self","shut up and dance","the weather girls","september"):
            self.assertEqual(self.ask("play "+song),("extra",("play",(song,"youtube"))),song)

    def test_alarms_by_their_time(self):
        tomorrow = datetime.now().replace(hour=7,minute=0,second=0,microsecond=0)+timedelta(days=1)
        everyday._add("alarm","",tomorrow.timestamp())
        everyday._add("alarm","gym",tomorrow.replace(hour=18,minute=30).timestamp())
        self.assertIn("couldn't find",everyday.cancel_schedule("alarm","9 am"))
        self.assertIn("couldn't find",everyday.cancel_schedule("alarm","7 pm"))
        self.assertIn("2 matching",everyday.cancel_schedule("alarm","tomorrow"))
        self.assertIn("gym",everyday.cancel_schedule("alarm","6:30 pm").lower())
        self.assertIn("Cancelled",everyday.cancel_schedule("alarm","7 o'clock"))
        self.assertEqual(everyday._rows("alarm"),[])


if __name__=="__main__":
    unittest.main()