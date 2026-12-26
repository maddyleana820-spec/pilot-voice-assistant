"""Chess, Solitaire, twenty questions, and what is said to a music player."""
import random
import threading
import time
import unittest
from unittest.mock import patch

import test_isolated  # noqa: F401

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import extras
import guessing
import player
import voicegames
from dialogue import Dialogue
from chessrules import MATE, Position, search, spoken
from chessrules import square as square_name
import chesstalk
from tabletop import HOMES, WASTE, Chess, Solitaire

app = QApplication.instance() or QApplication([])


def square(name):
    return (8-int(name[1]))*8+"abcdefgh".index(name[0])


def placed(pieces, white=True, rights="", ep=-1):
    board = ["."]*64
    for piece, where in pieces.items():
        for name in where.split():
            board[square(name)] = piece
    return Position(board,white,rights,ep)


def count(position, depth):
    moves = position.moves()
    return len(moves) if depth==1 else sum(count(after,depth-1) for _,after in moves)


class ChessTests(unittest.TestCase):
    def test_rules(self):
        # How many games are possible is known exactly.
        self.assertEqual([count(Position(),d) for d in (1,2,3)],[20,400,8902])
        tricky = Position("r...k..rp.ppqpb.bn..pnp....PN....p..P.....N..Q.pPPPBBPPPR...K..R")
        self.assertEqual([count(tricky,d) for d in (1,2)],[48,2039])

    def test_castling_en_passant_and_promotion(self):
        castle = placed({"K":"e1","R":"a1 h1","k":"e8"},rights="KQ")
        self.assertEqual({m[1] for m,_ in castle.moves() if m[0]==square("e1")}&{square("c1"),square("g1")},{square("c1"),square("g1")})
        moved = castle.after((square("e1"),square("g1"),""))
        self.assertEqual((moved.board[square("f1")],moved.board[square("h1")],moved.rights),("R",".",""))
        guarded = placed({"K":"e1","R":"h1","k":"e8","r":"f8"},rights="K")
        self.assertNotIn(square("g1"),{m[1] for m,_ in guarded.moves() if m[0]==square("e1")})
        passing = placed({"K":"e1","P":"e5","p":"d5","k":"e8"},ep=square("d6"))
        self.assertEqual(passing.after((square("e5"),square("d6"),"")).board[square("d5")],".")
        game = Chess()
        game.now = placed({"K":"e1","P":"b7","k":"h5"})
        game.allowed = game.now.moves()
        game.choose(square("b7"))
        game.choose(square("b8"))
        self.assertEqual(game.now.board[square("b8")],"Q")

    def test_pilot_answers_takes_back_and_mates(self):
        random.seed(1)
        game = Chess()
        game.click(4.5*60,6.5*60)
        game.click(4.5*60,4.5*60)
        self.assertFalse(game.now.white)
        while not game.now.white:
            game.step()
        self.assertEqual(len(game.before),2)
        game.key(Qt.Key_Backspace)
        self.assertEqual("".join(game.now.board),"".join(Position().board))
        self.assertGreaterEqual(search(placed({"K":"g1","R":"a1","k":"g8","p":"f7 g7 h7"}),2),MATE)
        game.now = placed({"K":"g1","P":"f2 g2 h2","k":"g8","r":"a8"},white=True)
        game.allowed = game.now.moves()
        game.play((square("h2"),square("h3"),""))
        for _ in range(60):
            game.step()
        self.assertFalse(game.over)  # The king can escape now.
        self.assertTrue(game.now.white)

    def test_the_end(self):
        game = Chess()
        for a, b in (("f2","f3"),("e7","e5"),("g2","g4"),("d8","h4")):
            game.play((square(a),square(b),""))
        self.assertEqual(game.over,"Checkmate. Pilot wins!")
        game = Chess()
        game.now = placed({"K":"f6","Q":"g5","k":"h8"})
        game.play((square("g5"),square("g6"),""))
        self.assertIn("Stalemate",game.over)


