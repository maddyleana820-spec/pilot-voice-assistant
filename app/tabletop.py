"""Chess against Pilot, and Solitaire. Both can be played with the mouse or the keyboard."""
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen

from gamekit import SIDE, Game

ENTER = (Qt.Key_Space,Qt.Key_Return,Qt.Key_Enter)

# Chess rules ---------------------------------------------------------------------------
# Squares count from 0 (a8) to 63 (h1). Capital letters are White, small ones Black.

START = "rnbqkbnr"+"p"*8+"."*32+"P"*8+"RNBQKBNR"
WORTH = {"p":100,"n":320,"b":330,"r":500,"q":900,"k":0}
MATE = 100_000


def _steps(ways, far):
    """For every square, the squares that a piece reaches in each direction."""
    found = []
    for s in range(64):
        x, y = s%8, s//8
        lines = []
        for dx, dy in ways:
            line = []
            for n in range(1,8 if far else 2):
                a, b = x+dx*n, y+dy*n
                if not (0<=a<8 and 0<=b<8):
                    break
                line.append(b*8+a)
            if line:
                lines.append(line)
        found.append(lines)
    return found


_STRAIGHT, _SLANTED = ((1,0),(-1,0),(0,1),(0,-1)), ((1,1),(1,-1),(-1,1),(-1,-1))
REACH = {"n":_steps(((1,2),(2,1),(-1,2),(-2,1),(1,-2),(2,-1),(-1,-2),(-2,-1)),False),"k":_steps(_STRAIGHT+_SLANTED,False),
         "r":_steps(_STRAIGHT,True),"b":_steps(_SLANTED,True),"q":_steps(_STRAIGHT+_SLANTED,True)}
# Moving away from, or capturing on, one of these squares ends the right to castle.
_CORNERS = {0:"q",7:"k",56:"Q",63:"K",4:"kq",60:"KQ"}


