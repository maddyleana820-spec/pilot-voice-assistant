"""Words, dates and small sums: spelling, meanings, rhymes, tips, ages, Roman numerals, the sun, the moon and the air."""
from datetime import date, datetime, timedelta
import json
import re
import secrets
from urllib.parse import urlencode
from urllib.request import Request

import everyday
import talents
from organizer import number
from outside import urlopen

ONLINE = {"meaning","alike","history","sun","air"}
AGENT = {"User-Agent":"PilotVoiceAssistant/1.0"}
OFFLINE = "I couldn't look that up. Check your internet connection."


def _get(address, limit=2_000_000):
    with urlopen(Request(address,headers=AGENT),timeout=8) as response:
        return json.loads(response.read(limit))


def _words(**options):
    return _get("https://api.datamuse.com/words?"+urlencode(options),200_000)


def _joined(words):
    return words[0] if len(words)==1 else ", ".join(words[:-1])+" and "+words[-1]


# Words -----------------------------------------------------------------------------

ALPHABET = dict(zip("abcdefghijklmnopqrstuvwxyz","Alfa Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliett Kilo Lima Mike November Oscar Papa Quebec Romeo Sierra Tango Uniform Victor Whiskey X-ray Yankee Zulu".split()))
_KINDS = {"n":"noun","v":"verb","adj":"adjective","adv":"adverb"}


def do_spell(word, radio=False):
    letters = [c for c in word if c.isalnum()]
    if radio:
        return ", ".join(ALPHABET.get(c.lower(),c) for c in letters)+"."
    return f"{word.capitalize()}: "+", ".join(c.upper() for c in letters)+"."


def do_meaning(word):
    try:
        found = next((w for w in _words(sp=word,md="d",max=1) if w["word"].casefold()==word.casefold() and w.get("defs")),None)
    except (OSError,ValueError,KeyError,TypeError):
        return OFFLINE
    if not found:
        return f"I couldn't find {word} in the dictionary."
    said = []
    for line in found["defs"]:
        kind, _, text = line.partition("\t")
        text = re.sub(r"^\([^)]*\)\s*","",text).strip(" .:")
        if text and kind not in [k for k,_ in said]:
            said.append((kind,text[:200]))
    return f"{word.capitalize()}. "+" ".join((f"As {'an' if _KINDS[k][0]=='a' else 'a'} {_KINDS[k]}: " if k in _KINDS else "")+t+"." for k,t in said[:2])


def do_alike(how, word):
    """Synonyms, opposites and rhymes."""
    try:
        found = [w["word"] for w in _words(**{{"synonym":"rel_syn","opposite":"rel_ant","rhyme":"rel_rhy"}[how]:word,"max":6})]
        if not found and how=="synonym":
            found = [w["word"] for w in _words(ml=word,max=5)]
    except (OSError,ValueError,KeyError,TypeError):
        return OFFLINE
    if not found:
        return f"I found nothing that rhymes with {word}." if how=="rhyme" else f"I found no {how} for {word}."
    return {"synonym":f"Other words for {word}: ","opposite":f"The opposite of {word}: ","rhyme":f"These rhyme with {word}: "}[how]+_joined(found[:6 if how!="opposite" else 3])+"."


def do_count(what):
    import writer
    text = writer._clipboard()
    if not text.strip():
        return "Copy some text first, then ask again."
    words = len(re.findall(r"\b[\w'’-]+\b",text))
    return f"{words:,} words and {len(text):,} characters. That takes about {everyday.duration(max(1,round(words/200))*60)} to read." if what=="words" else f"{len(text):,} characters, {len(''.join(text.split())):,} without spaces."


SIGNS = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!#%+=?@-"  # Without the ones that look alike.


def do_password(length=16):
    import pc
    length = max(12,min(64,length))
    while True:
        made = "".join(secrets.choice(SIGNS) for _ in range(length))
        if all(any(c in group for c in made) for group in (SIGNS[:25],SIGNS[25:49],"23456789",SIGNS[57:])):
            break
    pc.copy(made)
    return f"A new password with {length} characters is on your clipboard. I don't keep it, so save it in your password manager."


