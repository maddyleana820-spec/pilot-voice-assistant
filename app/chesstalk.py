"""Chess moves said aloud, such as "knight to f3", while the chess board is open."""
import random
import re
import time

from chessrules import MATE, PIECES, search, spoken, square

GAME = None  # The open game, or None. games.py keeps this up to date.

_LETTERS = {"alpha":"a","ay":"a","bravo":"b","bee":"b","be":"b","charlie":"c","see":"c","sea":"c","delta":"d","dee":"d","echo":"e","foxtrot":"f","ef":"f","golf":"g","gee":"g","hotel":"h","aitch":"h","age":"h"}
_NUMBERS = {"one":"1","won":"1","two":"2","too":"2","three":"3","four":"4","for":"4","five":"5","six":"6","seven":"7","eight":"8","ate":"8"}
_KINDS = {**{name:kind for kind,name in PIECES.items()},"night":"n","horse":"n","tower":"r","rock":"r","prawn":"p","pond":"p"}
_FILLERS = {"to","takes","take","captures","capture","x","on","from","move","my","the","please","and","check","checkmate","at","goes","go","moves","i","i'll","let's","with","play","a","it's"}


def _parts(key):
    """(kinds, squares, single letters) in a spoken move, or None when other words are in it too."""
    text = re.sub(r"\b([a-h])[- ]?([1-8])\b",r"\1\2",re.sub(r"[.,!?]"," ",key))
    words, kinds, squares, letters = text.split(), [], [], []
    i = 0
    while i<len(words):
        word, after = words[i], words[i+1] if i+1<len(words) else ""
        letter = word if re.fullmatch(r"[a-h]",word) else _LETTERS.get(word)
        digit = after if re.fullmatch(r"[1-8]",after) else _NUMBERS.get(after)
        if letter and digit:
            squares.append(letter+digit)
            i += 1
        elif re.fullmatch(r"[a-h][1-8]",word):
            squares.append(word)
        elif word in _KINDS:
            kinds.append(_KINDS[word])
        elif letter and word!="a":
            letters.append(letter)
        elif word not in _FILLERS:
            return None
        i += 1
    return kinds, squares, letters


def find(position, key):
    """The allowed moves that a sentence could mean, or None if it isn't about a move."""
    allowed = [m for m,_ in position.moves() if m[2] in ("","q")]
    if re.fullmatch(r"(?:i |i'll |let's |please )?castles?(?: (?:on )?(?:the )?(?:(?:king|queen)(?:'?s)?[ -]?side|short|long|left|right))?|castling",key):
        sides = [m for m in allowed if position.board[m[0]].lower()=="k" and abs(m[0]-m[1])==2]
        if re.search(r"king|short|right",key):
            return [m for m in sides if m[1]>m[0]]
        return [m for m in sides if m[1]<m[0]] if re.search(r"queen|long|left",key) else sides
    parts = _parts(key)
    if not parts or not parts[1] or len(parts[1])>2 or len(parts[0])>2:
        return None
    kinds, squares, letters = parts
    fits = [m for m in allowed if square(m[1])==squares[-1] and (len(squares)==1 or square(m[0])==squares[0])]
    if len(squares)==1 and kinds:
        fits = [m for m in fits if position.board[m[0]].lower()==kinds[0]]
    elif len(squares)==1:
        pawns = [m for m in fits if position.board[m[0]].lower()=="p"]
        fits = pawns or fits
    if len(fits)>1 and letters:
        fits = [m for m in fits if square(m[0])[0]==letters[0]]
    return fits


def request(key):
    """(name, details) for something said about the open game, or None."""
    game = GAME
    if game is None:
        return None
    if re.fullmatch(r"(?:please )?(?:take (?:that|it|(?:my|the|that)(?: last)? move) back|take back (?:that|my|the)(?: last)? move|undo(?: (?:that|my|the)(?: last)? move)?)",key):
        return "chess",("back",)
    if re.fullmatch(r"(?:give me |can i have |i need )?(?:a |some )?(?:hint|tip|help)(?: please)?|what (?:should|would) (?:i|you) (?:play|move|do)(?: (?:here|now|next))?|what's (?:a |the |my )?(?:good|best) move|(?:any|do you have any) (?:ideas?|tips?|hints?)",key):
        return "chess",("hint",)
    if re.fullmatch(r"whose (?:turn|move) is it|is it my (?:turn|move)|what did you (?:play|move)|what was your (?:last )?move",key):
        return "chess",("turn",)
    return ("chess",("move",key)) if find(game.now,key) is not None else None


def _told(game):
    """The last move in words."""
    before = game.before[-1][0]
    return spoken(before,game.last,game.now)


def _wait(done, seconds):
    until = time.monotonic()+seconds
    while not done() and time.monotonic()<until:
        time.sleep(.03)
    return done()


def do_chess(what, key=""):
    game = GAME
    if game is None:
        return "Open the board first. Say, play chess."
    if game.over:
        return game.over+" Press New game to play again."
    if what=="turn":
        return ("It's your turn. "+(f"I played {_told(game)}." if game.last else "You are White.")) if game.now.white else "One moment, I'm thinking."
    if not game.now.white and not _wait(lambda:game.now.white or game.over,6):
        return "One moment, I'm still thinking."
    if what=="back":
        if len(game.before)<2:
            return "There's nothing to take back yet."
        game.wanted.append("back")
        return "Okay, that move is gone."
    if what=="hint":
        position = game.now
        value, _, best, after = max((-search(p,1),random.random(),m,p) for m,p in position.moves())
        return f"I'd play {spoken(position,best,after)}."+(" That's mate!" if value>=MATE else "")
    fits = find(game.now,key) or []
    if not fits:
        return "That move isn't possible here."+(" You're in check." if game.now.check() else "")
    if len(fits)>1:
        return "Which one? "+" or ".join(square(m[0]) for m in fits[:3]).capitalize()+"? Say where it starts, and where it goes."
    count = game.moved
    game.wanted.append(fits[0])
    if not _wait(lambda:game.moved>=count+2 or game.over and game.moved>count,8):
        return "Okay. I'm thinking."
    if game.over and game.moved<count+2:
        return game.over
    return _told(game).capitalize()+"."+(f" {game.over}" if game.over else "")
