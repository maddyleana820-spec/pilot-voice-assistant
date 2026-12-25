import test_isolated  # noqa: F401 (first, so nothing real is touched)
import random
import re
import unittest

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

import extras
import games
import parlor
import voicegames
import wordgames

app = QApplication.instance() or QApplication([])


class ArcadeTests(unittest.TestCase):
    def test_merge(self):
        slide = parlor.Merge.slide
        self.assertEqual(slide([2,2,2,2]),([4,4,0,0],8))
        self.assertEqual(slide([4,2,2,0]),([4,4,0,0],4))  # A tile merges only once per move.
        self.assertEqual(slide([0,2,0,4]),([2,4,0,0],0))
        game = parlor.Merge()
        game.cells = [1024,1024]+[0]*14
        game.key(Qt.Key_Left)
        self.assertEqual(game.cells[0],2048)
        self.assertIn("2048",game.over)
        game = parlor.Merge()
        game.cells = [2,4,2,4,4,2,4,2,2,4,2,4,4,2,4,0]
        game.key(Qt.Key_Right)
        self.assertEqual(sum(1 for c in game.cells if c),16)

    def test_merge_to_the_end(self):
        random.seed(3)
        game = parlor.Merge()
        for _ in range(5000):
            if game.over:
                break
            game.key(random.choice((Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down)))
        self.assertTrue(game.over)
        self.assertGreater(game.score,100)

    def test_bricks(self):
        random.seed(1)
        game = parlor.Bricks()
        for _ in range(6000):  # Someone who always stands under the ball clears the first wall.
            game.pointer(game.ball[0]+random.uniform(-40,40))
            game.step()
            self.assertTrue(0<=game.ball[0]<=games.SIDE)
        self.assertGreater(game.score,20)
        game = parlor.Bricks()
        for _ in range(9000):
            game.pointer(0 if game.ball[0]>games.SIDE/2 else games.SIDE)
            if game.over:
                break
            game.step()
        self.assertIn("last ball",game.over)

    def test_four_in_a_row(self):
        game = parlor.Four()
        game.board = {(0,0):"X",(0,1):"X",(0,2):"X",(6,0):"O",(6,1):"O",(5,0):"X",(4,0):"O"}
        game.wait = 1
        game.step()
        self.assertEqual(game.board.get((0,3)),"O")  # Pilot blocks.
        game.board = {(0,0):"O",(1,0):"O",(2,0):"O",(6,0):"X",(6,1):"X",(6,2):"X"}
        game.wait = 1
        game.step()
        self.assertEqual(game.over,"Pilot wins!")  # And wins rather than blocks.
        self.assertEqual(len(parlor.Four.LINES),69)
        random.seed(2)
        for _ in range(4):
            game = parlor.Four()
            for _ in range(200):
                if game.over:
                    break
                game.drop(random.randrange(7))
                game.wait = min(game.wait,1)
                game.step()
            self.assertTrue(game.over)

    def test_mines(self):
        random.seed(5)
        for _ in range(20):
            game = parlor.Mines()
            game.dig((4,4))
            self.assertFalse(game.over)  # The first one is always safe.
            self.assertEqual(len(game.mines),10)
        game.mark((0,0)) if (0,0) not in game.open else None
        for spot in [(x,y) for x in range(9) for y in range(9) if (x,y) not in game.mines]:
            game.flags.discard(spot)
            game.dig(spot)
        self.assertIn("Cleared",game.over)
        game = parlor.Mines()
        game.dig((0,0))
        game.dig(next(iter(game.mines)))
        self.assertEqual(game.over,"Boom!")

    def test_echo(self):
        random.seed(6)
        game = parlor.Echo()
        for round_ in range(4):
            for _ in range(400):
                if not game.watch:
                    break
                game.press(0)  # Pressing while watching does nothing.
                game.step()
            for i in list(game.order):
                game.press(i)
            self.assertEqual(game.score,round_+1)
        while game.watch:
            game.step()
        game.press((game.order[0]+1)%4)
        self.assertIn("remembered 4",game.over)

    def test_every_game_is_drawn_and_named(self):
        class Robot(QWidget):
            default_icon = QIcon()
        arcade = games.Arcade(Robot())
        for name in games.GAMES:
            arcade.side.setCurrentRow(list(games.GAMES).index(name))
            for _ in range(30):
                arcade.step()
            for key in (Qt.Key_Left,Qt.Key_Down,Qt.Key_Space,Qt.Key_1):
                arcade.game.key(key)
            picture = QImage(480,480,QImage.Format_ARGB32)
            with QPainter(picture) as p:
                arcade.game.paint(p,1.)
            self.assertTrue(arcade.game.help)
        self.assertLessEqual(set(extras.GAMES.values()),set(games.GAMES))
        self.assertEqual(set(games.GAMES),set(extras.GAMES.values()))
        for said, name in {"Play 2048":"2048","Let's play connect four":"Four in a Row","Open minesweeper":"Mines","Play simon says":"Echo","Play breakout":"Bricks"}.items():
            self.assertEqual(extras.request(said),("game",(name,)))


