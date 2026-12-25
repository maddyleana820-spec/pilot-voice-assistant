"""Equations, averages, teams, times in other cities, packing lists, and how the day and the week went."""
import ast
from contextlib import closing
from datetime import date, datetime, timedelta
from fractions import Fraction
import math
import random
import re
import statistics
import time

import agenda
import briefing
import everyday
from organizer import NUMBERS, TENS, number
import tracker
import wordplay

ONLINE = {"their_time"}

# Equations -----------------------------------------------------------------------------

_SAID = ((r"\bequals?\b|\bis equal to\b","="),(r"\bplus\b","+"),(r"\bminus\b","-"),(r"\btimes\b|\bmultiplied by\b","*"),(r"\bdivided by\b|\bover\b","/"),
         (r"\b(\w+) squared\b",r"\1**2"),(r"\^2|²","**2"),(r"×","*"),(r"÷","/"))
_NUMBER = re.compile(r"\b(?:(?:"+"|".join(TENS)+r")[- ](?:"+"|".join(NUMBERS[1:10])+r")|"+"|".join([*TENS,*sorted(NUMBERS[1:],key=len,reverse=True)])+r")\b")


def _side(node, x):
    """The value of one side for a given x. Only sums are possible here."""
    if isinstance(node,ast.Expression):
        return _side(node.body,x)
    if isinstance(node,ast.Constant) and isinstance(node.value,(int,float)):
        return Fraction(str(node.value))
    if isinstance(node,ast.Name):
        return x
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
        return _side(node.operand,x)*(-1 if isinstance(node.op,ast.USub) else 1)
    if isinstance(node,ast.BinOp):
        a, b = _side(node.left,x), _side(node.right,x)
        if isinstance(node.op,ast.Pow) and b in (1,2):
            return a**int(b)
        do = {ast.Add:lambda:a+b,ast.Sub:lambda:a-b,ast.Mult:lambda:a*b,ast.Div:lambda:a/b}.get(type(node.op))
        if do:
            return do()
    raise ValueError


def equation(key):
    """"2x plus 5 equals 15" as ("x", "2*x+5", "15"), or None."""
    text = _NUMBER.sub(lambda m:str(number(m[0])),key)
    for pattern, sign in _SAID:
        text = re.sub(pattern,sign,text)
    text = re.sub(r"(\d) *([a-z])\b",r"\1*\2",text.replace(",",""))
    text = re.sub(r"(\d|\b[a-z]) *\(",r"\1*(",text).replace(" ","")
    letters = set(re.findall(r"[a-z]",text))
    if len(letters)!=1 or text.count("=")!=1 or len(text)>80 or not re.fullmatch(r"[a-z\d.+*/()=-]+",text) or re.search(r"[a-z]{2}|\*{3}",text):
        return None
    left, right = text.split("=")
    return (letters.pop(),left,right) if left and right else None


def _nice(value):
    if isinstance(value,Fraction) and value.denominator==1:
        return str(value.numerator)
    if isinstance(value,Fraction) and value.denominator<=12:
        return f"{value.numerator} over {value.denominator}, or {float(value):.4g}"
    return f"about {float(value):.4g}"


def do_solve(name, left, right):
    try:
        trees = [ast.parse(side,mode="eval") for side in (left,right)]
        def f(x):
            return _side(trees[0],Fraction(x))-_side(trees[1],Fraction(x))
        c, one, other = f(0), f(1), f(-1)
        a, b = (one+other)/2-c, (one-other)/2
        if any(f(x)!=a*x*x+b*x+c for x in (2,3,-5)):
            return "I can only solve equations with x or x squared."
    except (ValueError,SyntaxError,ZeroDivisionError,OverflowError):
        return "I can only solve equations with x or x squared."
    if not a and not b:
        return f"That's true for every {name}." if not c else "That has no solution."
    if not a:
        return f"{name.upper()} is {_nice(-c/b)}."
    inside = b*b-4*a*c
    if inside<0:
        return "That has no solution among the real numbers."
    root = Fraction(math.isqrt(inside.numerator),math.isqrt(inside.denominator))
    root = root if root*root==inside else math.sqrt(inside)
    answers = sorted({(-b-root)/(2*a),(-b+root)/(2*a)})
    return f"{name.upper()} is {' or '.join(map(_nice,answers))}."


def do_figures(what, numbers):
    value = {"average":statistics.fmean,"median":statistics.median,"total":sum,"highest":max,"lowest":min}[what](numbers)
    return f"The {what} is {value:,.2f}".rstrip("0").rstrip(".")+"."


def do_teams(names, count):
    if count>len(names):
        return f"That's only {len(names)} people."
    mixed = random.sample(names,len(names))
    return " ".join(f"Team {i+1}: {wordplay._joined(mixed[i::count])}." for i in range(count))


# Times elsewhere -----------------------------------------------------------------------

