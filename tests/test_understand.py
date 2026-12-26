"""Loose wording, corrections, plans for later, notes, songs and Pilot's own voice."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
from contextlib import closing
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
import everyday
import extras
import learning
import organizer
import prefs
import understand
from dialogue import Dialogue
from live import REDO, Live
from streaming import CLAIM, UNDONE, Reply


def answers(*steps):
    """A stand-in for the language model."""
    conn = MagicMock()
    conn.getresponse.return_value.__enter__.return_value = MagicMock(status=200,read=lambda n:json.dumps({"message":{"content":json.dumps({"do":list(steps)})}}).encode())
    return lambda:conn


class Base:
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for target, value in (("prefs.FILE",self.folder/"settings.json"),("prefs._values",None),("learning.BASE",self.folder),("organizer.BASE",self.folder),("organizer.DATABASE",self.folder/"tasks.sqlite3"),("youtube._when",0.)):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)

    def rows(self):
        with closing(everyday.db()) as con:
            return con.execute("SELECT kind,label FROM timers ORDER BY id").fetchall()


class UnderstandTests(Base,unittest.TestCase):
    def test_suggestions_become_steps(self):
        self.assertEqual(understand.steps("it's way too loud","",answers("volume down")),["volume down"])
        self.assertEqual(understand.steps("get rid of chrome and put on some queen","",answers("close chrome","play Queen")),["close chrome","play Queen"])
        self.assertEqual(understand.steps("I like loud music","",answers()),[])

    def test_model_cannot_add_what_was_not_said(self):
        for said, wrong in (("remind me about the dentist tomorrow at nine","remind me tomorrow at 9 AM to call Emma"),("put on something nice","play Believer by Imagine Dragons"),
                            ("we're out of milk","add milk and beer to my shopping list"),("my computer is slow","close chrome"),("I'm tired","shut down computer"),("I like my alarm","cancel the alarm"),
                            ("when it is ten stop the pc","at 10 PM turn off the screen"),("show me something","press alt f4"),("open it","open evil.example.com"),("I like my list","clear my shopping list")):
            self.assertEqual(understand.steps(said,"",answers(wrong)),[],said)

    def test_half_a_request_is_not_done(self):
        self.assertEqual(understand.steps("turn it down and email Tom","",answers("volume down","paint the fence")),[])

    def test_plain_questions_skip_the_step(self):
        for text in ("why is milk white","tell me a joke","who is the president of France","hello"):
            self.assertFalse(understand.worth_asking(text),text)
        self.assertTrue(understand.worth_asking("tomorrow",'"set an alarm", asked: For what time?'))

    def test_bad_answers_are_ignored(self):
        self.assertEqual(understand.steps("it's too loud","",answers(5,None)),[])
        broken = MagicMock()
        broken.request.side_effect = OSError
        self.assertEqual(understand.steps("it's too loud","",lambda:broken),[])

    def test_risky_steps_still_ask(self):
        reply = Reply("shut the laptop down please","","\n","auto",notes="")
        reply.steps = ["shut down computer"]
        d = Dialogue()
        self.assertEqual(reply.finish(d,False)[0],"say")
        self.assertTrue(d.pending)
        self.assertIsNone(reply.finish(Dialogue(),True))

    def test_false_claims_are_not_spoken(self):
        for text in ("I've added milk to your shopping list.","I'll set a timer for five minutes.","Got it, I'll turn it down.","When 15 minutes have passed, I'll remind you right away.","Your timer is set."):
            self.assertTrue(CLAIM.fullmatch(text),text)
        for text in ("I'd pick the trivia.","Set a timer yourself.","I can tell you about whales.","Milk looks white because it scatters light."):
            self.assertFalse(CLAIM.fullmatch(text),text)
        reply = Reply("add milk","","\n","auto",notes="")
        reply.emit("warm","I've added milk to your list.",True)
        self.assertEqual(reply.queue.get_nowait()[0],UNDONE)

    def test_missing_details_are_asked_for(self):
        d = Dialogue()
        self.assertEqual(d.accept("remind me about the dentist"),("say","When should I remind you?"))
        self.assertEqual(d.recent[-1][1],"remind me about the dentist")
        self.assertEqual(d.accept("wake me tomorrow at half six please buddy")[0],"ask")

    def test_two_requests_in_one_sentence(self):
        self.assertEqual(Dialogue().accept("close chrome and play some queen"),("routine",("",["close chrome","play some queen"])))
        self.assertEqual(learning.split_steps("play believer and set volume to 40")[0],["play believer","set volume to 40"])

    def test_do_that_again(self):
        d = Dialogue()
        first = d.accept("play some queen")
        self.assertEqual(d.accept("do that again"),first)
        self.assertEqual(d.accept("do it")[0],"ask")

    def test_quiet(self):
        d = Dialogue(wake=True)
        d.accept("Pilot, hello")
        self.assertEqual(d.accept("shut up")[0],"ignore")
        self.assertFalse(d.awake())


class LaterTests(Base,unittest.TestCase):
    def test_times(self):
        self.assertEqual(everyday.later("in 30 minutes pause the music")[:3],("pause the music",1800,""))
        self.assertEqual(everyday.later("pause the music in half an hour")[:2],("pause the music",1800))
        self.assertEqual(everyday.later("every weekday at 8 am brief me"),("brief me",0,"01234",8,0))
        self.assertEqual(everyday.later("when it's 10 pm turn off the screen")[0],"turn off the screen")
        for text in ("remind me in 5 minutes to eat","set a timer for 5 minutes","what's the weather at 5","pause the music"):
            self.assertIsNone(everyday.later(text),text)

    def test_only_known_things_are_planned(self):
        self.assertEqual(learning.resolve("pause the music in 5 minutes")[0],"plan")
        self.assertIsNone(learning.resolve("in 5 minutes fly to the moon"))

    def test_risky_plan_asks_when_planned(self):
        d = Dialogue()
        kind, said = d.accept("in an hour shut down the computer")
        self.assertEqual(kind,"say")
        self.assertIn("Should I go ahead",said)
        self.assertEqual(d.accept("yes"),("routine",("",["in an hour shut down the computer"])))
        self.assertEqual(Dialogue().accept("in an hour pause the music")[0],"routine")

    def test_plan_fires_once_and_can_be_cancelled(self):
        self.assertIn("in 1 second",everyday.plan(("pause the music",1,"",0,0)))
        with patch("everyday.time.time",return_value=time.time()+2):
            self.assertIsNone(everyday.due(only_rings=True))
            item = everyday.due()
            self.assertEqual((item.kind,item.label),("action","pause the music"))
            self.assertIsNone(everyday.due())
        everyday.plan(("pause the music",600,"",0,0))
        self.assertIn("Plan to pause the music",everyday.list_schedule())
        self.assertIn("Cancelled the plan",everyday.cancel_schedule("action"))
        self.assertEqual(self.rows(),[])

    def test_plan_missed_while_closed_is_not_run(self):
        everyday.plan(("shut down the computer",1,"",0,0),True)
        with patch("everyday.time.time",return_value=time.time()+5000):
            item = everyday.due_plan()
        self.assertEqual(item.kind,"missed")
        self.assertIn("wasn't running",item.sentence)

    def test_plan_that_became_risky_asks(self):
        live = Live()
        live.carry_out(everyday.Due("action","shut down the computer","",False))
        self.assertEqual(live.typed.get_nowait(),"shut down the computer")
        live.carry_out(everyday.Due("confirmed","shut down the computer","",False))
        self.assertEqual(live.typed.get_nowait(),["shut down the computer"])

    def test_correction_replaces_the_timer(self):
        live = Live()
        for text, seconds in (("set a timer for 10 minutes",600),("make it 15",900)):
            before = everyday.snapshot()
            everyday.schedule("timer","",seconds)
            live.note(text,"Timer set.",before,True)
        self.assertEqual(len(self.rows()),1)
        self.assertIn("15 minutes",everyday.list_schedule("timer"))
        before = everyday.snapshot()
        everyday.schedule("timer","pasta",300)
        live.note("also set a pasta timer for 5 minutes","Timer set.",before,True)
        self.assertEqual(len(self.rows()),2)
        before = everyday.snapshot()
        live.note("actually play queen","Here.",before,True)
        self.assertEqual(len(self.rows()),2)

    def test_what_counts_as_a_correction(self):
        for text in ("make it 15","actually make that half an hour","no, tomorrow","twenty minutes","I meant 7 PM"):
            self.assertTrue(REDO.search(text),text)
        for text in ("and another one for 5 minutes","set an alarm for 7","actually also one for 5 minutes"):
            self.assertFalse(REDO.search(text),text)


class ExtrasTests(Base,unittest.TestCase):
    def test_songs(self):
        self.assertEqual(extras.play("play Believer by Imagine Dragons"),("play",("Believer by Imagine Dragons","youtube")))
        self.assertEqual(extras.play("play lofi beats on spotify"),("play",("lofi beats","spotify")))
        for text in ("play","play music","play some music","play it again","play a game","play chess with me","put on airplane mode","I play guitar"):
            self.assertIsNone(extras.play(text),text)
        with patch("os.startfile",create=True) as opened, patch("youtube.look",return_value=[]), patch("youtube.window",return_value=None):
            extras.run(("play",("AC/DC & friends","youtube")))
        self.assertTrue(opened.call_args[0][0].startswith("https://www.youtube.com/results?search_query=AC%2FDC+%26"))

    def test_notes(self):
        self.assertIn("no notes",extras.run(("notes_read",("",))))
        organizer.save_note("the code is on the fridge")
        organizer.save_note("buy paint")
        self.assertIn("2 notes",extras.run(("notes_read",("",))))
        self.assertIn("fridge",extras.run(extras.request("read my notes about code")))
        self.assertIn("buy paint",extras.run(extras.request("delete my last note")))
        self.assertIn("1 note.",extras.run(("notes_read",("",))))
        self.assertEqual(len(list((self.folder/"Library").glob("*.deleted"))),1)

    def test_own_voice(self):
        extras.run(extras.request("speak slower"))
        self.assertEqual(prefs.get("speed"),90)
        extras.run(extras.request("your volume to 60"))
        self.assertEqual(prefs.get("volume"),60)
        for _ in range(9):
            said = extras.run(extras.request("speak faster"))
        self.assertIn("as far",said)
        self.assertEqual(prefs.get("speed"),prefs.LIMITS["speed"][1])

    def test_switches_reach_the_robot(self):
        extras.run(extras.request("turn off subtitles"))
        extras.run(extras.request("only respond to your name"))
        self.assertEqual([extras.SWITCHES.get_nowait(),extras.SWITCHES.get_nowait()],[("subtitles",False),("wake",True)])


if __name__ == "__main__":
    unittest.main()
