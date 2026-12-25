"""Dates, clock times elsewhere, and quiet for a while."""
from datetime import date, datetime, timedelta
import re
import threading
import time

import agenda
import everyday
import sound

ONLINE = {"clock_there","clock_apart"}
ZONES = {"eastern":"New York","central":"Chicago","mountain":"Denver","pacific":"Los Angeles","gmt":"Reykjavik","greenwich":"Reykjavik","utc":"Reykjavik"}
_PLACE = r"([a-z][a-z .'-]{1,38}?)(?: standard| daylight)?(?: time)?(?: zone)?"
_AT = r"((?:\d{1,2}|\w+)(?::[0-5]\d)?(?: ?[ap]m| o'?clock)?)"
_quiet = None  # The timer that brings the sound back.


def _said(day):
    return f"{day:%A}, {day:%B} {day.day}"


def _offset(place):
    """(name, seconds ahead of universal time). Zones such as Eastern stand for one of their cities."""
    found = everyday.find_city(ZONES.get(place,place))
    if not found:
        raise ValueError(place)
    return (place.title() if place in ZONES else found["city"]), int(everyday._fetch("api","forecast",latitude=found["lat"],longitude=found["lon"],timezone="auto",forecast_days=1)["utc_offset_seconds"])


def _hours(seconds):
    return f"{abs(seconds)/3600:g} hour{'s' if abs(seconds)!=3600 else ''}"


def do_clock_there(hour, minute, source, target):
    """What time it is in one place when it is some time in another. No source means here."""
    try:
        here = _offset(source)[1] if source else time.localtime().tm_gmtoff
        name, there = _offset(target)
    except (OSError,ValueError,KeyError,TypeError):
        return "I couldn't look those places up."
    then = datetime.combine(date.today(),datetime.min.time())+timedelta(hours=hour,minutes=minute,seconds=there-here)
    moved = (then.date()-date.today()).days
    return f"It's {then:%H:%M} in {name}{' the next day' if moved>0 else ' the day before' if moved<0 else ''}."


def do_clock_apart(first, second):
    try:
        a, here = _offset(first) if first else ("here",time.localtime().tm_gmtoff)
        b, there = _offset(second)
    except (OSError,ValueError,KeyError,TypeError):
        return "I couldn't look those places up."
    apart = there-here
    return f"{b} has the same time as {a}." if not apart else f"{b} is {_hours(apart)} {'ahead of' if apart>0 else 'behind'} {a}."


def do_date_of(words):
    day = agenda.day_of(words)
    return f"That's {_said(day)}." if day else "I didn't catch the day."


