"""YouTube by voice, and staying quiet while a video plays. Nothing is opened or looked up."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import io
import json
import socket
import time
import unittest
import zlib
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import extras
import learning
import live
import outside
import prefs
import streaming
import youtube
from dialogue import Dialogue


def renderer(name, title):
    return youtube.MARK+json.dumps({"videoId":name,"title":{"runs":[{"text":title}]},"ownerText":{"runs":[{"text":"Someone"}]},"lengthText":{"simpleText":"3:25"}})


REAL_ENSURE = youtube.ensure
PAGE = "<script>{"+renderer("aaaaaaaaaaa","First {song}")+","+renderer("short","Not a video")+","+renderer("sssssssssss","A short")[:-1]+',"navigationEndpoint":{"url":"/shorts/sssssssssss"}},'+renderer("bbbbbbbbbbb","Second")+","+youtube.MARK+'{"videoId":"ccccc'


class YouTubeTests(unittest.TestCase):
    def setUp(self):
        self.went = []
        for target, value in (("youtube._found",[]),("youtube._place",0),("youtube._when",0.),("youtube.window",lambda:None),("youtube.os.startfile",self.went.append),
                              ("youtube.allowed",lambda:True),("youtube.look",lambda what:youtube.parse(PAGE)),("youtube.ensure",lambda title:None),("youtube._mine",""),("youtube._address",""),("youtube.sounding",lambda:False)):
            p = patch(target,value,create=target.endswith("startfile"))
            p.start()
            self.addCleanup(p.stop)

    def test_half_a_sentence_is_not_a_search(self):
        with patch("youtube._when",time.monotonic()):
            self.assertIsNone(youtube.request("Search for"))
            self.assertEqual(youtube.request("Search for cats"),("tube",("search","cats")))

    def said(self, text):
        return Dialogue().accept(text)

    def test_requests(self):
        for text, want in (("Search YouTube for cats",("search","cats")),("search for cats on YT",("search","cats")),("Open YouTube and search for cats",("search","cats")),
                           ("open yt and play believer",("play","believer")),("play cats on youtube",("play","cats")),("Watch Mr Beast",("play","Mr Beast")),("Show me funny cat videos",("search","funny cat videos"))):
            self.assertEqual(self.said(text),("extra",("tube",want)),text)
        self.assertEqual(self.said("open yt"),("auto",["open youtube"]))
        self.assertEqual(self.said("open youtube and set volume to 30"),("routine",("",["open youtube","set volume to 30"])))
        for text in ("next video","search for cats","play the second video","watch out","search the web for cats"):
            self.assertNotEqual((self.said(text)[1] or " ")[0],"tube",text)

    def test_after_opening_it(self):
        youtube.opened()
        for text, want in (("search for cats",("search","cats")),("search youtube for cats",("search","cats")),("play the second one",("pick",1)),("next video",("next","")),("wrong one",("next","")),
                           ("full screen",("key","full")),("skip ahead 30 seconds",("jump",30)),("rewind a minute",("jump",-60)),("play it again",("key","restart"))):
            self.assertEqual(self.said(text),("extra",("tube",want)),text)
        self.assertEqual(self.said("search the web for cats")[0],"search")

    def test_plays_the_best_match_and_then_others(self):
        answer = extras.run(("play",("some song","youtube")))
        self.assertEqual((self.went,answer),(["https://www.youtube.com/watch?v=aaaaaaaaaaa"],"Playing First {song}"))
        self.assertIsInstance(answer,youtube.Quiet)
        extras.run(("tube",("next","")))
        self.assertEqual(self.went[-1],"https://www.youtube.com/watch?v=bbbbbbbbbbb")
        self.assertIn("no more",extras.run(("tube",("next",""))))
        extras.run(("tube",("previous","")))
        self.assertTrue(self.went[-1].endswith("aaaaaaaaaaa"))
        extras.run(("tube",("search","cats & dogs")))
        self.assertTrue(self.went[-1].endswith("search_query=cats+%26+dogs"))
        extras.run(("tube",("pick",0)))
        self.assertTrue(self.went[-1].endswith("aaaaaaaaaaa"))

    def test_offline_or_failing_still_opens_the_results(self):
        with patch("youtube.look",side_effect=OSError), self.assertLogs(level="WARNING"):
            self.assertIn("here are the results",youtube.do_tube("play","cats"))
        with patch("youtube.allowed",lambda:False), patch("youtube.look") as look:
            youtube.do_tube("play","cats")
            look.assert_not_called()
        self.assertIn("results?search_query=cats",self.went[-1])

    def test_closes_only_its_own_tab(self):
        with patch("youtube.focus",return_value=True), patch("pyautogui.hotkey") as keys, patch("pyautogui.press") as press, patch("youtube.time.sleep"):
            youtube.do_tube("play","cats")
            with patch("youtube.window",lambda:(1,"My own video - YouTube - Google Chrome")), patch("youtube.sounding",lambda:True):
                youtube.do_tube("play","cats")
            keys.assert_not_called()
            press.assert_called_once_with("playpause")
            with patch("youtube.window",lambda:(1,"(3) First {song} - YouTube - Google Chrome")):
                youtube.do_tube("next")
            keys.assert_called_once_with("ctrl","w")
            with patch("youtube.window",lambda:(1,"youtube.com/watch?v=bbbbbbbbbbb - Google Chrome")):  # Still loading.
                youtube.do_tube("previous")
            self.assertEqual(keys.call_count,2)
        self.assertEqual(len(self.went),4)
        with patch("pyautogui.press") as press:
            self.assertIn("can't see",youtube.do_tube("key","full"))
            press.assert_not_called()

    def test_starts_a_video_the_browser_kept_paused(self):
        for status, pressed in (("Playing",0),("Paused",1),(None,1)):
            with patch("youtube._mine","A song"), patch("youtube.window",lambda:(1,"A song - YouTube - Google Chrome")), patch("youtube.focus",return_value=True), \
                    patch("youtube.sound.media",return_value={"status":status}), patch("pyautogui.press") as press:
                REAL_ENSURE("A song",3,-1)
                self.assertEqual(press.call_count,pressed)
        with patch("youtube._mine","Another"), patch("pyautogui.press") as press:
            REAL_ENSURE("A song",3,-1)  # Something else was asked for since.
            press.assert_not_called()

    def test_only_what_was_said_is_searched(self):
        self.assertTrue(learning._own_words(("tube",("play","queen")),"put on some queen"))
        self.assertFalse(learning._own_words(("tube",("play","believer")),"put on some queen"))


class LookTests(unittest.TestCase):
    def test_reads_a_compressed_page(self):
        pack = zlib.compressobj(wbits=31)
        reply = io.BufferedReader(io.BytesIO(pack.compress(PAGE.encode())+pack.flush()))
        reply.headers = {"Content-Encoding":"gzip"} if hasattr(reply,"__dict__") else None
        with patch("youtube.urlopen",return_value=MagicMock(__enter__=lambda s:SimpleNamespace(read1=reply.read1,headers={"Content-Encoding":"gzip"}))):
            self.assertEqual([v[0] for v in youtube.look("x")],["aaaaaaaaaaa","bbbbbbbbbbb"])

    def test_the_quick_route_is_tried_first(self):
        places = [(socket.AF_INET6,1,6,"",("::1",443)),(socket.AF_INET,1,6,"",("127.0.0.1",443))]
        for broken, want in ((None,[socket.AF_INET]),(socket.AF_INET,[socket.AF_INET,socket.AF_INET6])):
            tried = []
            def make(family, *_, broken=broken, tried=tried):
                tried.append(family)
                return MagicMock(connect=MagicMock(side_effect=OSError if family==broken else None))
            with patch("outside.socket.getaddrinfo",return_value=places), patch("outside.socket.socket",make):
                outside.connect(("example.com",443),5)
            self.assertEqual(tried,want)


class QuietTests(unittest.TestCase):
    def test_a_video_is_not_answered(self):
        d = Dialogue()
        d.noisy = lambda:True
        for text in ("Thank you guys for watching","open calculator","what do you think about that","yes"):
            self.assertEqual(d.accept(text),("ignore",""),text)
            self.assertTrue(d.ignored)
        self.assertEqual(d.accept("Pilot, open calculator")[0],"auto")
        self.assertEqual(d.accept("stop"),("auto",["play pause"]))
        self.assertEqual(d.accept("pause the video"),("auto",["play pause"]))
        self.assertEqual(d.accept("set volume to 30")[0],"tool")
        d.pending = ["shut down computer"]
        d.confirm_by = time.monotonic()+9
        self.assertEqual(d.accept("Yes")[0],"ignore")  # The video may not approve anything.
        self.assertEqual(d.accept("Pilot, yes")[0],"run")
        d.called = time.monotonic()+5  # Clicked, pressed the hotkey or typed.
        self.assertEqual(d.accept("open calculator")[0],"auto")

    def test_noticing_other_sound(self):
        p = live.Live()
        self.assertFalse(p.noisy())
        p.sounds.extend((time.monotonic(),n<3) for n in range(12))
        self.assertFalse(p.noisy(),"a short ding")
        p.sounds.extend((time.monotonic(),True) for _ in range(8))
        self.assertTrue(p.noisy())
        for name, value in (("guard",False),("myvoice",True)):
            with patch.dict(prefs._values or {},{}), patch("live.prefs.get",lambda key,n=name,v=value:v if key==n else True if key=="guard" else False):
                self.assertFalse(p.noisy())

    def test_videos_and_music_need_no_words(self):
        p = live.Live()
        self.assertFalse(p.speak(youtube.Quiet("Playing a song"),p.generation))
        self.assertEqual(p.caption[:2],("pilot","Playing a song"))
        self.assertEqual(p.acknowledge(["play pause"]),"")
        self.assertIn("Calculator",p.acknowledge(["open calculator"]))

    def test_politeness_is_left_out(self):
        for text in ("You're welcome!","You're very welcome.","My pleasure.","Thank you!","Thanks for asking.","Anytime!","No problem, happy to help."):
            self.assertTrue(streaming.POLITE.fullmatch(text),text)
        for text in ("Thank you is merci in French.","You're welcome to try the soup.","Any idea works.","It rained."):
            self.assertFalse(streaming.POLITE.fullmatch(text),text)


if __name__=="__main__":
    unittest.main()
