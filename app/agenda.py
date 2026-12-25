"""A calendar, a log of sleep, mood and weight, and saved links. All of it stays on this computer."""
from contextlib import closing
from datetime import date, datetime, timedelta
import os
import re
import time

import everyday
import organizer
import talents
import tracker

EARLY = 15*60  # Seconds before an event that Pilot mentions it.


def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, title TEXT, start REAL, whole INTEGER DEFAULT 0, told INTEGER DEFAULT 0)")
    con.execute("CREATE TABLE IF NOT EXISTS links (name TEXT PRIMARY KEY, address TEXT)")
    return con


# Calendar ------------------------------------------------------------------------------

def between(start, end):
    """(id, title, start, whole day) of the events in this time, in order."""
    with closing(_db()) as con:
        return con.execute("SELECT id,title,start,whole FROM events WHERE start>=? AND start<? ORDER BY start,whole DESC",(start,end)).fetchall()


def day_events(day):
    start = datetime.combine(day,datetime.min.time())
    return between(start.timestamp(),(start+timedelta(days=1)).timestamp())


def _clock(start, whole):
    return "all day" if whole else f"at {datetime.fromtimestamp(start):%H:%M}"


def _day(day):
    ahead = (day-date.today()).days
    return {0:"today",1:"tomorrow"}.get(ahead) or f"on {day:%A}"+("" if 0<ahead<7 else f", {day:%B} {day.day}")


def listed(events):
    return ", ".join(f"{title} {_clock(start,whole)}" for _,title,start,whole in events)


_DAYWORD = (r"(?:on )?(?:(?:the )?day after tomorrow|today|tonight|tomorrow(?: (?:morning|afternoon|evening|night))?|(?:next |this )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?: (?:morning|afternoon|evening|night))?|"
            r"the (?:\d{1,2}(?:st|nd|rd|th)|(?:(?:twenty|thirty)[- ])?(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)|(?:ten|eleven|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twentie|thirtie)th|twelfth)(?! (?:of|"+"|".join(talents.MONTHS)+r"|time|one|thing|place|floor))|(?:the )?(?:"+"|".join(talents._ORDINALS)+r"|(?:twenty|thirty)[- ](?:"+"|".join(talents._ORDINALS[:9])+r"))(?: of)? (?:"+"|".join(talents.MONTHS)+r")|"
            r"(?:the )?(?:"+"|".join(talents.MONTHS)+r") (?:the )?(?:twenty|thirty)[- ](?:one|two|three|four|five|six|seven|eight|nine)|(?:the )?(?:"+"|".join(talents.MONTHS)+r") (?:the )?[\w-]+(?: (?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth))?|(?:the )?\d{1,2}(?:st|nd|rd|th)?(?: of)? (?:"+"|".join(talents.MONTHS)+r"))")
_TIME = r"\b(?:at|from) (?P<hour>\d{1,2}|noon|midnight|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?::(?P<minute>[0-5]\d))?(?: ?(?P<half>[ap])\.?m\b\.?| o'?clock)?"


def day_of(words):
    """The date these words mean, or None."""
    words = re.sub(r"^on ","",words.lower().strip())
    if "day after tomorrow" in words:
        return date.today()+timedelta(days=2)
    words = re.sub(r" (?:morning|afternoon|evening|night)$","",words)
    return date.today() if words=="tonight" else talents.the_day(words)


def moment(text):
    """Take the day and the time out of a sentence: (start, whole day, the other words) or None."""
    text = everyday.clock_words(text)
    found = re.search(r"\b"+_DAYWORD+r"\b",text,re.I)
    day = day_of(found[0]) if found else None
    if found and not day:
        return None
    rest = text[:found.start()]+" "+text[found.end():] if found else text
    clock = re.search(_TIME,rest,re.I)
    if not day and not clock:
        return None
    hour, minute = 0, 0
    if clock:
        word = clock["hour"].lower()
        hour, minute, half = 12 if word=="noon" else 0 if word=="midnight" else organizer.number(word), int(clock["minute"] or 0), (clock["half"] or "").lower()
        if hour>23 or half and not 1<=hour<=12:
            return None
        late = re.search(r"\b(?:afternoon|evening|tonight|night)\b",found[0],re.I) if found else None
        if half:
            hour = hour%12+(12 if half=="p" else 0)
        elif word not in ("noon","midnight") and (1<=hour<=6 or late and hour<12):
            hour += 12  # "At three" is the afternoon in a calendar.
        rest = rest[:clock.start()]+" "+rest[clock.end():]
    start = datetime.combine(day or date.today(),datetime.min.time())+timedelta(hours=hour,minutes=minute)
    if not day and start<=datetime.now():
        start += timedelta(days=1)
    return start.timestamp(), not clock, " ".join(rest.split())


