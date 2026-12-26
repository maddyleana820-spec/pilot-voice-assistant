"""Persistent local tasks and dedicated Windows file tools."""
import math
import os
from pathlib import Path
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta

from folders import known_folder

BASE = Path(__file__).resolve().parent
DATABASE = BASE/"tasks.sqlite3"
PLACES = ("Desktop","Documents","Downloads","Pictures","Music","Videos")
NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()


TENS = {"twenty":20,"thirty":30,"forty":40,"fifty":50,"sixty":60,"seventy":70,"eighty":80,"ninety":90}


def number(word):
    tens, _, unit = word.replace("-"," ").partition(" ")
    if tens in TENS and (not unit or unit in NUMBERS[1:10]):
        return TENS[tens]+(NUMBERS.index(unit) if unit else 0)
    if word in NUMBERS:
        return NUMBERS.index(word)
    return int(word) if word.isdecimal() and len(word)<9 else {"a":1,"an":1}.get(word,0)


CLOCK = r"(?P<day>today |tomorrow )?at (?P<hour>\w+)(?::(?P<minute>[0-5]\d))?(?: ?(?P<half>[ap])\.?m\.?| o'?clock)?(?P<after> today| tomorrow)?"


def clock_delay(match, now=None):
    """Seconds until a spoken clock time, or 0 if it is invalid or already past."""
    now = now or datetime.now()
    word = match["hour"].lower()
    hour = 12 if word=="noon" else 0 if word=="midnight" else number(word)
    if not hour and word not in ("midnight","0","00"):
        return 0
    half = (match["half"] or "").lower()
    if hour>23 or (half and not 1<=hour<=12):
        return 0
    day = (match["day"] or match["after"] or "").strip().lower()
    exact = bool(half) or word in ("noon","midnight") or hour>12 or hour==0
    if half:
        hour = hour%12+(12 if half=="p" else 0)
    elif day=="tomorrow" and not exact and hour<7:
        hour += 12  # "Tomorrow at three" means the afternoon.
    due = now.replace(hour=hour,minute=int(match["minute"] or 0),second=0,microsecond=0)
    if day=="tomorrow":
        due += timedelta(days=1)
    elif due<=now and not exact and hour<12 and due+timedelta(hours=12)>now:
        due += timedelta(hours=12)  # A bare "at five" means the next five o'clock.
    elif due<=now:
        if day=="today":
            return 0
        due += timedelta(days=1)
    return max(1,math.ceil(due.timestamp()-now.timestamp()))  # Rounded down, 10 PM would read back as 9:59.


def db():
    con = sqlite3.connect(DATABASE,timeout=3,isolation_level=None)
    con.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, title TEXT, due REAL, done INTEGER DEFAULT 0, announced INTEGER DEFAULT 0)")
    return con


def add_task(title: str, delay_seconds: int=0) -> str:
    """Add an open local task, optionally with a reminder after a delay."""
    title = title.strip()
    if not title or not title.isprintable() or len(title)>240 or not 0<=delay_seconds<=31536000:
        return "Please give me a short task and a valid time."
    due = time.time()+delay_seconds if delay_seconds else None
    with closing(db()) as con:
        i = con.execute("INSERT INTO tasks(title,due) VALUES (?,?)",(title,due)).lastrowid
    if not due:
        return f"Added task {i}. {title}."
    ahead = (datetime.fromtimestamp(due).date()-datetime.now().date()).days
    day = "" if not ahead else "tomorrow " if ahead==1 else time.strftime("on %A " if ahead<7 else "on %B %d ",time.localtime(due))
    return f"Okay, I'll remind you {day}at {time.strftime('%H:%M',time.localtime(due))}: {title}."


def list_tasks() -> str:
    """Read pending tasks, earliest reminders first."""
    with closing(db()) as con:
        rows = con.execute("SELECT id,title,due FROM tasks WHERE done=0 ORDER BY due IS NULL,due,id LIMIT 10").fetchall()
    return " ".join(f"Task {i}. {title}."+(time.strftime(" Due %b %d at %H:%M.",time.localtime(due)) if due else "") for i,title,due in rows) or "No open tasks."


def complete_task(task_id: int) -> str:
    """Mark a task complete and cancel any outstanding reminder."""
    with closing(db()) as con:
        changed = con.execute("UPDATE tasks SET done=1 WHERE id=? AND done=0",(task_id,)).rowcount
    return f"Completed task {task_id}." if changed else "I couldn't find that open task."


