"""The rules of chess, and a small player that looks a few moves ahead."""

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


def order(board, move):
    """Which moves to look at first: good captures and new queens."""
    a, b, turn = move
    return 10*WORTH.get(board[b].lower(),0)-WORTH[board[a].lower()]+(9000 if turn=="q" else 0)


def _calm(position, low, high):
    """The worth after all exchanges that are still open, so that no piece is given away."""
    best = position.worth()
    if best>=high:
        return best
    low = max(low,best)
    for _, after in sorted(position.moves(True),key=lambda m:-order(position.board,m[0])):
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
    for _, after in sorted(moves,key=lambda m:-order(position.board,m[0])):
        best = max(best,-search(after,depth-1,-high,-low))
        low = max(low,best)
        if low>=high:
            break
    return best


PIECES = {"k":"king","q":"queen","r":"rook","b":"bishop","n":"knight","p":"pawn"}


def square(s):
    return "abcdefgh"[s%8]+str(8-s//8)


def spoken(before, move, after):
    """A move in words, such as "knight takes e5, check"."""
    a, b, turn = move
    kind = before.board[a].lower()
    if kind=="k" and abs(a-b)==2:
        said = "castle"
    else:
        takes = before.board[b]!="." or kind=="p" and a%8!=b%8
        said = f"{PIECES[kind]} {'takes' if takes else 'to'} {square(b)}"+(f" and becomes a {PIECES[turn]}" if turn else "")
    return said+(", check" if after.check() and after.moves() else "")