def do_event_add(title, start, whole):
    if not whole and start<time.time():
        return "That time has already passed."
    title = title[:1].upper()+title[1:200]
    clash = [] if whole else [e for e in between(start-3000,start+3000) if not e[3]]
    with closing(_db()) as con:
        con.execute("INSERT INTO events(title,start,whole) VALUES (?,?,?)",(title,start,int(whole)))
    return f"It's on your calendar: {title}, {_day(datetime.fromtimestamp(start).date())}{'' if whole else ' '+_clock(start,0)}."+(f" That's close to {clash[0][1]} {_clock(clash[0][2],0)}." if clash else "")


def _span(words):
    """(first day, how many days) of "next week", "this month" or "the weekend", or None."""
    words, today = re.sub(r"^(?:for |on )?(?:the |this |my )*","",words), date.today()
    if words in ("week","next 7 days"):
        return today, 7
    if words=="next week":
        return today+timedelta(days=7-today.weekday()), 7
    if words in ("weekend","next weekend"):
        ahead = max(5-today.weekday(),0)
        return today+timedelta(days=ahead), 7-(today+timedelta(days=ahead)).weekday()
    if words in ("month","next month"):
        after = (today.replace(day=1)+timedelta(days=32)).replace(day=1)
        return (today,(after-today).days) if words=="month" else (after,((after+timedelta(days=32)).replace(day=1)-after).days)
    return None


def do_events(words):
    span = _span(words) if words else None
    if span and span!=(date.today(),7):
        said = [f"{_day(d)[0].upper()+_day(d)[1:]}: {listed(day_events(d))}." for d in (span[0]+timedelta(days=n) for n in range(span[1])) if day_events(d)]
        return " ".join(said[:10]) or f"Your calendar is empty {words}."
    if span:
        words = "this week"
    if words in ("this week","week","the week","next 7 days"):
        first = date.today()
        said = [f"{_day(d)[0].upper()+_day(d)[1:]}: {listed(day_events(d))}." for d in (first+timedelta(days=n) for n in range(7)) if day_events(d)]
        return " ".join(said) or "Your calendar is empty for the next seven days."
    day = day_of(words) if words else date.today()
    if not day:
        return "I didn't catch the day."
    events = day_events(day)
    name = _day(day)
    return f"{name[0].upper()+name[1:]}: {listed(events)}." if events else f"Nothing is on your calendar {name}."


def do_event_next():
    with closing(_db()) as con:
        row = con.execute("SELECT title,start,whole FROM events WHERE start>=? ORDER BY start LIMIT 1",(time.time(),)).fetchone()
    return f"{row[0]}, {_day(datetime.fromtimestamp(row[1]).date())}{'' if row[2] else ' '+_clock(row[1],0)}." if row else "Nothing is coming up on your calendar."


def _matching(words, day):
    """Events with these words, on this day when there is one. No words means all of them."""
    wanted = set(re.findall(r"\w+",words.lower()))-{"the","my","a","an","event","events","appointment","appointments","meeting","meetings","plan","plans","with","date","scheduled","calendar","all"}
    span = _span(day) if day else (date.today(),3660)
    if not span:
        found = day_of(day)
        if not found:
            return []
        span = found, 1
    start = datetime.combine(span[0],datetime.min.time())
    return [e for e in between(max(start.timestamp(),datetime.combine(date.today(),datetime.min.time()).timestamp()),(start+timedelta(days=span[1])).timestamp()) if wanted<=set(re.findall(r"\w+",e[1].lower()))]


def do_event_cancel(words, day, sure=False):
    """Take one event off the calendar, or several after a yes."""
    if words=="next":
        found = between(time.time(),time.time()+3660*86400)[:1]
    else:
        found = _matching(words,day)
    if not found:
        return "Nothing like that is on your calendar."
    if len(found)>1 and not sure:
        return f"That could be {listed(found[:5])}. Which one?"
    with closing(_db()) as con:
        con.executemany("DELETE FROM events WHERE id=?",[(e[0],) for e in found])
    return f"I took {found[0][1]} off your calendar." if len(found)==1 else f"I took {len(found)} events off your calendar."


