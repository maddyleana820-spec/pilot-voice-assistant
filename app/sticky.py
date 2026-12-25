"""Sticky notes on the desktop, made by voice. They can be dragged, edited and closed, and come back after a restart."""
from contextlib import closing
import re

import organizer

COLORS = (("#fff3a3","yellow"),("#ffc9d6","pink"),("#c4f0c5","green"),("#c3e4ff","blue"),("#ffd9ae","orange"),("#e2d1ff","purple"))
MOST = 12


def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS stickies (id INTEGER PRIMARY KEY, text TEXT, color TEXT, x INTEGER, y INTEGER, hidden INTEGER DEFAULT 0)")
    return con


def notes():
    with closing(_db()) as con:
        return con.execute("SELECT id,text,color,x,y,hidden FROM stickies ORDER BY id").fetchall()


def change(query, *values):
    with closing(_db()) as con:
        return con.execute(query,values).rowcount


def _show():
    import extras
    extras.SHOW.put(("notes",""))


def do_sticky_add(text, color=""):
    if len(notes())>=MOST:
        return f"There are {MOST} sticky notes already. Remove one first."
    known = {name:code for code,name in COLORS}
    text = text[:1].upper()+text[1:500]
    change("INSERT INTO stickies(text,color) VALUES (?,?)",text,known.get(color) or COLORS[len(notes())%len(COLORS)][0])
    _show()
    return "It's on your desktop."


def do_sticky_read():
    said = [text.strip() for _,text,_,_,_,_ in notes() if text.strip()]
    return f"Your sticky notes: {'. '.join(said)}." if said else "You have no sticky notes."


def do_sticky_hide(hidden):
    count = change("UPDATE stickies SET hidden=?",int(hidden))
    _show()
    return ("They're out of the way. Say, show my sticky notes, to bring them back." if hidden else "Here they are.") if count else "You have no sticky notes."


def do_sticky_drop(words=""):
    wanted = set(re.findall(r"\w+",words.lower()))-{"the","about","with","my","a","to"}
    gone = [n for n in notes() if not wanted or wanted<=set(re.findall(r"\w+",n[1].lower()))]
    if not gone:
        return f"I don't see a sticky note about {words}." if words else "You have no sticky notes."
    if words:
        gone = gone[:1]
    for note in gone:
        change("DELETE FROM stickies WHERE id=?",note[0])
    _show()
    return f"Removed: {gone[0][1][:80]}." if len(gone)==1 else f"All {len(gone)} sticky notes are gone."


def request(t, key):
    """(name, details) for one of these requests, or None."""
    colors = "|".join(name for _,name in COLORS)
    m = re.fullmatch(r"(?:(?:make|create|add|put|stick|write|leave)(?: me| up)? |new )(?:an? |another )?(?:("+colors+r") )?(?:sticky(?: note)?|post-?it(?: note)?|desktop note)(?: (?:up )?on (?:my |the )?(?:desktop|screen))?(?: (?:saying|that says|to|about|with|for|called))?[:,]? (.{2,500})",t,re.I)
    if m:
        return "sticky_add",(m[2],(m[1] or "").lower())
    m = re.fullmatch(r"(?:stick|pin|put) (.{2,300}) (?:on|to) (?:my |the )?(?:desktop|a sticky note)(?: as a (?:sticky )?note)?",t,re.I)
    if m and (re.search(r"stick|pin",key) and not re.fullmatch(r"(?:this|that|it|this window|the window|the file.*|the shortcut.*)",m[1],re.I)):
        return "sticky_add",(m[1],"")
    if re.fullmatch(r"(?:read|what's on|what do|tell me)(?: me)? my sticky notes(?: say)?",key):
        return "sticky_read",()
    if re.fullmatch(r"(?:hide|put away) (?:my |the |all )*sticky notes",key):
        return "sticky_hide",(True,)
    if re.fullmatch(r"(?:show|bring back|open)(?: me)? (?:my |the |all )*sticky notes",key):
        return "sticky_hide",(False,)
    if re.fullmatch(r"(?:remove|delete|clear|close|throw away) (?:my |the |all )*sticky notes",key):
        return "sticky_drop",()
    m = re.fullmatch(r"(?:remove|delete|close|throw away) (?:my |the )?sticky note (?:about |with |saying )?(.{2,60})|(?:remove|delete|close|throw away) (?:my |the )?(.{2,60}?) sticky note",key)
    if m:
        return "sticky_drop",(m[1] or m[2],)


