"""A small cat that lives on the desktop. It strolls, naps, plays and likes to be petted. Drawn here, without image files."""
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

import mind
import prefs

FUR, DARK, LIGHT, PINK, EYE, COLLAR = map(QColor,("#6b7897","#4c5775","#dfe6f5","#ff9fc6","#9dfbe6","#2fb5c4"))
WIDTH, HEIGHT = 168, 142


def paint_cat(p, pose, t, happy=False, look=0.):
    """One cat of 200 by 160 units, facing right."""
    p.setRenderHint(QPainter.Antialiasing)
    round_pen = lambda color,width:QPen(color,width,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin)
    walking = pose in ("walk","chase")
    pace = 15 if pose=="chase" else 8
    asleep = pose=="nap"
    sitting = pose in ("sit","eat","happy","wash")
    bob = abs(math.sin(t*pace))*3 if walking else math.sin(t*(1.3 if asleep else 2.2))*1.2
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0,0,0,45))
    p.drawEllipse(QPointF(98,151),58,6)
    # Tail
    tail = QPainterPath()
    if asleep:
        tail.moveTo(46,132)
        tail.cubicTo(30,152,80,156,120,148)
    else:
        sway = math.sin(t*(4 if happy or walking else 1.6))*13
        base = QPointF(52,122 if sitting else 98-bob)
        tail.moveTo(base)
        tail.cubicTo(base.x()-34,base.y()+4,base.x()-38+sway*.4,base.y()-34,base.x()-22+sway,base.y()-54)
    p.setBrush(Qt.NoBrush)
    p.setPen(round_pen(DARK,13))
    p.drawPath(tail)
    p.setPen(Qt.NoPen)
    if asleep:
        p.setBrush(FUR)
        p.drawEllipse(QRectF(38,98-bob,116,54+bob))
        head = QPointF(142,120-bob*.5)
    elif sitting:
        p.setBrush(FUR)
        path = QPainterPath(QPointF(98,72))
        path.cubicTo(40,82,34,150,62,151)
        path.lineTo(134,151)
        path.cubicTo(146,130,140,86,122,72)
        p.drawPath(path)
        p.setBrush(LIGHT)
        p.drawEllipse(QRectF(104,92,28,48))
        for x in (104,126):
            p.drawRoundedRect(QRectF(x-10,143,22,10),5,5)
        head = QPointF(118,60+bob+(26+4*math.sin(t*9) if pose=="eat" else 0))
    else:
        for i,(x,color) in enumerate(((66,DARK),(122,DARK),(76,FUR),(132,FUR))):
            p.save()
            p.translate(x,112-bob)
            p.rotate(math.sin(t*pace+(0,math.pi,math.pi,0)[i])*26 if walking else 0)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(-7,-6,14,45),7,7)
            p.setBrush(LIGHT)
            p.drawRoundedRect(QRectF(-7,30,16,10),5,5)
            p.restore()
        p.setBrush(FUR)
        p.drawRoundedRect(QRectF(46,82-bob,104,46),23,23)
        p.setBrush(DARK)
        for x in (74,92,110):
            p.drawRoundedRect(QRectF(x,82-bob,7,17),3.5,3.5)
        head = QPointF(148,72-bob)
    # Head
    p.translate(head)
    p.rotate(18 if asleep else 9*math.sin(t*7) if pose=="happy" else 3*math.sin(t*1.1))
    for side in (-1,1):
        twitch = 5*max(0,math.sin(t*1.7+side)-.93)*14
        ear = QPainterPath(QPointF(side*30,-10))
        ear.lineTo(side*(29+twitch),-44)
        ear.lineTo(side*7,-27)
        ear.closeSubpath()
        p.setPen(round_pen(FUR,5))
        p.setBrush(FUR)
        p.drawPath(ear)
        inner = QPainterPath(QPointF(side*25,-17))
        inner.lineTo(side*(26+twitch*.8),-36)
        inner.lineTo(side*13,-26)
        inner.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(PINK)
        p.drawPath(inner)
    p.setBrush(FUR)
    p.drawEllipse(QPointF(0,0),35,30)
    p.setBrush(DARK)
    for x in (-8,0,8):
        p.drawRoundedRect(QRectF(x-2,-30,4,12 if x else 15),2,2)
    p.setBrush(LIGHT)
    p.drawEllipse(QPointF(0,13),19,13)
    blink = abs((t+.9)%4.3-2.15)<.07
    for side in (-1,1):
        if asleep or blink or happy:
            p.setBrush(Qt.NoBrush)
            p.setPen(round_pen(QColor("#1c2438"),3.2))
            p.drawArc(QRectF(side*15-7,-6,14,11),(180 if asleep or blink else 0)*16,180*16)
            p.setPen(Qt.NoPen)
        else:
            p.setBrush(EYE)
            p.drawEllipse(QPointF(side*15,-1),8,9)
            p.setBrush(QColor("#141a2a"))
            p.drawEllipse(QPointF(side*15+look*3.4,-1),3.6 if pose!="chase" else 5.6,7)
            p.setBrush(QColor(255,255,255,230))
            p.drawEllipse(QPointF(side*15+look*3-2,-5),2,2)
    p.setBrush(PINK)
    p.drawEllipse(QPointF(0,8),3.8,2.8)
    p.setBrush(Qt.NoBrush)
    p.setPen(round_pen(QColor("#1c2438"),2))
    p.drawArc(QRectF(-9,9,9,7),180*16,180*16)
    p.drawArc(QRectF(0,9,9,7),180*16,180*16)
    p.setPen(round_pen(QColor(235,240,255,190),1.4))
    for side in (-1,1):
        for dy in (-2,4):
            p.drawLine(QPointF(side*20,12+dy*.6),QPointF(side*43,9+dy*2))
    if not asleep:
        p.setPen(round_pen(COLLAR,6))
        p.drawArc(QRectF(-24,6,48,25),200*16,140*16)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffd166"))
        p.drawEllipse(QPointF(0,33),5,5)
    p.restore()


