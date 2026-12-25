import test_isolated  # noqa: F401 (first, so nothing real is touched)
from collections import deque
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

import calm
from dialogue import Dialogue
import extras
import handy
import kitchen
import tracker

MEAL = {"strMeal":"Pancakes","strArea":"American","strInstructions":"Prep: 10 min\r\nSTEP 1\r\nPut 100g flour and 1 tbsp oil into a bowl.\r\n2. Heat the oven to 180°C/350°F and wait 5-10 mins.\r\nServe hot with sugar.",
        "strIngredient1":"Flour","strMeasure1":"100g ","strIngredient2":"Eggs","strMeasure2":"2 large","strIngredient3":"","strIngredient4":None}


class Base(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        for target, value in (("prefs.FILE",base/"settings.json"),("prefs._values",None),("organizer.BASE",base),("organizer.DATABASE",base/"tasks.sqlite3")):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)

    def means(self, wanted):
        for said, what in wanted.items():
            with self.subTest(said):
                self.assertEqual(extras.request(said),what)


class KitchenTests(Base):
    def tearDown(self):
        kitchen.STATE.update(recipe=None,at=-1,found=[])

    def test_phrases(self):
        self.means({"Give me a recipe for pancakes":("recipe",("pancakes",)),"Find me a butter chicken recipe":("recipe",("butter chicken",)),"How do I cook rice?":("recipe",("rice",)),"What should I cook tonight?":("recipe",()),"Give me an idea for dinner":("recipe",()),
                    "What can I cook with chicken?":("cook_with",("chicken",)),"Next step":("step",("next",)),"Repeat that step":("step",("again",)),"Read step two":("step",(1,)),"What are the ingredients?":("step",("parts",)),
                    "Go back a step":("step",("back",)),"Close the recipe":("step",("stop",)),"Add the ingredients to my shopping list":("shop",())})
        for said in ("How do I make a table in Word?","Next","Next song","What can I do with chicken wire?"):
            self.assertIsNone(extras.request(said),said)

    def test_measures_are_spoken(self):
        self.assertEqual(kitchen.plain("Add 2 tbsp oil and 300ml milk"),"Add 2 tablespoons oil and 300 milliliters milk")
        self.assertEqual(kitchen.plain("1 tsp salt"),"1 teaspoon salt")
        self.assertEqual(kitchen.plain("Bake at 200°C (400°F, gas mark 6) for 5-10 mins."),"Bake at 200 degrees for 5 to 10 minutes.")

    def test_a_whole_recipe(self):
        self.assertIn("No recipe is open",kitchen.do_step("next"))
        with patch("kitchen._get",return_value=[{**MEAL,"strMeal":"Banana Pancakes"},MEAL]):
            said = kitchen.do_recipe("pancakes")
        self.assertTrue(said.startswith("Pancakes. You need 2 things: flour and eggs. It has 3 steps."),said)
        self.assertEqual(kitchen.do_step("next"),"Step 1. Put 100 grams flour and 1 tablespoon oil into a bowl.")
        self.assertEqual(kitchen.do_step("next"),"Step 2. Heat the oven to 180 degrees and wait 5 to 10 minutes.")
        self.assertIn("Step 2",kitchen.do_step("again"))
        self.assertIn("Step 1",kitchen.do_step("back"))
        self.assertIn("That's the last step",kitchen.do_step(2))
        self.assertIn("Enjoy your Pancakes",kitchen.do_step("next"))
        self.assertEqual(kitchen.do_step("parts"),"You need 100 grams flour and 2 large eggs.")
        self.assertIn("Banana",kitchen.do_step("other"))
        self.assertIn("2 things",kitchen.do_shop())
        self.assertIn("flour",extras.do_list_read("shopping"))
        kitchen.do_step("stop")
        self.assertIn("No recipe is open",kitchen.do_shop())

    def test_nothing_found_or_no_internet(self):
        with patch("kitchen._get",return_value=[]):
            self.assertIn("no recipe for stones",kitchen.do_recipe("stones"))
            self.assertIn("nothing with stones",kitchen.do_cook_with("stones"))
        with patch("kitchen._get",side_effect=OSError):
            self.assertIn("internet",kitchen.do_recipe("rice"))
        offline = Dialogue()
        offline.online = False
        self.assertIn("turned off",offline.accept("Give me a recipe for pancakes")[1])


