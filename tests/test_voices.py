import test_isolated  # noqa: F401 (first, so nothing real is touched)
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from voice_menu import Voices, command
from dialogue import Dialogue


class VoiceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        fake = patch.object(Voices,"valid",return_value=True)
        fake.start()
        self.addCleanup(fake.stop)
        self.bank = Voices(self.dir,Path)

    def test_switch_and_remember(self):
        self.assertEqual(self.bank.name, "Amy")
        kind, request = Dialogue().accept("Hey Pilot, switch to Jenny.")
        self.assertEqual(kind, "voice")
        self.bank.respond(request)
        self.assertEqual(Voices(self.dir,Path).name, "Jenny")
        self.assertEqual(self.bank.respond(command("current voice"))[1],"I'm using Jenny.")

    def test_preview(self):
        before = self.bank.voice
        voice, _ = self.bank.respond(command("Preview Ryan"))
        self.assertNotEqual(before, voice)
        self.assertEqual(self.bank.voice,before)
        self.assertFalse(self.bank.preference.exists())

    def test_controls(self):
        for n in self.bank.available:
            self.assertEqual(command(f"Use {n}."), ("use", n))
        self.bank.respond(command("previous voice"))
        self.assertEqual(self.bank.name, "Joe")
        self.bank.respond(command("next voice"))
        self.assertEqual(self.bank.name, "Amy")
        self.assertEqual(Dialogue().accept("Hey Pilot, switch to clear."), ("voice", ("use","Claire")))
        self.assertEqual(command("change your voice to Corey"),("use","Cori"))
        self.assertEqual(command("use a male voice"),("use","Leo"))
        self.bank.respond(command("use a male voice"))
        self.assertEqual(self.bank.name,"Ryan")  # Leo isn't installed here.
        self.assertNotIn("Joe", self.bank.respond(command("list female voices"))[1])
        self.assertIsNone(command("What is a voice assistant?"))

    def test_approval_priority(self):
        d=Dialogue()
        d.offer(["click"])
        self.assertEqual(d.accept("use Jenny"), ("voice",("use","Jenny")))
        self.assertEqual(d.pending,[])

    def test_failure(self):
        self.bank.preference.write_text("../unknown")
        self.assertEqual(Voices(self.dir,Path).name,"Amy")
        with patch.object(self.bank,"load",side_effect=OSError):
            self.bank.respond(command("use Alan"))
        self.assertEqual(self.bank.name,"Amy")
