import test_isolated  # noqa: F401 (first, so nothing real is touched)
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import time
import unittest
from unittest.mock import patch
import zipfile

import numpy as np

import briefing
import calm
import extras
import learning
import organizer
import pc
import prefs
import tidy
import tracker
import voicegames
import wordplay


class Fresh(unittest.TestCase):
    """Each test starts with an empty database."""
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for target, value in (("organizer.DATABASE",self.folder/"tasks.sqlite3"),("organizer.BASE",self.folder)):
            change = patch(target,value)
            change.start()
            self.addCleanup(change.stop)

    def means(self, cases):
        for text, expected in cases.items():
            with self.subTest(text):
                self.assertEqual(extras.request(text),expected)


class PhraseTests(Fresh):
    def test_requests(self):
        self.means({
            "I drank a glass of water.":("water_add",(1,)), "Add two glasses of water":("water_add",(2,)), "I just had another glass of water":("water_add",(1,)),
            "How much water did I drink today?":("water_read",()), "Set my water goal to ten glasses":("water_goal",(10,)), "Undo the last glass":("water_undo",()),
            "Track reading as a habit":("habit_add",("reading",)), "Add a new habit called morning walk":("habit_add",("morning walk",)), "How are my habits doing?":("habit_read",()),
            "I spent 200 rupees on lunch":("spend",(200.0,"rupees","lunch","today")), "I paid $12.50 for a taxi yesterday":("spend",(12.5,"dollars","taxi","yesterday")),
            "I spent twenty euros at the cinema":("spend",(20.0,"euros","cinema","today")), "I spent ₹1,200 on groceries":("spend",(1200.0,"rupees","groceries","today")),
            "How much did I spend this week?":("spent",("this week","")), "How much money have I spent on food this month?":("spent",("this month","food")), "Show my expenses":("spent",("month","")),
            "Delete my last expense":("spend_undo",()), "Emma's birthday is March 3rd":("birthday_add",("Emma","march 3rd")), "My mom's birthday is on the 5th of June":("birthday_add",("your mom","the 5th of june")),
            "When is Emma's birthday?":("birthday_read",("Emma",)), "Whose birthday is next?":("birthday_read",()),
            "Make a flashcard: capital of France, answer Paris":("card_add",("capital of France","Paris")), "Add a flashcard, mitochondria means powerhouse of the cell":("card_add",("mitochondria","powerhouse of the cell")),
            "How many flashcards do I have?":("card_count",()), "Save my clipboard as address":("snippet_add",("address","")), "Paste the text called address":("snippet_paste",("address",)),
            "How do you spell necessary?":("spell",("necessary",False)), "Spell Rosa with the phonetic alphabet":("spell",("rosa",True)), "Define ubiquitous":("meaning",("ubiquitous",)), "What does serendipity mean?":("meaning",("serendipity",)),
            "What rhymes with orange?":("alike",("rhyme","orange")), "Give me a synonym for happy":("alike",("synonym","happy")), "What's the opposite of brave?":("alike",("opposite","brave")),
            "Make me a strong password":("password",(16,)), "What's 49 in Roman numerals?":("roman",(49,)), "Is 97 a prime number?":("prime",(97,)),
            "What's a 15 percent tip on 80 dollars?":("tip",(15,80.0,1)), "Twenty percent tip on 60 split between three people":("tip",(20,60.0,3)), "Split 90 dollars between four people":("split",(90.0,4)),
            "What day was July 20th 1969?":("weekday",("july 20th 1969",)), "What's the date in 3 weeks?":("ahead",(3,"week",False)), "What day was it 10 days ago?":("ahead",(10,"day",True)),
            "How many days are there between March 1st and June 1st?":("between",("march 1st","june 1st")), "Is 2028 a leap year?":("leap",(2028,)), "What week is it?":("week_number",()),
            "When is the next full moon?":("moon",(True,)), "What's the moon phase tonight?":("moon",()), "When is sunset?":("sun",("sunset",)), "How's the air quality today?":("air",()), "What happened on this day in history?":("history",()),
            "Play rain sounds":("calm",("rain",0)), "Play some relaxing ocean waves for 30 minutes":("calm",("ocean",30)), "Turn on white noise":("calm",("white",0)), "Stop the rain":("calm_stop",()), "Help me fall asleep":("calm",("rain",45)),
            "Let's do a breathing exercise":("breathe",()), "Tidy up my downloads folder":("sort",("downloads",)), "Undo the sorting":("unsort",()), "What are the biggest files in my downloads?":("biggest",("downloads",)),
            "What's taking up all my space?":("biggest",("",)), "Find duplicate files":("duplicates",("",)), "Zip the folder called holiday photos":("zip",("holiday photos",)), "How long has my computer been on?":("uptime",()),
            "What's my IP address?":("address",()), "What Wi-Fi am I on?":("wifi",()), "Save this layout as work":("layout_save",("work",)), "Use my work layout":("layout_use",("work",)),
        })

    def test_not_requests(self):
        for text in ("I spent three hours on homework","I spent the weekend with my family","I drank too much last night","What does this mean?","What's the meaning of life?","What does that error mean?","I did it","I finished my homework",
                     "Her birthday party was great","How do you spell it?","What day is it?","What's the date?","Play Purple Rain","Play Set Fire to the Rain","Play Riders on the Storm","Play Ocean Eyes","Stop","Tell me about the moon","I love the rain",
                     "Zip it","I paid attention","What's the opposite?","My flash card is full","Is this a prime location?","Share the news with Tom","Today is my birthday","I had a coffee"):
            with self.subTest(text):
                found = extras.request(text)
                self.assertFalse(found and found[0] not in ("play","tube"),found)


