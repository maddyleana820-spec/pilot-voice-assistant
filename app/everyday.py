"""Timers, alarms, repeating reminders and weather."""
from collections import namedtuple
from contextlib import closing
from datetime import date, datetime, timedelta
import json
import re
import time
from urllib.parse import urlencode

import organizer
from organizer import CLOCK, NUMBERS, TENS, clock_delay, number
from sound import get_volume, now_playing, set_volume
from outside import urlopen

WEEK = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
LATE = 300  # Seconds after which a timer missed while Pilot was closed is only mentioned.
PLANS = ("action","confirmed")  # Requests to carry out later. "Confirmed" ones may lose work and were approved beforehand.
Due = namedtuple("Due","kind label sentence rings")


# Storage ---------------------------------------------------------------------

def db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS timers (id INTEGER PRIMARY KEY, kind TEXT, label TEXT, due REAL, repeat TEXT DEFAULT '')")
    con.execute("CREATE TABLE IF NOT EXISTS rang (kind TEXT, label TEXT, at REAL)")
    return con


def _add(kind, label, due, repeat=""):
    with closing(db()) as con:
        con.execute("INSERT INTO timers(kind,label,due,repeat) VALUES (?,?,?,?)",(kind,label,due,repeat))


def next_timer():
    """(label, when it ends) of the timer that ends first, or None."""
    with closing(db()) as con:
        return con.execute("SELECT label,due FROM timers WHERE kind='timer' AND due>? ORDER BY due LIMIT 1",(time.time(),)).fetchone()


