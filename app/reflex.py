"""Pilot's own small language model. It knows at once what the most common requests and plain conversation look like.

It counts words and pieces of words, and gives a probability for each kind of request. That takes well under a
millisecond on the processor. Only when it is sure is the large model spared a question. It is trained on this
computer by train.py, together with the way its user words things.
"""
import logging
import re
import threading
import zlib
from pathlib import Path

import numpy as np

FILE = Path(__file__).resolve().parent/"reflex.npz"
BANK = FILE.with_name("training.txt")
SIZE = 1<<15
SURE = {"act":.95, "chat":.95}  # Chosen with cross-validation in train.py, so that mistakes are rarer than the large model's.
LOCK = threading.Lock()
_model = None  # (table, names), or () when the file is missing.
_known = None  # The user's own sentences in it.


def features(text):
    """Positions of the words, word pairs and letter groups in a table of fixed size."""
    words = re.findall(r"[a-z0-9']+",text.lower().replace("’","'"))
    padded = ["<",*words,">"]
    parts = ["w"+w for w in words]+["p"+a+" "+b for a,b in zip(padded,padded[1:])]
    for word in words:
        word = f"<{word}>"
        parts += ["c"+word[i:i+n] for n in (3,4,5) for i in range(len(word)-n+1)]
    return np.unique(np.array([zlib.crc32(p.encode())%SIZE for p in parts],dtype=np.int64))


def fit(rows, labels, weights=None, start=None, rounds=14, rate=.35, decay=2e-6, seed=0):
    """Logistic regression with AdaGrad. rows are results of features(), labels are numbers."""
    count = max(labels)+1 if start is None else start.shape[1]
    table = np.zeros((SIZE,count),dtype=np.float32) if start is None else start.astype(np.float32)
    seen = np.full_like(table,1e-2)
    random = np.random.default_rng(seed)
    weights = np.ones(len(rows)) if weights is None else weights
    for _ in range(rounds):
        for i in random.permutation(len(rows)):
            row = rows[i]
            if not len(row):
                continue
            scale = 1/np.sqrt(len(row))
            score = table[row].sum(0)*scale
            chance = np.exp(score-score.max())
            chance /= chance.sum()
            chance[labels[i]] -= 1
            slope = chance*scale*weights[i]+decay*table[row]
            seen[row] += slope*slope
            table[row] -= rate*slope/np.sqrt(seen[row])
    return table


def chances(table, row):
    score = table[row].sum(0)/np.sqrt(max(1,len(row)))
    chance = np.exp(score-score.max())
    return chance/chance.sum()


def save(table, names, path=None):
    np.savez_compressed(path or FILE,table=np.round(table,2).astype(np.float16),names=np.array(names))


def base():
    """The model as it was shipped, or None."""
    try:
        with np.load(FILE,allow_pickle=False) as saved:
            return saved["table"].astype(np.float32), [str(n) for n in saved["names"]]
    except (OSError,ValueError,KeyError) as error:
        logging.warning("The small model is missing (%s)",type(error).__name__)
        return None


def bank():
    """The sentences it was trained on: [(kind, sentence)]."""
    try:
        return [tuple(line.split("\t",1)) for line in BANK.read_text(encoding="utf-8").splitlines() if "\t" in line]
    except OSError:
        return []


def personal(model, heard, sample=500):
    """Train further on how this user words things. Some of the first sentences are mixed in, so nothing is forgotten."""
    table, names = model
    rows, labels, weights = [], [], []
    for said, steps in heard:
        name = steps[0].lower() if len(steps)==1 and steps[0].lower() in names else "other"
        for _ in range(4):
            rows.append(features(said))
            labels.append(names.index(name))
            weights.append(2)
    if not rows:
        return model
    old = bank()
    for i in np.random.default_rng(0).permutation(len(old))[:sample]:
        rows.append(features(old[i][1]))
        labels.append(names.index(old[i][0]))
        weights.append(1)
    return fit(rows,labels,weights,table,rounds=4,rate=.1), names


def refresh():
    """Take in what was learned or taken back since the last time. Under a second, in the background."""
    global _model, _known
    import learning
    heard = [h for h in learning.load()["heard"] if isinstance(h,list) and len(h)==2 and h[1]]
    with LOCK:
        if _model is not None and heard==_known:
            return False
        shipped = base()
        _model, _known = (personal(shipped,heard) if shipped else ()), heard
        return True