class Position:
    """One moment of a chess game. A move is (from, to, piece a pawn turns into or "")."""
    __slots__ = ("board","ep","rights","white")

    def __init__(self, board=START, white=True, rights="KQkq", ep=-1):
        self.board, self.white, self.rights, self.ep = list(board), white, rights, ep

    def attacked(self, s, white):
        """Whether that side could capture on a square."""
        board = self.board
        own = str.upper if white else str.lower
        for kind in "nk":
            piece = own(kind)
            if any(board[line[0]]==piece for line in REACH[kind][s]):
                return True
        for kind in "rb":
            pieces = own(kind)+own("q")
            for line in REACH[kind][s]:
                for t in line:
                    if board[t]!=".":
                        if board[t] in pieces:
                            return True
                        break
        row = s//8+(1 if white else -1)
        return 0<=row<8 and any(0<=x<8 and board[row*8+x]==own("p") for x in (s%8-1,s%8+1))

    def check(self, white=None):
        white = self.white if white is None else white
        return self.attacked(self.board.index("K" if white else "k"),not white)

    def _all(self, captures):
        board, white = self.board, self.white
        for s, piece in enumerate(board):
            if piece=="." or piece.isupper()!=white:
                continue
            kind = piece.lower()
            if kind=="p":
                ahead = -8 if white else 8
                last = s//8==(1 if white else 6)
                turns = "qrbn" if last else ("",)
                if (not captures or last) and board[s+ahead]==".":
                    for turn in turns:
                        yield s, s+ahead, turn
                    if s//8==(6 if white else 1) and board[s+2*ahead]==".":
                        yield s, s+2*ahead, ""
                for x in (-1,1):
                    if 0<=s%8+x<8:
                        t = s+ahead+x
                        if board[t]!="." and board[t].isupper()!=white or t==self.ep:
                            for turn in turns:
                                yield s, t, turn
                continue
            for line in REACH[kind][s]:
                for t in line:
                    if board[t]==".":
                        if not captures:
                            yield s, t, ""
                    else:
                        if board[t].isupper()!=white:
                            yield s, t, ""
                        break
            if kind=="k" and not captures:
                # The king may not start in check or pass over an attacked square. Where it lands is checked with every move.
                if ("K" if white else "k") in self.rights and board[s+1]==board[s+2]=="." and not self.attacked(s,not white) and not self.attacked(s+1,not white):
                    yield s, s+2, ""
                if ("Q" if white else "q") in self.rights and board[s-1]==board[s-2]==board[s-3]=="." and not self.attacked(s,not white) and not self.attacked(s-1,not white):
                    yield s, s-2, ""

    def after(self, move):
        """The position once a move is made."""
        a, b, turn = move
        new = Position.__new__(Position)
        board = new.board = self.board[:]
        piece = board[a]
        kind = piece.lower()
        new.white, new.ep, new.rights = not self.white, -1, self.rights
        board[b], board[a] = piece, "."
        if kind=="p":
            if b==self.ep:
                board[b+(8 if self.white else -8)] = "."
            elif abs(a-b)==16:
                new.ep = (a+b)//2
            if turn:
                board[b] = turn.upper() if self.white else turn
        elif kind=="k" and abs(a-b)==2:
            corner, inside = (b+1,b-1) if b>a else (b-2,b+1)
            board[inside], board[corner] = board[corner], "."
        if new.rights:
            for lost in _CORNERS.get(a,"")+_CORNERS.get(b,""):
                new.rights = new.rights.replace(lost,"")
        return new

    def moves(self, captures=False):
        """[(move, position after it)] for every allowed move."""
        found = ((m,self.after(m)) for m in self._all(captures))
        return [(m,p) for m,p in found if not p.check(self.white)]

    def bare(self):
        """Too few pieces are left for anyone to win."""
        left = [p for p in self.board if p not in ".Kk"]
        return not left or len(left)==1 and left[0] in "NnBb"

    def worth(self):
        """How good this is for the side to move, from the pieces and where they stand."""
        total, late = 0, sum(p in "QqRr" for p in self.board)<=3
        for s, piece in enumerate(self.board):
            if piece==".":
                continue
            white, kind = piece.isupper(), piece.lower()
            x, up = s%8, 7-s//8 if white else s//8
            middle = 7-abs(2*x-7)+7-abs(2*(s//8)-7)  # 0 in a corner, 12 in the center
            value = WORTH[kind]
            if kind=="p":
                value += up*up*(3 if late else 1)+(12 if x in (3,4) and up>=3 else 0)
            elif kind in "nb":
                value += 4*middle-(10 if up==0 else 0)
            elif kind=="k":
                value += 4*middle if late else -12*up-(0 if x in (1,2,6,7) else 14)
            elif kind=="q":
                value += middle
            elif up==6:
                value += 18
            total += value if white else -value
        return total if self.white else -total


def _order(board, move):
    a, b, turn = move
    return 10*WORTH.get(board[b].lower(),0)-WORTH[board[a].lower()]+(9000 if turn=="q" else 0)


def _calm(position, low, high):
    """The worth after all exchanges that are still open, so that no piece is given away."""
    best = position.worth()
    if best>=high:
        return best
    low = max(low,best)
    for _, after in sorted(position.moves(True),key=lambda m:-_order(position.board,m[0])):
        value = -_calm(after,-high,-low)
        best = max(best,value)
        low = max(low,value)
        if low>=high:
            break
    return best


def search(position, depth, low=-MATE*2, high=MATE*2):
    """How good a position is for the side to move, when both sides play well for a few moves."""
    if not depth:
        return _calm(position,low,high)
    moves = position.moves()
    if not moves:
        return -MATE-depth if position.check() else 0
    if position.bare():
        return 0
    best = -MATE*2
    for _, after in sorted(moves,key=lambda m:-_order(position.board,m[0])):
        best = max(best,-search(after,depth-1,-high,-low))
        low = max(low,best)
        if low>=high:
            break
    return best


class Chess(Game):
    rate, help = 30, "You are White. Click a piece and then a square, or use the arrow keys and Enter. Backspace takes a move back."
    CELL = SIDE/8
    SHAPES = dict(zip("kqrbnp","♚♛♜♝♞♟",strict=True))

    def __init__(self):
        super().__init__()
        self.now, self.picked, self.at, self.last = Position(), None, 52, None
        self.before, self.seen, self.quiet = [], {}, 0
        self.allowed = self.now.moves()
        self.left, self.found = [], []  # Pilot's moves still to look at, and what the others are worth.

    def play(self, move):
        """Make a move and see whether the game has ended."""
        board = self.now.board
        self.before.append((self.now,self.last,self.quiet,dict(self.seen)))
        self.quiet = 0 if board[move[0]] in "Pp" or board[move[1]]!="." else self.quiet+1
        self.now, self.last, self.picked = self.now.after(move), move, None
        self.allowed = self.now.moves()
        same = ("".join(self.now.board),self.now.white,self.now.rights,self.now.ep)
        self.seen[same] = self.seen.get(same,0)+1
        if not self.allowed:
            if not self.now.check():
                self.over = "Stalemate. It's a draw."
            elif self.now.white:
                self.over = "Checkmate. Pilot wins!"
            else:
                self.score, self.over = 1, "Checkmate. You win!"
        elif self.now.bare() or self.quiet>=100 or self.seen[same]>=3:
            self.over = "It's a draw."
        elif not self.now.white:
            self.left, self.found = sorted(self.allowed,key=lambda m:-_order(self.now.board,m[0])), []

    def choose(self, s):
        if not self.now.white or self.over:
            return
        # A pawn that arrives becomes a queen, which is what almost everyone wants.
        move = next((m for m,_ in self.allowed if m[0]==self.picked and m[1]==s and m[2] in ("","q")),None)
        if move:
            self.play(move)
        else:
            self.picked = s if self.now.board[s].isupper() and s!=self.picked else None

    def click(self, x, y):
        self.at = min(7,max(0,int(y//self.CELL)))*8+min(7,max(0,int(x//self.CELL)))
        self.choose(self.at)

    def key(self, key):
        x, y = self.at%8, self.at//8
        ways = {Qt.Key_Left:(-1,0),Qt.Key_Right:(1,0),Qt.Key_Up:(0,-1),Qt.Key_Down:(0,1)}
        if key in ways:
            self.at = (y+ways[key][1])%8*8+(x+ways[key][0])%8
        elif key in ENTER:
            self.choose(self.at)
        elif key==Qt.Key_Backspace and len(self.before)>=2 and self.now.white:
            del self.before[-1]
            self.now, self.last, self.quiet, self.seen = self.before.pop()
            self.picked, self.allowed = None, self.now.moves()

    def step(self):
        """Pilot looks at one of its moves at a time, so that the window never stops."""
        if self.now.white or self.over:
            return
        if self.left:
            move, after = self.left.pop(0)
            best = max((v for v,_ in self.found),default=-MATE*2)
            # A little chance makes every game different. Mates are never left to chance.
            value = -search(after,1,-MATE*2,-best+12)
            self.found.append((value+(random.randint(0,12) if abs(value)<MATE else 0),move))
        else:
            self.play(max(self.found)[1])

    def paint(self, p, t):
        cell = self.CELL
        targets = {m[1] for m,_ in self.allowed if m[0]==self.picked}
        king = self.now.board.index("K" if self.now.white else "k") if self.now.check() else -1
        p.setPen(Qt.NoPen)
        for s, piece in enumerate(self.now.board):
            box = QRectF(s%8*cell,s//8*cell,cell,cell)
            color = QColor("#2f456b" if (s%8+s//8)%2 else "#5d7aa6")
            if king==s:
                color = QColor("#a33c55")
            elif s==self.picked:
                color = QColor("#35b7c4")
            elif self.last and s in self.last[:2]:
                color = QColor("#3c7f86")
            p.setBrush(color)
            p.drawRect(box)
            if piece!=".":
                p.setFont(QFont("Segoe UI Symbol",30))
                shape = self.SHAPES[piece.lower()]
                p.setPen(QColor("#0a101d" if piece.isupper() else "#c9d6ee"))
                for dx, dy in ((-1.2,0),(1.2,0),(0,-1.2),(0,1.2)):
                    p.drawText(box.translated(dx,dy),Qt.AlignCenter,shape)
                p.setPen(QColor("#ffffff" if piece.isupper() else "#10182a"))
                p.drawText(box,Qt.AlignCenter,shape)
                p.setPen(Qt.NoPen)
            if s in targets:
                p.setBrush(QColor(119,248,250,210))
                p.drawEllipse(box.center(),8,8)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#77f8fa"),3))
        p.drawRect(QRectF(self.at%8*cell,self.at//8*cell,cell,cell).adjusted(2,2,-2,-2))
        p.setPen(Qt.NoPen)


# Solitaire -----------------------------------------------------------------------------

SUITS, NAMES = "♠♥♦♣", ("A",*map(str,range(2,11)),"J","Q","K")
WASTE, HOMES = 7, 8  # Piles 0 to 6 lie on the table, then the open card, then the four piles to fill.


def _red(card):
    return card[1] in (1,2)


class Solitaire(Game):
    rate, help = 60, "Click a card, then where it goes. Right-click sends it up. Keyboard: arrows, Enter, and Space for the next card."
    WIDE, HIGH, TOP = 60, 84, 104
    GAP = (SIDE-7*WIDE)/8

    def __init__(self):
        super().__init__()
        cards = [(rank,suit) for suit in range(4) for rank in range(1,14)]  # The ace is 1.
        random.shuffle(cards)
        self.piles = [[cards.pop() for _ in range(i+1)] for i in range(7)]
        self.hidden = list(range(7))  # How many cards of each pile are still face down.
        self.stock, self.waste, self.homes = cards, [], [[],[],[],[]]
        self.picked = None  # (pile, first card)
        self.at = 0  # Where the keyboard is: 0 to 6 on the table, 7 to 13 in the row above.

    def cards(self, pile):
        return self.piles[pile] if pile<WASTE else self.waste if pile==WASTE else self.homes[pile-HOMES]

    def turn(self):
        """The next card, or all of them again."""
        self.picked = None
        if self.stock:
            self.waste.append(self.stock.pop())
        else:
            self.stock, self.waste = self.waste[::-1], []

    def fits(self, cards, pile):
        """Whether these cards may go on a pile."""
        there = self.cards(pile)
        rank, suit = cards[0]
        if pile>=HOMES:
            return len(cards)==1 and rank==len(there)+1 and (not there or there[0][1]==suit)
        return rank==13 if not there else pile<WASTE and there[-1][0]==rank+1 and _red(there[-1])!=_red(cards[0])

    def move(self, source, first, pile):
        cards = self.cards(source)[first:]
        if not cards or pile in (source,WASTE) or not self.fits(cards,pile):
            return False
        del self.cards(source)[first:]
        self.cards(pile).extend(cards)
        if source<WASTE and self.piles[source]:
            self.hidden[source] = min(self.hidden[source],len(self.piles[source])-1)
        self.picked = None
        if sum(map(len,self.homes))==52:
            self.score, self.over = 1, "You win!"
        return True

    def up(self, pile):
        """Send the last card of a pile to where it is collected."""
        cards = self.cards(pile)
        return bool(cards) and pile<HOMES and any(self.move(pile,len(cards)-1,HOMES+i) for i in range(4))

    def offset(self, pile):
        """How far apart the cards of a pile are drawn."""
        return min(24,(SIDE-self.TOP-self.HIGH-8)/max(1,len(self.piles[pile])-1))

    def spot(self, x, y):
        """(pile, card) below the mouse. The closed cards are pile -1."""
        column = min(6,max(0,int((x-self.GAP/2)//(self.WIDE+self.GAP))))
        if y<self.TOP-4:
            return (-1,0) if column==0 else (WASTE,len(self.waste)-1) if column==1 else (HOMES+column-3,0) if column>=3 else None
        cards = self.piles[column]
        return column, max(0,min(len(cards)-1,int((y-self.TOP)//self.offset(column))))

    def choose(self, pile, card):
        if pile==-1:
            self.turn()
        elif self.picked and self.picked[0]==pile:
            if self.picked[1]!=len(self.cards(pile))-1 or not self.up(pile):  # The same card twice sends it up.
                self.picked = None
        elif not (self.picked and self.move(*self.picked,pile)):
            open_ = pile<HOMES and self.cards(pile) and (pile==WASTE or card>=self.hidden[pile])
            self.picked = (pile,card) if open_ else None

    def click(self, x, y):
        where = self.spot(x,y)
        if where:
            self.at = where[0] if 0<=where[0]<WASTE else {-1:7,WASTE:8}.get(where[0],where[0]+2)
            self.choose(*where)

    def flag(self, x, y):
        where = self.spot(x,y)
        if where and where[0]>=0:
            self.up(where[0])

    def key(self, key):
        row, x = divmod(self.at,7)
        if key in (Qt.Key_Left,Qt.Key_Right):
            self.at = row*7+(x+(1 if key==Qt.Key_Right else -1))%7
            if self.at==9:  # Nothing lies there.
                self.at += 1 if key==Qt.Key_Right else -1
        elif key in (Qt.Key_Up,Qt.Key_Down):
            if key==Qt.Key_Down and self.picked and self.picked[0]==self.at and self.picked[1]<len(self.piles[self.at])-1:
                self.picked = (self.at,self.picked[1]+1)  # Take fewer cards.
            else:
                self.at = x if row else 7+x if x!=2 else 8
        elif key==Qt.Key_Space:
            self.turn()
        elif key in ENTER:
            if row:
                self.choose(*{0:(-1,0),1:(WASTE,len(self.waste)-1)}.get(x,(HOMES+x-3,0)))
            else:
                self.choose(x,self.hidden[x])

    def step(self):
        # Once every card is open and dealt, the rest is only work, so it happens by itself.
        if not self.over and not self.stock and not self.waste and not any(self.hidden):
            any(self.up(i) for i in range(7))

    def place(self, pile, card=0):
        """Where a card is drawn."""
        column = pile if pile<WASTE else {WASTE:1}.get(pile,pile-HOMES+3)
        return QRectF(self.GAP+column*(self.WIDE+self.GAP),self.TOP+card*self.offset(pile) if pile<WASTE else 10,self.WIDE,self.HIGH)

    def draw(self, p, box, card, chosen=False):
        p.setPen(QPen(QColor("#77f8fa" if chosen else "#0a101d"),3 if chosen else 1))
        p.setBrush(QColor("#28406b" if card is None else "#f3f6fd"))
        p.drawRoundedRect(box,7,7)
        if card is None:
            p.setPen(QPen(QColor("#4a6aa3"),2))
            p.drawRoundedRect(box.adjusted(7,7,-7,-7),4,4)
        else:
            p.setPen(QColor("#c4304f" if _red(card) else "#141c2e"))
            p.setFont(QFont("Segoe UI",12,QFont.DemiBold))
            p.drawText(box.adjusted(6,1,0,0),Qt.AlignLeft|Qt.AlignTop,NAMES[card[0]-1]+SUITS[card[1]])
            p.setFont(QFont("Segoe UI Symbol",22))
            p.drawText(box.adjusted(0,22,0,0),Qt.AlignCenter,SUITS[card[1]])
        p.setPen(Qt.NoPen)

    def empty(self, p, box, text=""):
        p.setPen(QPen(QColor("#33486b"),2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(box,7,7)
        p.setFont(QFont("Segoe UI Symbol",18))
        p.drawText(box,Qt.AlignCenter,text)
        p.setPen(Qt.NoPen)

    def paint(self, p, t):
        first = QRectF(self.GAP,10,self.WIDE,self.HIGH)
        if self.stock:
            self.draw(p,first,None)
        else:
            self.empty(p,first,"↻" if self.waste else "")
        for pile in range(WASTE,HOMES+4):
            cards = self.cards(pile)
            if cards:
                self.draw(p,self.place(pile),cards[-1],bool(self.picked) and self.picked[0]==pile)
            else:
                self.empty(p,self.place(pile),"" if pile==WASTE else "A")
        for pile, cards in enumerate(self.piles):
            if not cards:
                self.empty(p,self.place(pile))
            for i, card in enumerate(cards):
                self.draw(p,self.place(pile,i),None if i<self.hidden[pile] else card,bool(self.picked) and self.picked[0]==pile and i>=self.picked[1])
        # A small dot shows where the keyboard is.
        column = self.at%7
        x = self.GAP+column*(self.WIDE+self.GAP)+self.WIDE/2
        p.setBrush(QColor("#77f8fa"))
        p.drawEllipse(QPointF(x,5 if self.at>=7 else self.TOP-5),3,3)