class TrackerTests(Fresh):
    def test_water(self):
        self.addCleanup(prefs.put,"water",8)
        self.assertIn("No water",tracker.do_water_read())
        self.assertEqual(tracker.do_water_goal(3),"Okay, 3 glasses a day.")
        self.assertEqual(tracker.do_water_add(1),"That's 1 glass today. 2 to go.")
        self.assertIn("reached your goal",tracker.do_water_add(2))
        self.assertEqual(tracker.do_water_undo(),"Took it back. 1 glass today.")

    def test_habits_and_streaks(self):
        tracker.do_habit_add("reading")
        tracker.do_habit_add("morning walk")
        self.assertIn("already",tracker.do_habit_add("reading"))
        today = date.today()
        for back in (1,2,4):
            tracker._change("INSERT INTO counted(what,day,amount) VALUES ('habit:reading',?,1)",(today-timedelta(days=back)).isoformat())
        self.assertEqual(tracker.streak("reading"),2)  # Not done yet today, which doesn't end it.
        self.assertEqual(extras.request("I did my reading"),("habit_done",("reading",)))
        self.assertIsNone(extras.request("I did my homework"))
        self.assertIn("3 days in a row",tracker.do_habit_done("reading"))
        self.assertIn("already",tracker.do_habit_done("reading"))
        self.assertEqual(tracker.do_habit_read(),"Done today: reading. Still to do: morning walk.")
        self.assertIn("3 days in a row",tracker.do_habit_read("reading"))
        self.assertIn("morning walk",tracker.do_habit_done("walk"))
        self.assertIn("stopped",tracker.do_habit_drop("reading"))

    def test_spending(self):
        self.assertEqual(tracker.do_spend(200.0,"rupees","lunch"),"Noted, 200 rupees for lunch. 200 rupees this month.")
        tracker.do_spend(50.5,"rupees","bus")
        self.assertIn("250.50 rupees today. The most went to lunch.",tracker.do_spent("today"))
        self.assertEqual(tracker.do_spent("this month","lunch"),"You spent 200 rupees on lunch this month.")
        self.assertIn("Removed 50.50 rupees for bus",tracker.do_spend_undo())
        self.assertEqual(tracker.do_spent("today"),"You spent 200 rupees today.")
        self.assertIn("Nothing",tracker.do_spent("last month"))

    def test_birthdays(self):
        soon = date.today()+timedelta(days=1)
        tracker.do_birthday_add("Emma",f"{soon:%B} {soon.day}")
        self.assertIn("tomorrow",tracker.do_birthday_read("emma"))
        self.assertIn("Emma tomorrow",tracker.do_birthday_read())
        self.assertEqual(tracker.birthday_note(),"Emma's birthday is tomorrow.")
        self.assertIn("Emma's birthday is tomorrow",briefing.today(online=False))
        self.assertIn("forgot",tracker.do_birthday_drop("Emma"))
        self.assertEqual(tracker.birthday_note(),"")
        self.assertEqual(tracker._next(2,29,date(2027,3,1)),date(2028,2,29))

    def test_flashcards(self):
        self.assertIsNone(voicegames.request("test my flashcards"))
        self.assertIn("no flashcards",extras.run(extras.request("Test my flashcards")))
        tracker.do_card_add("capital of France","Paris")
        game = voicegames.request("test my flashcards")
        self.assertEqual(game.start(),"1 card. capital of France?")
        self.assertTrue(game.fits("it's paris"))
        said, more = game.answer("it's paris")
        self.assertFalse(more)
        self.assertIn("1 out of 1",said)
        self.assertIn("0 to practice today",tracker.do_card_count())  # It comes back tomorrow.
        for said, right in (("eighteen","18"),("the powerhouse of the cell","powerhouse of the cell")):
            self.assertTrue(tracker._same(said,right))
        self.assertFalse(tracker._same("london","Paris"))

    def test_texts(self):
        import writer
        with patch.object(writer,"_clipboard",return_value="12 Long Street, 50670 Cologne"):
            self.assertIn("Saved",tracker.do_snippet_add("address",""))
        self.assertEqual(extras.request("Paste my address"),("snippet_paste",("address",)))
        self.assertIsNone(extras.request("Paste my homework"))
        for private in ("my password is hunter2","4111 1111 1111 1111"):
            self.assertIn("password manager",tracker.do_snippet_add("thing",private))
        with patch.object(writer,"_clipboard") as board, patch.object(writer,"_front",return_value=(1,"ConsoleWindowClass")), patch("pyautogui.hotkey") as keys:
            tracker.do_snippet_paste("address")
            keys.assert_not_called()  # Never into a command window.
            board.assert_called_once()
        self.assertEqual(tracker.do_snippet_list(),"Your saved texts: address.")


