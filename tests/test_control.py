"""Controlling the computer, background research, subtitles and tricks. Nothing here touches the real system."""
import test_isolated  # noqa: F401 (first, so nothing real is touched)
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import background
import commands
import learning
import pc
from companion import movement, paced
from dialogue import Dialogue
from live import Live

OPEN = [(1,"notepad","notes.txt - Notepad"),(2,"discord","General - Discord")]


class ControlTests(unittest.TestCase):
    def test_everyday_phrasings(self):
        for text,want in {"How much battery do I have left?":"battery status","What apps are open?":"list open apps","Can you free up some memory?":"free memory",
                          "Turn off the screen":"turn off screen","Dance for me!":"dance","What games do I have?":"list games","Why is my laptop so slow?":"computer usage"}.items():
            self.assertEqual(Dialogue().accept(text),("auto",[want]),text)

    def test_only_commands_that_lose_work_ask(self):
        for text in ("restart my computer","shut down","turn off my laptop","empty the recycle bin"):
            d = Dialogue()
            self.assertEqual(d.accept(text)[0],"say",text)
            self.assertTrue(d.pending)
            self.assertIn(d.accept("yes")[1][0],pc.RISKY)
        self.assertEqual(Dialogue().accept("close it")[0],"close")

    def test_taught_steps_with_risk_ask_each_time(self):
        self.assertTrue(learning.risky(["open youtube","shut down the computer"]))
        self.assertFalse(learning.risky(["minimize discord","battery status"]))
        self.assertFalse(commands.routine(["restart computer"]))

    def test_windows_by_name(self):
        with patch("windows.windows",return_value=OPEN):
            self.assertEqual(pc.request("minimize Discord"),("window","minimize","discord"))
            self.assertEqual(pc.request("put notepad on the left"),("window","left","notepad"))
            self.assertIsNone(pc.request("show my tasks"))
            self.assertIsNone(pc.request("focus on my homework"))
            self.assertEqual(pc.run(("window","check","discord")),"Yes, Discord is open.")
            self.assertEqual(pc.run(("window","maximize","spotify")),"Spotify isn't open.")

    def test_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("downloads","documents"):
                (root/name).mkdir()
            (root/"downloads"/"Tax form 2026.pdf").write_text("x")
            (root/"downloads"/"free game.exe").write_text("x")
            with patch("pc.known_folder",lambda n:root/n), patch("pc.os.startfile",create=True) as start:
                self.assertEqual(pc.run(("file","tax form")),"Opening Tax form 2026.")
                self.assertIn("could be a program",pc.run(("file","free game")))
                self.assertEqual(start.call_count,1)
                (root/"documents"/"Tax form 2026.pdf").write_text("mine")
                self.assertIn("already a file",pc.do_move("tax form 2026","documents"))
                (root/"documents"/"Tax form 2026.pdf").unlink()
                self.assertIn("Moved",pc.do_move("tax form 2026","documents"))
                self.assertTrue((root/"documents"/"Tax form 2026.pdf").exists())

    def test_clipboard_keeps_passwords_quiet(self):
        board = SimpleNamespace(CF_UNICODETEXT=13,OpenClipboard=lambda:None,CloseClipboard=lambda:None,IsClipboardFormatAvailable=lambda _:True,GetClipboardData=lambda _:text)
        with patch.dict("sys.modules",win32clipboard=board):
            text = "hunter2Secret!"
            self.assertIn("won't read",pc.run("read clipboard"))
            text = "Milk and eggs"
            self.assertEqual(pc.run("read clipboard"),"It says: Milk and eggs")

    def test_reports_are_spoken_and_tricks_reach_the_robot(self):
        live = Live()
        with patch("live.execute",return_value="80 percent."):
            self.assertEqual(live.perform(["battery status"],0),"Command sent.")
        self.assertEqual(live.acknowledge(["battery status"]),"80 percent.")
        live.perform(["dance"],0)
        self.assertEqual(live.trick[0],"dance")

    def test_movements_end(self):
        for trick in ("dance","spin","jump","wave"):
            self.assertIsNotNone(movement(trick,.5,172))
            self.assertIsNone(movement(trick,9,172))

    def test_subtitles_escape_text(self):
        self.assertIn("&lt;b&gt;",paced("<b> is a tag",1))
        self.assertIn("one</span>",paced("one two",.4))


class BackgroundTests(unittest.TestCase):
    def test_requests(self):
        for text,want in {"look into electric cars":("topic","electric cars"),"research the moon and tell me when you're done":("topic","the moon"),
                          "in the background, find out about jazz":("topic","jazz"),"summarize bbc dot com":("page","bbc.com")}.items():
            self.assertEqual(background.request(text),want,text)
        for text in ("look into it","find my resume","what's the news","open youtube.com","search the web for cats"):
            self.assertIsNone(background.request(text),text)

    def test_home_network_is_off_limits(self):
        for address in ("http://127.0.0.1:11434/","http://192.168.0.1/","http://localhost/","http://[::1]/","file:///C:/x.txt","https://user:x@example.com/"):
            self.assertFalse(background.public(address),address)

    def finish(self, jobs):
        for _ in range(100):
            found = jobs.finished()
            if found:
                return found
            time.sleep(.02)

    def test_result_is_announced_once(self):
        jobs = background.Jobs()
        with patch("background.gather",return_value=[("A","text")]), patch("background.summarize",return_value="Jazz began in New Orleans."), patch.object(jobs,"save"):
            self.assertIn("on it",jobs.start("topic","jazz"))
            self.assertIn("Jazz began",self.finish(jobs)[1])
        self.assertIsNone(jobs.finished())
        self.assertIn("Jazz began",jobs.report())

    def test_offline_and_stop(self):
        jobs = background.Jobs()
        with patch("background.gather",side_effect=learning.Unreachable):
            jobs.start("topic","jazz")
            self.assertIn("couldn't reach",self.finish(jobs)[1])
        with patch("background.gather",side_effect=lambda w:time.sleep(.2) or [("A","t")]), patch("background.summarize",return_value="x"), patch.object(jobs,"save"):
            jobs.start("topic","jazz")
            self.assertIn("stopped",jobs.stop())
            time.sleep(.4)
        self.assertIsNone(jobs.finished())

    def test_page_text_skips_scripts(self):
        title, text = background.readable("<title>Hi</title><script>steal()</script><p>This is a paragraph that is long enough to keep.</p><nav>Menu entry that should not be in the text at all</nav>")
        self.assertEqual(title,"Hi")
        self.assertIn("long enough",text)
        self.assertNotIn("steal",text)
        self.assertNotIn("Menu",text)

    def test_offline_switch(self):
        d = Dialogue()
        d.online = False
        with patch.object(background.JOBS,"start") as start:
            self.assertIn("turned off",d.accept("look into electric cars")[1])
            start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