def refresh_soon():
    threading.Thread(target=refresh,daemon=True).start()


def guess(text):
    """(kind of request, probability). Kinds are "chat", "other" or the request itself."""
    if _model is None:
        refresh()
    if not _model or not 1<=len(text.split())<=40:
        return "other",0.
    table, names = _model
    chance = chances(table,features(text))
    best = int(chance.argmax())
    return names[best],float(chance[best])


# Numbers, names of places, several requests at once and refusals are for the large model.
DETAILS = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|eighty|hundred|half|quarter|percent|and|then|but|or|not|don't|never|if|when|after|before|until|"
                     r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekend|week|every|later)\b",re.I)
PLACE = re.compile(r"\b(?:in|for|at|to) (?!(?:the|my|me|a|this|today|tomorrow|here|now|us|you|it)\b)\w+",re.I)
# Things Pilot can do something about. Talk about them may still be a wish.
TOPICS = re.compile(r"\b(?:pilot|you|your|screens?|display|monitor|bright\w*|dark\w*|dim\w*|light|volume|sounds?|loud\w*|quiet\w*|noise|noisy|hear|speak\w*|voice|music|songs?|tracks?|tune|singer|artist|play\w*|games?|timers?|alarms?|clock|minutes?|hours?|"
                    r"wake|bed|remind\w*|forget|reminders?|tasks?|notes?|lists?|store|shop\w*|groceries|out of|ran out|weather|rain\w*|umbrella|coat|jacket|cold|hot|outside|sunny|snow\w*|schedule|plans?|planned|calendar|today|tomorrow|"
                    r"e?-?mails?|inbox|message|write|wrote|cat|kitty|pet|files?|downloads?|folder|documents?|open|close|start|stop|turn|switch|computer|laptop|pc|lock|screenshot|browser|chrome|spotify|app|apps|window|focus|notifications?|recipe|cook\w*|dinner|exercis\w*|work ?out|stretch\w*|motivat\w*|copied|clipboard|habits?|water|spent|expenses?|birthdays?|flashcards?|need|want|can|could|would|should|please)\b",re.I)


def sure(text):
    """What it is certain about: a request, "chat", or "" when the large model should decide."""
    name, chance = guess(text)
    if name=="chat":
        return name if chance>=SURE["chat"] and not TOPICS.search(text) else ""
    if name=="other" or chance<SURE["act"] or DETAILS.search(text) or "weather" in name and PLACE.search(text):
        return ""
    return name


COUNTS = {"act":0,"chat":0}  # What it settled by itself since Pilot was started.
_index = None


def ready():
    """Load everything now, so that the first request isn't slower."""
    refresh()
    alike("good morning")


def follow():
    """Train in the background when the user's own sentences changed."""
    import learning
    if _known is not None and len(_known)!=len(learning.load()["heard"]):
        refresh_soon()


def forget():
    """Back to the shipped model, at once."""
    global _model, _known
    with LOCK:
        _model = _known = None


def alike(text, most=4):
    """The training sentences that resemble this one most: [(sentence, [requests])]."""
    global _index
    if _index is None:
        known = [(kind,said) for kind,said in bank() if kind!="other"]
        rows = [features(said) for _,said in known]
        flat = np.concatenate(rows) if rows else np.zeros(0,dtype=np.int64)
        rare = np.log(1+len(rows)/(1+np.bincount(flat,minlength=SIZE)))
        _index = known, flat, np.repeat(np.arange(len(rows)),[len(r) for r in rows]), rare, np.array([np.sqrt((rare[r]**2).sum()) for r in rows])
    known, flat, owner, rare, length = _index
    if not known:
        return []
    row = features(text)
    here = np.zeros(SIZE)
    here[row] = rare[row]**2
    score = np.bincount(owner,weights=here[flat],minlength=len(known))/(length*np.sqrt((rare[row]**2).sum())+1e-9)
    return [(known[i][1],[] if known[i][0]=="chat" else [known[i][0]]) for i in np.argsort(-score)[:most] if score[i]>.15]
