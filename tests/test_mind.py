"""Suggestions, goals, the cat and the games."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import extras
import learning
import mind
import prefs
from dialogue import Dialogue
from live import Live


class MindTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for target, value in (("prefs.FILE",self.folder/"settings.json"),("prefs._values",None),("learning.BASE",self.folder),("organizer.BASE",self.folder),("organizer.DATABASE",self.folder/"tasks.sqlite3"),
                              ("mind.idle",lambda:0),("mind.undisturbed",lambda:True),("mail.connected",lambda:False)):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)

    def live(self):
        live = Live()
        live.state = "listen"
        live.mind.started = live.mind.last = time.monotonic()-90000
        return live

    def test_habits(self):
        for day in (1,2,3):
            mind.record(["open notepad"],datetime(2026,3,day,9,5))
        mind.record(["set volume to 30","close chrome"],datetime(2026,3,3,9,5))
        with patch("windows.windows",return_value=[]):
            self.assertEqual(mind.habit(datetime(2026,3,4,9,15)),"open notepad")
            self.assertIsNone(mind.habit(datetime(2026,3,4,15,0)))
            mind.record(["open notepad"],datetime(2026,3,4,9,10))
            self.assertIsNone(mind.habit(datetime(2026,3,4,9,15)))  # Already open today.

    def test_every_offer_is_something_it_can_do(self):
        live = self.live()
        for _key, _sentence, steps in mind.BORED:
            self.assertTrue(all(map(learning.resolve,steps)),steps)
            self.assertFalse(learning.risky(steps))
        self.assertTrue(learning.resolve("dim the screen") and learning.resolve("open storage settings") and learning.resolve("computer usage"))
        self.assertEqual(learning.resolve("look into football"),("research",("topic","football")))
        live.mind.busy_since = time.monotonic()-6000
        found = live.mind.rest(datetime(2026,3,4,15))
        self.assertIn("1 hour",found.sentence)
        self.assertTrue(learning.resolve(found.steps[0]))

    def test_yes_no_and_silence(self):
        live = self.live()
        d = live.dialogue
        idea = mind.Idea("break","Want a break?",["set a break timer for 5 minutes"])
        live.hold(idea)
        self.assertEqual(d.accept("yes please"),("routine",("",idea.steps)))
        live.hold(idea)
        self.assertEqual(d.accept("no thanks")[0],"say")
        self.assertFalse(live.mind.fresh("break"))
        live.hold(idea)
        self.assertEqual(d.accept("set volume to 30")[0],"tool")  # Something else simply replaces it.
        self.assertFalse(d.pending)

    def test_only_at_a_good_moment(self):
        live = self.live()
        with patch.object(live.mind,"idea",return_value=mind.Idea("tip x","Hi.",[])) as idea:
            for block in (lambda:prefs.put("initiative","off"),lambda:live.muted.set(),lambda:setattr(live,"talked",time.monotonic()),lambda:setattr(live,"state","speak"),lambda:setattr(live.mind,"last",time.monotonic())):
                live.muted.clear()
                prefs.put("initiative","lively")
                live.state, live.talked, live.mind.last = "listen", -1e9, time.monotonic()-90000
                block()
                live.mind.think()
                self.assertIsNone(live.mind.ready)
            idea.assert_not_called()
            live.mind.last = time.monotonic()-90000
            with patch("mind.undisturbed",return_value=False):
                live.mind.think()
            self.assertIsNone(live.mind.ready)
            live.mind.think()
            self.assertEqual(live.mind.take()[1].sentence,"Hi.")
            self.assertFalse(live.mind.fresh("anytip"))
            live.mind.think()
            self.assertIsNone(live.mind.take())  # Not twice in a row.

    def test_internet_is_not_asked_all_the_time(self):
        live = self.live()
        learning.add_fact("i love football")
        with patch("skills.news",return_value="") as news, patch("mind.TIPS",[]), patch("psutil.virtual_memory"), patch("shutil.disk_usage"):
            for _ in range(5):
                live.mind.idea(datetime(2026,3,4,15))
            self.assertLessEqual(news.call_count,1)
            live.mind.tried.clear()
            live.mind.idea(datetime(2026,3,4,15),"calm")
            self.assertLessEqual(news.call_count,1)

    def test_goals_use_only_harmless_steps(self):
        for said in ("get me ready to study","It's movie time","help me wind down","surprise me","I'm going to sleep"):
            self.assertEqual(Dialogue().accept(said)[0],"goal",said)
        for said in ("get me a coffee","open notepad","help me focus","I'm going to the shop"):
            self.assertNotEqual(Dialogue().accept(said)[0],"goal",said)
        for step in ("open notepad","play lofi beats","set volume to 30","dim the screen","focus for 45 minutes","in 45 minutes pause the music","remind me in 50 minutes to stretch","brief me","what's the weather today","feed the cat","look into easy dinner recipes","set a tea timer for 5 minutes","list my tasks"):
            self.assertTrue(mind.alone(step),step)
        for step in ("shut down computer","restart computer","close chrome","empty recycle bin","go to example.com","press delete","type hello","email Tom saying hi","set volume to 100","in 5 minutes shut down computer","cancel all my plans","clear my shopping list","lock computer","install spotify","delete my last note","turn off suggestions"):
            self.assertFalse(mind.alone(step),step)

    def test_requests(self):
        for said, wanted in (("feed the cat",("pet",("feed",))),("Pixel, come here",("pet",("come",))),("play snake",("game",("Snake",))),("let's play tic tac toe",("game",("Tic-tac-toe",))),("open your games",("game",("",))),
                             ("hide the cat",("pet",("hide",))),("call the cat Milo",("pet",("name","Milo"))),("stop suggesting things",("initiative",("off",))),("more suggestions",("initiative",("lively",)))):
            self.assertEqual(Dialogue().accept(said),("extra",wanted),said)
        self.assertEqual(Dialogue().accept("any ideas?")[0],"suggest")
        for said in ("come here","play some music","what is a cat","my cat is ill"):
            self.assertNotIn(Dialogue().accept(said)[1],[("pet",("come",))],said)
        extras.do_pet("name","Milo")
        self.assertEqual(extras.request("feed milo"),("pet",("feed",)))
        self.assertIn("letters",extras.do_pet("name","1234"))

    def test_voice_games(self):
        d = Dialogue()
        self.assertIn("Quiz time",d.accept("quiz me")[1])
        for _i in range(5):
            self.assertTrue(d.game_on())
            right = d.game.left[0][1]
            self.assertEqual(d.accept("what time is it")[1][:4],"It's")  # Still works in between.
            said = d.accept(right.replace("A hundred","one hundred").replace("A U","Au"))[1]
            self.assertNotIn("Not quite",said)
        self.assertIn("5 out of 5",said)
        self.assertFalse(d.game_on())
        d.accept("guess the number")
        d.game.secret = 42
        self.assertIn("Higher",d.accept("is it twenty?")[1])
        self.assertEqual(d.accept("set volume to 30")[0],"tool")
        self.assertIn("42 is right! It took you 2",d.accept("forty two")[1])
        d.accept("rock paper scissors")
        with patch("random.choice",return_value="rock"):
            d.accept("paper")
            self.assertIn("You win the game",d.accept("I take paper")[1])
        d.accept("quiz me")
        self.assertIn("0 right",d.accept("stop the quiz")[1])

    def test_windows_games(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        import games
        snake = games.Snake()
        snake.food = (9,10)
        snake.key(Qt.Key_Right)
        snake.step()
        self.assertEqual((snake.score,len(snake.body)),(1,4))
        snake.key(Qt.Key_Left)  # Turning straight back is ignored.
        for _ in range(30):
            snake.step()
        self.assertTrue(snake.over)
        board = games.Noughts()
        board.board = ["X","X","","O","O","","","",""]
        with patch("random.random",return_value=.9):
            board.wait = 1
            board.step()
        self.assertEqual(board.over,"Pilot wins!")
        pairs = games.Pairs()
        for card in range(8):
            for i in [i for i,c in enumerate(pairs.cards) if c==card]:
                pairs.click(i%4*120+60,i//4*120+60)
        self.assertIn("8 tries",pairs.over)

    def test_cat_and_arcade(self):
        from PySide6.QtWidgets import QApplication
        from companion import Companion
        QApplication.instance() or QApplication([])
        robot = Companion(Live(),self.folder/"robot-position.json")
        self.addCleanup(robot.close)
        robot.tick()
        cat = robot.cat
        self.assertTrue(cat.isVisible())
        extras.do_pet("feed")
        robot.tick()
        self.assertEqual(cat.pose,"eat")
        self.assertGreater(extras.fullness(),95)
        cat.act("ball")
        for _ in range(3):
            cat.stepped -= .1
            cat.step()
        for pose in ("sit","walk","nap","eat","happy","chase","wash"):
            cat.do(pose)
            self.assertFalse(cat.grab().isNull())
        extras.do_pet("hide")
        robot.tick()
        self.assertIsNone(robot.cat)
        extras.do_game("Pairs")
        robot.tick()
        self.assertEqual(robot.arcade.name,"Pairs")
        for name in ("Snake","Star Catcher","Pairs","Tic-tac-toe"):
            robot.arcade.open(name)
            robot.arcade.step()
            self.assertFalse(robot.arcade.grab().isNull())
        robot.arcade.game.score, robot.arcade.game.over = 1, "You win!"
        robot.arcade.step()
        robot.arcade.step()
        self.assertEqual(prefs.get("best")["Tic-tac-toe"],1)


if __name__ == "__main__":
    unittest.main()
