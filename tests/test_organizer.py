import test_isolated  # noqa: F401 (first, so nothing real is touched)
import unittest
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import accounts
import organizer
import extensions
from dialogue import Dialogue


class Tools(unittest.TestCase):
    def test_task_reminder(self):
        with TemporaryDirectory() as root, patch.object(organizer,"DATABASE",Path(root)/"test.db"):
            d=Dialogue()
            kind,(name,args)=d.accept("Pilot, remind me in ten minutes to call Emma.")
            self.assertEqual((kind,name,args),("tool","add_task",dict(title="call Emma",delay_seconds=600)))
            with patch("organizer.time.time",return_value=1000):
                organizer.add_task(**args)
                self.assertIsNone(organizer.due_reminder())
            with patch("organizer.time.time",return_value=1601):
                self.assertIn("call Emma",organizer.due_reminder())
                self.assertIsNone(organizer.due_reminder())
            self.assertIn("call Emma",organizer.list_tasks())
            self.assertIn("Completed",organizer.complete_task(1))
            self.assertNotIn("call Emma",organizer.list_tasks())

    def test_notes_and_files(self):
        with TemporaryDirectory() as temp, patch.object(organizer,"BASE",Path(temp)),patch("organizer.known_folder",side_effect=lambda name:Path(temp)/name):
            organizer.save_note("buy tea")
            self.assertEqual(next((Path(temp)/"Library").glob("*.txt")).read_text(),"buy tea")
            (Path(temp)/"Documents").mkdir()
            (Path(temp)/"Documents"/"Test Invoice.txt").touch()
            self.assertIn("Test Invoice",organizer.find_files("invoice"))

    @patch("mail.old_way",return_value=True)
    @patch("mail.connected",return_value=False)
    def test_private(self,*_):
        d=Dialogue()
        self.assertEqual(d.accept("Read my Gmail")[0],"say")
        self.assertEqual(d.accept("confirm"),("tool",("brief",dict(provider="google",category="inbox"))))
        self.assertEqual(d.accept("Check my Outlook calendar")[0],"say")
        d.accept("cancel")
        self.assertNotEqual(d.accept("confirm")[0],"tool")
        self.assertEqual(d.accept("open instagram"),("auto",["open instagram"]))
        self.assertEqual(d.accept("open Wi-Fi settings"),("auto",["open wifi settings"]))

    @patch("requests.get")
    @patch("accounts.outside.note")
    @patch("accounts.google",return_value="mock")
    def test_google(self,auth,note,get):
        get.side_effect=[Mock(**{"json.return_value":{"messages":[{"id":"12"}]}}),
            Mock(**{"json.return_value":{"payload":{"headers":[{"name":"Subject","value":"Hello"}]}}})]
        self.assertIn("Hello",accounts.brief("google","inbox"))

    @patch("requests.get")
    @patch("accounts.outside.note")
    @patch("accounts.microsoft",return_value="mock")
    def test_microsoft(self,auth,note,get):
        get.return_value.json.return_value={"value":[{"subject":"Trip","isAllDay":True}]}
        self.assertIn("Trip",accounts.brief("microsoft","calendar"))


class Extension(unittest.IsolatedAsyncioTestCase):
    async def test_read(self):
        entry=json.loads((test_isolated.APP/"connections.example.json").read_text())["project notes"]
        entry["tool"]="system_status"
        entry["arguments"]={}
        with patch("dialogue.aliases",return_value={"status":entry}):
            d=Dialogue()
            self.assertEqual(d.accept("run connection status")[0],"say")
            kind, data=d.accept("confirm")
            self.assertEqual(kind,"extension")
            self.assertIn("RAM",await extensions.run(data))

class RadeonTests(unittest.TestCase):
    def test_adapter(self):
        import radeon
        self.assertEqual(radeon.select([(0,0x10de,"RTX"),(1,0x1002,"AMD Radeon(TM) 890M Graphics")]),1)
        with self.assertRaises(RuntimeError):
            radeon.select([(0,0x10de,"RTX")])

    def test_provider(self):
        import radeon
        loader=Mock()
        ort=loader.ort
        ort.get_available_providers.return_value=["DmlExecutionProvider","CPUExecutionProvider"]
        radeon.configure(loader,1)
        options=Mock()
        loader.ort.InferenceSession("model",options,[])
        self.assertFalse(options.enable_mem_pattern)
        self.assertEqual(ort.InferenceSession.call_args.kwargs["providers"][0],("DmlExecutionProvider",{"device_id":"1"}))
