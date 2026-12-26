"""Podcasts and audiobooks: requests, finding, and keeping the place, without any real sound or network."""
import json
import threading
import unittest
from unittest.mock import MagicMock, patch

import test_isolated  # noqa: F401

import calm
import extras
import podcasts
import prefs
from dialogue import Dialogue

FEED = """<rss><channel><title>Show</title>
<item><title><![CDATA[Bees & <b>birds</b>]]></title><enclosure length="1" type="audio/mpeg" url="https://a.example/3.mp3?x=1&amp;y=2"/></item>
<item><title>Only text</title></item>
<item><title>Older</title><enclosure url='https://a.example/2.mp3'/></item>
<item><title>Cut off</title><enclosure url="https://a.exam"""


class FakeEpisode(threading.Thread):
    def __init__(self, title, link, start=0):
        super().__init__(daemon=True)
        self.kind, self.place, self.done, self.ready, self.heard = "episode: "+title, start, threading.Event(), threading.Event(), False

    def run(self):
        self.heard = True
        self.ready.set()
        self.done.wait(5)


def ask(text):
    dialogue = Dialogue()
    dialogue.wake = False
    with patch("windows.windows",return_value=[]):
        return dialogue.accept(text)


class PodcastTests(unittest.TestCase):
    real = podcasts.Episode

    def setUp(self):
        for name, new in {"podcasts.Episode":FakeEpisode,"radio._public":lambda link:True}.items():
            one = patch(name,new)
            one.start()
            self.addCleanup(one.stop)
        self.addCleanup(self.clear)
        self.clear()

    def clear(self):
        calm.stop()
        podcasts._items, podcasts._at, podcasts._what, podcasts._player = [], 0, ("",""), None
        prefs.put("listening",{})

    def test_requests(self):
        for said, wanted in {"play the podcast Science Friday":("podcast",("science friday",)),"play the Science Friday podcast":("podcast",("science friday",)),"play a podcast about history":("podcast",("history",)),
                             "play the latest episode of the Science Friday podcast":("podcast",("science friday",)),"play the audiobook Pride and Prejudice":("audiobook",("pride and prejudice",)),
                             "read me the audio book Treasure Island":("audiobook",("treasure island",))}.items():
            self.assertEqual(ask(said),("extra",wanted),said)

    def test_other_requests(self):
        for said in ("play a song","open the podcast app","play the podcast on Spotify","read the newspaper","open my notebook","what is a podcast","I love this book","book a table for two","next song","stop"):
            kind, what = ask(said)
            self.assertNotIn(what[0] if kind=="extra" else "",("podcast","audiobook","episode","listen_on","listen_pause"),said)

    def test_reading_the_list(self):
        self.assertEqual(podcasts.episodes(FEED),[("Bees & birds","https://a.example/3.mp3?x=1&y=2"),("Older","https://a.example/2.mp3")])
        self.assertEqual(podcasts.episodes("not a list"),[])

    def test_books_must_match(self):
        books = {"response":{"docs":[{"identifier":"beatrix","title":"Treasury of Beatrix Potter","creator":"Beatrix Potter"},{"identifier":"../bad","title":"Harry Potter"},{"identifier":"island","title":"Treasure Island","creator":"R. L. Stevenson"}]}}
        files = {"result":[{"name":"b 2.mp3","format":"64Kbps MP3","title":"Two"},{"name":"a1.mp3","format":"64Kbps MP3","title":"One"},{"name":"x.png","format":"PNG"}]}
        with patch("podcasts._read",side_effect=lambda link,most=0:json.dumps(files if "metadata" in link else books).encode()):
            self.assertIsNone(podcasts.find_book("harry potter"))
            self.assertEqual(podcasts.find_book("treasure island"),("Treasure Island",[("One","https://archive.org/download/island/a1.mp3"),("Two","https://archive.org/download/island/b%202.mp3")]))
            self.assertIsNone(podcasts.find_book("the of"))

    def test_podcast_from_start_to_later(self):
        show = ("Show",[("New","https://a/3"),("Middle","https://a/2"),("Old","https://a/1")])
        self.assertIn("nothing to continue",podcasts.do_listen_on())
        with patch("podcasts.find_podcast",return_value=show):
            self.assertEqual(extras.run(("podcast",("show",))),"Here's the newest episode of Show: New.")
        self.assertIn("newest",podcasts.do_episode(1))
        self.assertEqual(extras.run(ask("previous episode")[1]),"Here's Middle.")
        podcasts._player.place = 100
        self.assertEqual(ask("skip ahead 2 minutes"),("extra",("listen_jump",(120,))))
        self.assertEqual(ask("go back 10 seconds"),("extra",("listen_jump",(-10,))))
        podcasts.do_listen_jump(125)
        self.assertEqual(podcasts._player.place,225)
        self.assertEqual(podcasts.do_listen_name(),"This is Middle, from Show. You're 3 minutes and 45 seconds in.")
        self.assertIn("continue my podcast",extras.run(ask("stop")[1]))
        self.assertFalse(podcasts.playing())
        podcasts._items, podcasts._what = [], ("","")  # As after a restart.
        self.assertEqual(extras.run(ask("continue my podcast")[1]),"Going on with Show.")
        self.assertEqual((podcasts._items[podcasts._at][0],podcasts._player.place),("Middle",220))

    def test_books_go_on_by_themselves(self):
        with patch("podcasts.find_book",return_value=("Island",[("One","https://a/1"),("Two","https://a/2")])):
            self.assertIn("Island",podcasts.do_audiobook("island"))
        podcasts._ended(podcasts._player)
        self.assertEqual(podcasts._items[podcasts._at][0],"Two")
        self.assertEqual(podcasts.do_episode(1),"There are no more.")
        old = podcasts._player
        self.assertEqual(podcasts.do_episode(-1),"Here's One.")
        podcasts._ended(old)  # What was replaced doesn't start anything.
        self.assertEqual(podcasts._items[podcasts._at][0],"One")

    def test_place_is_kept_while_it_plays(self):
        podcasts._what, podcasts._items, podcasts._at = ("book","Island"), [("One","https://a/1")], 0
        frame = MagicMock(time=65.0)
        recording = MagicMock()
        recording.__enter__.return_value.decode.return_value = [frame]
        with patch("av.open",return_value=recording), patch("av.AudioResampler") as change:
            change.return_value.resample.return_value = [MagicMock()]
            one = PodcastTests.real("One","https://a/1",30)
            podcasts._player = one
            for _ in one.pieces():
                one.done.set()
        self.assertEqual(prefs.get("listening")["place"],65)

    def test_failures(self):
        with patch("podcasts.find_podcast",return_value=None):
            self.assertIn("couldn't find",podcasts.do_podcast("zzz"))
        with patch("podcasts.find_podcast",side_effect=OSError):
            self.assertIn("internet connection",podcasts.do_podcast("zzz"))
        prefs.put("listening",{"items":"broken"})
        self.assertIn("nothing to continue",podcasts.do_listen_on())


if __name__=="__main__":
    unittest.main()
