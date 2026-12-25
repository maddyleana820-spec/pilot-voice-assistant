"""What Pilot mishears and what was really said, learned when the user corrects it. Kept in fixes.json on this PC."""
import difflib
import json
import re
import threading
import time

import commands
import learning

MOST = 200
LOCK = threading.Lock()
# "No, I said ..." with the right words, and complaints without them.
COMPLAINT = re.compile(r"(?:no,? |hey,? |sorry,? |but )*(?:(?:that's|that is|that was|it's) not what i said|i (?:didn't|did not|never) say that|you (?:misheard|misunderstood)(?: me| that)?|"
                       r"you (?:heard|got) (?:me|that|it) wrong|you didn't hear me (?:right|correctly|properly))",re.I)
# One of these in place of another changes the meaning, so such a mistake is never made into a rule.
MEANING = set("no not don't dont nope yes yeah yep never on off up down left right in out open close start stop play pause add remove delete cancel confirm mute unmute lock shut restart today tomorrow yesterday "
              "am pm morning evening more less louder quieter faster slower first last next previous before after my your his her "
              "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand half quarter".split())
# After any of these the name of a program or a song is expected, so a fix for one also holds for the others.
VERBS = set("open close start launch quit minimize maximize switch play".split())
_before = {}  # Corrected sentences and how they sounded, so that a wrong fix can be replaced.


def _words(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*",text.lower().replace("’","'"))


def _load():
    try:
        saved = json.loads((learning.BASE/"fixes.json").read_text(encoding="utf-8"))
        return [f for f in saved if isinstance(f,list) and len(f)==2 and all(isinstance(t,str) for t in f)]
    except (OSError,ValueError,TypeError):
        return []


def _save(fixes):
    tmp = learning.BASE/"fixes.tmp"
    tmp.write_text(json.dumps(fixes[-MOST:],indent=1,ensure_ascii=False),encoding="utf-8")
    tmp.replace(learning.BASE/"fixes.json")


def known():
    """Pairs of what was heard and what was meant, newest last."""
    return _load()


def request(text):
    """What was asked for, or nothing if it was only a complaint about the sentence before."""
    return "" if COMPLAINT.fullmatch(text.strip(" .!?,").replace("’","'")) else text


def alike(a, b):
    """How similar two sentences sound, roughly, from 0 to 1."""
    return difflib.SequenceMatcher(None,"".join(_words(a)),"".join(_words(b))).ratio()


def _spans(heard, meant):
    """The parts that differ: (word before, misheard words, right words, word after)."""
    a, b = _words(heard), _words(meant)
    shown = re.findall(r"[^\W_]+(?:['’][^\W_]+)*",meant)
    for kind,i,j,k,m in difflib.SequenceMatcher(None,a,b,False).get_opcodes():
        if kind!="equal":
            yield a[i-1] if i else "", a[i:j], shown[k:m], a[j] if j<len(a) else ""


def _real(text):
    """Whether these words are a command, or the name of a program on this computer. Those must keep working."""
    try:
        return bool(commands.direct(text) or commands.direct("open "+text))
    except ValueError:
        return True


def learn(heard, meant):
    """Remember a correction. False when it is no mishearing, or too risky to repeat by itself."""
    heard = _before.get(learning.key_of(heard),heard).strip()
    meant = meant.strip()
    if not 1<=len(_words(heard))<=25 or not _words(meant) or len(meant)>200 or learning._SECRET.search(heard+" "+meant):
        return False
    if _words(heard)==_words(meant) or alike(heard,meant)<.45:
        return False
    if _real(heard):
        return False
    for _,wrong,right,_ in _spans(heard,meant):
        if wrong and _real(" ".join(wrong)):
            return False
        if any(w in MEANING or re.search(r"\d",w) for w in [*wrong,*_words(" ".join(right))]):
            return False
    with LOCK:
        gone = (_words(heard),_words(meant))
        _save([f for f in _load() if _words(f[0]) not in gone]+[[heard[:200],meant]])
    return True


def forget(heard=None):
    with LOCK:
        _save([f for f in _load() if heard is not None and f[0]!=heard])


def apply(text):
    """The sentence with known mishearings put right."""
    from dialogue import ADDRESS
    called = ADDRESS.match(text)
    start = called.end() if called else 0
    said = text[start:]
    fixes = _load()
    if not fixes or not _words(said):
        return text
    fixed = next((meant for heard,meant in reversed(fixes) if _words(heard)==_words(said)),None)
    if fixed is None:
        fixed = said
        for heard, meant in reversed(fixes):
            for before,wrong,right,after in _spans(heard,meant):
                if wrong and right and len(wrong)<=4 and len(right)<=4:
                    fixed = _put_right(fixed,before,wrong,right,after)
    if fixed==said:
        return text
    if len(_before)>50:
        _before.clear()
    _before[learning.key_of(fixed)] = said
    return text[:start]+fixed


def _put_right(text, before, wrong, right, after):
    """Replace misheard words, but only next to a word they were misheard with. "Disco" stays a real word elsewhere."""
    found = list(re.finditer(r"[^\W_]+(?:['’][^\W_]+)*",text))
    words = [m[0].lower().replace("’","'") for m in found]
    for i in range(len(words)-len(wrong)+1):
        if words[i:i+len(wrong)]!=wrong:
            continue
        left, end = words[i-1] if i else "", i+len(wrong)
        follows = words[end] if end<len(words) else ""
        if before and (left==before or left in VERBS and before in VERBS) or after and follows==after and after not in ("the","a","and","to","of","for"):
            return text[:found[i].start()]+" ".join(right)+text[found[end-1].end():]
    return text


def names():
    """Words that were often misheard, as a hint for the listening model."""
    found = []
    for heard, meant in reversed(_load()):
        for _,_,right,_ in _spans(heard,meant):
            word = " ".join(right)
            if word[:1].isupper() and len(word)<30 and word not in found:
                found.append(word)
    return found[:8]


class Complaint:
    """After "that's not what I said", the next sentence shows what was meant."""
    def __init__(self):
        self.heard, self.until = "", 0

    def open(self, heard):
        self.heard, self.until = heard, time.monotonic()+60
        return "Sorry. Say it once more, or type it on my Talk page."

    def answer(self, text):
        """What to say when it was misheard the same way again, otherwise None."""
        heard, self.heard = self.heard, ""
        if not heard or time.monotonic()>self.until:
            return None
        if _words(heard)==_words(text):
            self.heard, self.until = heard, time.monotonic()+180
            return f"I still hear: {heard.strip(' .!?')}. Please type it on my Talk page, and I'll remember it."
        learn(heard,text)
        return None