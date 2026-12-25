"""Non-activating desktop companion for Pilot Live."""
import ctypes
import html
import json
import logging
import math
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QPoint, QTimer, QPointF, QRectF
from PySide6.QtGui import QActionGroup, QColor, QCursor, QIcon, QPainter, QPixmap, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QLabel, QWidget, QMenu, QSystemTrayIcon

from avatar import Avatar, COLORS
from extras import SHOW, SWITCHES
import sticky
import access
import everyday
import prefs
from services import SITES, SETTINGS

POSITION = Path(__file__).resolve().parent/"robot-position.json"
SIZES = {"Tiny":112, "Small":172, "Large":246}


def fit(point,size,area):
    return QPoint(max(area.left(),min(point.x(),area.right()+1-size)),
                  max(area.top(),min(point.y(),area.bottom()+1-size)))


def hotkey(action, stop, write=lambda:None):
    """Ctrl+Alt+Space to talk and Ctrl+Alt+T to type, from any app. Windows sends them only to the thread that asked."""
    from ctypes import wintypes
    user = ctypes.WinDLL("user32")
    if not any(user.RegisterHotKey(None,1,0x4003,key) for key in (0x20,0x50)):  # Without repeats. Ctrl+Alt+P is the spare.
        logging.warning("The talk hotkey is used by another program")
        return
    user.RegisterHotKey(None,2,0x4003,0x54)
    message = wintypes.MSG()
    try:
        while not stop.is_set():
            while user.PeekMessageW(ctypes.byref(message),None,0,0,1):
                if message.message==0x0312:
                    (write if message.wParam==2 else action)()
            time.sleep(.03)
    finally:
        user.UnregisterHotKey(None,1)
        user.UnregisterHotKey(None,2)


def paced(text, share):
    """The sentence with the words that were already said in full color."""
    words = text.split()
    done = min(len(words),max(1,math.ceil(len(words)*share)))
    bright, dim = (html.escape(" ".join(part)) for part in (words[:done],words[done:]))
    return f'<span style="color:#f1f6ff">{bright}</span> <span style="color:{access.color("#93a2bd")}">{dim}</span>'


def movement(trick, t, size):
    """(x, y, turn, wide) of the robot while it dances, jumps, spins or waves, or None when it is done."""
    s, fade = math.sin, min(1,t*3)
    if trick=="dance" and t<7:
        return s(t*5.2)*size*.16*fade, -abs(s(t*5.2))*size*.13*fade, s(t*5.2)*13*fade, 1
    if trick=="spin" and t<1.8:
        return 0, -s(t/1.8*math.pi)*size*.1, 0, math.cos(t/1.8*4*math.pi)
    if trick=="jump" and t<1.5:
        return 0, -abs(s(t/1.5*2*math.pi))*size*.24, 0, 1
    if trick=="wave" and t<3:
        return 0, 0, s(t*4)*3, 1
    return None


class Bubble(QLabel):
    """Rounded note. A see-through top-level label doesn't draw its own background."""
    edge = "#2a3955"

    def paintEvent(self,event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            strong = prefs.get("contrast")
            p.setPen(QPen(QColor("#ffffff" if strong else self.edge),2 if strong else 1))
            p.setBrush(QColor(access.color("#101727")))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),10,10)
        super().paintEvent(event)


