import test_isolated  # noqa: F401 (first, so nothing real is touched)
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtCore import Qt,QRect,QPoint
from PySide6.QtTest import QTest
from companion import Companion, QApplication, fit
from live import Live
from avatar import COLORS


class BotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file=Path(folder.name)/"layout.json"
        self.bot=Companion(Live(),self.file)
        self.addCleanup(self.bot.close)
        self.bot.show()
        self.app.processEvents()

    def test_transparent_and_on_top(self):
        bot=self.bot
        for flag in [Qt.FramelessWindowHint,Qt.WindowStaysOnTopHint,Qt.WindowDoesNotAcceptFocus]:
            self.assertTrue(bot.windowFlags() & flag)
        self.assertTrue(bot.testAttribute(Qt.WA_ShowWithoutActivating))
        for state in COLORS:
            bot.live.state=state
            bot.live.level=.10
            image=bot.grab().toImage()
            self.assertEqual(image.pixelColor(1,1).alpha(),0)
            self.assertEqual(image.pixelColor(86,64).alpha(),255)
        bot.set_pass_through(True)
        self.assertTrue(bot.windowFlags() & Qt.WindowTransparentForInput)
        bot.set_pass_through(False)
        self.assertFalse(bot.windowFlags() & Qt.WindowTransparentForInput)

    def test_drag_mute_and_restore(self):
        bot=self.bot
        bot.move(200,200)
        QTest.mousePress(bot,Qt.LeftButton,pos=QPoint(85,60))
        QTest.mouseMove(bot,QPoint(120,95))
        QTest.mouseRelease(bot,Qt.LeftButton,pos=QPoint(85,60))
        self.assertEqual(bot.pos(),QPoint(235,235))
        bot.change_size(112)
        other=Companion(Live(),self.file)
        self.addCleanup(other.close)
        self.assertEqual(other.width(),112)
        self.assertEqual(other.pos(),bot.pos())
        QTest.mouseDClick(bot,Qt.LeftButton,pos=QPoint(56,47))
        self.assertTrue(bot.live.muted.is_set())
        bot.mic.trigger()
        self.assertFalse(bot.live.muted.is_set())

    def test_multiple_monitors(self):
        self.assertEqual(fit(QPoint(-2300,970),172,QRect(-1920,0,1920,1080)),QPoint(-1920,908))

    def test_all_icons(self):
        self.assertEqual(len(self.bot.skins),10)
        for name in self.bot.skins:
            self.bot.pick(name)
            self.assertTrue(self.bot.portrait.hasAlphaChannel())
            self.assertFalse(self.bot.grab().isNull())
        self.bot.pick("Pulse interface")
        self.assertTrue(self.bot.pulse)
        self.assertFalse(self.bot.grab().isNull())
        self.bot.pick("Animated Nova")
        self.assertFalse(self.bot.pulse)
