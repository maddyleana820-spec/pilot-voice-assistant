"""The main loop, from a request to what is said and done. Nothing real is opened, played or sent."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import asyncio
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import learning
import live
import mail
import outside


class Answer:
    """Stands in for a streamed answer whose words were already spoken."""
    def __init__(self, understood=None, words="Sure."):
        self.understood, self.played, self.question = understood, [words], "a question"
        self.actions, self.steps, self.failed, self.unknown, self.first_audio = [], [], False, False, None

    def finish(self, dialogue, cut):
        return None if cut else self.understood


class LoopTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.done, self.said, self.interrupt = [], [], ()
        for target, value in (("prefs.FILE",self.folder/"settings.json"),("prefs._values",None),("learning.BASE",self.folder),("organizer.BASE",self.folder),
                              ("organizer.DATABASE",self.folder/"tasks.sqlite3"),("outside.FILE",self.folder/"online.json"),("live.ROOT",self.folder),
                              ("live.windows.close",self.act("close","Closed.")),("live.pc.run",self.act("pc","Done with that.")),("live.os.startfile",self.act("start",None)),
                              ("live.briefing.today",lambda online:"A quiet day."),("live.papers.run",self.act("paper","It is about trees."))):
            p = patch(target,value)
            p.start()
            self.addCleanup(p.stop)
        self.live = live.Live()
        self.live.perform = lambda actions,gen:self.done.append(("run",actions)) or "Command sent."
        self.live.speak = self.speak

    def act(self, name, answer):
        return lambda *a,**k:self.done.append((name,*a)) or answer

    def speak(self, value, gen, speaker=None, loud=False):
        text = value if isinstance(value,str) else " ".join(value.played) if hasattr(value,"played") else value
        self.said.append(text)
        return text in self.interrupt

    def talk(self, *requests, session=None):
        for request in requests:
            self.live.typed.put(request)

        async def run():
            task = asyncio.create_task(self.live.loop(session))
            end = time.monotonic()+15
            while time.monotonic()<end and not task.done() and not (self.live.typed.empty() and self.live.state in ("idle","mute")):
                await asyncio.sleep(.01)
            self.live.stop.set()
            await asyncio.wait_for(task,5)
        self.live.listen = lambda:setattr(self.live,"state","idle") or time.sleep(.01)
        asyncio.run(run())
        return self.said

    def test_plain_requests(self):
        self.talk("what time is it","say that again","close spotify","open calculator","brief me")
        self.assertRegex(self.said[0],r"It's \d\d:\d\d")
        self.assertEqual(self.said[1],self.said[0])
        self.assertEqual(self.said[2],"Closed.")
        self.assertIn(("run",["open calculator"]),self.done)
        self.assertIn("A quiet day.",self.said)

    def test_settings_and_mute(self):
        self.talk("open your settings","mute yourself" if self.live.dialogue.accept("mute yourself")[0]=="mute" else "stop listening")
        self.assertEqual((self.live.page,self.said),("General",["Here are my settings."]))
        self.assertTrue(self.live.muted.is_set())

    def test_failures_are_explained_and_nothing_waits_for_a_yes(self):
        self.live.dialogue.pending = ["click"]
        with patch("live.windows.close",side_effect=RuntimeError), self.assertLogs(level="WARNING"):
            self.talk("close spotify")
        self.assertIn("That didn't work",self.said[-1])
        self.assertFalse(self.live.dialogue.pending)

    def test_email_problem_is_said(self):
        self.live.letter = AsyncMock(side_effect=mail.Trouble("Please connect Gmail first."))
        self.talk("check my email")
        self.assertEqual(self.said,["Please connect Gmail first."])

    def test_understood_request_is_carried_out(self):
        with patch.object(self.live.dialogue,"ask",AsyncMock(return_value=("stream",Answer(("routine",("",["close spotify","open calculator"])))))):
            self.talk("spotify can go and I need to do sums")
        self.assertIn("Closed.",self.said[-1])
        self.assertTrue(any(d[0]=="close" for d in self.done))
        self.assertTrue(any(d[0]=="run" for d in self.done))

    def test_a_step_that_fails_is_said(self):
        for error, want in ((RuntimeError,"That didn't work."),(mail.Trouble("Please connect Gmail first."),"Please connect Gmail first.")):
            self.live.stop.clear()
            with patch("live.windows.close",side_effect=error), patch.object(self.live.dialogue,"ask",AsyncMock(return_value=("stream",Answer(("routine",("",["close spotify"])))))):
                if error is RuntimeError:
                    with self.assertLogs(level="WARNING"):
                        self.talk("spotify can go now")
                else:
                    self.talk("spotify can go now")
            self.assertEqual(self.said[-1],want)

    def test_other_ends_of_an_answer(self):
        for understood, want in ((("say","Which one?"),"Which one?"),(["open calculator"],None),(None,None)):
            self.live.stop.clear()
            self.done.clear()
            self.said.clear()
            with patch.object(self.live.dialogue,"ask",AsyncMock(return_value=("stream",Answer(understood)))):
                self.talk("well what do you think of that")
            self.assertEqual(self.said[0],"Sure.")
            if want:
                self.assertEqual(self.said[-1],want)
            self.assertEqual(bool(self.done),isinstance(understood,list))

    def test_interrupted_question_is_never_an_approval(self):
        self.interrupt = ("Shall I?",)
        self.live.dialogue.pending = ["click"]
        with patch.object(self.live.dialogue,"ask",AsyncMock(return_value=("stream",Answer(("say","Shall I?"))))):
            self.talk("well what do you think of that")
        self.assertFalse(self.live.dialogue.pending)

    def test_planned_steps_run_by_themselves(self):
        self.talk(["close spotify","open calculator"])
        self.assertEqual([d[0] for d in self.done],["close","run"])

    def test_routine_steps(self):
        async def run(*steps):
            return await self.live.routine(None,"",list(steps),self.live.generation)
        with patch("live.asyncio.sleep",AsyncMock()), patch("pyautogui.hotkey") as keys, patch("live.skills.apps_in_front",return_value=["word"]):
            for kind, value, want in (("pc","x","Done with that."),("briefing","","A quiet day."),("paper",("read","x"),"It is about trees."),("site","example.com",""),("settings","ms-settings:",""),
                                      ("keys",("ctrl","s"),""),("appkeys",("ctrl","b","word"),""),("appkeys",("ctrl","b","excel"),"click on excel first"),("strange","","no longer know")):
                with patch("live.learning.resolve",return_value=(kind,value)):
                    result = asyncio.run(run("step"))
                self.assertIn(want,result,kind)
            self.assertEqual([c.args for c in keys.call_args_list],[("ctrl","s"),("ctrl","b")])
            self.live.generation += 1
            self.assertEqual(asyncio.run(self.live.routine(None,"",["mute"],self.live.generation-1)),"Cancelled.")

    def test_muted_still_rings_and_runs_plans(self):
        self.live.deliver = AsyncMock(return_value=None)
        alarm = SimpleNamespace(kind="alarm",rings=True,sentence="It's seven.",label="")
        with patch("live.due",return_value=alarm):
            asyncio.run(self.live.while_muted())
        self.live.deliver.assert_awaited()
        self.live.deliver.reset_mock()
        self.live.next_check = 0
        with patch("live.due",side_effect=OSError), self.assertLogs(level="WARNING"):
            asyncio.run(self.live.while_muted())
        self.live.deliver.assert_not_awaited()

    def test_alarm_is_shown_while_it_rings(self):
        item = SimpleNamespace(kind="alarm",rings=True,sentence="It's seven o'clock.",label="")
        self.interrupt = ("It's seven o'clock.",)
        self.live.listen = lambda:live.np.zeros(10)
        self.live.hear = lambda audio:"snooze please"
        with patch("live.bell",return_value="ring"):
            self.assertEqual(asyncio.run(self.live.ring(item,self.live.generation)),"snooze please")
        self.assertEqual(self.live.caption[:2],("alarm","It's seven o'clock."))

    def test_starts_everything_and_reports_failure(self):
        started = []
        for name in ("load_apps","load_listening","load_hearing"):
            setattr(self.live,name,lambda n=name:started.append(n))
        self.live.load_voices = lambda load:started.append("load_voices")
        self.live.mind.start = lambda:None
        self.live.converse = AsyncMock()
        with patch("live.warmup",lambda:None), patch("live.desk.Watch"), patch("live.ROOT",Path(live.__file__).parent):
            asyncio.run(self.live.start())
            self.live.converse.assert_awaited()
            self.assertEqual(len(started),4)
            self.live.load_listening = lambda:1/0
            self.live.converse.reset_mock()
            with self.assertLogs(level="ERROR"):
                self.live.worker()
        self.live.converse.assert_not_awaited()
        self.assertEqual(self.live.state,"error")

    def test_forget_everything_in_settings(self):
        """This once stopped halfway and left the notes about conversations."""
        import recall
        from settings_window import QMessageBox, Settings
        rebuilt = []
        window = SimpleNamespace(rebuild=rebuilt.append)
        learning.add_fact("my dog is called Rex")
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes), patch("settings_window.mind.forget") as mind, patch.object(recall,"forget") as notes:
            Settings.forget_all(window)
        self.assertEqual(learning.load()["facts"],[])
        mind.assert_called_once()
        notes.assert_called_once()
        self.assertTrue(rebuilt)


class BackgroundTests(unittest.TestCase):
    def test_reads_only_public_pages_and_counts_them(self):
        import background
        page = SimpleNamespace(headers=SimpleNamespace(get=lambda *a:"text/html",get_content_charset=lambda:"utf-8"),read=lambda n:b"<p>Hello</p>")
        opened = SimpleNamespace(__enter__=lambda s:page,__exit__=lambda *a:None)
        class Open:
            def __enter__(self): return page
            def __exit__(self, *a): return None
        del opened
        with patch("background.public",return_value=True), patch("background.build_opener",return_value=SimpleNamespace(open=lambda r,timeout:Open())), patch.object(outside,"note") as note:
            self.assertEqual(background.fetch("https://example.com/a"),"<p>Hello</p>")
            note.assert_called_once()
        with patch.object(outside,"note") as note:
            for address in ("http://127.0.0.1/","file:///c:/x","http://192.168.1.1/"):
                with self.assertRaises(OSError):
                    background.fetch(address)
            note.assert_not_called()


if __name__=="__main__":
    unittest.main()
