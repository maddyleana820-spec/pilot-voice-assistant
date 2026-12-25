"""A window with a QR code, for sending a link or text to a phone."""
import segno
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget


class Picture(QWidget):
    def __init__(self, text):
        super().__init__()
        self.rows = [bytes(row) for row in segno.make(text,error="m",micro=False).matrix]
        self.setFixedSize(340,340)
        self.setAccessibleName("QR code")

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(),QColor("white"))  # Phones need dark on light, with a border.
        count = len(self.rows)
        size = self.width()//(count+8)
        edge = (self.width()-size*count)//2
        for y, row in enumerate(self.rows):
            for x, dark in enumerate(row):
                if dark:
                    p.fillRect(edge+x*size,edge+y*size,size,size,QColor("black"))


class Code(QWidget):
    def __init__(self, text):
        super().__init__(None,Qt.Tool|Qt.WindowStaysOnTopHint)
        self.setWindowTitle("Pilot QR code")
        self.setStyleSheet("QWidget {background:#101828;color:#e8eefc;font:10pt 'Segoe UI';}")
        said = QLabel(text if len(text)<120 else text[:117]+"…")
        said.setTextFormat(Qt.PlainText)
        said.setWordWrap(True)
        said.setMaximumWidth(340)
        box = QVBoxLayout(self)
        box.addWidget(Picture(text),alignment=Qt.AlignHCenter)
        box.addWidget(said)
        box.addWidget(QLabel("Made on this computer. Press Esc to close."))
        self.adjustSize()
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.center()-self.rect().center())

    def keyPressEvent(self, event):
        if event.key()==Qt.Key_Escape:
            self.close()