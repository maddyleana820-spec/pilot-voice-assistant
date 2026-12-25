import test_isolated  # noqa: F401 (first, so nothing real is touched)
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import commands
from dialogue import Dialogue
from streaming import Reply


class RiskTests(unittest.TestCase):
    def test_chrome(self):
        for phrase in ("Pilot open chrome","Pilot, open Google Chrome.",
                       "Could you launch Chrome please?","Open Chrome browser"):
            d=Dialogue()
            self.assertEqual(d.accept(phrase),("auto",["open chrome"]))
            self.assertFalse(d.pending)

    def test_chrome_path(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,{"LOCALAPPDATA":folder},clear=True), patch("commands.subprocess.Popen") as popen:
            with self.assertRaises(FileNotFoundError):
                commands.execute("open chrome",None)
            popen.assert_not_called()
            exe=Path(folder)/"Google/Chrome/Application/chrome.exe"
            exe.parent.mkdir(parents=True)
            exe.touch()
            commands.execute("open chrome",None)
            popen.assert_called_once_with([str(exe)])

    def test_routine_and_sensitive(self):
        for cmd in ["volume up","scroll down","move left 50","switch windows","open downloads","new tab"]:
            self.assertEqual(Dialogue().accept(cmd),("auto",[cmd]))
        for cmd in ["close tab","close window","click","press enter","paste","type hello",
                    "save","undo","lock computer","take screenshot","backspace"]:
            d=Dialogue()
            # Said out loud, so it simply happens. A guess by the model still asks first.
            self.assertEqual(d.accept(cmd),("close","") if cmd=="close window" else ("auto",[cmd]))
            self.assertEqual(d.offer([cmd])[0],"say")
            self.assertEqual(d.accept("confirm"),("run",[cmd]))

    def test_stream(self):
        for actions in [["open chrome"],["open calculator","volume up"],["open chrome","paste"]]:
            d=Dialogue()
            reply=Reply("do this",[],"\n","auto")
            body=json.dumps({"actions":actions,"affect":"warm","answer":""})
            reply.read([json.dumps({"message":{"content":body},"done":True})])
            self.assertIsNone(reply.finish(d,True))
            self.assertFalse(d.pending)
            if "paste" in actions:
                self.assertFalse(reply.queue.empty())
                self.assertIsNone(reply.finish(d,False))
                self.assertEqual(d.pending,actions)
            else:
                self.assertTrue(reply.queue.empty())
                self.assertEqual(reply.finish(d,False),actions)
                self.assertFalse(d.pending)
