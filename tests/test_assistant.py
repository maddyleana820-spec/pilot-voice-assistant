"""Being heard, being understood and not asking needless questions."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import streaming
import test_learning
import windows
from dialogue import Dialogue
from live import Live
from speech import Cleaner
from streaming import Reply

OPEN = [(1,"notepad","notes.txt - Notepad"),(2,"chrome","Cats - YouTube - Google Chrome"),(3,"applicationframehost","Calculator"),(4,"winword","Letter - Word"),(5,"spotify","Song")]


def speech(rng, n):
    """Changing bands of noise, roughly like syllables."""
    out = np.zeros(n)
    for i in range(0,n,2400):
        f = rng.uniform(250,3200,6)
        t = np.arange(min(2400,n-i))/16000
        out[i:i+len(t)] = (np.sin(2*np.pi*np.outer(f,t)+rng.uniform(0,6,(6,1))).sum(0))*np.hanning(len(t))
    return (out*.05).astype("float32")


class Loud:
    """Stands in for the neural speech detector, which rightly ignores artificial sounds."""
    last = 0.
    def reset(self):
        self.last = 0.
    def __call__(self, frame):
        self.last = float(np.sqrt(np.mean(frame**2))>.012)
        return self.last


class Room:
    """A speaker and a microphone in the same room, for Live.speak."""
    def __init__(self, live, gain, user=None, at=0):
        self.live, self.gain, self.user, self.at = live, gain, user, at
        self.air, self.time, self.written, self.aborted = np.zeros(16000*30), 0, 0, False
        self.tail = np.exp(-np.arange(1200)/250)*np.random.default_rng(2).normal(0,.05,1200)
        self.tail[0] = 1
        self.pending = []
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def abort(self): self.aborted = True
    def write(self, block):
        part = np.interp(np.arange(0,480,1.5),np.arange(480),block[:,0])
        i = self.time+800
        self.air[i:i+len(part)+1199] += np.convolve(part,self.tail)*self.gain
        self.pending.append(np.any(block))
        self.time += 320
        while self.written+480<=self.time:
            mic = self.air[self.written:self.written+480].copy()
            if self.user is not None:
                j = self.written-self.at
                if 0<=j<len(self.user)-480:
                    mic += self.user[j:j+480]
            self.live.microphone(mic.astype("float32").reshape(-1,1))
            self.written += 480


class HearingTests(unittest.TestCase):
    def play(self, gain, user=None, at=0, practice=9):
        live = Live()
        live.sense, live.cleaner = Loud(), Cleaner()
        live.cleaner.practice = practice
        rng = np.random.default_rng(3)
        voice = np.interp(np.arange(0,16000*6,2/3),np.arange(16000*6),speech(rng,16000*6)).astype("float32")
        device = Room(live,gain,user,at)
        with patch.dict(sys.modules,sounddevice=SimpleNamespace(OutputStream=lambda **k:device)), patch("live.render",return_value=[voice]):
            return live.speak("Hello",0,object()), device, live

    def test_own_voice_does_not_interrupt(self):
        for gain in (.1,.3,.6):
            cut, device, _ = self.play(gain,practice=0)
            self.assertFalse(cut,gain)
            self.assertFalse(device.aborted)

    def test_user_can_still_interrupt(self):
        user = speech(np.random.default_rng(9),16000*2)*1.5
        for gain in (.1,.3):
            cut, device, live = self.play(gain,user,16000*2)
            self.assertTrue(cut,gain)
            self.assertLess(device.time,16000*3.6)
            self.assertGreater(len(live.buffered),10)

    def test_click_or_hotkey_always_interrupts(self):
        live = Live()
        live.sense = Loud()
        device = Room(live,0)
        write = device.write
        def later(block):
            write(block)
            if device.time==16000:
                live.call()
        device.write = later
        with patch.dict(sys.modules,sounddevice=SimpleNamespace(OutputStream=lambda **k:device)), patch("live.render",return_value=[np.full(24000*5,.1,dtype="float32")]):
            self.assertTrue(live.speak("Hello",0,object()))
        self.assertTrue(device.aborted)
        self.assertEqual(device.time,16000)
        self.assertEqual(live.subtitle[0],"")
        self.assertTrue(live.dialogue.awake())

    def test_subtitle_follows_playback(self):
        live, seen = Live(), []
        live.sense = Loud()
        device = Room(live,0)
        write = device.write
        device.write = lambda block:(write(block),seen.append(live.subtitle[0]))
        with patch.dict(sys.modules,sounddevice=SimpleNamespace(OutputStream=lambda **k:device)), patch("live.render",return_value=[np.full(4800,.1,dtype="float32")]):
            self.assertFalse(live.speak("Hello there. How are you?",0,object()))
        self.assertEqual(list(dict.fromkeys(seen)),["Hello there.","How are you?"])

    def test_full_graphics_memory_moves_listening_to_the_processor(self):
        class Full:
            def transcribe(self,*a,**k): raise RuntimeError("CUDA out of memory")
        class Small:
            def __init__(self,*a,**k): pass
            def transcribe(self,*a,**k): return [SimpleNamespace(text=" hello")], None
        live = Live()
        live.whisper = Full()
        with patch("faster_whisper.WhisperModel",Small):
            self.assertEqual(live.hear(np.ones(1600,dtype="float32")*.1),"hello")
        self.assertIsInstance(live.whisper,Small)

    def test_a_no_heard_as_yes_does_not_confirm(self):
        live = Live()
        live.dialogue.offer(["shut down computer"])
        answers = iter(["Yeah.","No."])
        live.whisper = SimpleNamespace(transcribe=lambda *a,**k: ([SimpleNamespace(text=next(answers))],None))
        kind, said = live.dialogue.accept(live.hear(np.ones(1600,dtype="float32")*.1))
        self.assertEqual((kind,said),("say","Sorry, was that a yes or a no?"))
        self.assertEqual(live.dialogue.pending,["shut down computer"])
        live.whisper = SimpleNamespace(transcribe=lambda *a,**k: ([SimpleNamespace(text="Yes.")],None))
        self.assertEqual(live.dialogue.accept(live.hear(np.ones(1600,dtype="float32")*.1)),("run",["shut down computer"]))

    def test_commands_heard_in_the_past_tense(self):
        self.assertEqual(tuple(Dialogue(wake=True).accept("Pilot closed Spotify.")),("close","spotify"))
        self.assertEqual(Dialogue(wake=True).accept("Pilot turned the volume down.")[0],"auto")

    def test_near_names_need_a_request(self):
        for text in ("Highlights, open calculator","Pilots what's the time?","Hi-Lets, will it rain tomorrow?","Pirate, close the window"):
            self.assertNotEqual(Dialogue(wake=True).accept(text)[0],"ignore",text)
        for text in ("Highlights of the match are next","The violet flowers are nice","I like the island","Polite people wait"):
            self.assertEqual(Dialogue(wake=True).accept(text)[0],"ignore",text)

    def test_asking_twice_is_answered(self):
        d = Dialogue(wake=True)
        self.assertEqual(d.accept("What should I cook tonight?")[0],"ignore")
        self.assertTrue(d.ignored)
        self.assertEqual(d.accept("What should I paint tonight")[0],"ask")
        self.assertFalse(d.ignored)

    def test_canned_phrases_are_not_spoken(self):
        for text, said in (("Sure! Try the pasta. How can I assist you today?",["Try the pasta."]),("Of course!",["Of course!"]),("That's rough. Let me know if you need anything.",["That's rough."])):
            r = Reply("Hi",[],"\n","auto")
            r.emit("warm",text[:9])
            r.emit("warm",text,True)
            self.assertEqual([p for p,_ in r.queue.queue],said)

    def test_small_talk(self):
        d = Dialogue()
        for text in ("Hello!","Pilot, hi","What can you do?"):
            self.assertEqual(d.accept(text)[0],"say",text)
        for text in ("Thank you so much","Thanks.","Okay, thanks Pilot","Thanks for that"):
            self.assertEqual(d.accept(text),("ignore",""),text)
        self.assertEqual(d.accept("Thanks. Open calculator")[0],"auto")

    def test_slow_reply_says_something(self):
        r = Reply("Hi",[],"\\n","auto")
        r.patience = .05
        def slow():
            time.sleep(.2)
            r.queue.put(("Hello.","warm"))
            r.queue.put(None)
        with patch.object(r,"run",slow):
            r.played = [p for p,_ in r.phrases()]
        self.assertEqual(r.played,[streaming.WAITING,"Hello."])
        d = Dialogue()
        r.finish(d,False)
        self.assertEqual(d.history[-1]["content"],"Hello.")


class PermissionTests(unittest.TestCase):
    setUp = test_learning.LearningTests.setUp

    def test_many_ways_to_say_yes_and_no(self):
        for text in ("Confirm.","I confirm","Confirmed","Okay, confirm it","Yes","Yeah","Yes please","Sure, go ahead","Pilot, confirm","Do it"):
            d = Dialogue()
            d.offer(["paste"])
            self.assertEqual(d.accept(text),("run",["paste"]),text)
        for text in ("No","Cancel","No, don't do it","Never mind","Don't confirm"):
            d = Dialogue()
            d.offer(["paste"])
            self.assertNotIn(d.accept(text)[0],("run","auto"),text)
            self.assertFalse(d.pending)

    def test_unclear_answer_is_asked_once_more(self):
        self.d.offer(["paste"])
        self.assertIn("yes or a no",self.d.accept("I'm firm")[1])
        self.assertEqual(self.d.accept("yes"),("run",["paste"]))
        self.d.offer(["paste"])
        self.d.accept("Death.")
        self.d.accept("Bananas.")
        self.assertFalse(self.d.pending)

    def test_new_request_replaces_an_unanswered_question(self):
        self.d.offer(["paste"])
        self.assertEqual(self.d.accept("open calculator"),("auto",["open calculator"]))
        self.assertFalse(self.d.pending)

    def test_closing(self):
        for text, name in (("Close Chrome","chrome"),("close the app",""),("please close this window",""),("quit spotify","spotify"),("Can you close notepad for me?","notepad"),("exit the calculator app","calculator"),("close it","")):
            self.assertEqual(Dialogue().accept(text),("close",name),text)
        self.d.accept("open calculator")
        self.assertEqual(self.d.accept("close it"),("close","calculator"))
        for text in ("close the tab","shut down the computer","close my eyes","shut up","close everything"):
            self.assertIsNone(windows.request(text),text)

    def test_finds_the_right_window(self):
        for name, handle, page in (("chrome",2,False),("word",4,False),("calculator",3,False),("notepad",1,False),("spotify",5,False),("youtube",2,True)):
            hits, inside = windows.match(name,OPEN)
            self.assertEqual(([h[0] for h in hits],inside),([handle],page),name)
        self.assertEqual(windows.close("excel",OPEN),"Excel isn't open.")
        for text, name in (("Close, Spotify.","spotify"),("close-votify","votify")):
            self.assertEqual(windows.request(text),name)
        with patch("windows.c.WinDLL") as user:
            user.return_value.PostMessageW.return_value = 1
            user.return_value.IsWindowVisible.return_value = 0
            self.assertEqual(windows.close("botify",OPEN),"Closed Spotify.")
            self.assertEqual(windows.close("note pad",OPEN),"Closed Note Pad.")
            self.assertEqual(windows.close("butterfly",OPEN),"Butterfly isn't open.")
        self.assertEqual(windows.match("cats",OPEN[:1])[0],[])

    def test_model_may_act_only_on_what_was_asked(self):
        r, said = test_learning.reply("Could you paste that","command","",["paste"],"")
        self.assertEqual((said,r.finish(self.d,False)),([],["paste"]))
        r, _ = test_learning.reply("I feel tired","command","",["lock computer"],"")
        self.assertEqual(r.actions,[])


if __name__ == "__main__":
    unittest.main()
