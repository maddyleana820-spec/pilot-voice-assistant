"""The small model: training, safety checks, personal sentences, and its place in front of the large model."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import learning
import reflex
import understand


def no_model():
    raise AssertionError("The large model was asked")


class ReflexTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for target, value in (("learning.BASE",Path(folder.name)),("reflex._model",None),("reflex._known",None),("reflex.COUNTS",{"act":0,"chat":0})):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)

    def test_acts_at_once_when_sure(self):
        for text, want in (("skip this song","next track"),("grab a picture of my screen","take screenshot"),("check my inbox","check my email"),("slow down, I can't follow you","speak slower")):
            self.assertEqual(understand.steps(text,"",no_model),[want] if reflex.sure(text) else None,text)
        self.assertEqual(understand.steps("My sister is getting married","",no_model),[])
        self.assertEqual(reflex.COUNTS,{"act":4,"chat":1})

    def test_details_are_left_to_the_large_model(self):
        with patch("reflex.guess",return_value=("next track",1.)):
            for text in ("skip two songs","skip this and close chrome","don't skip this","skip this song in 10 minutes","skip it later"):
                self.assertEqual(reflex.sure(text),"",text)
            self.assertEqual(reflex.sure("skip it please"),"next track")
        with patch("reflex.guess",return_value=("what's the weather today",1.)):
            self.assertEqual(reflex.sure("how is it in Lisbon"),"")
            self.assertEqual(reflex.sure("how is it in the morning"),"what's the weather today")
        with patch("reflex.guess",return_value=("chat",1.)):
            self.assertEqual(reflex.sure("the screen is so bright"),"")  # Maybe a wish.
            self.assertEqual(reflex.sure("my brother has a red bicycle"),"chat")
        with patch("reflex.guess",return_value=("next track",.94)):
            self.assertEqual(reflex.sure("skip it please"),"")

    def test_every_request_it_knows_can_be_carried_out(self):
        _, names = reflex.base()
        self.assertIn("other",names)
        for name in names:
            if name not in ("chat","other"):
                self.assertIsNotNone(learning.resolve(name),name)
                self.assertNotRegex(name,"shut|restart|delete|send")
                self.assertFalse(learning.risky([name]),name)

    def test_careful_requests_need_the_users_words(self):
        with patch("reflex.sure",return_value="lock computer"), patch("understand.worth_asking",return_value=False):
            self.assertEqual(understand.steps("I'm getting some coffee","",no_model),[])
            self.assertEqual(understand.steps("lock it please","",no_model),["lock computer"])

    def test_two_models_that_agree_are_trusted(self):
        with patch("reflex.guess",return_value=("what's the weather today",.8)):
            self.assertTrue(understand._agreed("do I need boots","what's the weather today",["what's the weather today"],""))
            self.assertFalse(understand._agreed("do I need boots","mute",["mute"],""))
            self.assertFalse(understand._agreed("do I need boots","what's the weather today",["what's the weather today","mute"],""))

    def test_learns_the_users_own_words_and_forgets_them(self):
        phrase = "bin the racket"
        self.assertEqual(reflex.sure(phrase),"")
        learning.hear(phrase,["mute"])
        self.assertTrue(reflex.refresh())
        self.assertFalse(reflex.refresh())
        self.assertEqual(reflex.guess(phrase)[0],"mute")
        self.assertEqual(reflex.guess("skip this song")[0],"next track")  # Nothing else was lost.
        self.assertTrue(learning.wrong("that's wrong"))
        reflex.refresh()
        self.assertNotEqual(reflex.guess(phrase)[0],"mute")
        learning.hear(phrase,["mute"])
        reflex.refresh()
        learning.forget_everything()
        self.assertNotEqual(reflex.guess(phrase)[0],"mute")

    def test_works_without_its_file(self):
        with patch("reflex.FILE",Path("missing.npz")), patch("reflex.BANK",Path("missing.txt")), patch("reflex._index",None), self.assertLogs(level="WARNING"):
            self.assertEqual(reflex.guess("skip this song"),("other",0.))
            self.assertEqual(reflex.alike("skip this song"),[])

    def test_similar_sentences(self):
        found = reflex.alike("anything new in my inbox",3)
        self.assertEqual(len(found),3)
        self.assertIn(["check my email"],[steps for _,steps in found])

    def test_training_works(self):
        rows = [reflex.features(t) for t in ("louder please","make it louder","quieter please","make it quieter")]
        table = reflex.fit(rows,[0,0,1,1])
        self.assertGreater(reflex.chances(table,reflex.features("a bit louder"))[0],.6)
        self.assertGreater(reflex.chances(table,reflex.features("a bit quieter"))[1],.6)
        with tempfile.TemporaryDirectory() as folder:
            reflex.save(table,["a","b"],Path(folder)/"m.npz")
            with patch("reflex.FILE",Path(folder)/"m.npz"):
                self.assertEqual(reflex.base()[1],["a","b"])

    def test_sentences_are_well_formed(self):
        data = reflex.bank()
        self.assertGreater(len(data),6000)
        _, names = reflex.base()
        self.assertEqual({kind for kind,_ in data},set(names))


if __name__=="__main__":
    unittest.main()