def due_reminder():
    with closing(db()) as con:
        row=con.execute("SELECT id,title FROM tasks WHERE done=0 AND announced=0 AND due<=? ORDER BY due LIMIT 1",(time.time(),)).fetchone()
        if row and con.execute("UPDATE tasks SET announced=1 WHERE id=? AND announced=0 AND done=0",(row[0],)).rowcount:
            return "Reminder. "+row[1]


def find_files(query: str) -> str:
    """Search file names in the user's standard folders, without reading contents."""
    query=query.strip().casefold()
    if not query:
        return "Please give me a file name."
    found=[]
    deadline=time.monotonic()+3
    for folder in PLACES:
        root = known_folder(folder)
        for parent, dirs, files in os.walk(root):
            if time.monotonic()>deadline:
                return "Partial results. "+("; ".join(found) or "Try a more specific name.")
            dirs[:]=[d for d in dirs if not d.startswith(".") and not (Path(parent)/d).is_junction()]
            for name in files:
                if query in name.casefold():
                    found.append(str(Path(folder)/(Path(parent)/name).relative_to(root)))
                    if len(found)>=5:
                        return "; ".join(found)
    return "; ".join(found) or "No matching file names in the standard folders."


def save_note(text: str) -> str:
    """Create a new note in the local search library without replacing existing files."""
    if not text.strip() or len(text)>1200:
        return "Please dictate a short note."
    root = BASE/"Library"
    root.mkdir(exist_ok=True)
    stamp = time.time_ns()
    while (root/f"Note-{stamp}.txt").exists():  # Two notes in the same tick of the clock.
        stamp += 1
    name = root/f"Note-{stamp}.txt"
    with name.open("x",encoding="utf-8") as f:
        f.write(text)
    return "Saved a new note in your library."


def request(text):
    t=re.sub(r"^please\s+","",text.strip().rstrip(".!?"),flags=re.I)
    key=t.lower()
    if key in ("my tasks","list tasks","list my tasks","what are my tasks","what's on my list","list reminders","read my tasks","show my tasks"):
        return "list_tasks",{}
    if key in ("system status","check system status","battery status","check battery"):
        return "system_status",{}
    for pattern, name, arg in [
        (r"(?:add|put) (.+?) (?:to|on|onto) (?:my |the |our )?(?:to-?do|to do|task)s?(?: list)?","add_task","title"),
        (r"(?:add (?:a )?task|new task|add to my list)[: ,]+(.+)","add_task","title"),
        (r"(?:take (?:a )?note|save (?:a )?note|remember this)[: ,]+(.+)","save_note","text"),
        (r"(?:find|search for|look for|where is) (?:a |my |the )?files? (?:named |called |containing )?(.+)","find_files","query")]:
        m=re.fullmatch(pattern,t,re.I)
        if m:
            return name,{arg:m[1]}
    m=re.fullmatch(r"(?:finish|complete|mark) task (?:number )?(\w+)(?: (?:as )?done)?",key)
    if m and number(m[1]):
        return "complete_task",{"task_id":number(m[1])}
    t=re.sub(r"\bin (?:half an hour|a half hour)\b","in 30 minutes",t,flags=re.I)
    for pattern in (r"remind me "+CLOCK+r"[:, ]+to (?P<title>.+)", r"remind me to (?P<title>.+?) "+CLOCK):
        m=re.fullmatch(pattern,t,re.I)
        delay=clock_delay(m) if m else 0
        if delay:
            return "add_task",{"title":m["title"],"delay_seconds":delay}
    amount=r"(?P<n>(?:"+"|".join(TENS)+r")[- ]\w+|\w+)"
    for pattern in (r"remind me in "+amount+r" (?P<unit>seconds?|minutes?|hours?|days?)[:, ]+to (?P<title>.+)",
                    r"remind me to (?P<title>.+) in "+amount+r" (?P<unit>seconds?|minutes?|hours?|days?)"):
        m=re.fullmatch(pattern,t,re.I)
        if m and number(m['n'].lower()):
            delay=number(m['n'].lower())*{"second":1,"minute":60,"hour":3600,"day":86400}[m['unit'].lower().rstrip("s")]
            return "add_task",{"title":m['title'],"delay_seconds":delay}