class Cat(QWidget):
    def __init__(self, robot):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus|Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(WIDTH,HEIGHT)
        self.setMouseTracking(True)
        self.robot = robot
        self.pose, self.until, self.goal, self.facing = "sit", time.monotonic()+6, None, -1
        self.x = 0.
        self.hearts, self.strokes, self.ball = [], 0, None
        self.drag, self.dragged = None, False
        self.checked = self.stepped = time.monotonic()
        self.hidden = False  # Out of the way of a full-screen game or film.
        self.menu = QMenu(self)
        self.menu.setStyleSheet(robot.menu.styleSheet())
        for label, action in (("Feed","feed"),("Throw the ball","ball"),("Chase the mouse","chase"),("Nap","nap"),("Send away","hide")):
            self.menu.addAction(label,lambda checked=False,a=action:self.act(a))
        area = self.area()
        self.x = float(max(area.left(),area.right()-robot.width()-WIDTH-60))
        self.move(round(self.x),area.bottom()-HEIGHT+1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(33)

    def area(self):
        return (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).availableGeometry()

    def do(self, pose, seconds=6., goal=None):
        self.pose, self.until, self.goal = pose, time.monotonic()+seconds, goal
        if pose!="walk" and pose!="chase":
            self.ball = None

    def act(self, action):
        """Something the user asked for, by voice or from the menu."""
        area = self.area()
        if action=="feed":
            prefs.put("petfed",round(time.time()))
            self.do("eat",5)
        elif action=="stroke":
            self.love()
        elif action=="come":
            spot = QCursor.pos()
            screen = (QApplication.screenAt(spot) or QApplication.primaryScreen()).availableGeometry()
            if screen!=area:
                self.x = float(screen.left())
                self.move(round(self.x),screen.bottom()-HEIGHT+1)
            self.do("walk",30,min(max(screen.left(),spot.x()-WIDTH/2),screen.right()-WIDTH))
        elif action=="chase":
            self.do("chase",20)
        elif action=="ball":
            goal = random.uniform(area.left(),max(area.left()+1,area.right()-WIDTH))
            self.do("walk",30,goal)
            self.ball = goal
        elif action=="nap":
            self.do("nap",600)
        elif action in ("wake","stop"):
            self.do("sit",8)
        elif action=="hide":
            prefs.put("pet",False)
            self.hide()

    def love(self):
        self.do("happy",2.5)
        self.hearts.append((time.monotonic(),random.uniform(-26,26)))
        self.hearts = self.hearts[-6:]

    def decide(self):
        """What a cat would do next."""
        lively = prefs.get("petlife")=="lively"
        if mind.idle()>240:
            return self.do("nap",30)
        choice = random.choices(("sit","walk","wash","nap","chase"),(4,3,2,1,1 if lively else 0) if lively else (6,1.5,2,2.5,0))[0]
        if choice=="walk":
            area = self.area()
            goal = min(max(area.left(),self.x+random.choice((-1,1))*random.uniform(150,650)),area.right()-WIDTH)
            return self.do("walk",40,goal)
        self.do(choice,{"sit":random.uniform(6,20),"wash":5,"nap":random.uniform(25,70),"chase":8}[choice])

    def step(self):
        now = time.monotonic()
        passed, self.stepped = min(.1,now-self.stepped), now
        if now-self.checked>2:
            self.checked = now
            hide = not mind.undisturbed()
            if hide!=self.hidden:
                self.hidden = hide
                self.setVisible(not hide and self.robot.isVisible())
        if self.hidden or self.drag is not None:
            return
        area = self.area()
        if self.pose=="chase":
            self.goal = min(max(area.left(),QCursor.pos().x()-WIDTH/2),area.right()-WIDTH)
        if self.pose in ("walk","chase") and self.goal is not None:
            left = self.goal-self.x
            if abs(left)>4:
                self.facing = 1 if left>0 else -1
                self.x += math.copysign(min(abs(left),(260 if self.pose=="chase" or self.ball is not None else 95)*passed),left)
            elif self.pose=="walk":
                self.love() if self.ball is not None else self.do("sit",random.uniform(5,14))
        if prefs.get("still"):
            self.pose, self.goal, self.ball, self.until = "sit", None, None, now+5
        elif now>self.until:
            self.decide()
        floor = area.bottom()-HEIGHT+1
        self.move(round(self.x),min(floor,self.y()+round(900*passed)) if self.y()<floor else floor)  # It lands on its feet after being carried.
        self.hearts = [h for h in self.hearts if now-h[0]<1.6]
        moving = self.pose in ("walk","chase","happy","eat") or self.hearts or self.y()<floor
        rate = 33 if moving else 150 if self.pose=="nap" else 70
        if self.timer.interval()!=rate:
            self.timer.setInterval(rate)
        self.update()

    def paintEvent(self, event):
        now = time.monotonic()
        look = max(-1.,min(1.,(QCursor.pos().x()-self.geometry().center().x())/350))*self.facing
        with QPainter(self) as p:
            p.scale(WIDTH/200,HEIGHT/169)
            p.save()
            if self.facing<0:
                p.translate(200,0)
                p.scale(-1,1)
            paint_cat(p,self.pose,0 if prefs.get("still") else now,self.pose=="happy",look)
            if self.ball is not None:  # Rolling just ahead of the cat.
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#ff526e"))
                p.drawEllipse(QPointF(184,140-9*abs(math.sin(now*6))),10,10)
                p.setBrush(QColor("#ffc2cb"))
                p.drawEllipse(QPointF(184+5*math.cos(now*14),140-9*abs(math.sin(now*6))+5*math.sin(now*14)),3,3)
            if self.pose=="eat":
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#ff8f5a"))
                p.drawEllipse(QRectF(142,133,38,12))
                p.setBrush(QColor("#2fb5c4"))
                p.drawRoundedRect(QRectF(139,139,44,15),7,7)
            p.restore()
            font = p.font()
            font.setFamily("Segoe UI")
            if self.pose=="nap":
                for i in range(3):
                    age = (now*.5+i/3)%1
                    font.setPointSizeF(9+5*age)
                    p.setFont(font)
                    p.setPen(QColor(150,215,255,round(230*(1-age))))
                    p.drawText(QPointF(100+self.facing*(48+22*age),90-62*age),"z")
            for born, dx in self.hearts:
                age = (now-born)/1.6
                heart(p,100+dx,44-36*age,9,QColor(255,122,170,round(255*(1-age))))

    def mousePressEvent(self, event):
        if event.button()==Qt.LeftButton:
            self.drag, self.dragged = event.globalPosition().toPoint()-self.pos(), False
        elif event.button()==Qt.RightButton:
            self.menu.popup(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if self.drag is not None:
            spot = event.globalPosition().toPoint()-self.drag
            if self.dragged or (spot-self.pos()).manhattanLength()>5:
                self.dragged = True
                self.move(spot)
                self.x = float(spot.x())
        else:  # Stroking it with the pointer.
            self.strokes += 1
            if self.strokes>=28:
                self.strokes = 0
                self.love()

    def leaveEvent(self, event):
        self.strokes = 0

    def mouseReleaseEvent(self, event):
        if event.button()==Qt.LeftButton and self.drag is not None:
            self.drag = None
            self.stepped = time.monotonic()
            area = self.area()
            self.x = float(min(max(area.left(),self.x),area.right()-WIDTH))
            self.do("sit",4) if self.dragged else self.love()


def heart(p, x, y, size, color):
    path = QPainterPath(QPointF(x,y+size))
    path.cubicTo(x-size*1.7,y-size*.2,x-size*.8,y-size*1.4,x,y-size*.4)
    path.cubicTo(x+size*.8,y-size*1.4,x+size*1.7,y-size*.2,x,y+size)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPath(path)