class Companion(QWidget):
    def __init__(self, live, path=POSITION):
        flags = (Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                 Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        super().__init__(None,flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWindowTitle("Pilot")
        self.live = live
        self.path = path
        self.drag = None
        self.dragged = False
        self.moving = None  # Where the robot is walking to, and what comes after that.
        self.avatar = Avatar()
        self.setFixedSize(SIZES["Small"],SIZES["Small"])
        self.home()
        try:
            x,y,size = json.loads(path.read_text())
            if all(isinstance(i,int) and abs(i)<100000 for i in (x,y)) and size in SIZES.values():
                self.setFixedSize(size,size)
                self.move(x,y)
                self.keep_visible()
        except (OSError,ValueError,TypeError):
            pass
        icon = QPixmap(96,96)
        icon.fill(Qt.transparent)
        with QPainter(icon) as painter:
            self.avatar.paint(painter,96,0,"listen",0)
        self.tray = QSystemTrayIcon(QIcon(icon),self)
        self.tray.setToolTip("Pilot • Right-click for controls")
        self.menu = QMenu(self)
        self.menu.setStyleSheet("""
        QMenu {background: #101727; color: #e3ecfc; border: 1px solid #334666;
               padding: 6px; font: 10pt 'Segoe UI';}
        QMenu::item {padding: 7px 26px; border-radius: 5px;}
        QMenu::item:selected {background: #233b56; color: #77f8fa;}
        QMenu::separator {background:#2a3955; height:1px; margin:5px;}
        """)
        self.settings = None  # The window, once it was opened.
        self.cat = self.arcade = self.code = None
        self.board = sticky.Board()
        SHOW.put(("notes",""))
        self.switches = {}
        self.menu.addAction("Settings…",self.open_settings)
        self.menu.addAction("Today…",lambda:self.open_settings("Today"))
        self.menu.addAction("Type to Pilot…",lambda:self.open_settings("Talk"))
        self.menu.addAction("Games…",self.open_games)
        self.pet = self.menu.addAction("Cat on the desktop",lambda:prefs.put("pet",self.pet.isChecked()))
        self.pet.setCheckable(True)
        self.menu.addSeparator()
        self.mic = self.menu.addAction("Mute",self.toggle_mute)
        self.wake_file = path.with_name("wake-name.txt")
        try:
            wake = self.wake_file.read_text().strip()!="off"
        except (OSError,UnicodeError):
            wake = True
        self.live.dialogue.wake = wake
        self.wake = self.menu.addAction("Only respond to “Pilot”")
        self.wake.setCheckable(True)
        self.wake.setChecked(wake)
        self.wake.toggled.connect(self.set_wake)
        self.look_file = path.with_name("screen-questions.txt")
        try:
            look = self.look_file.read_text().strip()!="off"
        except (OSError,UnicodeError):
            look = True
        self.live.dialogue.look = look
        self.look = self.menu.addAction("Allow screen questions")
        self.look.setCheckable(True)
        self.look.setChecked(look)
        self.look.toggled.connect(self.set_look)
        for label,attribute,name in (("Learn about me from chats","learn","learn-from-chats.txt"),("Look things up online","online","look-up-online.txt")):
            self.add_switch(label,attribute,path.with_name(name))
        self.captions = True
        self.shown = 0
        self.bubble = Bubble(None,flags | Qt.WindowTransparentForInput)
        self.bubble.setAttribute(Qt.WA_ShowWithoutActivating)
        self.bubble.setAttribute(Qt.WA_TranslucentBackground)
        self.bubble.setTextFormat(Qt.PlainText)
        self.bubble.setWordWrap(True)
        self.bubble.setFixedWidth(300)
        self.countdown = Bubble(None,flags | Qt.WindowTransparentForInput)
        self.countdown.setAttribute(Qt.WA_ShowWithoutActivating)
        self.countdown.setAttribute(Qt.WA_TranslucentBackground)
        self.countdown.setTextFormat(Qt.PlainText)
        self.countdown.edge = "#3f7f9a"
        self.next_timer, self.looked = None, 0.
        self.add_switch("Show what you heard","captions",path.with_name("captions.txt"),self)
        self.add_switch("Subtitles when you talk","subtitles",path.with_name("subtitles.txt"),self)
        self.default_icon = QIcon(icon)
        self.skin_file = path.with_name("robot-icon.txt")
        self.skins = {p.stem:p for p in sorted((POSITION.parent/"icons").glob("*.png"))}
        self.skin_actions = {}
        self.portrait = None
        chooser = self.menu.addMenu("Desktop icon")
        group = QActionGroup(chooser)
        for name in ["Animated Nova","Pulse interface",*self.skins]:
            thumb = self.default_icon if name not in self.skins else QIcon(str(self.skins[name]))
            action = chooser.addAction(thumb,name)
            action.setCheckable(True)
            group.addAction(action)
            action.triggered.connect(lambda checked=False,n=name:self.pick(n))
            self.skin_actions[name] = action
        try:
            saved = self.skin_file.read_text().strip()
        except (OSError,UnicodeError):
            saved = "Animated Nova"
        self.pick(saved,save=False)
        self.menu.addSeparator()
        for label,mapping in [("Accounts and apps",SITES),("Windows controls",SETTINGS)]:
            sub=self.menu.addMenu(label)
            for title,url in sorted(mapping.items()):
                sub.addAction(title.title(),lambda checked=False,u=url:os.startfile(u))
        self.menu.addSeparator()
        for label,size in SIZES.items():
            self.menu.addAction(label,lambda checked=False,n=size:self.change_size(n))
        self.menu.addAction("Move to bottom right",self.reset)
        self.pass_through = self.menu.addAction("Click through robot")
        self.pass_through.setCheckable(True)
        self.pass_through.setEnabled(QSystemTrayIcon.isSystemTrayAvailable())
        self.pass_through.toggled.connect(self.set_pass_through)
        self.menu.addSeparator()
        self.menu.addAction("Quit Pilot",self.close)
        self.menu.aboutToShow.connect(self.update_menu)
        self.tray.setContextMenu(self.menu)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)
        if os.name=="nt" and QApplication.platformName()=="windows":
            threading.Thread(target=hotkey,args=(self.talk,live.stop,self.write),daemon=True).start()
        QApplication.instance().screenRemoved.connect(self.keep_visible)

    def open_settings(self, page="General"):
        if self.settings is None:
            from settings_window import Settings
            self.settings = Settings(self)
        self.settings.open(page)

    def open_games(self, name=""):
        if self.arcade is None:
            from games import Arcade
            self.arcade = Arcade(self)
        self.arcade.open(name)

    def show_code(self, text):
        """A QR code in a small window of its own."""
        from codes import Code
        if self.code is not None:
            self.code.close()
        self.code = Code(text)
        self.code.show()

    def look_after_cat(self):
        """Bring the cat in or send it away, as chosen by voice, menu or settings."""
        wanted = prefs.get("pet")
        if wanted and self.cat is None:
            from cat import Cat
            self.cat = Cat(self)
            self.cat.show()
        elif not wanted and self.cat is not None:
            self.cat.timer.stop()
            self.cat.close()
            self.cat.deleteLater()
            self.cat = None
        while not SHOW.empty():
            kind, what = SHOW.get()
            if kind=="game":
                self.open_games(what)
            elif kind=="qr":
                self.show_code(what)
            elif kind=="notes":
                self.board.refresh()
            elif self.cat:
                self.cat.act(what)

    def pick(self, name, save=True):
        image = QPixmap(str(self.skins[name])) if name in self.skins else None
        self.pulse = name=="Pulse interface"
        if self.pulse:
            self.portrait=None
            self.tray.setIcon(self.default_icon)
        elif image is None or image.isNull():
            name = "Animated Nova"
            self.portrait = None
            self.tray.setIcon(self.default_icon)
        else:
            self.portrait = image.scaled(512,512,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            self.tray.setIcon(QIcon(self.portrait))
        self.skin_actions[name].setChecked(True)
        if save:
            try:
                self.skin_file.write_text(name)
            except OSError:
                pass
        self.update()

    def talk(self):
        """The hotkey: stop talking and listen, also when the microphone was muted."""
        if self.live.muted.is_set():
            self.live.muted.clear()
        self.live.call()

    def write(self):
        """The other hotkey: type instead of talking."""
        self.live.page = "Talk"

    def show_caption(self):
        """Subtitles while Pilot talks, and otherwise what it heard for a few seconds. Never saved."""
        said, start, length = self.live.subtitle
        said = re.sub(r"<[^>]*>","",said).strip()
        if said and self.subtitles and self.isVisible() and self.live.state=="speak":
            share = (time.monotonic()-start)/max(.3,length-.2)
            text = paced(said,share)
            if self.shown!=text:
                self.bubble.setTextFormat(Qt.RichText)
                if not isinstance(self.shown,str):
                    self.bubble.edge = "#68ffcc"
                    self.resize_bubble()
                    self.bubble.setStyleSheet("QLabel {padding:10px 14px; font:%dpt 'Segoe UI';}" % prefs.get("subtitle"))
                self.shown = text
                self.bubble.setText(text)
                self.bubble.adjustSize()
            self.place_bubble()
            return
        who, text, when = self.live.caption
        age = time.monotonic()-when
        wanted = bool(text) and (self.captions or who=="alarm") and self.isVisible() and age<(4 if who=="missed" else 7)
        if not wanted:
            if self.bubble.isVisible():
                self.bubble.hide()
            return
        if self.shown!=self.live.caption:
            self.shown = self.live.caption
            missed = who=="missed"
            self.bubble.setTextFormat(Qt.PlainText)
            self.bubble.setText(f"I heard: “{text}”\nSay “Pilot” first if that was for me." if missed else "⏰ "+text if who=="alarm" else f"“{text}”")
            self.bubble.edge = "#2a3955" if missed else "#ffb347" if who=="alarm" else "#3f7f9a"
            self.resize_bubble()
            self.bubble.setStyleSheet("QLabel {color:%s; padding:9px 12px; font:%dpt 'Segoe UI';}" % (access.color("#93a2bd" if missed else "#e3ecfc"),prefs.get("subtitle")+4 if who=="alarm" else max(9,prefs.get("subtitle")-1)))
            self.bubble.adjustSize()
        self.place_bubble()

    def show_timer(self):
        """How long the next timer still runs, below the robot."""
        now = time.time()
        if time.monotonic()>=self.looked:
            self.looked = time.monotonic()+1.5
            try:
                self.next_timer = everyday.next_timer() if prefs.get("countdown") else None
            except (OSError,sqlite3.Error):
                self.next_timer = None
        if not self.next_timer or not self.isVisible() or not 0<self.next_timer[1]-now<=6*3600:
            if self.countdown.isVisible():
                self.countdown.hide()
            return
        label, due = self.next_timer
        left = math.ceil(due-now)
        text = "⏱ "+(f"{left//3600}:{left//60%60:02}:{left%60:02}" if left>=3600 else f"{left//60}:{left%60:02}")+(f"  {label[:18]}" if label else "")
        if self.countdown.text()!=text:
            self.countdown.setStyleSheet("QLabel {color:%s; padding:5px 11px; font:%dpt 'Segoe UI';}" % (access.color("#e3ecfc"),max(10,prefs.get("subtitle"))))
            self.countdown.setText(text)
            self.countdown.adjustSize()
        area = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).availableGeometry()
        y = self.y()+self.height()+2
        self.countdown.move(max(area.left(),min(self.x()+(self.width()-self.countdown.width())//2,area.right()-self.countdown.width())),y if y+self.countdown.height()<=area.bottom() else self.y()-self.countdown.height()-2)
        if not self.countdown.isVisible():
            self.countdown.show()

    def resize_bubble(self):
        self.bubble.setFixedWidth(round(300*max(1,prefs.get("subtitle")/11)))

    def place_bubble(self):
        area = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).availableGeometry()
        x = self.x()-self.bubble.width()-6
        if x<area.left():
            x = min(self.x()+self.width()+6,area.right()-self.bubble.width())
        self.bubble.move(x,max(area.top(),min(self.y()+self.height()//3,area.bottom()-self.bubble.height())))
        if not self.bubble.isVisible():
            self.bubble.show()

    def perform(self):
        """Walks move the window. Other tricks are drawn in paintEvent."""
        trick, start = self.live.trick
        if prefs.get("still") and trick:
            self.live.trick = trick, start = ("",0)
        if trick in ("come here","take a walk","go home"):
            self.live.trick = ("",0)
            area = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).availableGeometry()
            corner = QPoint(area.right()-self.width()-10,area.bottom()-self.height()-12)
            stops = {"come here":[QCursor.pos()-QPoint(self.width()//2,self.height()+24)],"go home":[corner],
                     "take a walk":[QPoint(area.left()+20,corner.y()),self.pos()]}[trick]
            self.moving = [fit(p,self.width(),(QApplication.screenAt(p) or QApplication.primaryScreen()).availableGeometry()) for p in stops]
        if self.moving and self.drag is None:
            left = self.moving[0]-self.pos()
            distance = math.hypot(left.x(),left.y())
            step = 13
            if distance<=step:
                self.move(self.moving.pop(0))
                if not self.moving:
                    self.save()
            else:
                self.move(self.pos()+QPoint(round(left.x()/distance*step),round(left.y()/distance*step)))

    def tick(self):
        while not SWITCHES.empty():
            name, on = SWITCHES.get()
            (self.wake if name=="wake" else self.switches[name]).setChecked(on)
        if self.live.page:  # Asked for by voice.
            page, self.live.page = self.live.page, None
            self.open_settings(page)
        self.look_after_cat()
        self.perform()
        self.show_caption()
        self.show_timer()
        active = self.live.state=="speak" or self.live.level>.005 or self.moving or self.live.trick[0]
        rate = 33 if active and not prefs.get("still") else 65
        if self.timer.interval()!=rate:
            self.timer.setInterval(rate)
        self.update()

    def home(self):
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.right()-self.width()-10,area.bottom()-self.height()-12)

    def reset(self):
        self.home()
        self.save()

    def save(self):
        try:
            self.path.write_text(json.dumps([self.x(),self.y(),self.width()]))
        except OSError:
            pass

    def keep_visible(self,*_):
        screen = QApplication.screenAt(self.geometry().center())
        if screen:
            self.move(fit(self.pos(),self.width(),screen.availableGeometry()))
        else:
            self.home()

    def change_size(self,size):
        center = self.geometry().center()
        self.setFixedSize(size,size)
        self.move(center-QPoint(size//2,size//2))
        self.keep_visible()
        self.save()

    def update_menu(self):
        self.pet.setChecked(prefs.get("pet"))
        self.mic.setText("Resume listening" if self.live.muted.is_set() else "Mute microphone")

    def set_pass_through(self,enabled):
        pos=self.pos()
        self.setWindowFlag(Qt.WindowTransparentForInput,enabled)
        self.move(pos)
        self.show()
        self.live.window=int(self.winId())

    def set_wake(self,enabled):
        self.live.dialogue.wake=enabled
        try:
            self.wake_file.write_text("on" if enabled else "off")
        except OSError:
            pass

    def add_switch(self,label,attribute,file,owner=None):
        """A remembered on/off menu entry for one Dialogue setting. On by default."""
        try:
            enabled = file.read_text().strip()!="off"
        except (OSError,UnicodeError):
            enabled = True
        owner = owner or self.live.dialogue
        setattr(owner,attribute,enabled)
        action = self.menu.addAction(label)
        action.setCheckable(True)
        action.setChecked(enabled)
        def changed(on):
            setattr(owner,attribute,on)
            try:
                file.write_text("on" if on else "off")
            except OSError:
                pass
        action.toggled.connect(changed)
        self.switches[attribute] = action

    def set_look(self,enabled):
        self.live.dialogue.look=enabled
        try:
            self.look_file.write_text("on" if enabled else "off")
        except OSError:
            pass

    def toggle_mute(self):
        self.live.generation+=1
        self.live.dialogue.sleep()
        self.live.buffered=[]
        if self.live.muted.is_set():
            self.live.muted.clear()
        else:
            self.live.muted.set()
        self.update()

    def paintEvent(self,event):
        state = "mute" if self.live.muted.is_set() else self.live.state
        with QPainter(self) as painter:
            trick, start = self.live.trick
            pose = movement(trick,time.monotonic()-start,self.width()) if trick else None
            self.avatar.waving = pose is not None and trick=="wave"
            mood, when = self.live.feeling
            self.avatar.mood = mood if state=="speak" or state in ("listen","wait") and time.monotonic()-when<6 else "neutral"
            if pose:
                x,y,turn,wide = pose
                painter.translate(self.width()/2+x,self.height()*.62+y)
                painter.rotate(turn)
                painter.scale(.8*(wide if abs(wide)>.05 else .05),.8)
                painter.translate(-self.width()/2,-self.height()*.5)
            elif trick and trick not in ("come here","take a walk","go home"):
                self.live.trick = ("",0)
            elif self.moving:  # Small steps.
                painter.translate(self.width()/2,self.height())
                painter.rotate(5*math.sin(time.monotonic()*13))
                painter.translate(-self.width()/2,-self.height())
            if self.pulse:
                self.draw_pulse(painter,state)
                return
            if self.portrait is None:
                self.avatar.paint(painter,self.width(),0 if prefs.get("still") else time.monotonic(),state,self.live.level)
                return
            painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            w = self.width()
            dims = self.portrait.size().scaled(w,w-18,Qt.KeepAspectRatio)
            painter.drawPixmap((w-dims.width())//2,0,dims.width(),dims.height(),self.portrait)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#13172f"))
            painter.drawRoundedRect(w//2-20,w-18,40,18,9,9)
            painter.setBrush(QColor(COLORS[state]))
            for j in range(-2,3):
                h = 4+round((3-abs(j))*3*min(1,self.live.level*10))
                painter.drawRoundedRect(w//2+j*6-2,w-9-h//2,4,h,2,2)

    def draw_pulse(self,p,state):
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width()/200,self.width()/200)
        p.translate(100,100)
        t=0 if prefs.get("still") else time.monotonic()
        accent=QColor(COLORS[state])
        a=min(1.,self.live.level*11) if state!="mute" else 0
        lens=QRadialGradient(-15,-24,106)
        lens.setColorAt(0,QColor("#27486b"))
        lens.setColorAt(.52,QColor("#0d1933"))
        lens.setColorAt(1,QColor("#07091b"))
        p.setBrush(lens)
        p.setPen(QPen(QColor("#405280"),2))
        p.drawEllipse(QPointF(),76,76)
        p.setBrush(Qt.NoBrush)
        for r,rate,col in [(82,34,accent),(90,-24,QColor("#9581ff"))]:
            p.setPen(QPen(col,3,Qt.SolidLine,Qt.RoundCap))
            for i in range(3):
                p.drawArc(QRectF(-r,-r,2*r,2*r),int((rate*t%360+120*i)*16),72*16)
        for i in range(60):
            p.rotate(6)
            p.setPen(QPen(accent if i%5==0 else QColor("#536888"),1.5))
            p.drawLine(0,62,0,69 if i%5==0 else 65)
        p.setPen(QPen(accent,6,Qt.SolidLine,Qt.RoundCap))
        for i in range(-5,6):
            h=(1-abs(i)/6)*(8+5*math.sin(i+t*3)+a*(15+12*math.cos(i*1.7+t*12)))
            p.drawLine(QPointF(i*8,-h),QPointF(i*8,h))

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.drag=event.globalPosition().toPoint()-self.pos()
            self.pressed=event.globalPosition().toPoint()
            self.dragged=False
            self.moving=None
        elif event.button()==Qt.RightButton:
            self.menu.popup(event.globalPosition().toPoint())

    def mouseMoveEvent(self,event):
        if self.drag is not None and event.buttons() & Qt.LeftButton:
            if (event.globalPosition().toPoint()-self.pressed).manhattanLength()>5:
                self.dragged=True
            if self.dragged:
                self.move(event.globalPosition().toPoint()-self.drag)

    def mouseReleaseEvent(self,event):
        if self.drag is not None:
            self.drag=None
            if not self.dragged:  # A plain click stops any reply and listens.
                self.live.call()
                return
            self.keep_visible()
            self.save()

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.toggle_mute()

    def closeEvent(self,event):
        self.live.stop.set()
        self.countdown.close()
        if self.settings:
            self.settings.close()
        if self.arcade:
            self.arcade.close()
        if self.cat:
            self.cat.timer.stop()
            self.cat.close()
        self.tray.hide()
        self.save()
        event.accept()
        QApplication.instance().quit()
