"""Nova's articulated desktop robot. The shells are rendered from Blender meshes."""
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRadialGradient

import prefs

STRENGTH = {"subtle":.6,"natural":1.,"strong":1.}  # Strong only changes the voice.

ASSETS = Path(__file__).resolve().parent / "robot"
COLORS = {"listen":"#51f5ff","wait":"#4f86c6","think":"#be97ff","speak":"#68ffcc",
          "mute":"#aab4cf","confirm":"#ffc251","error":"#ff526e"}


MOODS = ("excited","gentle","curious","calm","angry")
ANGER = "#ff6a3d"


class Avatar:
    def __init__(self):
        for piece in ("head","arm","body"):
            image = QImage(str(ASSETS / (piece+".png")))
            if image.isNull():
                raise FileNotFoundError(piece+".png")
            setattr(self, piece, image.convertToFormat(QImage.Format_ARGB32_Premultiplied))
        self.level = 0.
        self.waving = False
        self.mood = "neutral"
        self.face = dict.fromkeys(MOODS,0.)  # How much of each feeling shows. It fades from one to the next.

    def paint(self, p, size, t, state, level):
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.scale(size/640,size/640)
        p.setPen(Qt.NoPen)
        self.level += (min(1.,float(level)*10)-self.level)*.46
        amp = self.level if state in ("speak","listen") else 0
        speaking = state=="speak"
        asleep = state=="mute"
        accent = QColor(COLORS[state])
        much = STRENGTH[prefs.get("expression")]
        for name in MOODS:
            self.face[name] += ((min(1.,much) if name==self.mood and not asleep and state not in ("error","think") else 0)-self.face[name])*.18
        joy, sad, wonder, calm, rage = (self.face[name] for name in MOODS)

        if rage>.02:  # The lights heat up.
            hot = QColor(ANGER)
            accent = QColor(*(round(a+(b-a)*min(1.,rage)) for a,b in zip(accent.getRgb()[:3],hot.getRgb()[:3])))

        def glow(x,y,r,alpha):
            g = QRadialGradient(x,y,r)
            c=QColor(accent)
            c.setAlpha(alpha)
            g.setColorAt(0,c)
            c.setAlpha(0)
            g.setColorAt(1,c)
            p.setBrush(g)
            p.drawEllipse(QPointF(x,y),r,r)

        def bar(x,y,w,h,color):
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x-w/2,y-h/2,w,h),min(w,h)/2,min(w,h)/2)

        bob = math.sin(t*2.55)
        p.translate(0,9*bob*(1-.45*max(sad,calm))-amp*5-joy*16*abs(math.sin(t*6.5))+sad*7)
        p.translate(rage*4*math.sin(t*41),rage*3*math.sin(t*33))  # Trembling.
        for side in (-1,1):
            p.save()
            p.translate(320,0)
            p.scale(side,1)
            p.translate(-320,0)
            p.translate(431,427)
            gesture = (18+14*math.sin(4*t)+9*amp) if speaking and side==1 else 0
            if self.waving and side==1:
                gesture = 95+24*math.sin(11*t)
            p.rotate(-6+4*math.sin(t*2.55-.8)-gesture-joy*(34+12*math.sin(9*t))+sad*5-rage*(26+7*math.sin(13*t)))
            p.drawImage(-431,-427,self.arm)
            p.restore()
        p.drawImage(0,0,self.body)
        glow(320,444,44,120)
        for j in range(-2,3):
            h = 10+(2.7-abs(j))*(4+11*amp)
            if state=="think":
                h=16+10*math.sin(t*7-j)
            bar(320+j*13,444,7,h,accent)

        p.translate(320,238)
        p.rotate(2.7*math.sin(t*1.45)+(-7 if state=="think" else 0)+wonder*10-sad*5+rage*2.5*math.sin(t*9))
        p.translate(-320, -238+(11 if asleep else 0)+3*math.sin(3*t)+amp*5)
        p.drawImage(0,0,self.head)
        glow(412,44,26+15*amp,190)
        bar(412,44,19,19,accent)
        p.translate(8*math.sin(t*.84), -10 if state=="think" else 0)
        blink = min(1.,abs((t+1.63)%3.83-1.915)*11)
        for side in (-1,1):
            x=320+side*75
            glow(x,224,63,110)
            if state=="error":
                p.setPen(QPen(accent,10,Qt.SolidLine,Qt.RoundCap))
                for a in (-1,1):
                    p.drawLine(QPointF(x-16,224-16*a),QPointF(x+16,224+16*a))
                p.setPen(Qt.NoPen)
            elif asleep:
                bar(x,239,49,8,accent)
            elif joy>.55:  # Happy eyes are two arcs.
                arc=QPainterPath(QPointF(x-25,236))
                arc.quadTo(x,236-52*joy,x+25,236)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(accent,13,Qt.SolidLine,Qt.RoundCap))
                p.drawPath(arc)
                p.setPen(Qt.NoPen)
            else:
                h=9+blink*(57+amp*9)*(1-.38*sad-.25*calm-.42*rage)*(1+wonder*(.22 if side==1 else -.1))
                p.save()
                p.translate(x,224+7*sad)
                p.rotate(side*(13*sad-17*rage))  # The outer corners drop, or the inner ones.
                p.translate(-x,-224)
                bar(x,224,39+5*wonder+9*rage,h,accent)
                p.restore()
                if rage>.2:  # Brows, drawn together.
                    p.save()
                    p.translate(x-side*4,224-46*rage)
                    p.rotate(side*-24*rage)
                    bar(0,0,64,13,accent)
                    p.restore()
                if h>35 and sad<.4 and rage<.3:
                    bar(x-5,224-h/2+13,14,10,QColor("#edffff"))
            if not asleep and rage<.5:
                for j in (-1,0,1):
                    p.save()
                    p.translate(320+side*109+j*10,269)
                    p.rotate(22)
                    bar(0,0,5+3*joy,12+4*joy,QColor("#ff98ca"))
                    p.restore()
        if state=="think":
            for j in (-1,0,1):
                bar(320+j*20,279+5*math.sin(6*t-j),10,10,accent)
        elif asleep or state=="error":
            bar(320,277,34,7,accent)
        elif speaking and amp>.11:
            bar(320,275,37+amp*14,9+amp*29,accent)
        else:
            smile=QPainterPath(QPointF(296,268))
            smile = QPainterPath(QPointF(296-8*joy,268+7*sad+9*rage))
            smile.quadTo(320,296+20*joy-29*sad-10*calm-41*rage,344+8*joy,268+7*sad+9*rage)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(accent,9,Qt.SolidLine,Qt.RoundCap))
            p.drawPath(smile)
        p.restore()
