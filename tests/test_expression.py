"""Feelings, stories, translations, the diary, dates, characters, selected text and hourly reminders."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import commands
import emotive
import everyday
import learning
import mail
import organizer
import prefs
import soft
import stories
import streaming
import talents
import writer
from dialogue import Dialogue
from feelings import feel, fits, plain


class Local(unittest.TestCase):
    """Nothing here touches the user's own files."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        for target, name, value in ((prefs,"FILE",base/"s.json"),(prefs,"_values",None),(learning,"BASE",base),(organizer,"BASE",base),(organizer,"DATABASE",base/"t.db")):
            change = patch.object(target,name,value)
            change.start()
            self.addCleanup(change.stop)


class Feelings(unittest.TestCase):
    def test_moods(self):
        for text, mood in (("You win!","excited"),("Good night, sleep well.","calm"),("I'm sorry to hear that.","gentle"),("Shall I open it?","curious"),("The kettle is on.","warm")):
            self.assertEqual(feel(text),mood,text)

    def test_sounds_fit_the_news(self):
        self.assertFalse(fits("sigh","excited"))
        self.assertFalse(fits("laugh","gentle"))
        self.assertTrue(fits("laugh","excited"))
        self.assertTrue(fits("sigh","gentle"))
        self.assertEqual(plain("<sigh> I see."),"I see.")

    def test_wrong_sound_is_dropped_from_a_reply(self):
        for raw, mood, kept in (("<sigh> That's great news for you. ","excited",False),("<laugh> That's great news for you. ","excited",True)):
            reply = streaming.Reply("hi",[],"","auto")
            reply.emit(mood,raw,True)
            self.assertEqual(reply.queue.get()[0].startswith("<"),kept)


class Talents(Local):
    def test_diary(self):
        d = Dialogue()
        self.assertEqual(d.accept("Dear diary, today I went swimming.")[1][0],"diary_add")
        talents.do_diary_add("today I went swimming")
        self.assertIn("Today I went swimming.",talents.do_diary_read("today"))
        self.assertIn("nothing",talents.do_diary_read("yesterday"))
        talents.do_diary_drop()
        self.assertIn("empty",talents.do_diary_read())

    def test_dates(self):
        now = date(2026,12,25)
        for text, wanted in (("christmas",date(2026,12,25)),("christmas eve",date(2027,12,24)),("march 3rd",date(2027,3,3)),("the third of march",date(2027,3,3)),("twenty first of june",date(2027,6,21)),
                             ("february 29",date(2028,2,29)),("friday",date(2027,1,1)),("easter",date(2027,3,28)),("tomorrow",date(2026,12,26))):
            self.assertEqual(talents.the_day(text,today=now),wanted,text)
        self.assertEqual(talents.the_day("friday",back=True,today=now),date(2026,12,18))
        for text in ("the bus","pizza","march 45th","dinner"):
            self.assertIsNone(talents.the_day(text,today=now),text)

    def test_birthday(self):
        self.assertIn("Tell me",talents.do_countdown("my birthday"))
        learning.add_fact("my birthday is March 3rd")
        self.assertIn("Your birthday",talents.do_countdown("my birthday"))

    def test_characters_reach_the_model(self):
        plain_prompt = commands.chat_payload("hi",[],"",streaming=True)["messages"][0]["content"]
        self.assertEqual(Dialogue().accept("talk like a pirate"),("extra",("character",("pirate",))))
        talents.do_character("pirate")
        prompt = commands.chat_payload("hi",[],"",streaming=True)["messages"][0]["content"]
        self.assertIn("pirate",prompt)
        self.assertNotIn("pirate",plain_prompt)
        talents.do_character("friendly")
        self.assertEqual(commands.chat_payload("hi",[],"",streaming=True)["messages"][0]["content"],plain_prompt)

    def test_requests(self):
        for text, kind in (("How do you say thank you in French?","translate"),("Tell me a story about a dragon","story"),("What's the story with the news","ask"),("Fix the grammar of this","marked"),
                           ("Read this to me","marked"),("Translate this to Spanish","marked")):
            self.assertEqual(Dialogue().accept(text)[0],kind,text)
        self.assertIsNone(writer.request("make it louder"))
        self.assertIsNone(writer.request("fix my wifi"))
        self.assertIsNone(writer.request("say that again"))


