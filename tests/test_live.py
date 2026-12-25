import test_isolated  # noqa: F401 (first, so nothing real is touched)
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dialogue import Dialogue, tool
from knowledge import Index
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class VoiceTests(unittest.TestCase):
    def test_no_wake_or_idle_timeout(self):
        for address in ("","Pilot ","Pilot, ","Hey Pilot! "):
            d = Dialogue()
            self.assertEqual(d.accept(address+"How are you?"), ("ask","How are you?"))
            with patch("dialogue.time.monotonic",return_value=10**10):
                self.assertEqual(d.accept("How about tomorrow?"), ("ask","How about tomorrow?"))
                self.assertEqual(d.accept(address+"open calculator"),("auto",["open calculator"]))
                self.assertFalse(d.pending)

    def test_stop(self):
        d = Dialogue()
        self.assertEqual(d.accept("Pilot stop talking")[0],"ignore")
        self.assertEqual(d.accept("Pilot, stop listening")[0],"mute")
        self.assertEqual(d.accept("...")[0],"ignore")

    def test_confirm(self):
        d = Dialogue()
        self.assertEqual(d.accept("Hey, Pilot!")[0], "say")
        d.offer(["close window"])
        self.assertEqual(d.accept("Confirm."), ("run", ["close window"]))
        self.assertNotEqual(d.accept("confirm")[0], "run")
        d.offer(["click"])
        self.assertEqual(d.accept("no")[1], "Okay, I won't.")
        d.offer(["click"])
        d.confirm_by = time.monotonic()-1
        self.assertNotEqual(d.accept("confirm")[0], "run")
        self.assertFalse(d.pending)

    def test_retrieve(self):
        with TemporaryDirectory() as folder:
            index = Index(Path(folder))
            p = Path(folder)/"travel.md"
            p.write_text("The train departs at nine.")
            self.assertIn("nine",index.search("When does the train depart?"))
            p.unlink()
            self.assertEqual(index.search("train"),"")

    def test_folders_above_may_have_another_name(self):
        with TemporaryDirectory() as folder:
            (Path(folder)/"Library").mkdir()
            (Path(folder)/"Library"/"travel.md").write_text("The train departs at nine.")
            self.assertIn("nine",Index(Path(folder)/"x"/".."/"Library").search("train"))

    def test_a_link_to_another_folder_is_refused(self):
        with TemporaryDirectory() as folder:
            index = Index(Path(folder)/"Library")
            (Path(folder)/"Library").mkdir()
            (Path(folder)/"Library"/"travel.md").write_text("The train departs at nine.")
            with patch.object(type(index.root),"resolve",lambda p:Path("C:/Elsewhere") if p.name=="Library" else p):
                self.assertEqual(index.search("train"),"")


class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_server(self):
        params = StdioServerParameters(command=sys.executable,args=[str(test_isolated.APP/"knowledge.py")])
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                self.assertIn("RAM", await tool(session,"system_status",{}))
                d = Dialogue()
                with patch("dialogue.plan",return_value=([], "Fine.", False)) as model:
                    await d.ask(session,"How is my battery?")
                    self.assertIn("RAM", model.call_args.args[3])
                    self.assertEqual(len(d.history),2)
                    d.sleep()
                    self.assertFalse(d.history)
