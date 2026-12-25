import test_isolated  # noqa: F401 (first, so nothing real is touched)
import unittest
from unittest.mock import patch
import learning
import skills
from dialogue import Dialogue
from streaming import Reply
import test_learning

PAGE = """<table><tr><th>Press</th><th>To</th></tr>
<tr><td><p>Windows
 key+V</p></td><td><p>Open the clipboard history.<br>Note: off by default.</p></td></tr>
<tr><td>Mute the video</td><td>m</td></tr><tr><td>Bold</td><td>\u2318/Ctrl + b</td></tr>
<tr><td>Mac only</td><td>\u2318 + Option + k</td></tr><tr><td>Delete the page</td><td>Ctrl+Shift+D</td></tr></table>"""


class SkillTests(unittest.TestCase):
    setUp = test_learning.LearningTests.setUp

    def page(self):
        skills._cache.clear()
        self.addCleanup(skills._cache.clear)
        return patch.object(skills,"fetch",return_value=PAGE)

    def test_reads_tables_in_either_order(self):
        with self.page():
            self.assertEqual(dict(skills.shortcuts("youtube")),{"Open the clipboard history":"windows v","Mute the video":"m","Bold":"control b","Delete the page":"control shift d"})

    def test_harmful_functions_are_never_offered(self):
        for what in ("Delete the selected item","Close the current tab","Send message","Leave meeting","Open the Run dialog box","Lock your PC"):
            self.assertTrue(skills.harmful(what),what)
        self.assertFalse(skills.harmful("Activate closed captions"))
        with self.page(), patch.object(skills,"choose",side_effect=lambda goal,options: self.seen.extend(options)):
            self.seen = []
            skills.find("delete the page",("explorer",""))
            self.assertTrue(self.seen)
            self.assertEqual({kind for _,_,kind in self.seen},{"settings"})

    def test_every_settings_page_and_app_key_resolves(self):
        for name in skills.SETTINGS:
            self.assertEqual(learning.resolve(f"open the {name} settings page")[0],"settings",name)
        self.assertEqual(learning.resolve("press shift n in youtube"),("appkeys",["shift","n","youtube"]))
        self.assertEqual(learning.resolve("press windows period"),("keys",["win","."]))
        self.assertIsNone(learning.resolve("open the secret settings page"))
        self.assertEqual({*learning._APPS.split("|")},{*skills.PAGES}-{"windows"})

    def test_run_dialog_always_asks(self):
        self.assertTrue(learning.risky(["press windows r"]))
        self.assertTrue(learning.risky(["press shift delete"]))
        self.assertFalse(learning.risky(["press c in youtube"]))

    def test_app_in_front(self):
        self.assertEqual(skills.apps_in_front(("chrome","Cats - YouTube - Google Chrome")),["youtube","chrome"])
        self.assertEqual(skills.apps_in_front(("notepad","YouTube notes")),[])

    def test_found_skill_is_used_and_remembered(self):
        r = Reply("Turn on captions",[],"\n","auto",notes="",online=True)
        with patch.object(skills,"find",return_value=(["press c in youtube"],"Help.")):
            r.seek(r.question)
        self.assertEqual(learning.load()["commands"],{})
        self.assertEqual(r.finish(Dialogue(),False),("routine",["press c in youtube"]))
        self.assertEqual(learning.load()["commands"],{"turn on captions":["press c in youtube"]})

    def test_interrupted_offer_is_not_pending(self):
        d, r = Dialogue(), Reply("x y",[],"\n","auto",notes="",online=True)
        r.skill = ("x y",["press c in youtube"])
        self.assertIsNone(r.finish(d,True))
        self.assertEqual(learning.load()["commands"],{})

    def test_article_must_match_the_numbers(self):
        titles = ["2026 Formula 2 Championship","2026 Formula One World Championship","Formula One"]
        self.assertEqual(learning.best_title("2026 Formula 1 Championship",titles),titles[1])
        self.assertIsNone(learning.best_title("2026 Formula 1 Championship",titles[:1]))
        self.assertEqual(learning.best_title("Nintendo CEO",["Nintendo","List of Nintendo games"]),"Nintendo")

    def test_questions_are_answered_not_taught(self):
        r, said = test_learning.reply("How do I boil an egg?","unsupported","",[],"")
        self.assertEqual((said,r.unknown,r.again),([],False,True))
        r, _ = test_learning.reply("Who is the CEO of Nintendo?","chat","",[],"A guess.")
        self.assertEqual(r.topic,"Who is the CEO of Nintendo?")
        self.assertFalse(learning.factual("who are you?"))

    def test_news_and_search_requests(self):
        self.assertEqual(skills.news_request("What's the news today?"),"")
        self.assertEqual(skills.news_request("Any news about the space station?"),"space station")
        self.assertIsNone(skills.news_request("I have news for you"))
        self.assertEqual(Dialogue().accept("search the web for pasta recipes"),("search","pasta recipes"))
        self.assertEqual(Dialogue().accept("learn how to open the emoji picker"),("skill","open the emoji picker"))
        off = Dialogue(); off.online = False
        self.assertIn("turned off",off.accept("what's the news")[1])
        self.assertIn("turned off",off.accept("learn how to open the emoji picker")[1])


if __name__ == "__main__":
    unittest.main()
