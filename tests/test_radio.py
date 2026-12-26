"""Internet radio: what is asked, which stations are allowed, and playing, without any real sound or network."""
import io
import json
import threading
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

import test_isolated  # noqa: F401

import calm
import extras
import prefs
import radio
from dialogue import Dialogue


class FakeRadio(threading.Thread):
    works = True

    def __init__(self, name, link):
        super().__init__(daemon=True)
        self.kind, self.done, self.ready, self.heard = "radio: "+name, threading.Event(), threading.Event(), False

    def run(self):
        self.heard = self.works
        self.ready.set()
        self.done.wait(5 if self.works else 0)


def ask(text):
    dialogue = Dialogue()
    dialogue.wake = False
    with patch("windows.windows",return_value=[]):
        return dialogue.accept(text)


class RadioTests(unittest.TestCase):
    def tearDown(self):
        calm.stop()
        radio._found = []
        prefs.put("station","")

    def test_requests(self):
        for said, wanted in {"play the radio":("radio",("",)),"turn on the radio":("radio",("",)),"play jazz radio":("radio",("jazz",)),"play a classical music station":("radio",("classical music",)),"find a jazz station":("radio",("jazz",)),
                             "play BBC Radio 4":("radio",("bbc radio 4",)),"tune in to capital fm":("radio",("capital fm",)),"play the station called Groove Salad":("radio",("groove salad",)),"play Radio Paradise":("radio",("radio paradise",)),"play radio ga ga":("play",("radio ga ga","youtube")),"turn off the radio":("radio_stop",())}.items():
            self.assertEqual(ask(said),("extra",wanted),said)

    def test_not_the_radio(self):
        for said in ("play some jazz","find a gas station","where is the train station","who invented the radio","play the song radio by lana","find the nearest police station","I heard it on the radio"):
            self.assertNotIn("radio",str(self.name(said)),said)

        self.assertIsNone(radio.request("turn on the power station"))

    def name(self, said):
        kind, what = ask(said)
        return what[0] if kind=="extra" else kind

    def test_while_it_plays(self):
        self.assertNotIn("radio",self.name("next"))
        with patch("calm.playing",return_value="radio: Some FM"):
            for said, wanted in {"stop":"radio_stop","pause":"radio_stop","quiet":"radio_stop","next station":"radio_next","change the channel":"radio_next","what station is this":"radio_name"}.items():
                self.assertEqual(self.name(said),wanted,said)
            self.assertNotIn("radio",self.name("what time is it"))

    def test_only_the_open_internet(self):
        def at(address):
            return patch("radio.socket.getaddrinfo",return_value=[(0,0,0,"",(address,0))])
        for address, good in {"8.8.8.8":True,"192.168.1.1":False,"127.0.0.1":False,"10.0.0.5":False,"169.254.1.1":False,"::1":False}.items():
            with at(address):
                self.assertEqual(radio._public("http://station.example/live"),good,address)
        with at("8.8.8.8"):
            for link in ("file:///C:/secret.mp3","ftp://station.example/x","C:/secret.mp3",""):
                self.assertFalse(radio._public(link),link)

    def test_the_list(self):
        stations = [{"name":" Jazz <b>One</b> ","url_resolved":"http://a.example/1"},{"name":"JAZZ b one B","url_resolved":"http://a.example/2"},{"name":"","url_resolved":"x"},{"name":"No link"},{"name":"Two","url_resolved":"http://a.example/3"}]
        with patch("radio.outside.urlopen",return_value=io.BytesIO(json.dumps(stations).encode())) as opened:
            self.assertEqual([link for _,link in radio.search("hip hop")],["http://a.example/1","http://a.example/3"])
        self.assertIn("bytag/hiphop",opened.call_args[0][0].full_url)
        with patch("radio.outside.urlopen",side_effect=OSError):
            self.assertIn("internet connection",radio.do_radio("jazz"))

    def test_playing(self):
        found = [("One","http://a/1"),("Two","http://a/2")]
        with patch("radio.search",return_value=found), patch("radio._public",return_value=True), patch("radio.Radio",FakeRadio):
            self.assertEqual(extras.run(("radio",("jazz",))),"Here's One.")
            self.assertEqual(radio.do_radio_name(),"This is One.")
            self.assertEqual(prefs.get("station"),"One")
            self.assertEqual(radio.do_radio_next(),"Here's Two.")
            self.assertEqual(radio.do_radio_next(),"Here's One.")
            self.assertEqual(radio.do_radio_stop(),"Radio off.")
            self.assertEqual(radio.do_radio_stop(),"The radio is off.")
            with patch.object(FakeRadio,"works",False):
                self.assertIn("None of those",radio.do_radio("jazz"))
        with patch("radio.search",return_value=[]):
            self.assertIn("couldn't find",radio.do_radio("zzz"))
            with patch("extras.run",return_value="ok") as run:
                self.assertEqual(radio.do_radio("radio nowhere"),"ok")
            run.assert_called_once_with(("play",("radio nowhere","youtube")))
        with patch("radio.search",return_value=found), patch("radio._public",return_value=False), patch("radio.Radio") as started:
            radio.do_radio("jazz")
        started.assert_not_called()

    def test_sleep_timer(self):
        self.assertEqual(ask("play jazz radio for 20 minutes"),("extra",("radio",("jazz",1200))))
        self.assertNotEqual(self.name("set a sleep timer for 30 minutes"),"sleep_timer")  # An ordinary timer, as nothing plays.
        one = FakeRadio("One","http://a/1")
        calm.start(one)
        one.ready.wait(2)
        for said, seconds in {"set a sleep timer for 30 minutes":1800,"stop the radio in 10 minutes":600,"stop playing in an hour":3600}.items():
            self.assertEqual(ask(said),("extra",("sleep_timer",(seconds,))),said)
        with patch("radio.threading.Timer") as timer:
            self.assertEqual(radio.do_sleep_timer(600),"It will stop in 10 minutes.")
            end = timer.call_args[0][1]
        two = FakeRadio("Two","http://a/2")
        calm.start(two)
        end()
        self.assertEqual(radio.playing(),"Two")  # It was meant for the first one.
        with patch("radio.threading.Timer") as timer:
            radio.do_sleep_timer(600)
            timer.call_args[0][1]()
        self.assertEqual(radio.playing(),"")
        self.assertEqual(radio.do_sleep_timer(600),"Nothing is playing.")

    def test_softer_while_pilot_speaks(self):
        heard = []
        out = MagicMock()
        out.__enter__.return_value.write = heard.append
        one = radio.Radio("One","http://a/1")

        def pieces():
            for n in range(120):
                calm._spoke = 0 if n<60 else float("inf")
                yield np.ones((1024,2),np.float32)
            one.done.set()
        with patch("sounddevice.OutputStream",return_value=out), patch.object(one,"pieces",pieces):
            one.run()
        calm._spoke = 0
        self.assertTrue(one.heard)
        self.assertAlmostEqual(float(heard[59].max()),radio.VOLUME,3)
        self.assertAlmostEqual(float(heard[-1].max()),radio.VOLUME*.2,3)
        self.assertLess(float(heard[0].max()),radio.VOLUME*.3)  # It fades in.


if __name__=="__main__":
    unittest.main()