def do_days_left(what):
    today = date.today()
    first = date(today.year+1,1,1) if what=="year" else date(today.year+today.month//12,today.month%12+1,1) if what=="month" else today+timedelta(days=7-today.weekday())
    left = (first-today).days-1
    return f"{left} day{'s' if left!=1 else ''} left after today." if left else f"Today is the last day of the {what}."


def do_until_clock(hour, minute):
    now = datetime.now()
    then = now.replace(hour=hour,minute=minute,second=0,microsecond=0)
    if then<=now:
        then += timedelta(days=1)
    return f"{everyday.duration((then-now).total_seconds())} until {then:%H:%M}.".capitalize()


def do_date_time():
    now = datetime.now()
    return f"It's {now:%H:%M} on {_said(now)}."


def do_sound_off(seconds):
    """Mute the speakers, for some time when seconds isn't 0."""
    global _quiet
    if _quiet:
        _quiet.cancel()
        _quiet = None
    sound.set_mute(True)
    if seconds:
        _quiet = threading.Timer(seconds,do_sound_on)
        _quiet.daemon = True
        _quiet.start()
        return f"Muted for {everyday.duration(seconds)}."
    return ""


def do_sound_on():
    global _quiet
    if _quiet:
        _quiet.cancel()
        _quiet = None
    sound.set_mute(False)
    return "The sound is back on."


def _oclock(words):
    """(hour, minute) of "ten pm", "8" or "noon", or None. A bare hour is the next one."""
    found = agenda.moment("at "+words)
    if not found or found[1] or found[2]:
        return None
    at = datetime.fromtimestamp(found[0])
    if not re.search(r"[ap]m\b|noon|midnight|1[3-9]|2\d",words) and 1<=at.hour%12:
        other = at.replace(hour=(at.hour+12)%24)
        now = datetime.now()
        at = min((at,other),key=lambda x:(x.replace(year=now.year,month=now.month,day=now.day)-now).total_seconds()%86400)
    return at.hour, at.minute


def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(r"(?:if|when) (?:it's|it is) "+_AT+r"(?: here| in "+_PLACE+r")?,? (?:what time is it|what's the time|what is the time|what time will it be) in "+_PLACE,key) or \
        re.fullmatch(r"what(?: time)? is "+_AT+r"(?: here| in "+_PLACE+r"| "+_PLACE+r") in "+_PLACE,key)
    if m and re.search(r"\d|noon|midnight|[ap]m|o'?clock",m[1]):
        at = _oclock(m[1])
        if at:
            return "clock_there",(*at,next((x for x in m.groups()[1:-1] if x),""),m.groups()[-1])
    m = re.fullmatch(r"(?:what's |what is )?(?:the )?time difference (?:between|from) (?:(?:here|me)|"+_PLACE+r") (?:and|to) "+_PLACE+r"|how (?:far|many hours) (?:ahead|behind) is "+_PLACE,key)
    if m:
        a, b = m[1] or "", m[2] or m[3]
        return "clock_apart",("",a) if b=="here" else (a,b)
    m = re.fullmatch(r"(?:what|which) (?:day|date) (?:is|was|will|does)(?: it)? (?:on )?(?:the )?([\w-]+(?:st|nd|rd|th|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)|\w+ (?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth))(?: (?:be|on|fall on|be on))?|what(?:'s| is) the date (?:on |of )?((?:next |this )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|the day after tomorrow)|(?:what|which) (?:date|day of the month) (?:is|is on) ((?:next |this )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow)",key)
    if m and agenda.day_of(m[1] or m[2] or m[3]):
        return "date_of",(m[1] or m[2] or m[3],)
    m = re.fullmatch(r"how many days (?:are |do we have )?(?:left|remaining|remain|until the end)(?: are there)? (?:in|of) (?:the |this )?(year|month|week)|how many days (?:until|till) (?:the )?(?:end of (?:the |this )?)(year|month|week)|how many days are (?:there )?left (?:in )?(?:the |this )?(year|month|week)",key)
    if m:
        return "days_left",(m[1] or m[2] or m[3],)
    m = re.fullmatch(r"(?:how long|how much time|how many (?:hours|minutes))(?: is it| is left| do i have| left)? (?:until|till|before|to) "+_AT+r"|how close is it to "+_AT,key)
    if m and re.search(r"\d|noon|midnight|[ap]m|o'?clock",m[1] or m[2]):
        at = _oclock(m[1] or m[2])
        if at:
            return "until_clock",at
    if re.fullmatch(r"(?:what's |what is |tell me |give me )?(?:the )?(?:date and time|time and date)(?: today| now)?",key):
        return "date_time",()
    if re.fullmatch(r"unmute(?: (?:the |my )?(?:sound|speakers?|audio|computer|volume|pc|laptop))?|(?:turn|switch) (?:the |my )?(?:sound|audio) (?:back )?on|(?:turn|switch) (?:back )?on (?:the |my )?(?:sound|audio)",key):
        return "sound_on",()
    m = re.fullmatch(r"(?:mute|silence|go silent|turn off|mute the|turn off the)(?: (?:the |my )?(?:sound|speakers?|audio|computer|volume|pc|laptop|music|everything))? (?:for (.+)|until (.+))",key)
    if m:
        seconds, left = everyday.take_duration(m[1]) if m[1] else (0,"")
        if m[2] and (at := _oclock(m[2])):
            now = datetime.now()
            seconds = int((now.replace(hour=at[0],minute=at[1],second=0,microsecond=0)-now).total_seconds())%86400
        if 0<seconds<=86400 and not left.strip(" ,"):
            return "sound_off",(seconds,)