class SpokenChessTests(unittest.TestCase):
    def setUp(self):
        self.game = chesstalk.GAME = Chess()
        self.addCleanup(setattr,chesstalk,"GAME",None)

    def say(self, text):
        """What Pilot answers, with the window's timer running in another thread."""
        dialogue = Dialogue()
        dialogue.wake = False
        kind, what = dialogue.accept(text)
        self.assertEqual((kind,what[0]),("extra","chess"),text)
        stop = threading.Event()
        def window():
            while not stop.is_set():
                self.game.step()
                time.sleep(.001)
        timer = threading.Thread(target=window)
        timer.start()
        try:
            return extras.run(what)
        finally:
            stop.set()
            timer.join()

    def test_moves(self):
        for said, wanted in {"e2 to e4":"e2e4","E four":"e2e4","pawn to d4":"d2d4","night to f3":"g1f3","knight f 3":"g1f3","Knight to see three.":"b1c3"}.items():
            found = chesstalk.find(self.game.now,said.lower().strip("."))
            self.assertEqual(["".join(map(square_name,m[:2])) for m in found],[wanted],said)
        self.assertEqual(chesstalk.find(self.game.now,"queen to d5"),[])
        for said in ("open spotify","what time is it","tell me about knights","play some music","a cup of tea"):
            self.assertIsNone(chesstalk.find(self.game.now,said),said)
        both = placed({"K":"e1","R":"a1 h1","N":"b1 f3","k":"e8"},rights="KQ")
        self.assertEqual(len(chesstalk.find(both,"knight to d2")),2)
        self.assertEqual(len(chesstalk.find(both,"knight f to d2")),1)
        self.assertEqual([m[1] for m in chesstalk.find(both,"castle")],[square("g1")])  # The knight is in the way on the other side.

    def test_a_game_aloud(self):
        answer = self.say("Pilot, e2 to e4")
        self.assertRegex(answer,r"^(?:Pawn|Knight) to [a-h][1-8]\.$")
        self.assertEqual((self.game.now.board[square("e4")],self.game.now.white),("P",True))
        self.assertIn("isn't possible",self.say("king to e8"))
        self.assertIn("I'd play",self.say("give me a hint"))
        self.assertIn("I played",self.say("whose turn is it"))
        self.assertIn("gone",self.say("take that move back"))
        self.game.step()
        self.assertEqual(self.game.now.board[square("e4")],".")

    def test_words_for_moves(self):
        ready = placed({"K":"e1","P":"b7","k":"e8","r":"a8"})
        move = (square("b7"),square("a8"),"q")
        self.assertEqual(spoken(ready,move,ready.after(move)),"pawn takes a8 and becomes a queen, check")

    def test_only_while_the_board_is_open(self):
        chesstalk.GAME = None
        self.assertIsNone(chesstalk.request("e2 to e4"))
        self.assertIn("play chess",chesstalk.do_chess("hint"))


class SolitaireTests(unittest.TestCase):
    def test_all_cards_and_moves(self):
        random.seed(3)
        game = Solitaire()
        self.assertEqual(len({*game.stock,*(c for p in game.piles for c in p)}),52)
        game.piles, game.hidden = [[(13,0)],[(5,1),(12,2)],[],[(3,0)],[],[],[]], [0,1,0,0,0,0,0]
        game.choose(1,1)
        game.choose(0,0)
        self.assertEqual((game.piles[0],game.hidden[1]),([(13,0),(12,2)],0))  # The card below is open now.
        game.choose(0,0)
        game.choose(2,0)
        self.assertEqual(game.piles[2],[(13,0),(12,2)])  # Only a king, with all that lies on it, goes to an empty place.
        game.choose(3,0)
        game.choose(4,0)
        self.assertEqual(game.piles[3],[(3,0)])
        game.waste = [(1,3)]
        self.assertTrue(game.up(WASTE))
        self.assertEqual(game.homes[0],[(1,3)])
        self.assertFalse(game.fits([(2,0)],HOMES))

    def test_the_stock_goes_round(self):
        game = Solitaire()
        order = list(game.stock)
        for _ in range(25):
            game.key(Qt.Key_Space)
        self.assertEqual((game.stock,game.waste),(order,[]))

    def test_open_cards_finish_by_themselves(self):
        game = Solitaire()
        game.stock, game.waste, game.hidden = [], [], [0]*7
        game.piles = [[(rank,suit) for rank in range(13,0,-1)] for suit in range(4)]+[[],[],[]]
        for _ in range(60):
            game.step()
        self.assertEqual((game.over,game.score),("You win!",1))