# Numbers ---------------------------------------------------------------------------

_ROMAN = ((1000,"M"),(900,"CM"),(500,"D"),(400,"CD"),(100,"C"),(90,"XC"),(50,"L"),(40,"XL"),(10,"X"),(9,"IX"),(5,"V"),(4,"IV"),(1,"I"))


def roman(n):
    text = ""
    for value, sign in _ROMAN:
        text += sign*(n//value)
        n %= value
    return text


def do_roman(n):
    return f"{n} is {', '.join(roman(n))} in Roman numerals." if 0<n<4000 else "Roman numerals go from 1 to 3999."


def do_unroman(text):
    text = text.upper()
    values = dict((s,v) for v,s in _ROMAN if len(s)==1)
    total = sum(-values[a] if values[a]<values.get(b,0) else values[a] for a,b in zip(text,text[1:]+" "))
    return f"{text} is {total}." if 0<total<4000 and roman(total)==text else f"{text} isn't a Roman number."


def do_prime(n):
    if n<2:
        return f"No, {n} isn't a prime number."
    small = next((d for d in range(2,int(n**.5)+1) if n%d==0),0)
    return f"No, {n:,} is {small:,} times {n//small:,}." if small else f"Yes, {n:,} is a prime number."


def do_tip(percent, amount, people=1):
    tip = amount*percent/100
    text = f"The tip is {tip:,.2f}, which makes {amount+tip:,.2f} together"
    return text.replace(".00","")+(f". That's {(amount+tip)/people:,.2f} each.".replace(".00","") if people>1 else ".")


def do_split(amount, people):
    return f"That's {amount/people:,.2f} each.".replace(".00","")


def do_change(before, after):
    if not before:
        return "I can't compare with zero."
    percent = (after-before)/before*100
    return f"That's {abs(percent):,.1f} percent {'more' if percent>0 else 'less'}.".replace(".0 "," ") if percent else "That's the same."


# Dates -----------------------------------------------------------------------------

def _date(text, back=False):
    """A date that may have a year, such as "March 3rd 1995"."""
    m = re.fullmatch(r"(.+?),? (?:of )?(\d{4})",text.strip())
    if not m:
        return talents.the_day(text,back=back)
    near = talents.the_day(m[1])
    try:
        return near.replace(year=int(m[2])) if near else None
    except ValueError:  # The 29th of February in another year.
        return None


def _said(day, year=False):
    return f"{day:%A}, {day:%B} {day.day}"+(f", {day.year}" if year or day.year!=date.today().year else "")


def do_weekday(when):
    day = _date(when)
    if not day:
        return "I didn't catch the date."
    return f"{day:%B} {day.day}, {day.year} {'was' if day<date.today() else 'is'} a {day:%A}."


def do_ahead(count, unit, back=False):
    days = count*{"day":1,"week":7}.get(unit,0)*(-1 if back else 1)
    try:
        if days:
            day = date.today()+timedelta(days=days)
        else:  # Months and years keep the day of the month where possible.
            months = count*(12 if unit=="year" else 1)*(-1 if back else 1)+date.today().month-1
            year, month = date.today().year+months//12, months%12+1
            last = (date(year+month//12,month%12+1,1)-timedelta(days=1)).day
            day = date(year,month,min(last,date.today().day))
    except (ValueError,OverflowError):
        return "That's too far away."
    return f"That {'was' if back else 'will be'} {_said(day)}."


def do_between(first, second):
    a, b = _date(first), _date(second)
    if not a or not b:
        return "I didn't catch both dates."
    days = abs((b-a).days)
    return f"{days:,} day{'s' if days!=1 else ''}"+(f", about {round(days/7):,} weeks." if days>=21 else ".")


def do_age(when):
    day = _date(when,back=True)
    if not day or day>date.today():
        return "Tell me the full date of birth, with the year."
    today = date.today()
    years = today.year-day.year-((today.month,today.day)<(day.month,day.day))
    return f"{years} years old. That's {(today-day).days:,} days."


def do_leap(year):
    leap = year%4==0 and (year%100!=0 or year%400==0)
    return f"{'Yes' if leap else 'No'}, {year} {'is' if leap else 'is not'} a leap year."


def do_week_number():
    return f"It's week {date.today().isocalendar().week}."


# Sky and air -----------------------------------------------------------------------

def moon(day=None):
    """(name of the phase, days until the next full moon)"""
    month = 29.530588853
    age = ((day or datetime.now())-datetime(2000,1,6,18,14)).total_seconds()/86400%month
    names = ("new moon","waxing crescent","first quarter","waxing gibbous","full moon","waning gibbous","last quarter","waning crescent")
    return names[round(age/month*8)%8], (month/2-age)%month


def do_moon(full=False):
    name, left = moon()
    if full or name=="full moon":
        return "The moon is full right now." if name=="full moon" else f"The next full moon is around {_said(date.today()+timedelta(days=round(left)))}."
    return f"It's a {name}, and the next full moon is in about {round(left)} days."


def _home():
    here = everyday._config()
    return (here["lat"],here["lon"]) if "lat" in here and "lon" in here else None


NO_CITY = "Tell me your city first. Say, my city is London."


def do_sun(what="", ahead=0):
    here = _home()
    if not here:
        return NO_CITY
    try:
        found = everyday._fetch("api","forecast",latitude=here[0],longitude=here[1],daily="sunrise,sunset",timezone="auto",forecast_days=1+ahead)["daily"]
        rise, down = found["sunrise"][ahead][-5:], found["sunset"][ahead][-5:]
    except (OSError,ValueError,KeyError,TypeError,IndexError):
        return OFFLINE
    day = "tomorrow" if ahead else "today"
    return f"The sun rises at {rise} {day}." if what=="sunrise" else f"The sun sets at {down} {day}." if what=="sunset" else f"Today the sun rises at {rise} and sets at {down}."


def do_air():
    here = _home()
    if not here:
        return NO_CITY
    try:
        level = everyday._fetch("air-quality-api","air-quality",latitude=here[0],longitude=here[1],current="us_aqi")["current"]["us_aqi"]
        level = round(float(level))
    except (OSError,ValueError,KeyError,TypeError):
        return OFFLINE
    how = next(text for limit,text in ((50,"good"),(100,"okay for most people"),(150,"unhealthy for sensitive people"),(200,"unhealthy"),(300,"very unhealthy"),(9999,"dangerous")) if level<=limit)
    return f"The air quality index is {level}, which is {how}."+(" Better keep the windows closed." if level>150 else "")


def do_history():
    today = date.today()
    try:
        found = _get(f"https://en.wikipedia.org/api/rest_v1/feed/onthisday/selected/{today:%m}/{today:%d}",4_000_000)["selected"]
        events = [(int(e["year"]),e["text"]) for e in found if len(e["text"])<260]
    except (OSError,ValueError,KeyError,TypeError):
        return OFFLINE
    picked = sorted(secrets.SystemRandom().sample(events,min(2,len(events))))
    return "On this day: "+" ".join(f"In {year}, {text[:1]+text[1:].rstrip('.')}." for year,text in picked) if picked else "I found nothing for today."


# Requests --------------------------------------------------------------------------

def _sum(text):
    return float(re.sub(r"[^\d.]","",text)) if re.search(r"\d",text) else float(number(text))


def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(r"(?:how (?:do|would) (?:you|i) spell|how(?:'s| is) (.{2,40}) spelled|spell(?: out)?(?: the word| for me)?)(?: (.{2,40}?))?(?: for me)?( (?:in|with|using) (?:the )?(?:nato|phonetic|radio)(?: alphabet)?)?",key)
    if m and (m[1] or m[2]) and (m[1] or m[2]) not in ("it","that","this"):
        return "spell",(re.sub(r"^the word ","",m[1] or m[2]),bool(m[3]))
    m = re.fullmatch(r"(?:define|what(?:'s| is) the (?:definition|meaning) of|what does|look up the word|give me the definition of)(?: the word)? ([a-z][a-z' -]{1,30}?)( mean)?",key)
    if m and (not key.startswith("what does") or m[2]) and not re.fullmatch(r"(?:this|that|it|life|.*\b(?:this|that|my|your|you|it|error|screen)\b.*|.*'s .+)",m[1]):
        return "meaning",(re.sub(r"^(?:a|an|the) ","",m[1]),)
    m = re.fullmatch(r"(?:what(?:'s| is| are)? |give me |tell me |find )?(?:a |an |another |some |the )?(synonyms?|other words?|another word|opposites?|antonyms?|words? that rhymes?|words? rhyming|rhymes?)(?: (?:for|of|with|to))(?: the word)? ([a-z][a-z' -]{1,30})|what rhymes with ([a-z][a-z' -]{1,30})",key)
    if m:
        how = "rhyme" if not m[1] or "rhym" in m[1] else "opposite" if m[1].startswith(("opp","ant")) else "synonym"
        return "alike",(how,m[2] or m[3])
    m = re.fullmatch(r"(?:how many|count(?: the| my)?) (words|characters|letters) (?:are |is |in |on )*(?:my |the )?(?:clipboard|copied text|what i copied|text i copied)",key)
    if m:
        return "count",("words" if m[1]=="words" else "characters",)
    m = re.fullmatch(r"(?:make|create|generate|give|suggest)(?: me)? (?:a |an )?(?:new |strong |random |secure |safe )*password(?: (?:with|of) (\d{1,2})(?: characters| letters)?)?",key)
    if m:
        return "password",(int(m[1] or 16),)
    m = re.fullmatch(r"(?:what's |what is |write |convert )?(\d{1,4}) (?:in|to|as) roman(?: numerals?| numbers?)?",key)
    if m:
        return "roman",(int(m[1]),)
    m = re.fullmatch(r"(?:what (?:number )?is |what's |convert )(?:the )?roman (?:numeral|number) ([ivxlcdm](?:[ ,.]*[ivxlcdm])*)",key)
    if m:
        return "unroman",(re.sub("[^a-z]","",m[1]),)
    m = re.fullmatch(r"is (\d{1,3}(?:,\d{3})+|\d{1,9}) (?:a )?prime(?: number)?",key)
    if m:
        return "prime",(int(m[1].replace(",","")),)
    money = r"[$€£₹]?(\d[\d,]*(?:\.\d+)?)(?: (?:dollars|euros|pounds|rupees))?"
    m = re.fullmatch(rf"(?:what's |what is |calculate |how much is )?(?:an? |the )?(\d{{1,2}}|[a-z]+) ?(?:%|percent) tip (?:on|for|of) (?:a |an )?{money}(?: bill)?(?: (?:split|shared|divided)(?: (?:between|among|by))? (\w+)(?: people| ways)?)?",key)
    if m and (m[1].isdigit() or number(m[1])):
        return "tip",(int(m[1]) if m[1].isdigit() else number(m[1]),_sum(m[2]),max(1,number(m[3]) if m[3] else 1))
    m = re.fullmatch(rf"(?:split|divide|share) (?:a |the )?(?:bill of )?{money}(?: bill)? (?:between|among|by|with) (\w+)(?: people| friends| ways| of us)?",key)
    if m and number(m[2])>1:
        return "split",(_sum(m[1]),number(m[2]))
    m = re.fullmatch(r"(?:what's |what is )?(?:the )?(?:percentage |percent )(?:change|increase|decrease|difference) (?:from|between) (\d[\d,.]*) (?:to|and) (\d[\d,.]*)",key)
    if m:
        return "change",(_sum(m[1].rstrip(".,")),_sum(m[2].rstrip(".,")))
    m = re.fullmatch(r"(?:what|which) (?:day|weekday|day of the week) (?:is|was|will|does|did|will be)(?: it)?(?: on)? (.{3,40}?)(?: (?:be|fall on|be on))?",key)
    if m and m[1] not in ("it","today","it today") and _date(m[1]):
        return "weekday",(m[1],)
    m = re.fullmatch(r"(?:what(?:'s| is| will be| was)? )(?:the )?(?:date|day)(?: is it| will it be| was it| be)? (?:in )?(\w+) (day|week|month|year)s?( ago| from (?:now|today))?",key)
    if m and number(m[1]) and (m[3] or " in " in key):
        return "ahead",(number(m[1]),m[2],m[3]==" ago")
    m = re.fullmatch(r"how (?:many days|many weeks|long) (?:is it |are there |is there )?(?:between|from) (.{3,30}?) (?:and|to|until) (.{3,30})",key)
    if m and _date(m[1]) and _date(m[2]):
        return "between",(m[1],m[2])
    m = re.fullmatch(r"how old (?:is|am|are|would) (?:someone|somebody|a person|i|you)(?: be)?(?: if)?(?: (?:i was|who was|they were|you were|he was|she was))? born(?: on| in)? (.{6,30})",key)
    if m and _date(m[1],back=True):
        return "age",(m[1],)
    m = re.fullmatch(r"is (\d{4}|this(?: year)?) a leap year",key)
    if m:
        return "leap",(int(m[1]) if m[1].isdigit() else date.today().year,)
    if re.fullmatch(r"(?:what|which) week (?:number )?(?:is it|are we in|is this)|(?:what's|what is) the week number",key):
        return "week_number",()
    if re.fullmatch(r"(?:what|which)(?:'s| is)?(?: the)? (?:moon phase|phase of the moon|phase is the moon(?: in)?|moon)(?: today| tonight| right now)?|(?:how|what) does the moon look(?: like)?(?: tonight| today)?|is (?:it|there|the moon) (?:a )?full(?: moon)?(?: tonight| today)?",key):
        return "moon",()
    if re.fullmatch(r"when(?:'s| is) (?:the )?(?:next )?full moon",key):
        return "moon",(True,)
    m = re.fullmatch(r"(?:when(?:'s| is| does)|what time(?:'s| is| does)) (?:the )?(sunrise|sunset|sun (?:rises?|sets?|come up|go down|coming up|going down))(?: today| tonight| tomorrow)?|(sunrise|sunset)(?: time)?(?: today| tomorrow)?",key)
    if re.fullmatch(r"(?:when|what time) (?:does|will) it (?:get|be) (?:dark|light)(?: outside)?(?: today| tonight| tomorrow)?|(?:is it|will it|is it going to) (?:going to )?(?:be|get) (?:dark|light)(?: outside)? (?:by|at|before) [a-z\d: ]{1,12}",key):
        return "sun",("sunrise" if re.search(r"\blight\b",key) else "sunset",*((1,) if key.endswith("tomorrow") else ()))
    if m:
        said = m[1] or m[2]
        return "sun",("sunrise" if re.search("rise|up",said) else "sunset",*((1,) if key.endswith("tomorrow") else ()))
    if re.fullmatch(r"(?:how(?:'s| is)|what(?:'s| is)|check) the air(?: quality)?(?: index)?(?: like)?(?: today| outside| here| right now)*|is the air (?:clean|bad|good|healthy|polluted)(?: today| outside)*|(?:what's the )?(?:air quality|pollution)(?: level| index)?(?: today| here| outside)*",key):
        return "air",()
    if re.fullmatch(r"(?:what happened|tell me (?:something )?(?:that happened )?)(?: on)? (?:this day|today) in history|(?:what happened )?on this day(?: in history)?|today in history|this day in history",key):
        return "history",()