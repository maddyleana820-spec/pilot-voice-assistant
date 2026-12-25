"""Learning from what was misheard, and reading aloud for practice."""
import test_isolated  # noqa: F401  Keeps tests away from the real settings.
import queue
import unittest
import wave
from unittest.mock import patch

import numpy as np

import fixes
import hearing
import learning
import practice
from dialogue import Dialogue
from live import Live


class FixTests(unittest.TestCase):
    def setUp(self):
        fixes.forget()
        fixes._before.clear()
        self.addCleanup(fixes.forget)

    def test_a_correction_is_used_from_then_on(self):
        self.assertTrue(fixes.learn("Open disco.","Open Discord"))
        self.assertEqual(fixes.apply("Pilot, open disco."),"Pilot, Open Discord")
        self.assertEqual(fixes.apply("Close disco please"),"Close Discord please")
        self.assertIn("Discord",fixes.names())

    def test_the_word_stays_a_real_word_elsewhere(self):
        fixes.learn("Open disco","Open Discord")
        for text in ("I went to a disco last night","I love disco music","Hello"):
            self.assertEqual(fixes.apply(text),text)

    def test_numbers_and_opposites_never_become_a_rule(self):
        for heard, meant in (("Set a timer for 50 minutes","Set a timer for 15 minutes"),("Turn it up","Turn it down"),("Close Spotify","Open Spotify"),
                             ("Yes","No"),("I do want that","I don't want that"),("wake me at seven","wake me at eleven")):
            self.assertFalse(fixes.learn(heard,meant),heard)
        self.assertEqual(fixes.known(),[])

    def test_what_was_heard_exists_too(self):
        self.assertFalse(fixes.learn("Open calculator","Open calendar"))
        self.assertFalse(fixes.learn("Switch to calculator please","Switch to calendar please"))
        self.assertEqual(fixes.apply("Open calculator"),"Open calculator")

    def test_something_else_entirely_is_not_a_correction(self):
        self.assertFalse(fixes.learn("Open Discord","What's the weather in Rome"))
        self.assertFalse(fixes.learn("Open Discord","open discord."))
        self.assertFalse(fixes.learn("my password is hunter too","my password is hunter two"))

    def test_a_wrong_fix_can_be_replaced(self):
        fixes.learn("Open disco","Open Discovery")
        heard = fixes.apply("Open disco")
        self.assertEqual(heard,"Open Discovery")
        self.assertTrue(fixes.learn(heard,"Open Discord"))
        self.assertEqual(fixes.known(),[["Open disco","Open Discord"]])

    def test_a_complaint_is_not_the_sentence_to_correct(self):
        self.assertEqual(fixes.request("That’s not what I said."),"")
        self.assertEqual(fixes.request("Open disco."),"Open disco.")

    def test_a_damaged_file_is_ignored(self):
        for text in ("{","[1,2]",'{"a":1}','[["a",1]]'):
            (learning.BASE/"fixes.json").write_text(text,encoding="utf-8")
            self.assertEqual(fixes.apply("Open disco"),"Open disco")

    def test_a_yes_or_no_is_never_changed(self):
        fixes.learn("Nose","Noses are red")
        fixes._save([["Go","Confirm"]])
        one = Live()
        one.read = lambda sound: "Go"
        self.assertEqual(one.hear(np.zeros(10)),"Confirm")
        one.dialogue.pending = ["shut down computer"]
        self.assertEqual(one.hear(np.zeros(10)),"Go")