class SpokenTests(unittest.TestCase):
    def test_names(self):
        for said, kind in {"let's play hangman":wordgames.Hangman,"riddles":wordgames.Riddles,"tell me a riddle":wordgames.Riddles,"math quiz":wordgames.Sums,"quiz me on capitals":wordgames.Capitals,"true or false":wordgames.TrueFalse,
                           "play a spelling bee":wordgames.Bee,"word chain":wordgames.Chain,"quiz me":voicegames.Quiz,"guess the number":voicegames.Guess}.items():
            with self.subTest(said):
                self.assertIsInstance(voicegames.request(said),kind)
        for said in ("what's the capital of france","is that true or false","spell necessary","i like math","the last letter"):
            self.assertIsNone(voicegames.request(said))

    def test_rounds_can_be_won(self):
        for kind in (wordgames.Capitals,wordgames.Sums,wordgames.Riddles,wordgames.Bee,wordgames.TrueFalse):
            game, more = kind(), True
            self.assertIn(str(game.length),game.start())
            while more:
                question, right, pattern = game.left[0]
                said = ("true" if pattern else "false") if kind is wordgames.TrueFalse else right.lower()
                self.assertTrue(game.fits(said),(question,said))
                text, more = game.answer(said)
            self.assertEqual(game.score,game.length,kind.__name__)
            self.assertIn("out of",text)

    def test_wrong_answers_and_giving_up(self):
        game = wordgames.Sums()
        right = game.left[0][1]
        self.assertIn(right,game.answer("999")[0])
        self.assertIn("It's",game.answer("no idea")[0])
        self.assertEqual(game.score,0)
        self.assertEqual(wordgames.Sums._number("it's forty two"),42)
        self.assertEqual(wordgames.Sums._number("um 17"),17)

    def test_letters(self):
        for said, word in {"n e c e s s a r y":"necessary","n-e-c-e-s-s-a-r-y":"necessary","november echo charlie":"nec","b as in bravo":"b","bee ee ee":"beeee","double s":"ss"}.items():
            self.assertEqual(wordgames.letters(said),word)

    def test_hangman(self):
        game = wordgames.Hangman("rocket")
        self.assertIn("6 letters",game.start())
        self.assertEqual(game.answer("is there an r")[0],"Yes. R, blank, blank, blank, blank, blank.")
        self.assertIn("already",game.answer("r")[0])
        self.assertIn("No Z. 6 lives left",game.answer("zulu")[0])
        self.assertTrue(game.fits("is it pocket"))
        self.assertFalse(game.fits("what time is it"))
        self.assertIn("5 lives",game.answer("is it pocket")[0])
        self.assertFalse(game.answer("is it rocket")[1])
        game = wordgames.Hangman("rocket")
        for letter in "zyxwv":
            game.answer(letter)
        self.assertTrue(game.answer("u")[1])
        self.assertFalse(game.answer("q")[1])

    def test_chain(self):
        game = wordgames.Chain()
        game.last, game.used = "tiger", {"tiger"}
        self.assertIn("I need a word with R",game.answer("banana")[0])
        said, more = game.answer("rabbit")
        self.assertTrue(more)
        self.assertRegex(said,r"^T\w+\. Now one with [A-Z]\.$")
        self.assertIn("I win",game.answer("i give up")[0])
        self.assertTrue(all(w[0]==letter for letter,words in wordgames.CHAIN.items() for w in words))

    def test_questions_are_well_made(self):
        for question, right, pattern in voicegames.QUESTIONS+wordgames.RIDDLES:
            self.assertTrue(re.search(rf"\b(?:{pattern})\b",right,re.I) or right=="A U" or re.search(r"\d",pattern),question)
        self.assertGreater(len(voicegames.QUESTIONS),55)


if __name__=="__main__":
    unittest.main()