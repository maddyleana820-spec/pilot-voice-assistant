"""Places, trips, shares, favorite songs, lamps that aren't there, and the weekday of a date."""
import re
import unittest
from unittest.mock import patch

import test_isolated  # noqa: F401

import errands
import extras
from dialogue import Dialogue


class ErrandTests(unittest.TestCase):
    def ask(self, text):
        dialogue = Dialogue()
        dialogue.wake = False
        with patch("windows.windows",return_value=[]):
            return dialogue.accept(text)

    def test_pages(self):
        for said, wanted in {"recommend a restaurant in Seattle":("place","restaurant in seattle"),"where is the nearest pharmacy":("place","pharmacy near me"),"find italian restaurants near me":("place","italian restaurants near me"),
                             "when is the next train to Philadelphia":("transit","philadelphia"),"book a train ticket to Chicago that goes via Miami":("transit","chicago"),"I need a train ticket":("stations","train station near me"),
                             "book a flight to Tokyo for next month":("flights","tokyo"),"get me a taxi":("taxi",),"order a pizza":("food","pizza delivery near me"),"what movies are playing near me":("films","near me"),
                             "are there any events happening in town":("events","near me"),"amazon stock price":("stock","amazon"),"how's the stock market doing":("market",),"what's trending on twitter":("trends",),
                             "tweet that I finished my first marathon":("tweet","I finished my first marathon")}.items():
            self.assertEqual(self.ask(said),("extra",("web_page",wanted)),said)

    def test_nothing_is_ordered_or_posted(self):
        with patch("errands.os.startfile",create=True) as opened:
            for kind, (link, _) in errands._PAGES.items():
                self.assertTrue(link.startswith("https://"),kind)
                self.assertTrue(errands.do_web_page(kind,"fish & chips"),kind)
                self.assertNotIn("fish & chips",opened.call_args[0][0])  # The name can't add anything to the address.
            self.assertIn("yourself",errands.do_web_page("taxi"))
            self.assertIn("yourself",errands.do_web_page("tweet","Hello"))

    def test_ordinary_talk(self):
        for said in ("the food in Mexico was way better than I expected","how do I get to sleep","I want to train my dog","who invented the train","what is a stock","turn a frown upside down","the lights in Paris are lovely",
                     "I love this","tweet a complaint to customer care","tell me about museums","I like coffee"):
            kind, what = self.ask(said)
            self.assertNotIn(what[0] if kind=="extra" else "",("web_page","no_device","favorite","social"),said)
        self.assertNotEqual(self.ask("get rid of the alarm for the flight")[1][0],"web_page")

    def test_lamps_are_honest(self):
        for said, word in {"turn off the lights":"lamps","can you dim the living room lights":"lamps","start the robot vacuum cleaner":"vacuum","turn on the coffee machine":"coffee","make me a coffee":"coffee"}.items():
            kind, what = self.ask(said)
            self.assertEqual((kind,what[0]),("extra","no_device"),said)
            self.assertIn(word,extras.run(what))
        for said in ("turn off the screen","turn on night light","dim the screen","turn on dark mode"):
            self.assertNotIn("no_device",str(self.ask(said)),said)

    def test_honest_about_itself(self):
        for said, kind in {"what's your name":"name","who are you":"name","who made you":"maker","change your name to Max":"rename","call mum":"call","call the police":"emergency","I need an ambulance":"emergency","call 112":"emergency","draw me a cat":"draw"}.items():
            self.assertEqual(self.ask(said),("extra",("about",(kind,))),said)
            self.assertTrue(extras.run(("about",(kind,))))
        for said in ("who made you sad","call it a day","who are you talking to","draw a conclusion from this text for me please and thanks","ring the bell"):
            self.assertNotIn("about",str(self.ask(said)[1])[:9],said)

    def test_favorite_songs(self):
        with patch("sound.media",return_value={"title":"Rock and Roll, Part 2","artist":"Someone"}):
            self.assertIn("remember Rock and Roll, Part 2 by Someone",extras.run(self.ask("I love this song")[1]))
            self.assertIn("already",errands.do_favorite("add"))
        self.assertIn("You love 1 song: Rock and Roll, Part 2 by Someone",extras.run(self.ask("what are my favorite songs")[1]))
        with patch("extras.run",return_value="ok") as run:
            errands.do_favorite("play")
        self.assertEqual(run.call_args[0][0],("play",("Rock and Roll, Part 2 by Someone","youtube")))
        with patch("sound.media",return_value={}):
            self.assertIn("can't tell",errands.do_favorite("add"))
        extras.do_list_clear(errands.FAVORITES)
        self.assertIn("no favorite songs",errands.do_favorite("list"))

    def test_weekday_of_a_date(self):
        for said, wanted in {"what day of the week was February fourth nineteen seventy two":(1972,2,4),"what day of the week was the ninth of november nineteen eighty nine":(1989,11,9)}.items():
            self.assertEqual(self.ask(said),("extra",("day_of_date",wanted)),said)
        self.assertEqual(errands.do_day_of_date(1969,7,20),"July 20, 1969 was a Sunday.")
        self.assertIsNone(errands._weekday("what day is february 31"))
        self.assertEqual(self.ask("what day was July 4th 1976")[1][0],"weekday")
        self.assertGreaterEqual(errands._weekday("what day of the week is march 23")[0],2026)

    def test_every_part_has_its_own_names(self):
        names = [n for part in extras.PARTS for n in vars(part) if re.match(r"do_",n) and getattr(vars(part)[n],"__module__","")==part.__name__]
        self.assertEqual(len(names),len(set(names)))


if __name__=="__main__":
    unittest.main()