def do_their_time(hour, minute, city, here_wanted=True):
    """What the clock shows here when it is a certain time in another city, or the other way round."""
    try:
        place = everyday.find_city(city)
        if not place:
            return f"I couldn't find {city[:60]}."
        there = int(everyday._fetch("api","forecast",latitude=place["lat"],longitude=place["lon"],timezone="auto",forecast_days=1)["utc_offset_seconds"])
    except (OSError,ValueError,KeyError,TypeError):
        return wordplay.OFFLINE
    here = datetime.now().astimezone().utcoffset().total_seconds()
    moved = datetime(2000,1,2,hour,minute)+timedelta(seconds=(here-there)*(1 if here_wanted else -1))
    day = {1:" the day before",3:" the next day"}.get(moved.day,"")
    return f"Then it's {moved:%H:%M}{day} "+("here." if here_wanted else f"in {place['city']}.")


# Packing -------------------------------------------------------------------------------

ALWAYS = ("phone charger","toothbrush and toothpaste","underwear and socks","clothes for each day","medicine","wallet and ID","water bottle")
TRIPS = {"beach":("swimwear","sunscreen","sunglasses","towel","sandals"),"winter":("warm jacket","gloves","hat and scarf","thermal clothes","lip balm"),"camping":("tent","sleeping bag","flashlight","insect spray","rain jacket"),
         "business":("laptop and charger","formal clothes","documents","notebook and pen"),"hiking":("hiking shoes","rain jacket","snacks","first aid kit","sunscreen"),"city":("comfortable shoes","small backpack","umbrella","power bank"),
         "abroad":("passport","travel adapter","copies of documents","foreign money or card")}
_TRIP = {"ski":"winter","skiing":"winter","snow":"winter","mountain":"hiking","mountains":"hiking","seaside":"beach","summer":"beach","work":"business","weekend":"city","foreign":"abroad","international":"abroad","trekking":"hiking"}


def do_pack(kind):
    import extras
    things = [*TRIPS.get(kind,()),*ALWAYS]
    for thing in things:
        extras.do_list_add("packing",thing)
    return f"I made a packing list with {len(things)} things{' for the '+kind+' trip' if kind and kind!='abroad' else ''}. Say, what's on my packing list, or, remove towel from my packing list."


# The day and the week ------------------------------------------------------------------

def do_night(now=None):
    """What to know before going to sleep."""
    now = now or datetime.now()
    who = briefing.name()
    said = [f"Good night{', '+who if who else ''}."]
    morning = (now+timedelta(days=now.hour>=12)).replace(hour=0,minute=0,second=0,microsecond=0)
    end = (morning+timedelta(days=1)).timestamp()
    with closing(everyday.db()) as con:
        alarm = con.execute("SELECT due FROM timers WHERE kind='alarm' AND due BETWEEN ? AND ? ORDER BY due LIMIT 1",(now.timestamp(),end)).fetchone()
        planned = con.execute("SELECT label,due FROM timers WHERE kind='reminder' AND repeat NOT LIKE 'm%' AND due BETWEEN ? AND ? UNION SELECT title,due FROM tasks WHERE done=0 AND due BETWEEN ? AND ? ORDER BY 2 LIMIT 4",
                              (morning.timestamp(),end,morning.timestamp(),end)).fetchall()
    said.append(f"Your alarm is set for {time.strftime('%H:%M',time.localtime(alarm[0]))}." if alarm else "You have no alarm set.")
    if planned:
        said.append(f"{'Tomorrow' if morning>now else 'Today'}: "+", ".join(f"{label} at {time.strftime('%H:%M',time.localtime(due))}" for label,due in planned)+".")
    events = agenda.day_events(morning.date())
    if events:
        said.append(f"On your calendar: {agenda.listed(events[:4])}.")
    birthday = tracker.birthday_note(morning.date())
    if "is today" in birthday:
        said.append(birthday.replace("is today","is then"))
    return " ".join([*said,"Sleep well."])