def duration(seconds):
    seconds = max(0,round(seconds))
    if seconds >= 600:
        seconds = round(seconds/60)*60
    parts = [(seconds//3600,"hour"),(seconds%3600//60,"minute"),(seconds%60,"second")]
    return " and ".join(f"{n} {unit}{'s' if n!=1 else ''}" for n,unit in parts if n) or "a moment"


def _when(due):
    day = datetime.fromtimestamp(due)
    ahead = (day.date()-datetime.now().date()).days
    return ("" if not ahead else "tomorrow " if ahead==1 else day.strftime("%A "))+"at "+day.strftime("%H:%M")


def _days(repeat):
    if repeat.startswith("m"):
        minutes = int(repeat[1:])
        return "every hour, next" if minutes==60 else "every "+duration(minutes*60)+", next"
    if repeat == "0123456":
        return "every day"
    if repeat == "01234":
        return "every weekday"
    if repeat == "56":
        return "every weekend"
    return "every "+" and ".join(WEEK[int(d)].title() for d in repeat)


def next_due(repeat, hour, minute, now):
    if repeat.startswith("m"):  # Every so many minutes.
        return now+timedelta(minutes=int(repeat[1:]))
    for ahead in range(8):
        due = (now+timedelta(days=ahead)).replace(hour=hour,minute=minute,second=0,microsecond=0)
        if due > now and str(due.weekday()) in repeat:
            return due
    raise ValueError("No matching day")


def _name(kind, label):
    if kind in PLANS:
        return "plan to "+label
    if kind == "reminder":
        return "reminder to "+label
    return (label+" " if label else "")+kind


# Tools -----------------------------------------------------------------------

def schedule(kind: str, label: str = "", seconds: int = 0, repeat: str = "", hour: int = 0, minute: int = 0) -> str:
    """Start a timer or alarm, or a reminder that repeats on weekday digits (0 is Monday)."""
    label = label.strip()
    if (kind not in ("timer","alarm","reminder") or len(label)>240 or (label and not label.isprintable())
            or (repeat and not re.fullmatch("[0-6]{1,7}|m(?:[5-9]|[1-9][0-9]|[1-6][0-9][0-9]|7[01][0-9]|720)",repeat)) or not 0<=hour<24 or not 0<=minute<60
            or (not repeat and not 0<seconds<=31536000)):
        return "Please give me a valid time."
    due = next_due(repeat,hour,minute,datetime.now()).timestamp() if repeat else time.time()+seconds
    _add(kind,label,due,repeat)
    name = _name(kind,label)
    if kind == "timer":
        return f"{name[0].upper()+name[1:]} set for {duration(seconds)}."
    text = f"{name} set {_days(repeat)+' at '+datetime.fromtimestamp(due).strftime('%H:%M') if repeat else _when(due)}."
    if kind == "alarm":
        text += " Keep Pilot open and the laptop awake."
    return text[0].upper()+text[1:]


def _rows(kind="", label=""):
    with closing(db()) as con:
        rows = con.execute("SELECT id,kind,label,due,repeat FROM timers ORDER BY due").fetchall()
    return [r for r in rows if (not kind or r[1]==kind) and (not label or label.casefold() in r[2].casefold())]


def _at(kind, said):
    """The ones that are due when these words say, such as "7 am", "tomorrow" or "morning"."""
    said = said.casefold()
    clock = re.search(r"(?<!\w)(\d{1,2}|noon|midnight|"+"|".join(NUMBERS[1:13])+r")(?::(\d\d))?(?: ?([ap])m| o'?clock)?(?!\w)",said)
    part = re.search(r"\b(morning|afternoon|evening|night)\b",said)
    day = date.today()+timedelta(days=1) if "tomorrow" in said else date.today() if re.search(r"\b(?:today|tonight)\b",said) else None
    if not (clock or part or day):
        return []
    def fits(due):
        at = datetime.fromtimestamp(due)
        if day and at.date()!=day:
            return False
        if part and not {"morning":3<=at.hour<12,"afternoon":12<=at.hour<18,"evening":17<=at.hour<=23,"night":at.hour>=19 or at.hour<4}[part[1]]:
            return False
        if clock:
            hour = {"noon":12,"midnight":0}.get(clock[1],number(clock[1]))
            if clock[3]:
                hour = hour%12+(12 if clock[3]=="p" else 0)
            half = clock[3] or clock[1] in ("noon","midnight") or hour>12
            return at.minute==int(clock[2] or 0) and (at.hour==hour%24 if half else at.hour%12==hour%12)
        return True
    return [r for r in _rows(kind) if fits(r[3])]


def list_schedule(kind: str = "") -> str:
    """List running timers, alarms or repeating reminders."""
    text = []
    for _,k,label,due,repeat in _rows(kind)[:10]:
        name = _name(k,label)
        text.append((name[0].upper()+name[1:])+" "+(duration(due-time.time())+" left" if k=="timer" else
                    (_days(repeat)+" " if repeat else "")+("at "+datetime.fromtimestamp(due).strftime("%H:%M") if repeat else _when(due))))
    return ". ".join(text)+"." if text else f"No {kind or 'timer or alarm'}s are set."


def list_reminders() -> str:
    """Read open tasks, one-time reminders and repeating reminders."""
    repeating = [r for r in _rows("reminder") if r[4]]
    if not repeating:
        return organizer.list_tasks()
    return organizer.list_tasks()+" Repeating. "+list_schedule("reminder")


def cancel_schedule(kind: str, label: str = "", everything: bool = False) -> str:
    """Cancel a timer, alarm or repeating reminder."""
    if label.casefold() in ("current","running","active","upcoming","next","last","first","me","the next one"):
        label = ""
        rows = _rows(kind)[:1]
    else:
        rows = _rows(kind,label)+(_rows("confirmed",label) if kind=="action" else []) or _at(kind,label)
    kind = "plan" if kind=="action" else kind
    if kind=="timer" and not label:  # Paused ones are gone as well.
        import planner
        with closing(planner._db()) as con:
            if con.execute("DELETE FROM paused").rowcount and not rows:
                return "Cancelled the timer."
    if not rows:
        return f"I couldn't find that {kind}."
    if len(rows)>1 and not everything:
        return f"You have {len(rows)} matching {kind}s. "+list_schedule("" if kind=="plan" else kind)+f" Say its name, or cancel all {kind}s."
    with closing(db()) as con:
        con.executemany("DELETE FROM timers WHERE id=?",[(r[0],) for r in rows])
    return f"Cancelled {len(rows)} {kind}s." if len(rows)>1 else f"Cancelled the {_name(rows[0][1],rows[0][2])}."


def snooze(minutes: int = 5) -> str:
    """Repeat the last timer, alarm or reminder after a few minutes."""
    if not 1<=minutes<=720:
        return "Please give me a time up to twelve hours."
    with closing(db()) as con:
        row = con.execute("SELECT kind,label FROM rang WHERE at>? ORDER BY at DESC LIMIT 1",(time.time()-1800,)).fetchone()
        if row:
            con.execute("DELETE FROM rang")
    if not row:
        return "There's nothing to snooze."
    _add(*row,time.time()+minutes*60)
    return f"Snoozed for {duration(minutes*60)}."


def restore(item):
    """Try again shortly when the speakers failed before anyone could hear it."""
    _add(item.kind,item.label,time.time()+5)


def due_plan():
    return due(which="AND kind IN ('action','confirmed') ")


def due(only_rings=False, which=""):
    """Take the next item that is due. Repeating items move to their next day."""
    now = time.time()
    only_rings = only_rings or bool(which)
    with closing(db()) as con:
        row = con.execute("SELECT id,kind,label,due,repeat FROM timers WHERE due<=? "
                          +(which or "AND kind NOT IN ('reminder','action','confirmed') " if only_rings else "")+"ORDER BY due LIMIT 1",(now,)).fetchone()
        if row:
            i,kind,label,at,repeat = row
            if repeat:
                old = datetime.fromtimestamp(at)
                following = next_due(repeat,old.hour,old.minute,datetime.fromtimestamp(now)).timestamp()
                taken = con.execute("UPDATE timers SET due=? WHERE id=? AND due=?",(following,i,at)).rowcount
            else:
                taken = con.execute("DELETE FROM timers WHERE id=?",(i,)).rowcount
            if not taken:
                return None
            late = now-at > LATE
            if kind in PLANS:
                sentence = f"I was supposed to {label} at {datetime.fromtimestamp(at).strftime('%H:%M')}, but I wasn't running." if late else ""
                return Due("missed" if late else kind,label,sentence,False)
            if kind == "reminder":
                sentence = "Reminder. "+label
            elif late:
                sentence = f"Your {_name(kind,label)} went off at {datetime.fromtimestamp(at).strftime('%H:%M')} while I was away."
            elif kind == "timer" and label == "focus":
                sentence = "That's your focus time done. Nice work, take a break."
            elif kind == "timer":
                sentence = f"Your {_name(kind,label)} is done."
            else:
                sentence = f"It's {datetime.fromtimestamp(now).strftime('%H:%M')}. "+(label[0].upper()+label[1:]+"." if label else "This is your alarm.")
            item = Due(kind,label,sentence,kind!="reminder" and not late)
        else:
            sentence = None if only_rings else organizer.due_reminder()
            if not sentence:
                return None
            item = Due("reminder",sentence.removeprefix("Reminder. "),sentence,False)
        if item.kind not in (*PLANS,"missed"):  # Only what rang can be snoozed.
            con.execute("INSERT INTO rang VALUES (?,?,?)",(item.kind,item.label,now))
    return item


# Weather ---------------------------------------------------------------------

CODES = {0:"clear",1:"mostly clear",2:"partly cloudy",3:"cloudy",45:"foggy",48:"foggy",51:"light drizzle",53:"drizzle",
         55:"heavy drizzle",56:"freezing drizzle",57:"freezing drizzle",61:"light rain",63:"rain",65:"heavy rain",
         66:"freezing rain",67:"freezing rain",71:"light snow",73:"snow",75:"heavy snow",77:"snow grains",80:"light showers",
         81:"showers",82:"heavy showers",85:"snow showers",86:"heavy snow showers",95:"thunderstorms",
         96:"thunderstorms with hail",99:"thunderstorms with hail"}


def _config(value=None):
    path = organizer.BASE/"weather.json"
    if value is not None:
        path.write_text(json.dumps(value),encoding="utf-8")
        return value
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        return saved if isinstance(saved,dict) else {}
    except (OSError,ValueError):
        return {}


def _fetch(host, path, **params):
    with urlopen(f"https://{host}.open-meteo.com/v1/{path}?"+urlencode(params),timeout=5) as response:
        return json.loads(response.read(500_000))


def find_city(city):
    words = city.replace(","," ").split()[:6]
    for n in range(len(words),0,-1):
        hint = " ".join(words[n:]).casefold()
        for r in _fetch("geocoding-api","search",name=" ".join(words[:n]),count=10,language="en").get("results") or []:
            places = [str(r.get(k,"")).casefold() for k in ("country","admin1","country_code")]
            if not hint or hint in places or {"uk":"gb","usa":"us","america":"us"}.get(hint) in places:
                return {"city":r["name"],"country":r.get("country",""),"us":r.get("country_code")=="US",
                        "lat":round(r["latitude"],2),"lon":round(r["longitude"],2)}


def set_city(city: str) -> str:
    """Save the home city used for weather."""
    try:
        place = find_city(city)
    except (OSError,ValueError):
        return "I couldn't reach the weather service. Check your internet connection."
    if not place:
        return f"I couldn't find {city[:60]}."
    units = _config().get("units")
    _config({**place,**({"units":units} if units else {})})
    return f"Your weather city is {place['city']}, {place['country']}."


def set_units(units: str) -> str:
    """Use celsius or fahrenheit for weather."""
    if units not in ("celsius","fahrenheit"):
        return "Please choose celsius or fahrenheit."
    _config({**_config(),"units":units})
    return f"I'll use {units}."


def weather(day: str = "today", city: str = "", ask: str = "") -> str:
    """Forecast for today, tomorrow or a weekday, at home or in another city."""
    home = _config()
    if not city and "lat" not in home:
        return "Which city should I use? Say, set my city to, and then its name."
    try:
        place = find_city(city) if city else home
        if not place:
            return f"I couldn't find {city[:60]}."
        units = home.get("units") or ("fahrenheit" if (home if "lat" in home else place).get("us") else "celsius")
        data = _fetch("api","forecast",latitude=place["lat"],longitude=place["lon"],timezone="auto",forecast_days=8,
                      temperature_unit=units,current="temperature_2m,weather_code",
                      daily="weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max")
        daily = data["daily"]
        first = datetime.fromisoformat(daily["time"][0])
        i = 0 if day=="today" else 1 if day=="tomorrow" else (WEEK.index(day)-first.weekday())%7
        high, low = round(daily["temperature_2m_max"][i]), round(daily["temperature_2m_min"][i])
        chance = daily["precipitation_probability_max"][i]
        now, code = data["current"], daily["weather_code"][i]
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        return "I couldn't get the forecast. Check your internet connection."
    lead = ""
    if ask == "rain" and chance is not None:
        lead = "Probably. " if chance>=60 else "Maybe. " if chance>=30 else "Probably not. "
    where = place["city"]+("" if day=="today" else ", "+(day if day=="tomorrow" else day.title()))
    text = f"{lead}{where}. "
    if day == "today":
        text += f"{round(now['temperature_2m'])} degrees and {CODES.get(now['weather_code'],'changeable')} now. "
    else:
        # The daily code is the worst hour, which can contradict a tiny chance of rain.
        dry = chance is not None and chance<20 and code>=51
        text += ("mostly dry" if dry else CODES.get(code,"changeable")).capitalize()+". "
    text += f"High {high}, low {low}."
    return text+(f" {chance} percent chance of rain or snow." if chance is not None else "")


# Understanding ---------------------------------------------------------------

_N = r"(?:(?:"+"|".join(TENS)+r")[- ](?:"+"|".join(NUMBERS[1:10])+r")|\w+)"
_SPAN = re.compile(r"\b("+_N+r")[- ](hour|minute|min|second|sec)s?\b(?:,? and |,? )?",re.I)
_SIZE = {"hour":3600,"minute":60,"min":60,"second":1,"sec":1}


def take_duration(text):
    """Pull every spoken duration out of a phrase: (seconds, remaining words)."""
    text = re.sub(r"\b(?:a )?quarter of an hour\b","15 minutes",text,flags=re.I)
    text = re.sub(r"\b(?:half an hour|(?:a )?half[- ]hour)\b","30 minutes",text,flags=re.I)
    text = re.sub(r"\ban? (hour|minute) and a half\b",lambda m:"90 "+("minutes" if m[1].lower()=="hour" else "seconds"),text,flags=re.I)
    def half(m):
        n, unit = number(m[1].lower()), m[2].lower()
        return f"{n*60+30} "+("minutes" if unit=="hour" else "seconds") if n else m[0]
    text = re.sub(r"\b("+_N+r") and a half (hour|minute)s?\b",half,text,flags=re.I)
    total = 0
    def cut(m):
        nonlocal total
        n = number(m[1].lower())
        if not n:
            return m[0]
        total += n*_SIZE[m[2].lower()]
        return " "
    rest = _SPAN.sub(cut,text)
    return total, " ".join(rest.split())


_DAY = "|".join(WEEK)
_REPEAT = re.compile(r"\b(?:(?:on )?weekdays|daily|every (?P<what>day|morning|evening|night|weekday|weekend|"
                     r"(?:"+_DAY+r")(?:(?:,| and|, and) (?:"+_DAY+r"))*))\b",re.I)


def take_repeat(text):
    """Pull "every weekday" and similar out of a phrase: (days, part of day, rest)."""
    m = _REPEAT.search(text)
    if not m:
        return "", "", text
    what = (m["what"] or m[0].removeprefix("on ")).lower()
    named = [str(i) for i,d in enumerate(WEEK) if d in what]
    days = ("01234" if "weekday" in what else "56" if what=="weekend" else "".join(named) or "0123456")
    part = "a" if what=="morning" else "p" if what in ("evening","night") else ""
    return days, part, " ".join((text[:m.start()]+" "+text[m.end():]).split())


def clock_words(text):
    """Rewrite "half past seven", "quarter to nine" and "seven thirty" as digits."""
    def past(m):
        hour = number(m[2].lower())
        if not 1<=hour<=12:
            return m[0]
        kind = m[1].lower()
        return f"{hour}:30" if kind=="half past" else f"{hour}:15" if kind.endswith("past") else f"{hour-1 or 12}:45"
    text = re.sub(r"\b(half past|(?:a )?quarter past|(?:a )?quarter to) (\w+)",past,text,flags=re.I)
    def minutes(m):
        return f"{m[1]} {number(m[2].lower())}:{number(m[3].lower().replace('-',' ')):02d}"
    text = re.sub(r"\b(at|for) ("+"|".join(NUMBERS[1:13])+r") (fifteen|forty[- ]five|(?:ten|twenty|thirty|forty|fifty))\b(?! (?:hour|minute|second))",
                  minutes,text,flags=re.I)
    return re.sub(r"\b(at|for) (\d{1,2})[. ]([0-5]\d)\b",r"\1 \2:\3",text,flags=re.I)


def _clock(match, part, alarm=False):
    """Hour and minute for a repeating time. Bare hours use the likely half of the day."""
    word = match["hour"].lower()
    hour = 12 if word=="noon" else 0 if word=="midnight" else number(word)
    if (not hour and word not in ("midnight","0","00")) or hour>23:
        return None
    half = (match["half"] or part or "").lower()
    if half and 1<=hour<=12:
        hour = hour%12+(12 if half=="p" else 0)
    elif 1<=hour<(5 if alarm else 7) and not match["half"]:
        hour += 12
    return hour, int(match["minute"] or 0)


def _timed(kind, label, match, days, part):
    if days:
        at = _clock(match,part,kind=="alarm")
        return ("schedule",{"kind":kind,"label":label,"repeat":days,"hour":at[0],"minute":at[1]}) if at else None
    delay = clock_delay(match)
    return ("schedule",{"kind":kind,"label":label,"seconds":delay}) if delay else None


def _label(text):
    return re.sub(r"^(?:(?:a|an|the|my|for|to|called|named|labell?ed|new)\b ?)+|(?: for| called| named)+$","",text.strip(" ,"),flags=re.I).strip(" ,")


def _timer(t):
    m = re.fullmatch(r"(?:set|start|create|make|give me|begin)?(?: me)? ?(.*?)\btimer\b(.*)",t,re.I)
    if not m or re.match(r"(?:what|how|why|is|does|do|where|when|add|put|extend|shorten|take|remove|pause|resume|continue|hold)\b",t,re.I):
        return None
    seconds, rest = take_duration(m[1]+" | "+m[2])
    if seconds:
        label = " ".join(filter(None,(_label(p) for p in rest.split("|"))))
        return ("schedule",{"kind":"timer","label":label[:60],"seconds":seconds}) if len(label.split())<=5 else None
    if re.match(r"(?:set|start)\b",t,re.I):
        return "say","For how long? Try, set a timer for ten minutes."


def _alarm(t):
    days, part, rest = take_repeat(t)
    rest = clock_words(rest)
    m = re.fullmatch(r"(?:set|create|make)(?: me)? (?:an? |my )?(?P<before>.*?) ?alarm (?P<rest>.+)",rest,re.I)
    label, tail = (_label(m["before"]),m["rest"]) if m else ("","")
    if not m:
        m = re.fullmatch(r"wake me(?: up)? (?P<rest>.+)",rest,re.I)
        if not m:
            return ("say","For what time? Try, set an alarm for 7 AM.") if re.match(r"set (?:an? )?alarm\b|wake me up",t,re.I) else None
        tail = m["rest"]
    seconds, left = take_duration(tail)
    if seconds and left.lower() in ("in","for","in |"):
        return "schedule",{"kind":"alarm","label":label,"seconds":seconds}
    tail = re.sub(r"^((?:today|tomorrow) )?for ((?:today|tomorrow) )?(?:at )?",lambda m:(m[1] or m[2] or "")+"at ",tail.strip(" ,"),flags=re.I)
    clock = re.fullmatch(CLOCK+r"(?: (?:to|for|called|named) (?P<label>.+))?",tail,re.I)
    found = _timed("alarm",(clock["label"] or label)[:60],clock,days,part) if clock else None
    if not found and not days:
        import agenda
        start = agenda.moment(tail)
        if start and not start[1] and re.fullmatch(r"(?:for|on|at|in|the|,| )*",start[2],re.I) and 0<start[0]-time.time()<=31536000:
            return "schedule",{"kind":"alarm","label":label,"seconds":round(start[0]-time.time())}
    return found or ("say","I didn't catch that time. Try, set an alarm for 7 AM.")


def later(text):
    """Split "in ten minutes pause the music": (what to do, seconds, repeat days, hour, minute) or None."""
    t = re.sub(r"\bp\.m\b\.?","pm",re.sub(r"\ba\.m\b\.?","am",text.replace("’","'"),flags=re.I),flags=re.I)
    t = re.sub(r"^(?:please |can you |could you |would you )+|,? please$","",t.strip().rstrip(".!?"),flags=re.I).strip()
    t = re.sub(r"^when it(?:'s| is| gets) (?=\w+(?::\d\d)?(?: ?[ap]m| o'?clock)\b)","at ",t,flags=re.I)
    t = re.sub(r" from now\b","",re.sub(r"^((?:\w+ ){1,3}(?:minutes?|hours?|seconds?)) from now\b",r"in \1",t,flags=re.I),flags=re.I)
    every = re.match(r"(?:every|each)\b",t,re.I)  # "Every day at 7 tell me the weather" is a plan, "weather in ten minutes" isn't.
    if re.search(r"\b(?:remind|timer|alarm|wake me|focus|calculate|convert)\b"+("" if every else r"|\bweather\b")+r"|^(?:what|who|when|where|why|how|is|are|will|do|does|add|take a note)\b",t,re.I):
        return None
    tidy = lambda words:re.sub(r"^(?:then |please |and )","",words.strip(" ,"),flags=re.I)
    days, part, rest = take_repeat(t)
    rest = clock_words(rest.strip(" ,"))
    for pattern in (CLOCK+r"[, ]+(?P<what>.+)",r"(?P<what>.+?),? "+CLOCK):
        m = re.fullmatch(pattern,rest,re.I)
        if m:
            at = _clock(m,part) if days else None
            if at:
                return tidy(m["what"]),0,days,*at
            delay = 0 if days else clock_delay(m)
            if delay:
                return tidy(m["what"]),delay,"",0,0
    if days:
        return None
    for pattern in (r"(?:in|after) (?P<time>.+?(?:hours?|minutes?|mins?|seconds?|secs?|quarter of an hour|half))[, ]+(?P<what>(?!and\b).+)",r"(?P<what>.+?),? (?:in|after) (?P<time>.+)"):
        m = re.fullmatch(pattern,t,re.I)
        if m:
            seconds, left = take_duration(m["time"])
            if seconds and not left:
                return tidy(m["what"]),seconds,"",0,0


def when(planned):
    _, seconds, days, hour, minute = planned
    if days:
        return _days(days)+f" at {hour:02d}:{minute:02d}"
    return "in "+duration(seconds) if seconds<3600 else _when(time.time()+seconds)


def plan(planned, confirmed=False):
    what, seconds, days, hour, minute = planned
    _add("confirmed" if confirmed else "action",what,next_due(days,hour,minute,datetime.now()).timestamp() if days else time.time()+min(seconds,31536000),days)
    return f"Okay, I'll {re.sub(r'\bme\b','you',what)} {when(planned)}."


def snapshot():
    """Everything set right now, to see what one request added."""
    with closing(db()) as con:
        return ({("timers",*r) for r in con.execute("SELECT id,label,due FROM timers")} |
                {("tasks",*r) for r in con.execute("SELECT id,title,due FROM tasks WHERE done=0 AND due IS NOT NULL")})


def drop(rows):
    """Take back what a request added, after the user corrected it."""
    with closing(db()) as con:
        for table, i, label, at in rows:
            name = "label" if table=="timers" else "title"
            con.execute(f"DELETE FROM {'timers' if table=='timers' else 'tasks'} WHERE id=? AND {name}=? AND due=?",(i,label,at))


_EVERY = r"(?:every|each) (?:(?P<half>half (?:an )?hour)|(?:(?P<count>\d{1,3}|other|"+"|".join([*NUMBERS[2:],"thirty","forty","forty[- ]five","fifty","ninety"])+r") )?(?P<unit>minutes?|hours?))"


def _often(t):
    """"Remind me every two hours to drink water"."""
    for pattern in (r"remind me "+_EVERY+r"[:, ]+(?:to|that) (?P<title>.+)", r"remind me to (?P<title>.+?) "+_EVERY, _EVERY+r"[:,. ]+remind me to (?P<title>.+)"):
        m = re.fullmatch(pattern,t.strip(" ,."),re.I)
        if m:
            count = 2 if m["count"]=="other" else number((m["count"] or "one").lower().replace("-"," "))
            minutes = 30 if m["half"] else count*(60 if m["unit"].lower().startswith("hour") else 1)
            return ("schedule",{"kind":"reminder","label":m["title"][:240],"repeat":f"m{minutes}"}) if 5<=minutes<=720 else None


def _repeating(t):
    often = _often(re.sub(r"\breminds me\b","remind me",t,flags=re.I))
    if often:
        return often
    days, part, rest = take_repeat(re.sub(r"\breminds me\b","remind me",t,flags=re.I))
    if not days or "remind me" not in rest.lower():
        return None
    rest = clock_words(rest.strip(" ,."))
    for pattern in (r"remind me "+CLOCK+r"[:, ]+to (?P<title>.+)", r"remind me to (?P<title>.+?) "+CLOCK,
                    CLOCK+r"[:,. ]+remind me to (?P<title>.+)"):
        m = re.fullmatch(pattern,rest,re.I)
        found = _timed("reminder",m["title"][:240],m,days,part) if m else None
        if found:
            return found


_CORE = [(r"(?:(?:what|how)(?:'s| is| will)|tell me|check|get|give me|show me)?(?: ?(?:the|my))? ?(?:weather|forecast|weather forecast|temperature)"
          r"(?: (?:like|be|going to be|be like|look like|looking|looking like|forecast))*",""),
         (r"(?:will it|is it going to|is it gonna) (?:be )?(?:rain|snow|raining|snowing|rainy)","rain"),
         (r"is it (?:raining|snowing)","rain"),
         (r"(?:do|will|should) i (?:need|take|bring|wear|carry) (?:an? |my )?umbrella","rain"),
         (r"(?:do|will|should) i (?:need|take|bring|wear) (?:an? |my )?(?:coat|jacket|sweater)",""),
         (r"(?:is it|will it be|is it going to be) (?:hot|cold|warm|sunny|cloudy|windy)",""),
         (r"how (?:hot|cold|warm) (?:is it|will it be|is it going to be)","")]


def _weather(t):
    if re.search(r"\bweek(?:end)?\b|\bdays\b",t,re.I):
        return None  # Several days are answered by around.py.
    text, day = t, "today"
    m = re.search(r",? ?\b(?:(?:on|for|this|next) )?(today|tomorrow|tonight|right now|(?:later )?this (?:morning|afternoon|evening)|"+_DAY+r")(?: (?:morning|afternoon|evening|night))?\b",text,re.I)
    if m:
        day = m[1].lower() if m[1].lower() not in ("tonight","right now") and "this" not in m[1].lower() else "today"
        text = text[:m.start()]+text[m.end():]
    text = re.sub(r" (?:outside|now)\b","",text,flags=re.I).strip(" ,")
    city = ""
    m = re.fullmatch(r"(.+?) (?:in|for|at) ((?!the |an? |my )[^\d]{2,60})",text,re.I)
    if m:
        text, city = m[1], m[2].strip(" ,")
    for pattern, ask in _CORE:
        if re.fullmatch(pattern,text,re.I):
            return "weather",{"day":day,"city":city,"ask":ask}


def _volume(key):
    level = r"(?P<n>"+_N+r"|zero|max|maximum|full|half)(?: ?%| percent)?"
    m = re.fullmatch(r"(?:set |turn |change |put )?(?:the |my )?volume (?:up |down )?(?:to |at )?"+level,key)
    words = {"max":100,"maximum":100,"full":100,"half":50,"zero":0,"0":0}
    def value(word):
        n = words.get(word, 100 if word in ("hundred","a hundred","one hundred") else number(word))
        return n if (n or word in words) and n<=100 else None
    if m and not re.search(r"volume (?:up|down) (?!to )",key) and value(m["n"]) is not None:
        return "set_volume",{"percent":value(m["n"])}
    m = (re.fullmatch(r"(?:turn )?(?:the |my )?volume (?P<way>up|down) (?:by )?"+level,key) or
         re.fullmatch(r"turn (?P<way>up|down) (?:the |my )?volume by "+level,key))
    if m and value(m["n"]):
        return "set_volume",{"percent":value(m["n"])*(1 if m["way"]=="up" else -1),"relative":True}
    if key in ("what's the volume","what is the volume","what's my volume","current volume"):
        return "get_volume",{}


def request(text):
    """Match one everyday request: (tool, arguments), ("say", reply) or None."""
    t = re.sub(r"\bp\.m\b\.?","pm",re.sub(r"\ba\.m\b\.?","am",text.replace("’","'"),flags=re.I),flags=re.I)
    t = re.sub(r"^(?:please |can you |could you |would you )+|,? please$","",t.strip().rstrip(".!?"),flags=re.I).strip()
    key = " ".join(t.lower().replace(",","").split())
    m = re.fullmatch(r"snooze(?: (?:it|that|the alarm|the timer|this))?(?: (?:for|by) (.+))?",key)
    if m:
        seconds = take_duration(m[1])[0] if m[1] else 300
        return ("snooze",{"minutes":max(1,round(seconds/60))}) if seconds else ("say","For how long?")
    if re.fullmatch(r"(?:what's|what is|what|name|which) (?:is )?(?:this song|song is this|song is playing|song's playing|playing|playing now|playing right now|this track|track is this|the name of this song|this song called)",key):
        return "now_playing",{}
    m = re.fullmatch(r"(?:cancel|delete|remove|clear|stop|turn off|end|kill|quit|shut down|shut off|get rid of) (?P<all>all |every )?(?:of )?(?:my |the |that |this )?(?P<label>.*?) ?(?P<kind>timer|alarm|reminder|countdown)(?P<s>s)?(?: (?:to|for|called|named) (?P<more>.+))?",key)
    if m:
        return "cancel_schedule",{"kind":"timer" if m["kind"]=="countdown" else m["kind"],"label":m["more"] or _label(m["label"]),"everything":bool(m["all"] or m["s"])}
    m = re.fullmatch(r"(?:(?:list|show|read|check|what are|what|do i have)(?: (?:any|all))?(?: of)?(?: my| the)? )(?:active |running |repeating |recurring )?(timer|alarm)s?(?: (?:are|do i have|are set|are running|have i set)(?: set| running)?)?",key)
    if m:
        return "list_schedule",{"kind":m[1]}
    if re.fullmatch(r"(?:list|show|read|what are) (?:all )?(?:my )?reminders",key):
        return "list_reminders",{}
    if re.fullmatch(r"(?:what's|what is|what have you got|what do you have) (?:planned|scheduled)|(?:list|show|read) (?:my |the |all )?(?:plans|schedule|scheduled actions)",key):
        return "list_schedule",{}
    m = re.fullmatch(r"(?:cancel|delete|remove|stop|forget) (?P<all>all |every )?(?:my |the )?(?:plans?|scheduled actions?)(?: to (?P<label>.+))?",key)
    if m:
        return "cancel_schedule",{"kind":"action","label":m["label"] or "","everything":bool(m["all"])}
    if key in ("list repeating reminders","list my repeating reminders","what are my repeating reminders","list recurring reminders"):
        return "list_schedule",{"kind":"reminder"}
    if re.fullmatch(r"how (?:much time|long|many minutes)(?: is|'s| do i have| are)? (?:left|remaining|to go)(?: on .*)?|how's (?:the|my) .*timer(?: doing)?|time left",key):
        return "list_schedule",{"kind":"timer"}
    m = re.fullmatch(r"(?:set|change|make) my (?:home |weather )?(?:city|location) (?:to )?(.{2,60})|my (?:home |weather )?city is (.{2,60})",t,re.I)
    if m:
        return "set_city",{"city":(m[1] or m[2]).strip()}
    m = re.fullmatch(r"(?:use|switch to|change to) (celsius|centigrade|fahrenheit)",key)
    if m:
        return "set_units",{"units":"fahrenheit" if m[1]=="fahrenheit" else "celsius"}
    return _volume(key) or _repeating(t) or _alarm(t) or _timer(t) or _weather(t)


TOOLS = (schedule, list_schedule, list_reminders, cancel_schedule, snooze, weather, set_city, set_units, get_volume, set_volume, now_playing)