class Hourly(Local):
    def test_every_hour(self):
        for text, repeat in (("Remind me every hour to drink water","m60"),("Every two hours, remind me to stand up","m120"),("remind me to blink every half hour","m30")):
            kind, (name, args) = Dialogue().accept(text)
            self.assertEqual((kind,name,args["repeat"]),("tool","schedule",repeat),text)
        self.assertIn("every hour",everyday.schedule("reminder","drink water",repeat="m60"))
        for bad in ("m1","m721","m","m999"):
            self.assertIn("valid",everyday.schedule("reminder","x",repeat=bad))

    def test_comes_back(self):
        everyday.schedule("reminder","drink water",repeat="m60")
        now = everyday.time.time()
        with patch.object(everyday.time,"time",lambda:now+3700):
            self.assertEqual(everyday.due().label,"drink water")
            self.assertIsNone(everyday.due())
        with patch.object(everyday.time,"time",lambda:now+7400):
            self.assertEqual(everyday.due().label,"drink water")


class Stories(unittest.TestCase):
    def tell(self, lines, end=True):
        story = stories.Story("tell me a story")
        packets = [json.dumps({"message":{"content":c}}).encode() for c in lines]+([json.dumps({"done":True,"done_reason":"stop"}).encode()] if end else [])
        story.read(packets)
        return list(story.queue.queue)

    def test_moods_and_sounds(self):
        told = self.tell(["[excited] <gasp> The light we","nt out!\n[gentle] <laugh> Odd was sad.\n","No mood here.\n[purple] He ran."])
        self.assertEqual(told,[("<gasp> The light went out!","excited"),("Odd was sad.","gentle"),("No mood here.","warm"),("He ran.","warm")])

    def test_broken_off(self):
        with self.assertRaises(EOFError):
            self.tell(["[warm] Hello.\n"],end=False)

    def test_translation_is_checked(self):
        with patch.object(mail,"_model",lambda *a,**k:{"japanese":"Where is the station","sounds":"x"}), self.assertRaises(mail.Trouble):
            stories.translate("where is the station","Japanese")
        with patch.object(mail,"_model",lambda *a,**k:{"french":"Merci","sounds":"x"}):
            self.assertEqual(stories.translate("thanks","French"),("Merci","",True))


class Writer(unittest.TestCase):
    def work(self, answer, text="hello thier\n", front=1):
        board = []
        with patch.object(writer,"selected",lambda own=None:(1,text)), patch.object(writer,"_clipboard",lambda t=None:board.append(t)), patch.object(writer,"_front",lambda:(front,"")), \
             patch.object(mail,"_model",lambda *a,**k:{"text":answer,"answer":answer}), patch("pyautogui.hotkey") as keys:
            said = writer.run(writer.request("fix the grammar of this"))
        return said, board, keys.called

    def test_writes_back(self):
        said, board, pasted = self.work("<text>Hello there</text>")
        self.assertEqual((board,pasted),(["Hello there\n"],True))

    def test_nothing_to_change_and_moved_away(self):
        self.assertFalse(self.work("hello thier")[2])
        said, board, pasted = self.work("Hello there",front=2)
        self.assertFalse(pasted)
        self.assertIn("clipboard",said)

    def test_never_in_a_command_window(self):
        with patch.object(writer,"_front",lambda:(1,"ConsoleWindowClass")), patch("pyautogui.hotkey") as keys:
            self.assertIn("command window",writer.run(("read","")))
        keys.assert_not_called()

    def test_clipboard_comes_back(self):
        held = ["my own copy"]
        def board(text=None):
            if text is None:
                return held[0]
            held[0] = text
        with patch.object(writer,"_front",lambda:(1,"Notepad")), patch.object(writer,"_clipboard",board), patch("pyautogui.hotkey",lambda *a:held.__setitem__(0,"marked words")):
            self.assertEqual(writer.selected()[1],"marked words")
        self.assertEqual(held,["my own copy"])