class WordTests(Fresh):
    def test_numbers(self):
        self.assertEqual([wordplay.roman(n) for n in (4,9,49,1999,2026)],["IV","IX","XLIX","MCMXCIX","MMXXVI"])
        self.assertEqual(wordplay.do_unroman("mcmxcix"),"MCMXCIX is 1999.")
        self.assertIn("isn't",wordplay.do_unroman("iiii"))
        self.assertIn("Yes",wordplay.do_prime(97))
        self.assertEqual(wordplay.do_prime(91),"No, 91 is 7 times 13.")
        self.assertEqual(wordplay.do_tip(20,60.0,3),"The tip is 12, which makes 72 together. That's 24 each.")
        self.assertEqual(wordplay.do_split(90.0,4),"That's 22.50 each.")
        self.assertEqual(wordplay.do_change(50.0,75.0),"That's 50 percent more.")

    def test_dates(self):
        self.assertEqual(wordplay.do_weekday("july 20th 1969"),"July 20, 1969 was a Sunday.")
        self.assertEqual(wordplay.do_between("march 1st 2027","june 1st 2027"),"92 days, about 13 weeks.")
        self.assertIn("is not",wordplay.do_leap(1900))
        self.assertIn("will be",wordplay.do_ahead(1,"month"))
        self.assertIn("was",wordplay.do_ahead(10,"day",True))
        self.assertEqual(wordplay.moon(datetime(2026,1,3,10))[0],"full moon")
        self.assertEqual(wordplay.moon(datetime(2024,4,8,18))[0],"new moon")

    def test_password_is_only_copied(self):
        with patch.object(pc,"copy") as copied:
            said = wordplay.do_password(20)
        made = copied.call_args[0][0]
        self.assertEqual(len(made),20)
        self.assertNotIn(made,said)
        self.assertTrue(any(c.isdigit() for c in made) and any(c.isupper() for c in made) and any(not c.isalnum() for c in made))

    def test_dictionary(self):
        with patch.object(wordplay,"_words",return_value=[{"word":"brisk","defs":["adj\t(informal) Quick and active.","v\tTo make lively."]}]):
            self.assertEqual(wordplay.do_meaning("brisk"),"Brisk. As an adjective: Quick and active. As a verb: To make lively.")
            self.assertIn("couldn't find",wordplay.do_meaning("brisck"))
        with patch.object(wordplay,"_words",side_effect=OSError):
            self.assertEqual(wordplay.do_alike("rhyme","cat"),wordplay.OFFLINE)

    def test_needs_the_internet(self):
        self.assertLessEqual({"meaning","alike","air","sun","history","currency"},extras.ONLINE)
        self.assertEqual(wordplay.do_sun(),wordplay.NO_CITY)