def reminder(text):
    """(title, seconds from now) of a reminder said in any order, such as "remind me on Friday at 3 PM to call Emma", or None."""
    t = " ".join(text.replace("’","'").strip(" .!?").split())
    t = re.sub(r"^(?:(?:please|can you|could you|would you|and|hey) )+","",t,flags=re.I)
    if not re.search(r"\bremind me\b",t,re.I) or re.search(r"\b(?:every|each|daily|weekly|when|if|before|after|until|unless)\b",re.sub(r"\bto .*","",t),re.I) or re.search(r"\bevery\b",t,re.I):
        return None
    t = re.sub(r"\bremind me\b","",t,count=1,flags=re.I)
    m = re.search(r"\bin (?=(?:\w+ |half ){1,3}?(?:an? )?(?:seconds?|minutes?|hours?|days?|weeks?)\b)(.*)",t,re.I)
    seconds, rest = 0, t
    if m:
        length = re.match(r"((?:\w+ ){1,4}?(?:seconds?|minutes?|hours?|days?|weeks?)(?: and (?:a half|\w+ minutes?))?)(.*)",m[1],re.I)
        n = re.fullmatch(r"(an?|\w+) (day|week)s?",length[1],re.I) if length else None
        if n and organizer.number(n[1].lower()):
            seconds, left = organizer.number(n[1].lower())*(86400 if n[2].lower()=="day" else 604800), ""
        else:
            seconds, left = everyday.take_duration(length[1]) if length else (0,"")
        rest = t[:m.start()]+" "+length[2] if seconds and not left.strip() else t
        seconds = seconds if rest!=t else 0
    if not seconds:
        found = moment(t)
        if not found:
            return None
        start, whole, rest = found
        if whole:  # A day without a time: the morning, or the part of the day that was said.
            part = re.search(r"\b(?:morning|afternoon|evening|night|tonight)\b",t,re.I)
            start += {"afternoon":15,"evening":18,"night":20,"tonight":20}.get(part[0].lower() if part else "",9)*3600
            if start<=time.time():
                start = time.time()+3600
        elif not re.search(_DAYWORD,everyday.clock_words(t),re.I) and not re.search(r"[ap]\.?m\b|noon|midnight",t,re.I) and start-43200>time.time():
            start -= 43200
        seconds = round(start-time.time())
    if not 0<seconds<=31536000:
        return None
    title = re.sub(r"^(?:(?:to|about|of|that|for|on|at|in|the)\b[ ,]*)+(?=.*\w)","",rest.strip(" ,"),flags=re.I) if not re.match(r"(?:to|that) ",rest.strip(" ,"),re.I) else re.sub(r"^(?:to|that) ","",rest.strip(" ,"),flags=re.I)
    title = re.sub(r"^(?:(?:for|about|of|an?) )+(?=\w)","",title,flags=re.I)
    title = re.sub(r"(?: (?:for|on|at|in|about|to))+$","",title.strip(" ,"),flags=re.I)
    return title[:240] or "It's time", max(1,seconds)


def do_event_until(words):
    row = _event(words)
    if not row:
        return f"I don't see {words} on your calendar."
    left = (datetime.fromtimestamp(row[2]).date()-date.today()).days
    return f"{row[1]} is {'today' if not left else 'tomorrow' if left==1 else f'in {left} days, '+_day(datetime.fromtimestamp(row[2]).date())}{'' if row[3] else ' '+_clock(row[2],0)}."


def _event(words):
    wanted = set(re.findall(r"\w+",words.lower()))-{"the","my","a","an","event","appointment","with"}
    today = datetime.combine(date.today(),datetime.min.time()).timestamp()
    with closing(_db()) as con:
        return next((r for r in con.execute("SELECT id,title,start,whole FROM events WHERE start>=? ORDER BY start",(today,)) if wanted and wanted<=set(re.findall(r"\w+",r[1].lower()))),None)


def do_event_drop(words):
    row = _event(words)
    if not row:
        return f"I don't see {words} on your calendar."
    with closing(_db()) as con:
        con.execute("DELETE FROM events WHERE id=?",(row[0],))
    return f"I took {row[1]} off your calendar."


