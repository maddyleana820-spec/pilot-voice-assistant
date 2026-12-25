import test_isolated  # noqa: F401 (first, so nothing real is touched)
import unittest
from unittest.mock import Mock, patch
import commands as c
from pilot import Pilot


class TestPilot(unittest.TestCase):
    def setUp(self):
        import commands
        p = patch.object(commands,"_model","a-model")  # Otherwise the first test would look for the installed models.
        p.start()
        self.addCleanup(p.stop)

    def test_direct(self):
        for cmd in c.COMMANDS:
            self.assertEqual(c.direct(cmd), cmd)
        self.assertEqual(c.plan("Please open Calculator.", True), (["open calculator"], "", True))
        self.assertEqual(c.direct("Type Hi there!"), "type Hi there!")
        self.assertFalse(c.plan("close window", False)[2])

    def test_rejection(self):
        for cmd in ["open cmd", "open calculator && exit", "move up 1501", "do not click"]:
            self.assertIsNone(c.direct(cmd))
        with self.assertRaises(ValueError):
            c.direct("type hello\nexit")
        for actions in [["click"]*6, ["run cmd"], ["type x"], "click", [42]]:
            with self.assertRaises(ValueError):
                c.validate({"actions": actions})

    def test_input(self):
        gui = Mock()
        c.execute("move left 100", gui)
        gui.moveRel.assert_called_once_with(-100, 0, duration=0.2)
        c.execute("switch windows", gui)
        gui.hotkey.assert_called_once_with("alt", "tab")
        with self.assertRaises(ValueError):
            c.execute("run program", gui)

    def test_preview(self):
        app = Pilot.__new__(Pilot)
        app.stream = None
        app.status = Mock()
        app.preview = Mock()
        app.preview_request = True
        app.fast = True
        app.ready(c.plan("open calculator", False))
        self.assertEqual(app.phase, "idle")
        self.assertEqual(app.pending, [])
        app.preview_request = False
        app.preview.get.return_value = False
        app.ready(c.plan("click", False))
        self.assertEqual(app.phase, "approve")

    @patch("commands.http.client.HTTPConnection")
    def test_local(self, conn):
        response = conn.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"message":{"content":"{\\"actions\\":[\\"open calculator\\"]}"}}'
        self.assertEqual(c.plan("bring up the calculator", True), (["open calculator"], "", True))
        conn.assert_called_once_with("127.0.0.1", 11434, timeout=60)

    def test_shortcut_requires_approval(self):
        with patch.dict(c.SHORTCUTS, {"open example": "Example.lnk"}):
            self.assertEqual(c.plan("Open Example", False), (["open example"], "", False))
            with self.assertRaises(ValueError):
                c.validate({"actions": ["open example"]})