class CalmTests(unittest.TestCase):
    def test_every_sound_loops_cleanly(self):
        for kind in calm.SAID:
            with self.subTest(kind):
                wave = calm.make(kind,4,seed=1)
                self.assertEqual(len(wave),4*calm.RATE)
                self.assertLessEqual(float(np.abs(wave).max()),.81)
                self.assertTrue(np.isfinite(wave).all())
                self.assertGreater(float(wave.std()),.01)
                usual = float(np.abs(np.diff(wave)).max())
                self.assertLessEqual(abs(float(wave[0]-wave[-1])),usual*1.05)  # No click where it starts again.
        self.assertLessEqual(set(calm.NAMES.values()),set(calm.SAID))

    def test_softer_while_someone_speaks(self):
        self.assertFalse(calm.quiet())
        calm.hush(.05)
        self.assertTrue(calm.quiet())
        time.sleep(.07)
        self.assertFalse(calm.quiet())
        self.assertEqual(calm.do_calm_stop(),"No calming sound is playing.")


class TidyTests(Fresh):
    def setUp(self):
        super().setUp()
        self.root = self.folder/"downloads"
        self.root.mkdir()
        for module in (tidy,pc):
            change = patch.object(module,"known_folder",lambda name:self.folder/name.lower())
            change.start()
            self.addCleanup(change.stop)

    def file(self, name, text="x", age=600):
        path = self.root/name
        path.write_text(text)
        os.utime(path,(time.time()-age,)*2)
        return path

    def test_sort_and_back(self):
        for name in ("a.jpg","b.pdf","c.xyz","d.crdownload"):
            self.file(name)
        self.file("new.pdf",age=1)  # Perhaps still being written.
        (self.root/"Pictures").mkdir()
        (self.root/"Pictures"/"a.jpg").write_text("another one")
        said = tidy.do_sort()
        self.assertIn("Sorted 2 files",said)
        self.assertTrue((self.root/"Documents"/"b.pdf").exists() and (self.root/"Other"/"c.xyz").exists())
        self.assertTrue((self.root/"a.jpg").exists())  # A file with that name is already there.
        self.assertEqual((self.root/"Pictures"/"a.jpg").read_text(),"another one")
        self.assertTrue((self.root/"d.crdownload").exists() and (self.root/"new.pdf").exists())
        self.assertIn("Put 2 files back",tidy.do_unsort())
        self.assertTrue((self.root/"b.pdf").exists())
        self.assertFalse((self.root/"Documents").exists())
        self.assertIn("haven't sorted",tidy.do_unsort())

    def test_duplicates_and_biggest(self):
        self.file("one.txt","a"*20_000)
        self.file("two.txt","a"*20_000)
        self.file("other.txt","b"*20_000)
        self.assertEqual([len(g) for _,g in tidy.duplicates("downloads")],[2])
        self.assertIn("1 file exists more than once",tidy.do_duplicates("downloads"))
        self.file("huge.txt","c"*3_000_000)
        self.assertIn("huge.txt with 2.9 megabytes",tidy.do_biggest("downloads"))

    def test_zip(self):
        folder = self.root/"holiday"
        folder.mkdir()
        (folder/"a.txt").write_text("hello")
        for name in ("desktop","documents","pictures","videos","music"):
            (self.folder/name).mkdir(exist_ok=True)
        self.assertIn("holiday.zip",tidy.do_zip("holiday"))
        with zipfile.ZipFile(self.root/"holiday.zip") as made:
            self.assertEqual(made.namelist(),["holiday/a.txt"])
        self.assertIn("changed nothing",tidy.do_zip("holiday"))

    def test_layouts(self):
        self.assertIn("no layouts",tidy.do_layout_list())
        with closing(tidy._db()) as con:
            con.execute("INSERT INTO layouts VALUES ('work','[[\"chrome\",1,[0,0,800,600]]]')")
        with patch.object(tidy.windows,"windows",return_value=[]), patch.object(tidy,"_user"):
            self.assertIn("Not open: Chrome",tidy.do_layout_use("work"))
        self.assertIn("You have work",tidy.do_layout_use("home"))
        self.assertIn("forgot",tidy.do_layout_drop("work"))