def do_event_move(words, start, whole):
    row = _event(words)
    if not row:
        return f"I don't see {words} on your calendar."
    old = datetime.fromtimestamp(row[2])
    new = datetime.fromtimestamp(start)
    if whole and not row[3]:  # Only another day was said, so the time stays.
        new, whole = new.replace(hour=old.hour,minute=old.minute), False
    with closing(_db()) as con:
        con.execute("UPDATE events SET start=?,whole=?,told=0 WHERE id=?",(new.timestamp(),int(whole),row[0]))
    return f"{row[1]} is {_day(new.date())}{'' if whole else ' '+_clock(new.timestamp(),0)} now."


_look = 0.


def soon():
    """What to say about an event that starts soon, once for each."""
    global _look
    if time.monotonic()<_look:
        return ""
    _look = time.monotonic()+20
    now = time.time()
    with closing(_db()) as con:
        row = con.execute("SELECT id,title,start FROM events WHERE told=0 AND whole=0 AND start>? AND start<=? ORDER BY start LIMIT 1",(now-60,now+EARLY)).fetchone()
        if not row or not con.execute("UPDATE events SET told=1 WHERE id=? AND told=0",(row[0],)).rowcount:
            return ""
    left = round((row[2]-now)/60)
    return f"{row[1]} starts {'in '+str(left)+(' minutes' if left>1 else ' minute') if left>0 else 'now'}."


# Sleep, mood and weight ----------------------------------------------------------------

MOODS = {"terrible":1,"awful":1,"horrible":1,"bad":2,"sad":2,"low":2,"stressed":2,"tired":2,"okay":3,"ok":3,"fine":3,"so-so":3,"alright":3,"good":4,"happy":4,"calm":4,"great":5,"amazing":5,"fantastic":5,"excellent":5,"wonderful":5}
_NAMES = {1:"very low",2:"low",3:"okay",4:"good",5:"great"}


def _log(what, amount, once=True):
    day = date.today().isoformat()
    if once:
        tracker._change("DELETE FROM counted WHERE what=? AND day=?",what,day)
    tracker._change("INSERT INTO counted(what,day,amount) VALUES (?,?,?)",what,day,amount)


def logged(what, days=7):
    """[(day, amount)] of the last days, oldest first."""
    return tracker._rows("SELECT day,amount FROM counted WHERE what=? AND day>? ORDER BY day,id",what,(date.today()-timedelta(days=days)).isoformat())


def _hours(amount):
    return everyday.duration(round(amount*60)*60)


def do_slept(hours):
    _log("sleep",hours)
    rows = logged("sleep")
    return f"Noted, {_hours(hours)} of sleep."+(f" Your average this week is {_hours(sum(a for _,a in rows)/len(rows))}." if len(rows)>1 else "")


def do_sleep_read():
    rows = logged("sleep")
    return f"On average {_hours(sum(a for _,a in rows)/len(rows))} a night, from {len(rows)} night{'s' if len(rows)>1 else ''} this week." if rows else "Nothing yet this week. Say, I slept 7 hours."


def do_mood(word):
    _log("mood",MOODS[word],once=False)
    return "Noted. I hope it gets lighter soon." if MOODS[word]<3 else "Noted. Glad to hear it." if MOODS[word]>3 else "Noted."


def do_mood_read():
    rows = logged("mood")
    if not rows:
        return "Nothing yet this week. Say, log my mood as good."
    best, worst = max(rows,key=lambda r:r[1]), min(rows,key=lambda r:r[1])
    said = f"Mostly {_NAMES[round(sum(a for _,a in rows)/len(rows))]} this week."
    return said+(f" The best day was {date.fromisoformat(best[0]):%A}, the hardest was {date.fromisoformat(worst[0]):%A}." if best[1]!=worst[1] and best[0]!=worst[0] else "")


def do_weight(amount, unit):
    before = logged("weight "+unit,400)
    _log("weight "+unit,amount)
    before = [r for r in before if r[0]!=date.today().isoformat()]
    return f"Noted, {amount:g} {unit}."+(f" Last time, on {date.fromisoformat(before[-1][0]):%B} {int(before[-1][0][-2:])}, it was {before[-1][1]:g}." if before else "")


def do_weight_read():
    for unit in ("kilos","pounds"):
        rows = logged("weight "+unit,400)
        if rows:
            return f"{rows[-1][1]:g} {unit} on {date.fromisoformat(rows[-1][0]):%B} {int(rows[-1][0][-2:])}."+(f" The first one was {rows[0][1]:g}." if len(rows)>1 else "")
    return "Nothing yet. Say, I weigh 70 kilos."