class TwentyTests(unittest.TestCase):
    def test_every_animal_is_found(self):
        for animal, facts in guessing.ANIMALS.items():
            random.seed(animal)
            game, on = guessing.Twenty(), True
            game.start()
            while on:
                yes = game.now[1]==animal if game.now[0]=="is it" else game.now in facts
                said, on = game.answer("yes it is" if yes else "nope")
            self.assertTrue(said.startswith("Got it"),animal)
        self.assertLessEqual(set().union(*guessing.ANIMALS.values()),set(guessing.ASK))

    def test_words(self):
        game = guessing.Twenty()
        game.start()
        self.assertTrue(game.fits("i'm not sure"))
        self.assertFalse(game.fits("open spotify"))
        self.assertIsNone(game.answer("what about lunch"))
        self.assertTrue(game.answer("not really")[1])
        self.assertIsInstance(voicegames.request("let's play twenty questions"),guessing.Twenty)


class PlayerTests(unittest.TestCase):
    def ask(self, text):
        dialogue = Dialogue()
        dialogue.wake = False
        with patch("windows.windows",return_value=[]):
            return dialogue.accept(text)

    def test_requests(self):
        for said, wanted in {"shuffle":("shuffle",),"turn on shuffle":("shuffle",),"turn off shuffle":("unshuffle",),"repeat this song":("repeat",),"put this song on repeat":("repeat",),"stop repeating":("unrepeat",),
                             "repeat the playlist":("repeat_all",),"start the song over":("restart",),"play that song again":("restart",),"skip forward 30 seconds":("jump",30),"go back ten seconds":("jump",-10),
                             "rewind":("jump",-15),"how much of this song is left":("left",)}.items():
            self.assertEqual(self.ask(said),("extra",("player",wanted)),said)
        for said in ("go back","repeat that","skip","next song","start over","how much is left"):
            self.assertNotEqual((self.ask(said)[1] or ("",))[0],"player",said)

    def test_answers(self):
        for info, action, wanted in (({"ok":True},("jump",30),"Forward 30 seconds."),({"ok":True},("jump",-90),"Back 1 minute and 30 seconds."),({"ok":False},("shuffle",),"This player doesn't let me shuffle."),
                                     ({},("repeat",),"Nothing seems to be playing."),({"at":60,"end":185},("left",),"2 minutes and 5 seconds left.")):
            with patch("player._control",return_value=info):
                self.assertEqual(player.do_player(*action),wanted)
        with self.assertRaises(ValueError):
            player._control("'; anything")

    def test_other_names_traffic_and_codes(self):
        self.assertEqual(self.ask("hey siri set a timer for five minutes")[1][1]["seconds"],300)
        self.assertEqual(self.ask("okay google, what's the weather")[1][0],"weather")
        self.assertEqual(self.ask("google best pizza near me"),("search","best pizza near me"))
        self.assertEqual(self.ask("how is traffic"),("extra",("traffic",())))
        self.assertEqual(self.ask("1 usd in inr")[1][1][:3],(1.0,"USD","INR"))
        self.assertEqual(extras.request("let's play chess"),("game",("Chess",)))


if __name__=="__main__":
    unittest.main()