class Emotive(Local):
    def test_which_sentences(self):
        self.assertTrue(emotive.suits("<laugh> That is the best thing ever.","warm"))
        self.assertTrue(emotive.suits("I'm so proud of you today.","excited"))
        for text, mood in (("The timer is set for ten minutes.","warm"),("Yay!","excited"),("<breath> Let me think about that.","calm"),("word "*60,"excited")):
            self.assertFalse(emotive.suits(text,mood),text)
        prefs.put("feelings",False)
        self.assertFalse(emotive.suits("I'm so proud of you today.","excited"))

    def test_only_its_own_sounds(self):
        self.assertEqual(emotive.written("<sigh> I read [laugh] out <b>loud</b>."),"[sigh] I read laugh out loud .")

    def test_falls_back_to_the_quick_voice(self):
        voice = soft.Soft.__new__(soft.Soft)
        voice.name, voice.feel = "Luna", soft.FEEL["female"]
        voice.quick = lambda text,mood: iter(["quick"])
        voice.manner = lambda mood: (None,1,1,1)
        class Bad:
            def say(self,*a):
                raise RuntimeError
        class Rambling:
            def say(self,*a):
                return None
        for model in (Bad(),Rambling(),None):
            with patch.object(emotive,"ready",lambda v,m=model:m):
                self.assertEqual(list(voice.render("I'm so proud of you today.","excited")),["quick"])

    def test_not_installed(self):
        self.assertFalse(emotive.installed(Path("nowhere")))


class Brain(Local):
    def test_choice(self):
        for size, brain, first in ((12227,"auto","gemma4:12b"),(8188,"auto","qwen3.5:9b"),(0,"auto","qwen3.5:9b"),(12227,"qwen","qwen3.5:9b"),(8188,"gemma","gemma4:12b")):
            prefs.put("brain",brain)
            with patch.object(commands,"graphics_memory",lambda s=size:s):
                self.assertEqual(commands.order()[0],first)

    def test_only_one_installed(self):
        import io
        from types import SimpleNamespace
        prefs.put("brain","qwen")
        link = SimpleNamespace(request=lambda *a:None,getresponse=lambda:io.BytesIO(b'{"models":[{"name":"gemma4:12b"}]}'),close=lambda:None)
        with patch.object(commands,"_model",None), patch("commands.http.client.HTTPConnection",lambda *a,**k:link):
            self.assertEqual(commands.model(),"gemma4:12b")

    def test_checker(self):
        for said, step, fine in (("never mind the timer","cancel the timer",True),("move notepad to the left","put word on the left",False),("move word to the left","put word on the left",True),
                                 ("grab a picture of my screen","take screenshot",True),("power the computer off at midnight","at 12 AM shut down computer",True)):
            self.assertEqual(bool(learning.interpret(said,step)),fine,said)


class Heard(Local):
    def test_learns_wording_and_forgets_mistakes(self):
        learning.hear("make it cozy in here",["dim the screen"])
        self.assertEqual(learning.similar("make it really cozy here"),[("make it cozy in here",["dim the screen"])])
        self.assertEqual(learning.similar("what's the capital of Peru"),[])
        self.assertIn("Sorry",Dialogue().accept("no, that's not what I meant")[1])
        self.assertEqual(learning.similar("make it cozy in here"),[])

    def test_private_things_are_not_kept(self):
        learning.hear("my password is hunter two",["open notepad"])
        learning.hear("call 5551234 for me",["open notepad"])
        self.assertEqual(learning.load()["heard"],[])


if __name__ == "__main__":
    unittest.main()
