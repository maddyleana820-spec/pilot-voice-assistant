"""What all arcade games share: the size of the board, the colors and the base class."""
from PySide6.QtGui import QColor

SIDE = 480
GOOD, LINE, TEXT = QColor("#35b7c4"), QColor("#22304b"), QColor("#e3ecfc")


class Game:
    rate, help, over = 0, "", ""

    def __init__(self):
        self.score = 0
        self.over = ""  # What to show when it has ended.

    def key(self, key): pass
    def click(self, x, y): pass
    def flag(self, x, y): pass  # The right mouse button.
    def pointer(self, x): pass
    def step(self): pass
