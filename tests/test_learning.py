import test_isolated  # noqa: F401 (first, so nothing real is touched)
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import commands
import learning
from dialogue import Dialogue
from streaming import Reply


class Response(list):
    def __init__(self, kind, topic, actions, answer):
        raw = json.dumps({"kind":kind,"topic":topic,"actions":actions,"affect":"warm","answer":answer})
        packets = [{"message":{"content":raw[i:i+7]}} for i in range(0,len(raw),7)]+[{"done":True}]
        super().__init__(json.dumps(p).encode() for p in packets)


def reply(question, *answer, notes="", online=True):
    r = Reply(question,[],"\n","auto",notes=notes,online=online)
    r.read(Response(*answer))
    return r, [r.queue.get()[0] for _ in range(r.queue.qsize())]


class LearningTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for p in (patch.object(learning,"BASE",self.folder), patch.dict(commands.SHORTCUTS,{"open steam":Path("s.lnk"),"open uninstall steam":Path("u.lnk")},clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.d = Dialogue()

    def test_teach_confirm_and_use(self):
        kind, (said,steps) = self.d.accept("When I say movie time, open YouTube and set volume to 30.")
        self.assertEqual((kind,len(steps)),("routine",2))
        self.assertIn("Got it",said)
        self.assertEqual(Dialogue().accept("Movie time.")[0],"routine")

    def test_wrong_lesson_is_forgotten(self):
        self.d.accept("When I say movie time, open YouTube")
        self.assertIn("forgotten",self.d.accept("that's wrong")[1])
        self.assertEqual(learning.load()["commands"],{})

    def test_risky_lesson_is_saved_only_after_yes(self):
        for answer, count in (("no",0),("yes",1)):
            self.assertEqual(self.d.accept("When I say command box, press windows R")[0],"say")
            self.assertEqual(learning.load()["commands"],{})
            self.d.accept(answer)
            self.assertEqual(len(learning.load()["commands"]),count)

    def test_built_in_and_control_phrases_cannot_be_replaced(self):
        for phrase in ("confirm","stop","mute","open calculator","lock computer"):
            self.assertTrue(learning.problem(phrase),phrase)

    def test_steps_may_contain_and(self):
        self.assertEqual(learning.split_steps("add task buy milk and eggs")[0],["add task buy milk and eggs"])

    def test_risky_steps_ask_every_time(self):
        learning.teach("command box",["press windows R"])
        self.assertEqual(self.d.accept("command box")[0],"say")
        self.assertFalse(learning.risky(["close window"]))
        self.assertFalse(learning.risky(["press control shift d"]))

    def test_apps_open_at_once_but_uninstallers_ask(self):
        self.assertEqual(self.d.accept("open steam"),("auto",["open steam"]))
        self.assertEqual(self.d.accept("open uninstall steam")[0],"say")
        self.assertEqual(self.d.accept("yes"),("run",["open uninstall steam"]))

    def test_new_website_asks_once(self):
        self.assertEqual(self.d.accept("go to example.org")[0],"say")
        self.assertEqual(self.d.accept("yes"),("routine",("",["go to example.org"])))
        self.assertEqual(self.d.accept("go to example.org")[0],"routine")

    def test_correction_teaches_without_trusting(self):
        self.d.last = ("open steem",learning.date.today() and __import__("time").monotonic())
        self.assertEqual(self.d.accept("No, I meant open steam")[0],"routine")
        self.assertIn("open steem",learning.load()["commands"])
        self.assertEqual(learning.load()["apps"],[])

    def test_question_ends_a_lesson(self):
        self.d.start_lesson("turn on dark mode")
        self.assertEqual(self.d.accept("who was Einstein?"),("ask","who was Einstein?"))
        self.assertIsNone(self.d.teaching)

    def test_secrets_are_refused(self):
        for text in ("remember that my password is hunter","remember that my card is 4111 1111","remember my pin is 9921"):
            self.assertIn("won't store",self.d.accept(text)[1])
        self.assertIsNone(learning.notice("my name is 123456"))
        self.assertEqual(learning.load()["facts"],[])

    def test_facts_replace_and_forget(self):
        self.d.accept("remember that my favourite color is red")
        self.d.accept("remember that my favourite color is blue")
        self.assertEqual(learning.load()["facts"],["my favourite color is blue"])
        self.assertEqual(self.d.accept("forget about my favourite color")[1],"Forgotten.")
        self.assertEqual(learning.load()["facts"],[])

    def test_plain_forget_never_pretends(self):
        learning.teach("movie time",["open youtube"])
        self.assertEqual(self.d.accept("Forget movie time")[1],"Forgotten.")
        self.assertIn("don't have",self.d.accept("Forget movie time")[1])
        self.assertIn("cleared",self.d.accept("Forget our conversation")[1])

    def test_forget_everything_needs_confirmation(self):
        learning.add_fact("my dog is Rex")
        self.d.accept("forget everything")
        self.assertTrue(learning.load()["facts"])
        self.d.accept("confirm")
        self.assertFalse(learning.load()["facts"])

    def test_damaged_file_does_not_crash(self):
        (self.folder/"learned.json").write_text("{broken",encoding="utf-8")
        self.assertEqual(learning.load()["facts"],[])

    def test_unsupported_request_offers_a_lesson(self):
        r, said = reply("Turn on dark mode","command","",["open settings","click"],"")
        self.assertEqual((said,r.actions,r.unknown),([],[],True))
        r.finish(self.d,False)
        self.assertTrue(self.d.lesson_open())

    def test_real_command_still_runs(self):
        self.assertEqual(reply("Could you get Chrome going","command","",["open chrome"],"")[0].actions,["open chrome"])

    def test_fact_is_looked_up_unless_private_or_offline(self):
        self.assertEqual(reply("How tall is Everest?","fact","Everest",[],"Guess.")[0].topic,"Everest")
        self.assertIsNone(reply("When is my dentist appointment?","fact","dentist",[],"Hm.")[0].topic)
        self.assertIsNone(reply("How tall is Everest?","fact","Everest",[],"Guess.",online=False)[0].topic)
        self.assertIsNone(reply("Who is Project Falcon?","fact","Project Falcon",[],"Hm.",notes="work.md: Project Falcon notes")[0].topic)

    def test_lookup_is_saved_and_reused(self):
        search = {"pages":[{"title":"Everest","description":"mountain"}]}
        page = {"query":{"pages":{"1":{"title":"Everest","extract":"Everest is a mountain. "*5+"It is 8849 metres tall and cold."}}}}
        with patch.object(learning,"_wiki",side_effect=[search,page]) as wiki:
            self.assertIn("8849",learning.look_up("Everest","How tall is Everest?"))
            self.assertIn("8849",learning.look_up("Everest","How tall is Everest?"))
        self.assertEqual(wiki.call_count,2)
        self.assertTrue((self.folder/"Library"/"Learned-Everest.md").is_file())
        learning.forget_everything()
        self.assertFalse((self.folder/"Library"/"Learned-Everest.md").exists())

    def test_brief_server_errors_are_retried(self):
        error = learning.HTTPError("u",500,"x",{},None)
        good = unittest.mock.MagicMock()
        good.__enter__.return_value.read.return_value = b"{}"
        with patch.object(learning,"urlopen",side_effect=[error,good]), patch.object(learning.time,"sleep"):
            self.assertEqual(learning._wiki("x"),{})
        with patch.object(learning,"urlopen",side_effect=error), patch.object(learning.time,"sleep"):
            self.assertRaises(learning.Unreachable,learning.look_up,"Everest","How tall is Everest?")

    def test_prices_skip_the_encyclopedia(self):
        with patch.object(learning,"look_up",side_effect=AssertionError), patch("skills.news",return_value="Phone costs 900"):
            self.assertIn("900",learning.research("iPhone","What is the price of the latest iPhone?"))

    def test_rate_limit_is_respected(self):
        busy = learning.HTTPError("u",429,"x",{"Retry-After":"60"},None)
        with patch.object(learning,"urlopen",side_effect=busy) as web, patch.object(learning.time,"sleep") as sleep:
            self.assertRaises(learning.HTTPError,learning._wiki,"x")
        self.assertEqual((web.call_count,sleep.call_count),(1,0))

    def test_muting_a_microphone_is_not_muting_the_speakers(self):
        self.assertFalse(learning.grounded("mute my microphone in teams",["mute"]))
        self.assertTrue(learning.grounded("mute the sound",["mute"]))

    def test_year_in_the_question_decides(self):
        titles = ["2025 Formula One World Championship","Formula One","2026 Formula One World Championship"]
        self.assertEqual(learning.best_title("2026 Formula 1 championship",titles),titles[2])
        self.assertNotIn("2025",learning.best_title("Formula 1 championship",titles))
        with patch.object(learning,"look_up",return_value="x") as look, patch("skills.news",return_value=""):
            learning.research("Formula 1 championship","Who won the 2026 Formula 1 championship?")
            self.assertEqual(look.call_args.args[0],"2026 Formula 1 championship")
            learning.research("who wrote the novel Piranesi?","who wrote the novel Piranesi?")
            self.assertEqual(look.call_args.args[0],"novel Piranesi")

    def test_unrelated_article_is_not_used(self):
        self.assertIsNone(learning.best_title("liter",["Coffee cup"]))

    def test_forget_all_leaves_own_notes(self):
        (self.folder/"Library").mkdir()
        (self.folder/"Library"/"mine.md").write_text("keep",encoding="utf-8")
        learning.change(lambda d: d["topics"].update(x="mine.md",y="../outside.md"))
        learning.forget_everything()
        self.assertTrue((self.folder/"Library"/"mine.md").exists())

    def test_article_answers_cannot_act(self):
        self.assertEqual(commands.chat_payload("q",[],"c",streaming=True,article=True)["format"]["properties"]["actions"]["maxItems"],0)


if __name__ == "__main__":
    unittest.main()
