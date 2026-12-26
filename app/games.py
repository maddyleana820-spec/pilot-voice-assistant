"""Small games in one window: Snake, Star Catcher, Pairs, Tic-tac-toe, and the ones in parlor.py and tabletop.py."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QPushButton, QVBoxLayout, QWidget

from cat import heart, paint_cat
import chesstalk
from gamekit import GOOD, LINE, SIDE, TEXT, Game
import parlor
import prefs
import tabletop


class Snake(Game):
    rate, help = 115, "Arrow keys or W A S D. Eat the hearts."
    WAYS = {Qt.Key_Left:(-1,0),Qt.Key_A:(-1,0),Qt.Key_Right:(1,0),Qt.Key_D:(1,0),Qt.Key_Up:(0,-1),Qt.Key_W:(0,-1),Qt.Key_Down:(0,1),Qt.Key_S:(0,1)}

    def __init__(self):
        super().__init__()
        self.body, self.way, self.turns, self.moving = [(8,10),(7,10),(6,10)], (1,0), [], False
        self.feed()

    def feed(self):
        self.food = random.choice([(x,y) for x in range(20) for y in range(20) if (x,y) not in self.body])

    def key(self, key):
        way = self.WAYS.get(key)
        if way:
            last = self.turns[-1] if self.turns else self.way
            if way!=(-last[0],-last[1]) and len(self.turns)<3:
                self.turns.append(way)
                self.moving = True

    def step(self):
        if not self.moving:
            return
        if self.turns:
            self.way = self.turns.pop(0)
        head = (self.body[0][0]+self.way[0],self.body[0][1]+self.way[1])
        grows = head==self.food
        if head in self.body[:None if grows else -1] or not (0<=head[0]<20 and 0<=head[1]<20):
            self.over = "Ouch!"
            return
        self.body.insert(0,head)
        if grows:
            self.score += 1
            self.feed()
        else:
            self.body.pop()

    def paint(self, p, t):
        for i,(x,y) in enumerate(self.body):
            p.setBrush(QColor("#77f8fa") if not i else GOOD.darker(100+min(60,i*4)))
            p.drawRoundedRect(QRectF(x*24+1.5,y*24+1.5,21,21),7,7)
        x, y = self.body[0]
        p.setBrush(QColor("#0c1220"))
        for side in (-1,1):
            p.drawEllipse(QPointF(x*24+12+self.way[0]*4+self.way[1]*side*5,y*24+12+self.way[1]*4+self.way[0]*side*5),2.4,2.4)
        heart(p,self.food[0]*24+12,self.food[1]*24+13,7+math.sin(t*5),QColor("#ff7aaa"))


class Stars(Game):
    rate, help = 16, "Move with the mouse or the arrow keys. Catch stars, dodge the red rocks."

    def __init__(self):
        super().__init__()
        self.x, self.lives, self.things, self.wait, self.speed = SIDE/2, 3, [], 20, 2.4

    def key(self, key):
        if key in (Qt.Key_Left,Qt.Key_A,Qt.Key_Right,Qt.Key_D):
            self.pointer(self.x+(-34 if key in (Qt.Key_Left,Qt.Key_A) else 34))

    def pointer(self, x):
        self.x = min(max(36,x),SIDE-36)

    def step(self):
        self.wait -= 1
        if self.wait<=0:
            self.things.append([random.uniform(24,SIDE-24),-16,random.random()<min(.4,.12+self.score*.008)])
            self.wait = max(16,48-self.score)
        self.speed = min(7,2.4+self.score*.07)
        for thing in self.things[:]:
            thing[1] += self.speed
            if SIDE-80<thing[1]<SIDE-20 and abs(thing[0]-self.x)<44:
                self.things.remove(thing)
                if thing[2]:
                    self.lives -= 1
                else:
                    self.score += 1
            elif thing[1]>SIDE+16:
                self.things.remove(thing)
        if self.lives<=0:
            self.over = "The rocks got you!"

    def paint(self, p, t):
        for x, y, rock in self.things:
            p.setBrush(QColor("#ff526e") if rock else QColor("#ffd166"))
            if rock:
                p.drawEllipse(QPointF(x,y),14,12)
            else:
                star = QPainterPath()
                for i in range(10):
                    r, a = (15,6.5)[i%2], i*math.pi/5+t*2
                    spot = QPointF(x+r*math.sin(a),y-r*math.cos(a))
                    star.lineTo(spot) if i else star.moveTo(spot)
                star.closeSubpath()
                p.drawPath(star)
        p.save()
        p.translate(self.x-48,SIDE-80)
        p.scale(.48,.48)
        paint_cat(p,"sit",t)
        p.restore()
        for i in range(self.lives):
            heart(p,SIDE-20-i*24,20,8,QColor("#ff7aaa"))


class Pairs(Game):
    rate, help = 60, "Click two cards. Find all pairs in as few tries as you can."
    COLORS = ("#51f5ff","#ff7aaa","#ffd166","#8ee07a","#b58cff","#ff8f5a","#6fa8ff","#f1f6ff")

    def __init__(self):
        super().__init__()
        self.cards = random.sample([*range(8)]*2,16)
        self.found, self.open, self.wait, self.tries = set(), [], 0, 0

    def click(self, x, y):
        i = int(y//(SIDE/4))*4+int(x//(SIDE/4))
        if 0<=i<16 and not self.wait and i not in self.found and i not in self.open:
            self.open.append(i)
            if len(self.open)==2:
                self.tries += 1
                if self.cards[self.open[0]]==self.cards[self.open[1]]:
                    self.found.update(self.open)
                    self.open = []
                    if len(self.found)==16:
                        self.score = max(1,30-self.tries)
                        self.over = f"All found in {self.tries} tries!"
                else:
                    self.wait = 14

    def step(self):
        if self.wait:
            self.wait -= 1
            if not self.wait:
                self.open = []

    def paint(self, p, t):
        cell = SIDE/4
        for i, card in enumerate(self.cards):
            x, y = i%4*cell, i//4*cell
            seen = i in self.found or i in self.open
            p.setPen(QPen(QColor(self.COLORS[card]) if seen else QColor("#33486b"),2))
            p.setBrush(QColor("#1d2b45") if not seen else QColor("#101a2c"))
            p.drawRoundedRect(QRectF(x+8,y+8,cell-16,cell-16),12,12)
            p.setPen(Qt.NoPen)
            if seen:
                p.setBrush(QColor(self.COLORS[card]))
                c = QPointF(x+cell/2,y+cell/2)
                if card==1:
                    heart(p,c.x(),c.y(),19,QColor(self.COLORS[card]))
                elif card%4==0:
                    p.drawEllipse(c,24,24)
                elif card%4==1:
                    p.drawRoundedRect(QRectF(c.x()-22,c.y()-22,44,44),6,6)
                else:
                    sides = 3 if card%4==2 else 6
                    shape = QPainterPath()
                    for k in range(sides):
                        spot = QPointF(c.x()+28*math.sin(k*2*math.pi/sides),c.y()+(5 if sides==3 else 0)-28*math.cos(k*2*math.pi/sides))
                        shape.lineTo(spot) if k else shape.moveTo(spot)
                    shape.closeSubpath()
                    p.drawPath(shape)
            else:
                p.setBrush(QColor("#2a3c5e"))
                p.drawEllipse(QPointF(x+cell/2,y+cell/2),9,9)


class Noughts(Game):
    rate, help = 60, "You are X and start. Pilot is O."
    LINES = ((0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6))

    def __init__(self):
        super().__init__()
        self.board, self.wait = [""]*9, 0

    def won(self, board, who):
        return any(all(board[i]==who for i in line) for line in self.LINES)

    def value(self, board, who):
        if self.won(board,"O"):
            return 1
        if self.won(board,"X"):
            return -1
        free = [i for i in range(9) if not board[i]]
        if not free:
            return 0
        values = [self.value([*board[:i],who,*board[i+1:]],"X" if who=="O" else "O") for i in free]
        return max(values) if who=="O" else min(values)

    def click(self, x, y):
        i = int(y//(SIDE/3))*3+int(x//(SIDE/3))
        if 0<=i<9 and not self.board[i] and not self.wait:
            self.board[i] = "X"
            self.check()
            self.wait = 0 if self.over else 8

    def step(self):
        if self.wait:
            self.wait -= 1
            if not self.wait:
                free = [i for i in range(9) if not self.board[i]]
                # A perfect opponent is no fun, so now and then Pilot isn't paying attention.
                move = random.choice(free) if random.random()<.25 else max(free,key=lambda i:(self.won([*self.board[:i],"O",*self.board[i+1:]],"O"),self.value([*self.board[:i],"O",*self.board[i+1:]],"X")))
                self.board[move] = "O"
                self.check()

    def check(self):
        if self.won(self.board,"X"):
            self.score, self.over = 1, "You win!"
        elif self.won(self.board,"O"):
            self.over = "Pilot wins!"
        elif all(self.board):
            self.over = "It's a draw."

    def paint(self, p, t):
        cell = SIDE/3
        p.setPen(QPen(QColor("#33486b"),4,Qt.SolidLine,Qt.RoundCap))
        for i in (1,2):
            p.drawLine(QPointF(i*cell,24),QPointF(i*cell,SIDE-24))
            p.drawLine(QPointF(24,i*cell),QPointF(SIDE-24,i*cell))
        p.setBrush(Qt.NoBrush)
        for i, mark in enumerate(self.board):
            c = QPointF((i%3+.5)*cell,(i//3+.5)*cell)
            if mark=="X":
                p.setPen(QPen(QColor("#77f8fa"),13,Qt.SolidLine,Qt.RoundCap))
                for s in (-1,1):
                    p.drawLine(QPointF(c.x()-38,c.y()-38*s),QPointF(c.x()+38,c.y()+38*s))
            elif mark:
                p.setPen(QPen(QColor("#ff7aaa"),13))
                p.drawEllipse(c,42,42)
        p.setPen(Qt.NoPen)


GAMES = {"Snake":Snake,"Star Catcher":Stars,"Pairs":Pairs,"Tic-tac-toe":Noughts,
         "2048":parlor.Merge,"Bricks":parlor.Bricks,"Four in a Row":parlor.Four,"Mines":parlor.Mines,"Echo":parlor.Echo,"Chess":tabletop.Chess,"Solitaire":tabletop.Solitaire}
WINS = ("Tic-tac-toe","Four in a Row","Chess","Solitaire")  # Here the score counts games won.


class Board(QWidget):
    def __init__(self, arcade):
        super().__init__()
        self.arcade = arcade
        self.setFixedSize(SIDE,SIDE)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.t = 0.

    def paintEvent(self, event):
        game = self.arcade.game
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(LINE,1))
            p.setBrush(QColor("#0a101d"))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),12,12)
            p.setPen(Qt.NoPen)
            game.paint(p,self.t)
            if game.over:
                p.setBrush(QColor(8,12,22,205))
                p.drawRoundedRect(QRectF(self.rect()),12,12)
                p.setPen(TEXT)
                p.setFont(QFont("Segoe UI",22,QFont.DemiBold))
                p.drawText(QRectF(0,SIDE/2-60,SIDE,50),Qt.AlignCenter,game.over)
                p.setFont(QFont("Segoe UI",11))
                p.setPen(QColor("#93a2bd"))
                p.drawText(QRectF(0,SIDE/2,SIDE,30),Qt.AlignCenter,"Press Enter or click to play again")

    def keyPressEvent(self, event):
        if self.arcade.game.over:
            if event.key() in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
                self.arcade.restart()
        elif event.key()==Qt.Key_Escape:
            self.arcade.close()
        else:
            self.arcade.game.key(event.key())

    def mousePressEvent(self, event):
        if self.arcade.game.over:
            self.arcade.restart()
        else:
            (self.arcade.game.flag if event.button()==Qt.RightButton else self.arcade.game.click)(event.position().x(),event.position().y())
        self.update()

    def mouseMoveEvent(self, event):
        self.arcade.game.pointer(event.position().x())


class Arcade(QWidget):
    def __init__(self, robot):
        super().__init__(None,Qt.Window,objectName="settings")
        from settings_window import STYLE
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet(STYLE)
        self.setWindowTitle("Pilot games")
        self.setWindowIcon(robot.default_icon)
        self.side = QListWidget(objectName="side")
        self.side.setFixedWidth(168)
        self.side.setFocusPolicy(Qt.NoFocus)
        self.side.setAccessibleName("Games")
        self.side.addItems(list(GAMES))
        self.board = Board(self)
        self.points, self.help = QLabel(), QLabel(objectName="hint")
        self.help.setWordWrap(True)
        self.help.setMinimumHeight(36)
        self.help.setAlignment(Qt.AlignTop)
        again = QPushButton("New game")
        again.setFocusPolicy(Qt.NoFocus)
        again.clicked.connect(self.restart)
        top = QHBoxLayout()
        top.addWidget(self.points,1)
        top.addWidget(again)
        right = QVBoxLayout()
        right.setContentsMargins(22,16,22,18)
        right.setSpacing(12)
        right.addLayout(top)
        right.addWidget(self.board)
        right.addWidget(self.help)
        line = QHBoxLayout(self)
        line.setContentsMargins(0,0,0,0)
        line.setSpacing(0)
        line.addWidget(self.side)
        line.addLayout(right)
        self.setFixedSize(168+44+SIDE,self.sizeHint().height())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.name, self.game = "Snake", Snake()
        self.side.currentTextChanged.connect(self.choose)
        self.side.setCurrentRow(0)

    def open(self, name=""):
        if name in GAMES:
            self.side.setCurrentRow(list(GAMES).index(name))
        self.show()
        self.raise_()
        self.activateWindow()
        self.board.setFocus()
        self.timer.start(self.game.rate)

    def choose(self, name):
        self.name = name
        self.restart()

    def restart(self):
        self.game = GAMES[self.name]()
        self.listen()
        self.help.setText(self.game.help)
        if self.isVisible():
            self.timer.start(self.game.rate)
        self.board.setFocus()
        self.show_points()

    def listen(self):
        """Chess moves can be said aloud while the board is open."""
        chesstalk.GAME = self.game if self.name=="Chess" and self.isVisible() else None

    def show_points(self):
        best = prefs.get("best").get(self.name,0)
        if self.name=="Pairs":
            self.points.setText(f"Tries  {self.game.tries}"+(f"      Best  {30-best}" if best else ""))
        else:
            self.points.setText(f"Wins  {best}" if self.name in WINS else f"Score  {self.game.score}      Best  {max(best,self.game.score)}")

    def step(self):
        before = self.game.over
        if not before:
            self.game.step()
            self.board.t += self.game.rate/1000
        if self.game.over and self.timer.isActive():
            self.timer.stop()
            self.keep()
        self.show_points()
        self.board.update()

    def keep(self):
        best = dict(prefs.get("best"))
        old = best.get(self.name,0)
        best[self.name] = old+self.game.score if self.name in WINS else max(old,self.game.score)
        try:
            prefs.put("best",best)
        except OSError:
            pass

    def showEvent(self, event):
        self.listen()
        self.timer.start(self.game.rate)

    def hideEvent(self, event):
        chesstalk.GAME = None
        self.timer.stop()
