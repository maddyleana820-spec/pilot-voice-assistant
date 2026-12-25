"""Small everyday requests: ages, number systems, tips, shapes, folders, dark mode, a speed test and where things are."""
import ctypes
from datetime import date
import math
import os
from pathlib import Path
import re
import time
from urllib.parse import quote_plus
from urllib.request import Request
import webbrowser

from folders import known_folder
from organizer import number
from outside import urlopen
import tidy
import tracker
import wordplay

ONLINE = {"speed"}
SPEED = "https://speed.cloudflare.com/__down?bytes=5000000"
_FOLDER = r"(downloads|documents|pictures|desktop|music|videos)"
_N = r"(\d+(?:\.\d+)?)"
_MONEY = r"(?:[$€£₹] ?)?"+_N+r"(?: ?(dollars|euros|pounds|rupees|bucks))?"


def _say(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


# Numbers -------------------------------------------------------------------------------

def do_born(year):
    age = date.today().year-year
    return f"You'd be {age}, or {age-1} if your birthday is still to come this year." if age>1 else "That's too recent for me to tell."


def do_base(value, base):
    return {2:f"{value} is {value:b} in binary.",16:f"{value} is {value:X} in hexadecimal.",10:f"That's {value}."}[base]


def do_from_roman(letters):
    values = {"I":1,"V":5,"X":10,"L":50,"C":100,"D":500,"M":1000}
    parts = [values[c] for c in letters.upper()]
    return f"{letters.upper()} is {sum(-a if a<b else a for a,b in zip(parts,[*parts[1:],0]))}."


def do_factors(value):
    small = [i for i in range(1,math.isqrt(value)+1) if value%i==0]
    found = sorted({*small,*(value//i for i in small)})
    return f"{value} is a prime number, so only 1 and {value}." if len(found)==2 else f"The factors of {value} are {tracker._joined([str(f) for f in found])}."


def do_bill(amount, percent, people, money):
    tip = amount*percent/100
    money = " "+money if money else ""
    total = f"A {percent:g} percent tip is {_say(tip)}{money}, so {_say(amount+tip)} in all" if percent else f"That's {_say(amount)}{money}"
    return total+(f", and {_say((amount+tip)/people)} for each of the {people}." if people>1 else ".")


def do_tax(amount, percent, money):
    money = " "+money if money else ""
    return f"The tax is {_say(amount*percent/100)}{money}, so {_say(amount*(100+percent)/100)} with it."


def do_shape(kind, sizes):
    if kind=="circle":
        return f"The area is about {_say(math.pi*sizes[0]**2)}, and the way around it about {_say(2*math.pi*sizes[0])}."
    if kind=="sphere":
        return f"The volume is about {_say(4/3*math.pi*sizes[0]**3)}."
    return f"The {'volume' if kind=='box' else 'area'} is {_say(math.prod(sizes)/(2 if kind=='triangle' else 1))}."


def do_tally(last, down):
    numbers = range(last,0,-1) if down else range(1,last+1)
    return ", ".join(map(str,numbers))+(". Go!" if down else ".")


# The computer --------------------------------------------------------------------------

def do_theme(dark):
    """Windows' own dark or light look, for apps and the taskbar."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",0,winreg.KEY_SET_VALUE) as key:
        for name in ("AppsUseLightTheme","SystemUsesLightTheme"):
            winreg.SetValueEx(key,name,0,winreg.REG_DWORD,0 if dark else 1)
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF,0x001A,0,ctypes.c_wchar_p("ImmersiveColorSet"),2,200,None)
    return f"{'Dark' if dark else 'Light'} mode is on."


def do_folder_size(name):
    total = count = 0
    until = time.monotonic()+8
    for place, _, files in os.walk(known_folder(name)):
        for file in files:
            try:
                total += os.path.getsize(os.path.join(place,file))
                count += 1
            except OSError:
                pass
        if time.monotonic()>until:
            return f"More than {tidy._size(total)}. It's too large to count quickly."
    return f"Your {name} folder has {count:,} file{'' if count==1 else 's'}, {tidy._size(total)} in all." if count else f"Your {name} folder is empty."


def do_new(kind, name, where):
    """A new folder or empty text file. Nothing that exists is ever replaced."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]',"",name).strip(" .")[:80]
    if not name or re.fullmatch(r"(?:con|prn|aux|nul|com\d|lpt\d)",name,re.I):
        return "I can't use that name. Try another one."
    path = Path(known_folder(where))/(name+(".txt" if kind=="file" else ""))
    try:
        path.mkdir() if kind=="folder" else path.touch(exist_ok=False)
    except FileExistsError:
        return f"There already is a {kind} called {name} in {where}."
    except OSError:
        return f"I couldn't make that {kind}."
    return f"I made the {kind} {name} in {where}." if where!="desktop" else f"I made the {kind} {name} on your desktop."


def do_speed():
    try:
        got, taken, first = 0, 0., 0.
        for _ in range(8):  # A fast line needs more than one piece for a fair figure.
            asked = time.monotonic()
            with urlopen(Request(SPEED,headers={"User-Agent":"PilotVoiceAssistant/1.0"}),timeout=8) as response:
                began = time.monotonic()
                first = first or began-asked
                while taken+time.monotonic()-began<5 and (part := response.read(1<<16)):
                    got += len(part)
                taken += time.monotonic()-began
            if taken>=3:
                break
    except OSError:
        return "I couldn't reach the internet for the test."
    if got<100_000:
        return "The test didn't work this time."
    speed = got*8/1e6/max(taken,.001)
    what = "fine for anything" if speed>=100 else "enough for films in high quality" if speed>=25 else "enough for video calls" if speed>=5 else "rather slow"
    return f"About {speed:.0f} megabits per second. That's {what}. The first answer took {round(first*1000)} milliseconds."


def do_picture(what):
    webbrowser.open("https://www.google.com/search?udm=2&q="+quote_plus(what))
    return f"Here are pictures of {what}."


# Where things are ----------------------------------------------------------------------

_THINGS = (r"(?:[a-z']+ ){0,2}(?:keys?|wallet|purse|passport|glasses|sunglasses|phone|charger|headphones|earbuds|bag|backpack|umbrella|car|bike|bicycle|scooter|remote|book|notebook|laptop|tablet|camera|watch|ring|necklace|documents?|papers|receipts?|medicine|pills|jacket|coat|hat|cap|"
           r"gloves|scarf|shoes|boots|tickets?|card|id|licen[cs]e|usb stick|cable|adapter|tools|scissors|suitcase|umbrella|helmet|pen|contract|certificate|letter|gift|presents?)")
_AT = r"((?:in|on|under|at|behind|next to|inside|by|near|above|below|between|beside|with) .{2,80})"


def _thing(name):
    known = [r[0] for r in tracker._rows("SELECT name FROM places ORDER BY day DESC")]
    return name if name in known else next((k for k in known if set(name.split())<=set(k.split()) or set(k.split())<=set(name.split())),None)


def do_put(name, where):
    tracker._change("INSERT OR REPLACE INTO places(name,place,day) VALUES (?,?,?)",name,where,date.today().isoformat())
    return f"Got it. Ask me, where {'are' if _many(name) else 'is'} my {name}, when you need {'them' if _many(name) else 'it'}."


def _many(name):
    return name.endswith("s") and not name.endswith(("ss","lens"))


def do_where(name):
    found = _thing(name)
    if not found:
        return f"You haven't told me where your {name} {'are' if _many(name) else 'is'}. Next time say, I put my {name} in the drawer."
    place, day = tracker._rows("SELECT place,day FROM places WHERE name=?",found)[0]
    ago = (date.today()-date.fromisoformat(day)).days
    place = re.sub(r"\bmy\b","your",place)
    return f"Your {found} {'are' if _many(found) else 'is'} {place}. You told me {'today' if not ago else 'yesterday' if ago==1 else f'{ago} days ago'}."


# Requests ------------------------------------------------------------------------------

def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(r"how old (?:am i|would i be|is (?:someone|somebody|a person))(?: if i was| if they were| who was)? born in (\d{4})|i was born in (\d{4}),? how old am i",key)
    if m and 1900<=int(m[1] or m[2])<=date.today().year:
        return "born",(int(m[1] or m[2]),)
    m = re.fullmatch(r"(?:what's |what is |convert |write |turn |say )?(\d{1,12}) (?:in|to|into|as) (binary|hex|hexadecimal)",key)
    if m:
        return "base",(int(m[1]),2 if m[2]=="binary" else 16)
    m = re.fullmatch(r"(?:what's |what is |convert |turn )?(?:the )?(?:(?:binary (?:number )?([01]{1,40})|([01]{1,40}) (?:in |from )?binary)|(?:hex(?:adecimal)? (?:number )?([\da-f]{1,10})|([\da-f]{1,10}) (?:in |from )?hex(?:adecimal)?))(?: (?:in|to|into|as)(?: a)?(?: (?:decimal|normal|regular))?(?: numbers?)?)",key)
    if m:
        bits = m[1] or m[2]
        return "base",(int(bits,2) if bits else int(m[3] or m[4],16),10)
    m = re.fullmatch(r"(?:what's |what is |convert |what number is |turn )(?:the )?(?:roman (?:numeral|number) )?(m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3}))( (?:in|to|into|as)(?: a)?(?: (?:normal|regular|arabic))? (?:numbers?|numerals|digits)| in decimal)?",key)
    if m and m[1] and (m[2] or "roman" in key or "what number" in key):
        return "from_roman",(m[1],)
    m = re.fullmatch(r"(?:what are |what're |find |list |give me )?(?:all )?(?:the )?(?:factors|divisors) of (\d{1,10})",key)
    if m and int(m[1])>1:
        return "factors",(int(m[1]),)
    m = re.fullmatch(rf"(?:what's |what is |calculate |how much is )?(?:the |a )?(?:{_N} ?(?:%|percent) )?tip (?:on|for) {_MONEY}(?: (?:at|with) {_N} ?(?:%|percent))?(?: (?:for|between|among|split (?:by|between)) (\d+|[a-z]+)(?: people)?)?",key)
    if m and not wordplay.request(t,key):
        return "bill",(float(m[2]),float(m[1] or m[4] or 15),number(m[5]) or 1 if m[5] else 1,m[3] or "")
    m = re.fullmatch(rf"(?:split|divide|share) (?:a bill of |the bill of )?{_MONEY} (?:between|among|by|with) (\d+|[a-z]+)(?: people| friends| persons| of us)?(?: (?:with|plus|and)(?: a)? {_N} ?(?:%|percent)(?: tip)?)?",key)
    if m and 1<(number(m[3]) or 0)<=100 and not wordplay.request(t,key):
        return "bill",(float(m[1]),float(m[4] or 0),number(m[3]),m[2] or "")
    m = re.fullmatch(rf"(?:what's |what is |calculate )?(?:the )?(?:area|circumference|size) of a circle with (?:a )?(radius|diameter) (?:of )?{_N}.{{0,12}}",key)
    if m:
        return "shape",("circle",(float(m[2])/(2 if m[1]=="diameter" else 1),))
    m = re.fullmatch(rf"(?:what's |what is |calculate )?(?:the )?volume of a (?:sphere|ball) with (?:a )?(radius|diameter) (?:of )?{_N}.{{0,12}}",key)
    if m:
        return "shape",("sphere",(float(m[2])/(2 if m[1]=="diameter" else 1),))
    m = re.fullmatch(rf"(?:what's |what is |calculate )?(?:the )?(area|volume) of a (box|room|rectangle|triangle|square|cube)(?: (?:that's|that is|of|with sides?(?: of)?))? {_N}(?: ?(?:by|x|times|and) {_N})?(?: ?(?:by|x|times|and) {_N})?.{{0,12}}",key)
    if m:
        sizes = [float(x) for x in m.groups()[2:] if x]
        if m[2] in ("square","cube") and len(sizes)==1:
            sizes *= 3 if m[2]=="cube" else 2
        if len(sizes)==(3 if m[1]=="volume" else 2):
            return "shape",("box" if m[1]=="volume" else "triangle" if m[2]=="triangle" else "rectangle",tuple(sizes))
    m = re.fullmatch(rf"(?:what's |what is |calculate |how much is )?(?:the )?(?:sales tax|tax|vat|gst) (?:on|for|of) {_MONEY} (?:at|with) {_N} ?(?:%|percent)",key)
    if m:
        return "tax",(float(m[1]),float(m[3]),m[2] or "")
    m = re.fullmatch(r"count (?:(down) from|(?:up )?to|(down) to one from) (\d{1,2}|[a-z]+(?:[- ][a-z]+)?)(?: for me)?",key)
    if m and 1<(number(m[3]) or 0)<=60:
        return "tally",(number(m[3]),bool(m[1] or m[2]))
    m = re.fullmatch(r"(?:switch to|turn on|enable|activate|use|go to|change to|set windows to) (?:the )?(dark|light) (?:mode|theme)|turn off (?:the )?(dark|light) (?:mode|theme)",key)
    if m:
        return "theme",((m[1]=="dark") if m[1] else m[2]=="light",)
    m = re.fullmatch(rf"how (?:big|large|full) is (?:my |the )?{_FOLDER}(?: folder)?|(?:what's |what is )?(?:the )?size of (?:my |the )?{_FOLDER}(?: folder)?|how many files are in (?:my |the )?{_FOLDER}(?: folder)?",key)
    if m:
        return "folder_size",(m[1] or m[2] or m[3],)
    m = re.fullmatch(rf"(?:create|make|add)(?: me)? (?:a |an )?(?:new |empty )?(folder|text file|directory)(?: (?:called|named|with the name))? (.{{1,80}}?)(?: (?:on|in|inside) (?:my |the )?{_FOLDER}(?: folder)?)?",t,re.I)
    if m and not re.match(r"(?:on|in|inside|with|for)\b",m[2],re.I):
        return "new",("file" if "file" in m[1].lower() else "folder",m[2],(m[3] or "desktop").lower())
    if re.fullmatch(r"(?:run |do |start )?(?:an? |the )?(?:internet |wi-?fi |network )?speed ?test|how fast is my (?:internet|wi-?fi|connection|network)(?: connection)?|(?:test|check|measure) my (?:internet|wi-?fi|connection|network)(?: connection)?(?: speed)?|what's my (?:internet|wi-?fi|download) speed",key):
        return "speed",()
    m = re.fullmatch(r"(?:show me|show|find me|find|look up|search for|open|i want to see) (?:some |a few |a |an )?(?:pictures?|photos?|images?) of (?!my\b|me\b|the screen)(?:a |an |the )?(.{2,80})",key)
    if m:
        return "picture",(m[1],)
    m = re.fullmatch(rf"(?:i(?:'ve| have)?(?: just)? (?:put|left|placed|stored|hid|parked|keep|kept)|(?:please )?remember(?: that)? i (?:put|left|placed|stored|hid|parked|keep)) (?:my |the |our )?({_THINGS}) {_AT}",key)
    if m and not re.search(r"\d{1,2} ?(?:am|pm|o'clock)",m[2]):
        return "put",(m[1],m[2])
    m = re.fullmatch(rf"(?:remember(?: that)? )?i(?:'ve| have)?(?: just)? parked {_AT}",key)
    if m:
        return "put",("car",m[1])
    m = re.fullmatch(rf"where(?:'s| is| are| did i (?:put|leave|park|store|place|hide|keep)| have i (?:put|left)| do i keep) (?:my |the |our )?({_THINGS})(?: again)?|where did i (park)",key)
    if m:
        name = m[1] or "car"
        if _thing(name) or "did i" in key or "my" in key:
            return "where",(name,)