# Links ---------------------------------------------------------------------------------

def links():
    with closing(_db()) as con:
        return con.execute("SELECT name,address FROM links ORDER BY name").fetchall()


def do_link_save(name):
    import writer
    found = re.match(r"https?://[^\s<>\"]{3,1900}$",writer._clipboard().strip())
    if not found:
        return "Copy the address first, then say it again."
    name = name or re.sub(r"^www\.","",found[0].split("/")[2].split(":")[0])
    with closing(_db()) as con:
        con.execute("INSERT OR REPLACE INTO links(name,address) VALUES (?,?)",(name[:60],found[0]))
    return f"Saved as {name}. Say, open my {name} link."


def do_link_open(name):
    wanted = set(re.findall(r"\w+",name.lower()))
    row = next((r for r in links() if wanted and wanted<=set(re.findall(r"\w+",r[0].lower()))),None)
    if not row:
        return f"I have no link called {name}."
    os.startfile(row[1])
    return f"Opening {row[0]}."


def do_link_list():
    names = [n for n,_ in links()]
    return f"Your links: {', '.join(names[:12])}." if names else "No links yet. Copy an address, then say, save this link as recipes."


# Requests ------------------------------------------------------------------------------

_KIND = r"(?:appointment|meeting|event|call|interview|exam|class|lesson|date|party|flight|dinner|lunch|breakfast|game|match|reservation|visit)"


def _adding(t):
    m = (re.fullmatch(r"(?:add|create|make|put|schedule|book|set up|plan) (?:me )?(?:an? |the )?(?:new )?(?:calendar )?(?:event|appointment|entry) (?P<rest>.+)",t,re.I) or
         re.fullmatch(r"(?:add|put) (?P<rest>.+? (?:to|on|in) (?:my |the )?calendar\b.*)",t,re.I) or
         re.fullmatch(r"(?:schedule|plan) (?P<rest>(?:an? |my )?.*\b"+_KIND+r"\b.*)",t,re.I) or
         re.fullmatch(r"i(?:'ve got| have| got)(?: got)? (?P<rest>an? (?:[\w']+ ){0,3}"+_KIND+r"\b.*)",t,re.I))
    found = moment(m["rest"]) if m else None
    if not found:
        return None
    title = re.sub(r"\b(?:to|on|in) (?:my |the )?calendar\b","",found[2],flags=re.I)
    title = re.sub(r"^(?:(?:called|named|titled|for|about|an?|the|my|saying|on|to)\b ?)+|(?: (?:for|on|at|called|named))+$",""," ".join(title.split()).strip(" ,"),flags=re.I).strip(" ,")
    title = re.sub(r"\b(?:called|named|titled) ","",title,flags=re.I)
    return ("event_add",(title,found[0],found[1])) if len(title)>1 else None