def do_week():
    """A short look back at the last seven days."""
    import desk
    import prefs
    first = (date.today()-timedelta(days=6)).isoformat()
    said = []
    counted = dict(tracker._rows("SELECT what,SUM(amount) FROM counted WHERE day>=? GROUP BY what",first))
    if counted.get("water",0)>0:
        said.append(f"You drank {counted['water']:g} glasses of water, about {counted['water']/7:.1f} a day")
    done = sorted(((int(n),what[6:]) for what,n in counted.items() if what.startswith("habit:") and n),reverse=True)
    if done:
        said.append("You kept up "+wordplay._joined([f"{name} on {n} day{'s' if n!=1 else ''}" for n,name in done[:3]]))
    if counted.get("focus"):
        said.append(f"You focused for {everyday.duration(counted['focus']*60)}")
    spare = sorted(((int(n),what[4:]) for what,n in counted.items() if what.startswith("did:")),reverse=True)
    if spare:
        said.append("You spent "+wordplay._joined([f"{everyday.duration(n*60)} on {name}" for n,name in spare[:3]]))
    for what, read in (("sleep",agenda.do_sleep_read),("mood",agenda.do_mood_read)):
        if agenda.logged(what):
            line = read().rstrip(".")
            said.append(("Sleep: " if what=="sleep" else "Your mood: ")+line[0].lower()+line[1:])
    spent = tracker._rows("SELECT amount,money FROM spent WHERE gone=0 AND day>=?",first)
    if spent:
        said.append(f"You spent {tracker._sums(spent)}")
    if prefs.get("apptime"):
        apps = desk.used(7)
        if apps and sum(s for _,s in apps)>=60:
            said.append(f"You were at the screen for {everyday.duration(round(sum(s for _,s in apps)/60)*60)}, mostly in {apps[0][0]}")
    return ". ".join(["Here's your week",*said])+"." if said else "I have nothing to look back on yet. Tell me when you drink water, do a habit, sleep, read or spend money, and I'll sum it up here."


# Requests ------------------------------------------------------------------------------

def _names(text):
    return [n.strip().title() for n in re.split(r",\s*(?:and )?| and ",text) if n.strip()]


def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(r"(?:(?:can you )?solve(?: for [a-z](?: in)?(?=[ :])| [a-z] in(?= ))?(?: the)?(?: equation)?:? |what(?:'s| is) x (?:if|when|in) |find x (?:if|when|in) )(.{3,80})",key)
    if m:
        found = equation(m[1])
        if found:
            return "solve",found
    m = re.fullmatch(r"(?:what's |what is |find |calculate )?(?:the )?(average|mean|median|total|sum|highest|biggest|largest|lowest|smallest)(?: number)? (?:of|in|among|between) (-?[\d.,]+(?:(?:,| and|, and)? -?[\d.]+)+)",key)
    if m:
        numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?",m[2])]
        if len(numbers)>1:
            return "figures",({"mean":"average","sum":"total","biggest":"highest","largest":"highest","smallest":"lowest"}.get(m[1],m[1]),tuple(numbers))
    m = re.fullmatch(r"(?:split|divide|put|sort|make) (.{3,200}?) (?:into|in|to) (\d|two|three|four|five|six)(?: random| equal| fair)? (?:teams|groups)",key)
    if m:
        names = _names(m[1])
        if len(names)>2:
            return "teams",(names,int(m[2]) if m[2].isdigit() else number(m[2]))
    clock = r"(\d{1,2})(?::(\d\d))? ?(a\.?m\.?|p\.?m\.?|o'clock)?"
    m = re.fullmatch(rf"(?:what time is it here )?(?:if|when) (?:it's|it is) {clock} in ([a-z][a-z .'-]{{2,40}}?)(?:,? what(?:'s| is)?(?: the)? time(?: is it)?(?: here| for me)?)?|what time is {clock} (?:in )?([a-z][a-z .'-]{{2,40}}?) time(?: here| for me)?",key)
    if m and ("what time" in key or "the time" in key):
        hour, minute, half, city = m.groups()[:4] if m[1] else m.groups()[4:]
        hour = int(hour)%12+12*(half or "").startswith("p") if (half or "")[:1] in ("a","p") else int(hour)
        if hour<24 and int(minute or 0)<60:
            return "their_time",(hour,int(minute or 0),city,True)
    m = re.fullmatch(rf"what time (?:is it|will it be) in ([a-z][a-z .'-]{{2,40}}?) (?:if|when) (?:it's|it is) {clock} here",key)
    if m:
        half = m[4] or ""
        hour = int(m[2])%12+12*half.startswith("p") if half[:1] in ("a","p") else int(m[2])
        if hour<24:
            return "their_time",(hour,int(m[3] or 0),m[1],False)
    m = re.fullmatch(r"(?:make|start|create|write|give me|help me (?:with|make|write))(?: me)? (?:a |my )?packing list(?: for (?:a |the |my |our )?(?:trip (?:to the |to a |to )?)?(?:([a-z]+)(?: (?:trip|holiday|vacation|weekend|trail))?))?|(?:help me|what should i|what do i need to) pack(?: for (?:a |the |my )?([a-z]+)(?: (?:trip|holiday|vacation))?)?",key)
    if m:
        kind = m[1] or m[2] or ""
        kind = _TRIP.get(kind,kind)
        return "pack",(kind if kind in TRIPS else "",)
    if re.fullmatch(r"(?:good ?night|nighty night|sleep well|time for bed)(?:,? pilot)?",key):
        return "night",()
    if re.fullmatch(r"how (?:was|did) my week(?: go| look)?|(?:give me |show me |what's |read )?(?:my |a |the )?(?:weekly|week's|week) (?:recap|summary|review|report|overview)|(?:recap|sum up|summarize) my week|my week in review|what did i do this week",key):
        return "week",()