"""Remembering conversations: a line about each one, and lasting facts the user mentioned. Kept on this PC."""
from contextlib import closing
from datetime import date, timedelta
import logging
import re
import threading
import time

import learning
import mail
import organizer

QUIET = 75  # Seconds after the last word before a conversation counts as over.
KEEP = 60
_said, _last = [], 0.
_lock = threading.Lock()
TASK = """You keep the memory of a voice assistant. You get a conversation. Lines starting with USER are what the user said, lines starting with PILOT are the assistant.
summary: one short sentence in the past tense about what the user wanted or talked about, starting with You. Empty if it was only small talk or commands.
facts: at most three lasting facts the USER stated about themselves, their people, pets, likes or plans, each in the user's own first person, such as: my sister is called Anna. i am learning the guitar. i don't like mushrooms. Only what the user clearly said themselves. Never guesses, passing moods, questions, what PILOT said, passwords, numbers, money or health. Nothing that is over within weeks, such as an appointment. Usually this list is empty."""


def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS talks (id INTEGER PRIMARY KEY, day TEXT, summary TEXT)")
    return con


def heard(question, answer):
    """One exchange of a real conversation."""
    global _last
    with _lock:
        _said.append((question[:400],re.sub(r"<[^>]*>","",answer)[:250]))
        del _said[:-14]
        _last = time.monotonic()


def drop():
    with _lock:
        _said.clear()


def _own(fact, words):
    """Whether the user's own words are behind a fact."""
    key = learning._terms(fact)
    return bool(key) and len(key & learning._terms(words))>=max(1,len(key)*.6)


def digest(now=None):
    """Once a conversation is over, keep what matters. Called from time to time in the background."""
    with _lock:
        if len(_said)<2 or (now or time.monotonic())-_last<QUIET:
            return None
        talk = list(_said)
        _said.clear()
    try:
        found = mail._model(TASK,"\n".join(f"USER: {q}\nPILOT: {a}" for q,a in talk),{"summary":{"type":"string"},"facts":{"type":"array","maxItems":3,"items":{"type":"string","maxLength":120}}},300)
    except mail.Trouble:
        return None
    words = " ".join(q for q,_ in talk)
    summary = " ".join(str(found["summary"]).split())[:220]
    if summary and not learning._SECRET.search(summary):
        with closing(_db()) as con:
            con.execute("INSERT INTO talks(day,summary) VALUES (?,?)",(date.today().isoformat(),summary))
            con.execute("DELETE FROM talks WHERE id NOT IN (SELECT id FROM talks ORDER BY id DESC LIMIT ?)",(KEEP,))
    known = {learning.key_of(f) for f in learning.load()["facts"]}
    for fact in found["facts"]:
        fact = str(fact).strip(" .")
        if re.match(r"(?:my|i|i'm|we|our)\b",fact.replace("\u2019","'"),re.I) and 3<=len(fact.split())<=16 and learning.key_of(fact) not in known and _own(fact,words) and not re.search(r"\b(?:today|tomorrow|tonight|yesterday|next|this|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b",fact,re.I):
            learning.add_fact(fact)
    return summary


def talks(day=None):
    with closing(_db()) as con:
        return con.execute("SELECT id,day,summary FROM talks"+(" WHERE day=?" if day else "")+" ORDER BY id DESC",(day,) if day else ()).fetchall()


def forget(number=None):
    drop()
    with closing(_db()) as con:
        con.execute("DELETE FROM talks"+(" WHERE id=?" if number else ""),(number,) if number else ())


def context(question):
    """Earlier conversations that fit this question."""
    wanted, today = learning._terms(question), date.today()
    again = re.search(r"\b(?:last time|earlier|before|yesterday|again|remember|we talked|i told you)\b",question,re.I)
    fits = [(day,text) for _,day,text in talks() if wanted & learning._terms(text)][:2] or [(d,t) for _,d,t in talks()[:2] if again]
    return "Earlier conversations: "+" ".join(f"({_when(date.fromisoformat(day),today)}) {text}" for day,text in fits) if fits else ""


def _when(day, today):
    gone = (today-day).days
    return "today" if gone==0 else "yesterday" if gone==1 else f"{gone} days ago"


ASKED = re.compile(r"(?:do you remember )?what (?:did we|were we|have we) (?:talk(?:ed|ing)?|chat(?:ted|ting)?|discuss(?:ed|ing)?|speak(?:ing)?)(?: about)?(?: (last time|yesterday|today|earlier|recently|this week|before))?",re.I)
ERASE = re.compile(r"(?:please )?(?:forget|delete|erase) (?:what we talked about|(?:all )?(?:our|my) (?:old |past |earlier )?conversations)",re.I)


def request(key):
    """What to say about earlier conversations, or None."""
    if ERASE.fullmatch(key):
        forget()
        return "Okay, I've forgotten our earlier conversations."
    m = ASKED.fullmatch(key)
    if not m:
        return None
    day = {"yesterday":date.today()-timedelta(days=1),"today":date.today()}.get((m[1] or "").lower())
    found = talks(day.isoformat() if day else None)[:3]
    if not found:
        return "I don't have anything noted for that. I only remember longer conversations."
    return " ".join((("" if day else {"today":"Today: ","yesterday":"Yesterday: "}.get(_when(date.fromisoformat(d),date.today()),_when(date.fromisoformat(d),date.today()).capitalize()+": "))+text.rstrip(".")+".") for _,d,text in reversed(found))


def names():
    """Names the user mentioned, so that they are understood when spoken."""
    found = []
    for fact in reversed(learning.load()["facts"]):
        for name in re.findall(r"(?:called|named|name is|name's|call me|with|friend|brother|sister|boss|wife|husband|teacher) ([A-Z][a-z]{2,14})\b",fact):
            if name not in found:
                found.append(name)
    return found[:6]


def quietly():
    try:
        digest()
    except Exception as error:
        logging.warning("Memory unavailable (%s)",type(error).__name__)