def request(t, key):
    """(name, details) for one of these requests, or None."""
    found = _adding(t)
    if found:
        return found
    m = (re.fullmatch(r"(?:what's|what is|what do i have|what have i got|is there anything|do i have anything|do i have any (?:events|appointments|meetings)|show(?: me)?|read(?: me)?|check) (?:planned |coming up )?(?:on |in )?(?:my |the )?(?:calendar|schedule|agenda)(?: (?:for )?(.{3,30}))?",key) or
         re.fullmatch(r"(?:what do i have|what's planned|what have i got|do i have (?:anything|any (?:events|appointments|meetings)))(?: planned| on| going on)? (?:for )?("+_DAYWORD+r"|this week)",key))
    if m and (not m[1] or _span(m[1]) or day_of(m[1])):
        return "events",(m[1] or "",)
    if re.fullmatch(r"(?:when is|when's|what is|what's) (?:my |the )?next (?:event|appointment|meeting|thing on my calendar)|what's next on my (?:calendar|schedule|agenda)|what's coming up(?: on my calendar)?",key):
        return "event_next",()
    m = re.fullmatch(r"my (?!birthday)([a-z][\w' -]{2,40}?) (?:is|are|starts?) ((?:on )?.{3,40})",key)
    if m and re.search(r"\b"+_KIND+r"\b|\b(?:trip|wedding|test|deadline|holiday|vacation|concert|finals|surgery|graduation)s?\b",m[1]):
        found = moment(m[2])
        if found and not found[2]:
            return "event_add",(m[1],found[0],found[1])
    m = re.fullmatch(r"when(?:'s| is) my (.{2,40}? (?:appointment|meeting))",key)
    if m and not _event(m[1]):
        return "event_until",(m[1],)
    m = re.fullmatch(r"(?:how (?:many days|long)(?: is it| are there| is left| left)?|countdown|days) (?:until|till|til|to|before) (?:my |the )?(.{3,40})|when(?:'s| is) (?:my |the )(.{3,40})",key)
    if m and _event(m[1] or m[2]):
        return "event_until",(m[1] or m[2],)
    if key=="cancel my next event":
        return "event_cancel",("next","")
    m = re.fullmatch(r"clear my calendar(?: (?:for |on )?(.{3,30}))?",key)
    if m and (not m[1] or _span(m[1]) or day_of(m[1])):
        return "event_clear",("",m[1] or "")
    m = re.fullmatch(r"cancel (?:the |my )?(.{2,60}?) ("+_DAYWORD+r"|(?:this |next |the )?(?:week|weekend|month))(?: on my calendar)?",key)
    if m and _matching(m[1],m[2]):
        return "event_cancel",(m[1],m[2])
    m = re.fullmatch(r"(?:cancel|delete|remove|take|drop) (?:the |my )?(.{2,60}?)(?: (?:event|appointment|meeting))?(?: (?:from|off|on) (?:my |the )?calendar)",key) or re.fullmatch(r"(?:cancel|delete|remove) (?:the |my )?(.{2,60}?) (?:event|appointment|meeting)",key)
    if m and (key.endswith("calendar") or _event(m[1])):
        return "event_drop",(m[1],)
    m = re.fullmatch(r"(?:move|reschedule|change|postpone) (?:the |my )?(.{2,60}?)(?: (?:event|appointment|meeting))? to (.{3,40})",key)
    if m and _event(m[1]):
        found = moment(re.sub(r"^(?=\d|noon|midnight)","at ",m[2]))
        if found and not found[2]:
            return "event_move",(m[1],found[0],found[1])
    m = re.fullmatch(r"(?:i slept|log|i got) (?:for |about |around )?(\d{1,2}(?:\.\d)?|"+tracker._N[1:-1]+r")( and a half)? hours?(?: of sleep)?(?: last night| today)?",key)
    if m and ("slept" in key or "sleep" in key):
        amount = (float(m[1]) if m[1][0].isdigit() else tracker._amount(m[1]))+(.5 if m[2] else 0)
        if 0<amount<=24:
            return "slept",(amount,)
    if re.fullmatch(r"how (?:much|long|well) (?:did|have) i (?:sleep|slept|been sleeping)(?: this week| lately| on average)?|what's my (?:average sleep|sleep average)",key):
        return "sleep_read",()
    m = re.fullmatch(r"(?:log|record|track|note|save) (?:that )?my mood (?:is |as )?([\w-]+)(?: today)?|my mood (?:is|today is) ([\w-]+)(?: today)?",key)
    if m and (m[1] or m[2]) in MOODS:
        return "mood",(m[1] or m[2],)
    if re.fullmatch(r"how (?:was|is|has been|has) my mood(?: been)?(?: this week| lately)?",key):
        return "mood_read",()
    m = re.fullmatch(r"(?:i weigh|my weight is|log my weight(?: as| at)?|i weighed) (\d{2,3}(?:\.\d)?) ?(kilos?|kg|kilograms?|pounds?|lbs?)(?: today)?",key)
    if m:
        return "weight",(float(m[1]),"kilos" if m[2][0]=="k" else "pounds")
    if re.fullmatch(r"(?:what's|what is|what was) my (?:last )?weight|how much do i weigh",key):
        return "weight_read",()
    m = re.fullmatch(r"(?:save|keep|remember) (?:this|the|that) (?:link|address|url|website|page)(?: as (.{2,40}))?",key)
    if m and not re.search(r"favou?rite|bookmark",key):
        return "link_save",(m[1] or "",)
    if re.fullmatch(r"(?:open|show|list|read|what are)(?: me)? my (?:saved )?links",key):
        return "link_list",()
    m = re.fullmatch(r"open (?:the |my )?(?:saved )?link (?:called |named )?(.{2,40})|open (?:the |my )(.{2,40}) link",key)
    if m:
        return "link_open",(m[1] or m[2],)