class Board:
    """The notes that are open, kept the same as the saved ones."""
    def __init__(self):
        self.open = {}

    def refresh(self):
        saved = {n[0]:n for n in notes() if not n[5]}
        for i in [i for i in self.open if i not in saved]:
            self.open.pop(i).leave()
        for i, note in saved.items():
            if i not in self.open:
                self.open[i] = make(note,len(self.open),self)
                self.open[i].show()

    def close(self):
        for note in self.open.values():
            note.leave()
        self.open = {}


def make(note, place, board):
    """The window of one note. Qt is only loaded when there is a note to show."""
    from PySide6.QtCore import QPoint, Qt, QTimer
    from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

    class Note(QWidget):
        def __init__(self):
            super().__init__(None,Qt.Tool|Qt.FramelessWindowHint)
            self.number, text, color, x, y, _ = note
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WA_StyledBackground)
            self.setWindowTitle("Pilot sticky note")
            color = color if any(color==c for c,_ in COLORS) else COLORS[0][0]
            self.setStyleSheet(f"QWidget {{background:{color}; color:#1d2230;}} QPlainTextEdit {{border:none; font:11pt 'Segoe UI';}} QLabel {{color:#4c5264; font:9pt 'Segoe UI';}} "
                               "QPushButton {border:none; font:12pt 'Segoe UI'; padding:0 6px;} QPushButton:hover, QPushButton:focus {background:#1d2230; color:#ffffff;}")
            self.setFixedSize(220,190)
            top = QHBoxLayout()
            top.setContentsMargins(8,2,2,0)
            top.addWidget(QLabel("Drag here to move"),1)
            away = QPushButton("×")
            away.setAccessibleName("Remove this note")
            away.setToolTip("Remove this note")
            away.clicked.connect(self.remove)
            top.addWidget(away)
            self.edit = QPlainTextEdit(text)
            self.edit.setAccessibleName("Sticky note")
            self.edit.setTabChangesFocus(True)
            self.wait = QTimer(self)
            self.wait.setSingleShot(True)
            self.wait.timeout.connect(self.keep)
            self.edit.textChanged.connect(lambda:self.wait.start(600))
            box = QVBoxLayout(self)
            box.setContentsMargins(0,0,0,6)
            box.setSpacing(0)
            box.addLayout(top)
            box.addWidget(self.edit)
            self.grip = None
            area = QApplication.primaryScreen().availableGeometry()
            spot = QPoint(x,y) if x is not None and y is not None else QPoint(area.left()+30+place%4*236,area.top()+30+place//4*206)
            if not any(s.availableGeometry().contains(spot+QPoint(40,10)) for s in QApplication.screens()):
                spot = area.topLeft()+QPoint(30,30)  # Its screen is gone.
            self.move(spot)

        def mousePressEvent(self, event):
            self.grip = event.globalPosition().toPoint()-self.pos()

        def mouseMoveEvent(self, event):
            if self.grip is not None:
                self.move(event.globalPosition().toPoint()-self.grip)

        def mouseReleaseEvent(self, _):
            self.grip = None
            change("UPDATE stickies SET x=?,y=? WHERE id=?",self.x(),self.y(),self.number)

        def keep(self):
            change("UPDATE stickies SET text=? WHERE id=?",self.edit.toPlainText()[:2000],self.number)

        def remove(self):
            change("DELETE FROM stickies WHERE id=?",self.number)
            board.refresh()

        def leave(self):
            if self.wait.isActive():
                self.wait.stop()
                self.keep()
            self.close()
            self.deleteLater()

    return Note()