class HandyTests(Base):
    def test_phrases(self):
        self.means({"How far is Paris from London?":("far",("paris","london")),"How far away is Delhi from here?":("far",("delhi","")),"How far away is Bangalore?":("far",("bangalore","")),"How long does it take to drive 240 km at 80 km per hour?":("trip",(240,80)),
                    "Monthly payment for a loan of 500000 at 8 percent over 5 years":("loan",(500000,8,60)),"EMI for 5 lakhs at 9.5% for 36 months":("loan",(500000,9.5,36)),"How much should I save each month to have 12000 in one year?":("saving",(12000,12)),
                    "What's my BMI if I weigh 70 kilos and I'm 175 centimeters tall?":("bmi",(70,1.75)),"What's SOS in Morse code?":("morse",("sos",)),"Start a metronome at 100 beats per minute":("beat",(100,4)),"Stop the metronome":("calm_stop",()),
                    "Make a QR code for what I copied":("qr",("",)),"Turn this link into a QR code":("qr",("",)),"Make a QR code for https://Example.com/A":("qr",("https://Example.com/A",)),"Start a 10 minute workout":("workout",("full",10)),
                    "Start a workout":("workout",("full",7)),"Let's do a stretching break":("workout",("stretch",3)),"Give me a desk stretch":("workout",("desk",3)),"Stop the workout":("workout_stop",()),"Give me a quote":("quote",()),"Word of the day":("word",()),
                    "Tell me a tongue twister":("talk",("twister",)),"Would you rather":("talk",("rather",)),"What should we talk about?":("talk",("start",)),"How much did I focus this week?":("focused",(7,))})
        for said in ("How far is the moon from earth?","How far is it?","Do my homework","Start training the model","How long does it take to cook rice?"):
            self.assertNotIn((extras.request(said) or ("",))[0],("far","trip","workout"),said)

    def test_answers(self):
        places = {"paris":{"city":"Paris","lat":48.85,"lon":2.35},"london":{"city":"London","lat":51.51,"lon":-.13}}
        with patch("handy.everyday.find_city",places.get), patch("handy.everyday._config",return_value={}):
            self.assertIn("Paris is about 340 kilometers from London",handy.do_far("paris","london"))
            self.assertIn("my city is",handy.do_far("paris"))
            self.assertIn("couldn't find atlantis",handy.do_far("atlantis","london"))
        self.assertEqual(handy.do_trip(240,80),"About 3 hours without a break.")
        self.assertEqual(handy.do_loan(500000,8,60),"You'd pay 10,138 a month. Over 5 years that's 608,292, so 108,292 in interest.")
        self.assertIn("100 a month",handy.do_loan(1200,0,12))
        self.assertIn("1,000 a month",handy.do_saving(12000,12))
        self.assertIn("22.9, in the usual range",handy.do_bmi(70,1.75))
        with patch("handy.play") as play:
            self.assertEqual(handy.do_morse("SOS"),"dot dot dot; dash dash dash; dot dot dot.")
            self.assertLess(abs(play.call_args[0][0]).max(),.5)
            self.assertIn("letters",handy.do_morse("?!"))
        self.assertIn("Today's word is",handy.do_word())
        self.assertNotEqual(handy.do_quote(),handy.do_quote())

    def test_metronome(self):
        wave = handy.beat(120)
        self.assertEqual(len(wave),calm.RATE*2)
        with patch("calm.Player.start"):
            self.assertIn("240 beats",handy.do_beat(999))
            self.assertEqual(calm.playing(),"metronome 240")
            self.assertEqual(handy.calm.do_calm_stop(),"Okay.")

    def test_focus_time_adds_up(self):
        self.assertIn("haven't",handy.do_focused())
        extras.do_focus(25)
        extras.do_focus(50)
        self.assertEqual(handy.do_focused(),"1 hour and 15 minutes of focus today.")
        self.assertIn("on 1 day",handy.do_focused(7))
        with closing(tracker._db()) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM counted WHERE what='focus'").fetchone()[0],2)

    def test_workout_calls_out_moves(self):
        said = deque()
        class Quick(threading.Event):
            def wait(self, timeout=None):
                return self.is_set()
        with patch("handy.SAY",said):
            one = handy.Workout("full",2)
            one.over = Quick()
            one.start()
            one.join(5)
            self.assertTrue(said[0].startswith("First, jumping jacks"))
            self.assertEqual(said[1],"And rest.")
            self.assertIn("Last one",said[-2])
            self.assertIn("Done",said[-1])
            handy.do_workout("desk",3)
            self.assertIn("stopped",handy.do_workout_stop())
            self.assertIn("No workout",handy.do_workout_stop())
            time.sleep(.05)
            self.assertFalse(any("wrists" in x for x in said))

    def test_qr_code_window(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        import codes
        while not extras.SHOW.empty():
            extras.SHOW.get()
        with patch("writer._clipboard",return_value=""):
            self.assertIn("Copy a link",handy.do_qr())
        with patch("writer._clipboard",return_value="https://example.com"):
            self.assertIn("QR code",handy.do_qr())
        self.assertIn("too long",handy.do_qr("x"*2000))
        kind, text = extras.SHOW.get_nowait()
        window = codes.Code(text)
        image = window.grab().toImage()
        self.assertEqual((kind,text),("qr","https://example.com"))
        self.assertGreater(image.width(),300)
        window.close()
        app.processEvents()


if __name__=="__main__":
    unittest.main()