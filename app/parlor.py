"""More arcade games: 2048, Bricks, Four in a Row against Pilot, Mines and Echo. All can be played with the keyboard."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen

from gamekit import GOOD, SIDE, TEXT, Game

LEFT, RIGHT, UP, DOWN = (Qt.Key_Left,Qt.Key_A), (Qt.Key_Right,Qt.Key_D), (Qt.Key_Up,Qt.Key_W), (Qt.Key_Down,Qt.Key_S)
ENTER = (Qt.Key_Space,Qt.Key_Return,Qt.Key_Enter)


def _text(p, box, text, size, color=TEXT):
    p.setPen(QColor(color))
    p.setFont(QFont("Segoe UI",size,QFont.DemiBold))
    p.drawText(box,Qt.AlignCenter,text)
    p.setPen(Qt.NoPen)


class Merge(Game):
    rate, help = 40, "Arrow keys or W A S D slide all tiles. Equal tiles merge. Reach 2048."
    COLORS = ("#22304b","#24506b","#256f80","#1f8f95","#22a99a","#4dbb7e","#8cc45f","#c9c04c","#ecae48","#f18a4b","#f0636a","#e0559e")

    def __init__(self):
        super().__init__()
        self.cells = [0]*16
        self.add()
        self.add()

    def add(self):
        self.cells[random.choice([i for i in range(16) if not self.cells[i]])] = 2 if random.random()<.9 else 4

    @staticmethod
    def slide(line):
        """(the line pushed to the front, points)"""
        full, out, points = [n for n in line if n], [], 0
        while full:
            n = full.pop(0)
            if full and full[0]==n:
                full.pop(0)
                n *= 2
                points += n
            out.append(n)
        return out+[0]*(4-len(out)), points

    def moved(self, way):
        """(cells, points) after sliding one way."""
        cells, points = self.cells[:], 0
        for i in range(4):
            spots = [i*4+k for k in range(4)] if way in ("left","right") else [k*4+i for k in range(4)]
            spots = spots[::-1] if way in ("right","down") else spots
            line, more = self.slide([cells[s] for s in spots])
            points += more
            for spot, n in zip(spots,line):
                cells[spot] = n
        return cells, points

    def key(self, key):
        way = next((w for w,keys in (("left",LEFT),("right",RIGHT),("up",UP),("down",DOWN)) if key in keys),"")
        if not way:
            return
        cells, points = self.moved(way)
        if cells==self.cells:
            return
        won = max(self.cells)<2048<=max(cells)
        self.cells = cells
        self.score += points
        self.add()
        if won:
            self.over = "2048! You did it!"
        elif all(self.moved(w)[0]==self.cells for w in ("left","right","up","down")):
            self.over = "No more moves"

    def paint(self, p, t):
        cell = SIDE/4
        for i, n in enumerate(self.cells):
            box = QRectF(i%4*cell+7,i//4*cell+7,cell-14,cell-14)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.COLORS[min(11,int(math.log2(n)))] if n else "#121b2e"))
            p.drawRoundedRect(box,12,12)
            if n:
                _text(p,box,str(n),26 if n<1000 else 20)


class Bricks(Game):
    rate, help = 16, "Move with the mouse or the arrow keys. Keep the ball up and break all bricks."
    COLORS = ("#ff7aaa","#ff8f5a","#ffd166","#8ee07a","#51f5ff")

    def __init__(self):
        super().__init__()
        self.x, self.lives, self.level = SIDE/2, 3, 0
        self.fill()

    def fill(self):
        self.level += 1
        self.bricks = {(c,r) for c in range(8) for r in range(5)}
        self.serve()

    def serve(self):
        self.ball, self.wait = [self.x,SIDE-60.], 45
        turn, speed = random.uniform(-.6,.6), 4.2+self.level*.5
        self.fly = [speed*math.sin(turn),-speed*math.cos(turn)]

    def key(self, key):
        if key in LEFT+RIGHT:
            self.pointer(self.x+(-38 if key in LEFT else 38))

    def pointer(self, x):
        self.x = min(max(46,x),SIDE-46)

    def step(self):
        if self.wait:
            self.wait -= 1
            self.ball[0] = self.x
            return
        x, y = self.ball[0]+self.fly[0], self.ball[1]+self.fly[1]
        if not 8<x<SIDE-8:
            self.fly[0] *= -1
        if y<8:
            self.fly[1] = abs(self.fly[1])
        if self.fly[1]>0 and SIDE-46<y<SIDE-28 and abs(x-self.x)<54:
            speed, turn = math.hypot(*self.fly), (x-self.x)/54*1.05  # Where it hits decides where it goes.
            self.fly = [speed*math.sin(turn),-speed*math.cos(turn)]
        hit = (int(x//(SIDE/8)),int((y-40)//24)) if y>=40 else None
        if hit in self.bricks:
            self.bricks.remove(hit)
            self.score += 1
            across = abs((x%(SIDE/8))-SIDE/16)/(SIDE/16)>abs(((y-40)%24)-12)/12
            self.fly[0 if across else 1] *= -1
            if not self.bricks:
                self.fill()
                return
        self.ball = [min(max(8,x),SIDE-8),max(8,y)]
        if y>SIDE+10:
            self.lives -= 1
            if self.lives:
                self.serve()
            else:
                self.over = "That was the last ball"

    def paint(self, p, t):
        p.setPen(Qt.NoPen)
        for c, r in self.bricks:
            p.setBrush(QColor(self.COLORS[r]))
            p.drawRoundedRect(QRectF(c*SIDE/8+3,40+r*24+3,SIDE/8-6,18),5,5)
        p.setBrush(GOOD)
        p.drawRoundedRect(QRectF(self.x-44,SIDE-34,88,12),6,6)
        p.setBrush(QColor("#f1f6ff"))
        p.drawEllipse(QPointF(*self.ball),8,8)
        for i in range(self.lives):
            p.drawEllipse(QPointF(SIDE-18-i*20,18),5,5)


class Four(Game):
    rate, help = 40, "Click a column, or use the arrow keys and Space. Four in a row wins. You start."
    W, H = 7, 6
    LINES = [[(x+dx*k,y+dy*k) for k in range(4)] for x in range(7) for y in range(6) for dx,dy in ((1,0),(0,1),(1,1),(1,-1)) if 0<=x+dx*3<7 and 0<=y+dy*3<6]

    def __init__(self):
        super().__init__()
        self.board, self.at, self.wait = {}, 3, 0

    def spot(self, board, x):
        return next((y for y in range(self.H) if (x,y) not in board),None)

    def won(self, board, who):
        return any(all(board.get(s)==who for s in line) for line in self.LINES)

    def judge(self, board):
        worth = {(3,0):4,(2,1):0,(2,0):1}
        total = 0
        for line in self.LINES:
            found = [board.get(s) for s in line]
            mine, yours = found.count("O"), found.count("X")
            total += worth.get((mine,yours),0)-worth.get((yours,mine),0)
        return total

    def think(self, board, who, depth, low=-10**6, high=10**6):
        """How good the board is for Pilot when both play well for a few moves."""
        if self.won(board,"O"):
            return 1000+depth
        if self.won(board,"X"):
            return -1000-depth
        if not depth or len(board)==42:
            return self.judge(board)
        best = low if who=="O" else high
        for x in (3,2,4,1,5,0,6):
            y = self.spot(board,x)
            if y is None:
                continue
            board[(x,y)] = who
            value = self.think(board,"X" if who=="O" else "O",depth-1,low,high)
            del board[(x,y)]
            if who=="O":
                best = low = max(low,value)
            else:
                best = high = min(high,value)
            if low>=high:
                break
        return best

    def drop(self, x):
        y = self.spot(self.board,x)
        if self.wait or self.over or y is None:
            return
        self.board[(x,y)] = "X"
        self.check()
        self.wait = 0 if self.over else 10

    def click(self, x, y):
        self.at = min(6,int(x//(SIDE/7)))
        self.drop(self.at)

    def pointer(self, x):
        self.at = min(6,max(0,int(x//(SIDE/7))))

    def key(self, key):
        if key in LEFT+RIGHT:
            self.at = (self.at+(1 if key in RIGHT else -1))%7
        elif key in ENTER+DOWN:
            self.drop(self.at)

    def step(self):
        if self.wait:
            self.wait -= 1
            if not self.wait:
                free = [x for x in (3,2,4,1,5,0,6) if self.spot(self.board,x) is not None]
                self.board[(x := max(free,key=lambda x:self.think({**self.board,(x,self.spot(self.board,x)):"O"},"X",3)+random.random()),self.spot(self.board,x))] = "O"
                self.check()

    def check(self):
        if self.won(self.board,"X"):
            self.score, self.over = 1, "You win!"
        elif self.won(self.board,"O"):
            self.over = "Pilot wins!"
        elif len(self.board)==42:
            self.over = "It's a draw."

    def paint(self, p, t):
        cell = SIDE/7
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ff7aaa" if self.wait else "#77f8fa"))
        p.drawEllipse(QPointF((self.at+.5)*cell,34),9,9)
        for x in range(7):
            for y in range(6):
                who = self.board.get((x,y))
                p.setBrush(QColor({"X":"#77f8fa","O":"#ff7aaa"}.get(who,"#16213a")))
                p.drawEllipse(QPointF((x+.5)*cell,SIDE-(y+.5)*cell),27,27)


class Mines(Game):
    rate, help = 60, "Click to open, right-click to flag. Keys: arrows, Space opens, F flags. Numbers count the mines around."
    N, COUNT = 9, 10
    COLORS = ("","#6fa8ff","#8ee07a","#ff7a8a","#b58cff","#ffd166","#51f5ff","#f1f6ff","#93a2bd")

    def __init__(self):
        super().__init__()
        self.mines, self.open, self.flags, self.at, self.time = set(), set(), set(), (4,4), 0

    def around(self, x, y):
        return [(a,b) for a in range(x-1,x+2) for b in range(y-1,y+2) if (a,b)!=(x,y) and 0<=a<self.N and 0<=b<self.N]

    def dig(self, spot):
        if self.over or spot in self.flags or spot in self.open:
            return
        if not self.mines:  # The first one is always safe, and so is everything around it.
            free = [(x,y) for x in range(self.N) for y in range(self.N) if (x,y)!=spot and (x,y) not in self.around(*spot)]
            self.mines = set(random.sample(free,self.COUNT))
        if spot in self.mines:
            self.open.add(spot)
            self.over = "Boom!"
            return
        todo = [spot]
        while todo:
            one = todo.pop()
            if one in self.open:
                continue
            self.open.add(one)
            if not any(a in self.mines for a in self.around(*one)):
                todo += [a for a in self.around(*one) if a not in self.flags]
        if len(self.open)==self.N**2-self.COUNT:
            seconds = round(self.time*self.rate/1000)
            self.score, self.over = max(1,1000-seconds), f"Cleared in {seconds} seconds!"

    def mark(self, spot):
        if spot not in self.open and not self.over:
            self.flags ^= {spot}

    def _spot(self, x, y):
        return min(self.N-1,int(x//(SIDE/self.N))), min(self.N-1,int(y//(SIDE/self.N)))

    def click(self, x, y):
        self.at = self._spot(x,y)
        self.dig(self.at)

    def flag(self, x, y):
        self.at = self._spot(x,y)
        self.mark(self.at)

    def key(self, key):
        x, y = self.at
        if key in LEFT+RIGHT+UP+DOWN:
            self.at = ((x+(key in RIGHT)-(key in LEFT))%self.N,(y+(key in DOWN)-(key in UP))%self.N)
        elif key in ENTER:
            self.dig(self.at)
        elif key==Qt.Key_F:
            self.mark(self.at)

    def step(self):
        self.time += bool(self.mines)

    def paint(self, p, t):
        cell = SIDE/self.N
        for x in range(self.N):
            for y in range(self.N):
                spot, box = (x,y), QRectF(x*cell+2,y*cell+2,cell-4,cell-4)
                shown = spot in self.open or self.over and spot in self.mines
                p.setPen(QPen(QColor("#77f8fa"),2) if spot==self.at else Qt.NoPen)
                p.setBrush(QColor("#0f1829" if shown else "#24365a"))
                p.drawRoundedRect(box,7,7)
                p.setPen(Qt.NoPen)
                if shown and spot in self.mines:
                    p.setBrush(QColor("#ff526e"))
                    p.drawEllipse(box.center(),11,11)
                elif shown:
                    near = sum(a in self.mines for a in self.around(x,y))
                    if near:
                        _text(p,box,str(near),17,self.COLORS[near])
                elif spot in self.flags:
                    _text(p,box,"⚑",17,"#ffd166")


class Echo(Game):
    rate, help = 50, "Watch the order of the lights, then repeat it. Click, or press 1 to 4."
    COLORS = ("#51f5ff","#ff7aaa","#ffd166","#8ee07a")

    def __init__(self):
        super().__init__()
        self.order, self.lit, self.clock, self.place = [], None, 0, 0
        self.more()

    def more(self):
        self.order.append(random.randrange(4))
        self.place, self.watch, self.clock = 0, True, -14

    def press(self, i):
        if self.watch or self.over:
            return
        self.lit, self.clock = i, 5
        if i!=self.order[self.place]:
            self.over = f"You remembered {self.score}"
            return
        self.place += 1
        if self.place==len(self.order):
            self.score += 1
            self.more()

    def click(self, x, y):
        self.press(int(x>SIDE/2)+2*int(y>SIDE/2))

    def key(self, key):
        if Qt.Key_1<=key<=Qt.Key_4:
            self.press(int(key)-int(Qt.Key_1))

    def step(self):
        if not self.watch:
            self.clock -= 1
            self.lit = self.lit if self.clock>0 else None
            return
        self.clock += 1
        length = max(7,14-len(self.order)//2)  # Faster and faster.
        i = self.clock//length
        self.lit = self.order[i] if 0<=self.clock and i<len(self.order) and self.clock%length<length-3 else None
        if i>=len(self.order):
            self.watch, self.clock = False, 0

    def paint(self, p, t):
        half = SIDE/2
        p.setPen(Qt.NoPen)
        for i in range(4):
            box = QRectF(i%2*half+12,i//2*half+12,half-24,half-24)
            p.setBrush(QColor(self.COLORS[i]) if self.lit==i else QColor(self.COLORS[i]).darker(330))
            p.drawRoundedRect(box,26,26)
            _text(p,box,str(i+1),20,"#0c1220" if self.lit==i else "#93a2bd")
        p.setBrush(QColor("#0a101d"))
        p.drawEllipse(QPointF(half,half),58,58)
        _text(p,QRectF(half-58,half-58,116,116),"Watch" if self.watch else "Your turn",12)