class ComplaintTests(unittest.TestCase):
    def setUp(self):
        fixes.forget()
        fixes._before.clear()
        self.addCleanup(fixes.forget)
        self.d = Dialogue()

    def test_say_it_again(self):
        self.d.accept("Open disco")
        for complaint in ("That's not what I said.",):
            kind, answer = self.d.accept(complaint)
            self.assertEqual(kind,"say")
            self.assertIn("once more",answer)
        self.d.accept("Open Discord")
        self.assertEqual(fixes.known(),[["Open disco","Open Discord"]])

    def test_misheard_again_asks_for_typing(self):
        self.d.accept("Open disco")
        self.d.accept("You misheard me")
        kind, answer = self.d.accept("Open disco")
        self.assertEqual(kind,"say")
        self.assertIn("type it",answer)
        self.d.accept("Open Discord")  # Typed.
        self.assertEqual(fixes.known(),[["Open disco","Open Discord"]])

    def test_in_one_sentence(self):
        self.d.accept("Open disco")
        self.d.accept("No, I said open Discord")
        self.assertEqual(fixes.known(),[["Open disco","open Discord"]])

    def test_an_unrelated_request_teaches_nothing(self):
        self.d.accept("Open disco")
        self.d.accept("That's not what I said")
        self.d.accept("What's the weather in Rome tomorrow")
        self.assertEqual(fixes.known(),[])

    def test_forget_everything(self):
        fixes.learn("Open disco","Open Discord")
        self.d.accept("Forget everything")
        self.d.accept("Yes")
        self.assertEqual(fixes.known(),[])


class PracticeTests(unittest.TestCase):
    def setUp(self):
        practice.forget()
        fixes.forget()
        self.addCleanup(practice.forget)
        self.addCleanup(fixes.forget)
        self.sound = np.ones(1600,dtype="float32")*.1

    def test_sentences(self):
        self.assertEqual((len(practice.SENTENCES),len(set(practice.SENTENCES))),(50,50))

    def test_mistakes(self):
        self.assertEqual(practice.mistakes("Remind me at 5 PM to call Emma.","Remind me at 5pm to call Emma"),0)
        self.assertEqual(practice.mistakes("Search YouTube for cooking videos.","Search You Tube for cooking videos"),0)
        self.assertEqual(practice.mistakes("Switch to Discord.","Switch to disco."),1)

    def test_a_round(self):
        one = practice.Practice()
        first = one.sentence
        one.take(self.sound,"")
        self.assertEqual(one.sentence,first)
        one.take(self.sound,first)
        self.assertNotEqual(one.sentence,first)
        with wave.open(str(practice.folder()/"01.wav")) as file:
            self.assertEqual((file.getframerate(),file.getnframes()),(16000,1600))
        self.assertIn("1 of 50",practice.summary())
        self.assertNotIn(first,practice.Practice().todo)  # Goes on where it stopped.

    def test_a_bad_reading_is_repeated_once_and_then_kept(self):
        one = practice.Practice()
        one.take(self.sound,"Something completely different here")
        self.assertEqual(practice.results(),{})
        one.take(self.sound,"Something completely different here")
        self.assertEqual(len(practice.results()),1)
        self.assertEqual(fixes.known(),[])  # Far too different for a rule.

    def test_the_untouched_sound_is_kept(self):
        sound = hearing.pair(np.zeros(160),np.ones(160)*.5)
        practice.Practice.save(practice.SENTENCES[0],sound,"x")
        with wave.open(str(practice.folder()/"01.wav")) as file:
            self.assertGreater(max(np.frombuffer(file.readframes(160),"<i2")),16000)

    def test_nothing_read_aloud_is_a_request(self):
        one = Live()
        one.practise(True)
        one.read = lambda sound: "Lock the computer."
        with patch.object(one.dialogue,"accept") as accept:
            one.practice.todo = ["Lock the computer."]
            one.rehearse(self.sound)
            accept.assert_not_called()
        self.assertEqual(one.practice.sentence,"")
        one.practise(False)
        one.rehearse(self.sound)  # Too late, so it is dropped.

    def test_pauses_while_reading_do_not_cut_the_sentence(self):
        one = Live()
        one.practise(True)
        loud, still = np.full(480,.1,dtype="float32"), np.zeros(480,dtype="float32")
        said = iter([loud]*40+[still]*30+[loud]*20+[still]*60)
        class Feed:
            def empty(self): return True
            def get(self, timeout):
                try:
                    return next(said)
                except StopIteration:
                    one.stop.set()
                    raise queue.Empty from None
        one.frames = Feed()
        one.voiced = lambda frame: bool(frame.any())
        with patch("live.due",return_value=None):
            sound = one.listen()
        self.assertGreater(len(sound),480*88)
        self.assertIsNone(sound.early)


if __name__ == "__main__":
    unittest.main()