class RoutingTests(Fresh):
    def test_through_the_dialogue(self):
        from dialogue import Dialogue
        for text, name in {"Play rain sounds":"calm","I drank a glass of water":"water_add","What does serendipity mean?":"meaning","Tidy up my downloads":"sort","Stop the rain":"calm_stop","Emma's birthday is March 3rd":"birthday_add",
                           "Save this layout as work":"layout_save","How do you spell necessary?":"spell","I spent 200 rupees on lunch":"spend","Track reading as a habit":"habit_add","When is sunset?":"sun"}.items():
            with self.subTest(text):
                dialogue = Dialogue()
                dialogue.wake = False
                kind, value = dialogue.accept(text)
                self.assertEqual((kind,value[0]),("extra",name))

    def test_the_database_is_shared(self):
        self.assertEqual(organizer.DATABASE.parent,self.folder)


class OwnWordsTests(unittest.TestCase):
    def test_a_model_may_not_make_things_up(self):
        check = learning.interpret
        self.assertTrue(check("lunch was 12 euros, write that down","i spent 12 euros on lunch"))
        self.assertTrue(check("lunch was twelve euros","i spent 12 euros on lunch"))
        self.assertFalse(check("lunch was expensive","i spent 12 euros on lunch"))
        self.assertFalse(check("12 euros are gone","i spent 12 euros on lunch"))
        self.assertTrue(check("had two waters just now","i drank 2 glasses of water"))
        self.assertFalse(check("i had some water","i drank 3 glasses of water"))
        self.assertTrue(check("emma turns ten on march 3","emma's birthday is on march 3"))
        self.assertFalse(check("my sister has a birthday","emma's birthday is on march 3"))
        self.assertTrue(check("the reading thing isn't for me, stop it","stop tracking reading"))
        self.assertFalse(check("i like reading","stop tracking reading"))
        self.assertFalse(check("i bought something","undo my last expense"))
        self.assertTrue(check("some rain would help me sleep","play rain sounds"))


class TableTests(unittest.TestCase):
    def test_no_two_parts_use_the_same_table(self):
        import re
        from pathlib import Path
        import tracker
        found = [name for p in Path(tracker.__file__).parent.glob("*.py") if not p.name.startswith("test_") for name in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)",p.read_text(encoding="utf-8"))]
        self.assertGreater(len(found),8)
        self.assertEqual(len(found),len(set(found)),sorted(found))


class PageTests(Fresh):
    def test_what_the_page_shows(self):
        tracker.do_habit_add("reading")
        tracker.do_habit_done("reading")
        self.assertEqual(tracker.week("reading"),[False]*6+[True])
        tracker.do_spend(12.,"euros","lunch")
        self.assertEqual(tracker.month()[0][2:],(12.,"euros","lunch"))
        tracker.do_birthday_add("emma","march 3")
        self.assertRegex(tracker.coming()[0][1],r"March 3, (?:in \d+ days|today|tomorrow)")
        tracker.do_card_add("capital of Peru","Lima")
        self.assertEqual(tracker.cards()[0][1:],("capital of Peru","Lima"))
        self.assertIn("Lima",tracker.export())


if __name__=="__main__":
    unittest.main()