"""Exact sums, conversions, world time, lists, a stopwatch, focus time and small games."""
import ast
from contextlib import closing
import json
import operator
import os
import queue
import random
import re
import time
from urllib.parse import urlencode
from urllib.request import Request

import agenda
import around
import basics
import calm
import chesstalk
import clever
import desk
import errands
import everyday
import handy
import leisure
import kitchen
import organizer
import planner
import player
import prefs
import podcasts
import press
import radio
import reading
import sight
import phone
import smarthome
import talents
import sticky
import tidy
import timely
import tracker
import website
import windows
import wordplay
import youtube
from organizer import NUMBERS, TENS, number
from outside import urlopen

ONLINE = {"currency","time_in",*wordplay.ONLINE,*kitchen.ONLINE,*handy.ONLINE,*clever.ONLINE,*basics.ONLINE,*around.ONLINE,*timely.ONLINE,*radio.ONLINE,*podcasts.ONLINE,*website.ONLINE}
PARTS = (youtube,talents,tracker,wordplay,calm,tidy,desk,kitchen,handy,clever,basics,planner,press,agenda,around,leisure,sticky,timely,player,chesstalk,errands,radio,podcasts,reading,sight,smarthome,website,phone)  # Where the other do_ functions are.
SWITCHES = queue.Queue()  # Menu entries to turn on or off, handled by the robot.
SHOW = queue.Queue()  # ("pet", what it should do) or ("game", which one), also for the robot.


# Sums ----------------------------------------------------------------------------

_OPS = {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Pow:operator.pow}
_WORDS = re.compile(r"\b(?:(?:"+"|".join(TENS)+r")(?:[- ](?:"+"|".join(NUMBERS[1:10])+r"))?|"+"|".join(NUMBERS)+r")\b")


def _value(node):
    if isinstance(node,ast.Expression):
        return _value(node.body)
    if isinstance(node,ast.Constant) and type(node.value) in (int,float):
        return node.value
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub):
        return -_value(node.operand)
    if isinstance(node,ast.BinOp) and type(node.op) in _OPS:
        a, b = _value(node.left), _value(node.right)
        if isinstance(node.op,ast.Pow) and (abs(b)>64 or abs(a)>1e6):
            raise ValueError("Too large")
        return _OPS[type(node.op)](a,b)
    raise ValueError("Not a sum")


def spoken(value):
    if value!=value or abs(value)>=1e15:
        raise ValueError("Too large")
    value = round(value,2 if abs(value)>=10 else 4)
    return f"{int(value) if value==int(value) else value:,}"


def calculation(key):
    """A spoken sum as an expression, or None if it is anything else."""
    text = re.sub(r"^(?:(?:and |so )?(?:what's|what is|how much is|calculate|compute|work out|what does|what do) )","",key)
    text = re.sub(r" (?:equals?|make|come to|is)$","",text)
    text = _WORDS.sub(lambda m:str(number(m[0])),re.sub(r"(?<=\d),(?=\d{3}\b)","",text))
    text = re.sub(r"(?<=\d) ?(?:%|percent)"," percent",text)
    n = r"(\d+(?:\.\d+)?)"
    m = re.fullmatch(n+r" percent (of|off) (?:of )?[$€£]?"+n,text)
    if m:
        return f"{m[3]}*{m[1]}/100" if m[2]=="of" else f"{m[3]}*(100-{m[1]})/100"
    m = re.fullmatch(r"[$€£]?"+n+r" (plus|minus) "+n+" percent",text)
    if m:
        return f"{m[1]}*(100{'+' if m[2]=='plus' else '-'}{m[3]})/100"
    text = re.sub(r"\b(?:the )?square root of "+n,r"(\1**0.5)",text)
    text = re.sub(n+r" squared",r"(\1**2)",text)
    text = re.sub(n+r" cubed",r"(\1**3)",text)
    for pattern, sign in ((r" (?:to the power of|to the) "," ** "),(r" plus "," + "),(r" minus "," - "),(r" (?:times|multiplied by|x) | ?× ?"," * "),(r" (?:divided by|over) | ?÷ ?"," / ")):
        text = re.sub(pattern,sign,text)
    # "9/11" and "2-1" are dates and scores. With spaces around the sign it is a sum.
    if len(text)>80 or not re.fullmatch(r"[\d.()+*/ -]+",text) or not re.search(r" [-+/] |\*",text):
        return None
    return text.strip()


def do_sum(expression):
    try:
        return f"That's {spoken(_value(ast.parse(expression,mode='eval')))}."
    except ZeroDivisionError:
        return "You can't divide by zero."
    except (ValueError,SyntaxError,OverflowError,TypeError):
        return "That's too much for me to work out."


# Units and money -------------------------------------------------------------------

_UNITS = {}
for _kind, _sizes in {
    "length":{"mm|millimeter|millimetre":.001,"cm|centimeter|centimetre":.01,"m|meter|metre":1,"km|kilometer|kilometre":1000,"inch|inche":.0254,"foot|feet|ft":.3048,"yard":.9144,"mile":1609.344},
    "weight":{"mg|milligram":1e-6,"g|gram":.001,"kg|kilo|kilogram":1,"tonne":1000,"ounce|oz":.028349523125,"pound|lb":.45359237,"stone":6.35029318},
    "volume":{"ml|milliliter|millilitre":.001,"l|liter|litre":1,"cup":.2365882365,"tablespoon":.01478676478125,"teaspoon":.00492892159375,"pint":.473176473,"quart":.946352946,"gallon":3.785411784,"fluid ounce":.0295735295625},
    "speed":{"kilometers per hour|kilometres per hour|km/h|kph|kmh":1/3.6,"miles per hour|mph":.44704,"meters per second|metres per second|m/s":1,"knot":.514444},
    "data":{"kilobyte|kb":1e3,"megabyte|mb":1e6,"gigabyte|gb":1e9,"terabyte|tb":1e12},
    "time":{"second":1,"minute":60,"hour":3600,"day":86400,"week":604800}}.items():
    for _names, _size in _sizes.items():
        _UNITS.update(dict.fromkeys(_names.split("|"),(_kind,_size)))
_HEAT = {"celsius":"c","centigrade":"c","degree celsius":"c","c":"c","fahrenheit":"f","degree fahrenheit":"f","f":"f"}
_MONEY = {"dollar":"USD","us dollar":"USD","usd":"USD","euro":"EUR","eur":"EUR","pound":"GBP","british pound":"GBP","gbp":"GBP","yen":"JPY","rupee":"INR","indian rupee":"INR","franc":"CHF","swiss franc":"CHF",
          "canadian dollar":"CAD","australian dollar":"AUD","singapore dollar":"SGD","yuan":"CNY","won":"KRW","krona":"SEK","swedish krona":"SEK","zloty":"PLN","peso":"MXN","real":"BRL","ringgit":"MYR","rand":"ZAR","lira":"TRY","baht":"THB"}
_MONEY.update({code.lower():code for code in ("JPY","INR","CHF","CAD","AUD","SGD","CNY","KRW","SEK","PLN","MXN","BRL","MYR","ZAR","THB","NZD","AED")})


def _unit(word, table):
    word = re.sub(r"^degrees ","degree ",word.strip())
    return table.get(word) or table.get(word.removesuffix("s"))


def conversion(key):
    key = re.sub(r"([$€£])(\d[\d.,]*)",lambda m:m[2].rstrip(".,")+{"$":" dollars","€":" euros","£":" pounds"}[m[1]],re.sub(r"(?<=\d),(?=\d{3}\b)","",key)).replace("°"," degrees ")
    key = " ".join(re.sub(r"(?<=\d)(?=[a-z])"," ",key).split())
    m = re.fullmatch(r"(?:what's |what is )?(?:the )?(?:current )?exchange rate (?:for|of|from|between) (?:the |one )?(.+?)(?: (?:to|and|in|into) (?:the )?(.+))?",key)
    if m:
        key = f"1 {m[1]} to {m[2] or ('euros' if 'dollar' in m[1] else 'dollars')}"
    m = re.fullmatch(r"how (?:many|much) (.+?)(?: are| is)?(?: there)? in (?:(-?[\d.]+|\w+) )?(.+)",key)
    if m:
        target, amount, source = m[1], m[2] or "1", m[3]
    else:
        m = re.fullmatch(r"(?:convert |turn |change |what's |what is |how much is |how many is )?(-?[\w.-]+(?: (?:"+"|".join(NUMBERS[1:10])+r"))?) (.+?) (?:to|in|into|as) (.+)",key)
        if not m:
            return None
        amount, source, target = m.groups()
    try:
        amount = float(amount)
    except ValueError:
        amount = number(amount) if amount not in ("the","my") else 0
        if not amount:
            return None
    a, b = _unit(source,_UNITS), _unit(target,_UNITS)
    if a and b and a[0]==b[0]:
        return "convert",(amount*a[1]/b[1],target)
    a, b = _unit(source,_HEAT), _unit(target,_HEAT)
    if a and b and a!=b:
        return "convert",((amount*9/5+32 if a=="c" else (amount-32)*5/9),"degrees "+("Celsius" if b=="c" else "Fahrenheit"))
    a, b = _unit(source,_MONEY), _unit(target,_MONEY)
    if a and b and a!=b and amount>0:
        return "currency",(amount,a,b,target)


def do_convert(value, unit):
    return f"That's {spoken(value)} {unit}."


def do_currency(amount, source, target, name):
    try:
        # Only the two currencies are sent, never the amount.
        request = Request("https://api.frankfurter.dev/v1/latest?"+urlencode({"base":source,"symbols":target}),headers={"User-Agent":"PilotVoiceAssistant/1.0"})
        with urlopen(request,timeout=6) as response:
            rate = float(json.loads(response.read(20_000))["rates"][target])
    except (OSError,ValueError,KeyError,TypeError):
        return "I couldn't get the exchange rate right now."
    return f"About {round(amount*rate,2):,.2f} {name}, at the latest European Central Bank rate."


def do_time_in(city):
    try:
        place = everyday.find_city(city)
        if not place:
            return f"I couldn't find {city[:60]}."
        offset = int(everyday._fetch("api","forecast",latitude=place["lat"],longitude=place["lon"],timezone="auto",forecast_days=1)["utc_offset_seconds"])
    except (OSError,ValueError,KeyError,TypeError):
        return "I couldn't look that up. Check your internet connection."
    there = time.gmtime(time.time()+offset)
    day = "" if there.tm_yday==time.localtime().tm_yday else time.strftime(" on %A",there)
    return f"It's {time.strftime('%H:%M',there)}{day} in {place['city']}, {place['country']}."


# Lists --------------------------------------------------------------------------------

def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS lists (id INTEGER PRIMARY KEY, name TEXT, item TEXT)")
    return con


def _list(name):
    name = re.sub(r"^(?:my|the|our) ","",name)
    return "shopping" if name in ("grocery","groceries","shopping","food") else name


def items(name=None):
    with closing(_db()) as con:
        return con.execute("SELECT id,name,item FROM lists"+(" WHERE name=?" if name else "")+" ORDER BY name,id",(name,) if name else ()).fetchall()


def _joined(words):
    return words[0] if len(words)==1 else ", ".join(words[:-1])+" and "+words[-1]


def do_list_add(name, text):
    new = [i.strip(" ,")[:80] for i in re.split(r",\s*(?:and\s+)?|\s+and\s+",text) if i.strip(" ,")][:20]
    have = {item.casefold() for _,_,item in items(name)}
    fresh = [i for i in dict.fromkeys(new) if i.casefold() not in have]
    with closing(_db()) as con:
        con.executemany("INSERT INTO lists(name,item) VALUES (?,?)",[(name,i) for i in fresh])
    return f"Added {_joined(fresh)} to your {name} list." if fresh else f"That's already on your {name} list."


def do_list_read(name):
    found = [item for _,_,item in items(name)]
    return f"Your {name} list is empty." if not found else f"On your {name} list: {_joined(found[:15])}"+(f", and {len(found)-15} more." if len(found)>15 else ".")


def do_list_has(name, text):
    """"Is milk on my shopping list?" Plurals count too."""
    found = [item for _,_,item in items(name)]
    one = text.casefold().rstrip("s")
    match = next((i for i in found if i.casefold().rstrip("s")==one),None) or next((i for i in found if re.search(rf"\b{re.escape(one)}s?\b",i,re.I)),None)
    return f"Yes, {match} is on your {name} list." if match else f"No, {text} isn't on your {name} list. Say, add {text} to my {name} list."


def do_list_count(name):
    count = len(items(name))
    return f"There's {count} thing on your {name} list." if count==1 else f"There are {count or 'no'} things on your {name} list."


def do_list_last(name):
    found = items(name)
    return f"The last thing on your {name} list is {found[-1][2]}." if found else f"Your {name} list is empty."


def do_list_names():
    count = {}
    for _,name,_ in items():
        count[name] = count.get(name,0)+1
    if not count:
        return "You don't have any lists yet. Say, for example, add milk to my shopping list."
    if len(count)==1:
        return do_list_read(next(iter(count)))
    return f"You have {len(count)} lists: "+_joined([f"{name} with {n} thing{'s' if n!=1 else ''}" for name,n in count.items()])+"."


def do_list_new(name):
    if not name:
        return "What is the list for? Say, for example, add milk to my shopping list."
    return do_list_read(name) if items(name) else f"Your {name} list is ready. Say, add something to my {name} list."


def do_list_remove(name, text):
    if not name:  # Only "my list" was said.
        names = {n for _,n,_ in items()}
        name = next(iter(names)) if len(names)==1 else next((n for _,n,item in items() if item.casefold()==text.casefold()),"")
        if not name:
            return "Which list do you mean?" if names else "You don't have any lists yet."
    if text in ("last item","the last item","last one","the last one") and items(name):
        text = items(name)[-1][2]
    gone = [(i,item) for i,_,item in items(name) if item.casefold()==text.casefold()] or [(i,item) for i,_,item in items(name) if text.casefold() in item.casefold()][:1]
    if not gone:
        return f"{text.capitalize()} isn't on your {name} list."
    with closing(_db()) as con:
        con.executemany("DELETE FROM lists WHERE id=?",[(i,) for i,_ in gone])
    return f"Took {gone[0][1]} off your {name} list."


def do_list_clear(name):
    with closing(_db()) as con:
        count = con.execute("DELETE FROM lists WHERE name=?",(name,)).rowcount
    return f"Your {name} list is empty now." if count else f"Your {name} list was already empty."


# Stopwatch, focus and games -------------------------------------------------------------

_started = None


def do_stopwatch(action):
    global _started
    if action=="start":
        _started = time.monotonic()
        return "Go."
    if _started is None:
        return "The stopwatch isn't running."
    text = everyday.duration(time.monotonic()-_started)
    if action=="stop":
        _started = None
        return f"Stopped at {text}."
    return f"{text[0].upper()+text[1:]} so far."


def do_focus(minutes):
    everyday.schedule("timer","focus",minutes*60)
    handy.focused(minutes)
    return f"Okay, {everyday.duration(minutes*60)} of focus. I'll tell you when it's time for a break."


def do_luck(what, *details):
    if what=="coin":
        return random.choice(("Heads.","Tails."))
    if what=="dice":
        rolls = [random.randint(1,6) for _ in range(details[0])]
        return f"You rolled {_joined([str(r) for r in rolls])}"+(f". That's {sum(rolls)}." if len(rolls)>1 else ".")
    if what=="number":
        return f"{random.randint(*sorted(details)):,}."
    return random.choice(("I'd go with {}.","My pick is {}.","Let's say {}.")).format(random.choice(details))


# Notes, songs and Pilot's own settings --------------------------------------------------

def _notes():
    return sorted((organizer.BASE/"Library").glob("Note-*.txt"),key=lambda p:p.name,reverse=True)


def do_notes_read(about=""):
    found = [p.read_text(encoding="utf-8",errors="replace").strip() for p in _notes()]
    found = [t for t in found if not about or all(w in t.lower() for w in about.split())]
    if not found:
        return f"I have no notes about {about}." if about else "You have no notes yet. Say, take a note, and then the note."
    return f"You have {len(found)} note{'s' if len(found)>1 else ''}{' about '+about if about else ''}. "+" ".join((t[:200].rstrip(".")+".") for t in found[:3])


def do_notes_drop():
    found = _notes()
    if not found:
        return "You have no notes."
    text = found[0].read_text(encoding="utf-8",errors="replace").strip()
    found[0].rename(found[0].with_name(found[0].name+".deleted"))  # A misheard word must not lose it for good.
    return f"Deleted your last note: {text[:80]}."


def play(text):
    """A song, artist or video to look for. Games and the pause button are checked before this."""
    key = " ".join(re.sub(r"^(?:(?:please|can you|could you|i want to hear|i want to listen to|put on)\s+)+|,? please$",lambda m:"play " if "hear" in m[0] or "listen" in m[0] or "put on" in m[0] else "",text.strip().rstrip(".!?"),flags=re.I).split())
    key = re.sub(r"^play play ","play ",key,flags=re.I)
    if windows.ALSO.search(key) or re.search(r"\bwith me\b|\b(?:mode|disturb|lights?|headphones|captions|subtitles)$",key,re.I):
        return None
    m = re.fullmatch(r"play (?:me )?(?:the song |some |a song by |songs by |music by )?(.{2,80}?)(?: (?:on|in) (youtube|spotify)(?: music)?)?",key,re.I)
    if m and not re.fullmatch(r"(?:(?:the |my |some |a |any )?(?:music|song|songs|video|something|anything|it|this|that|game|games|next(?! to\b)|previous|pause)(?: .*)?|with .+|.*\bgames?|dead|along|nothing|nice(?: .*)?|(?:back (?:the|my|what|that)|about) .+|(?:the|my|those|these) notes.*)",m[1],re.I):
        return "play",(m[1],(m[2] or "youtube").lower())


def do_play(what, where):
    from urllib.parse import quote
    if where=="spotify":
        try:
            os.startfile("spotify:search:"+quote(what))
        except OSError:  # The app isn't installed.
            os.startfile("https://open.spotify.com/search/"+quote(what))
        return f"Here's {what} on Spotify. Pick the one you like."
    return youtube.do_tube("play",what)


_SELF = [(r"(?:speak|talk|go|be)(?: a (?:bit|little))? (?P<way>faster|slower|louder|quieter|softer)(?: please)?",None),
         (r"(?:turn|switch) (?P<on>on|off) (?:the |your )?subtitles|(?:turn|switch) (?:the |your )?subtitles (?P<on2>on|off)|(?P<show>show|hide) (?:the |your )?subtitles","subtitles"),
         (r"(?P<only>only (?:respond|answer|listen)(?: to me)? (?:to|when i say) (?:your name|pilot)|(?:turn|switch) on (?:the |your )?wake word)|(?:respond|answer|listen) to everything(?: i say)?|(?:turn|switch) off (?:the |your )?wake word","wake")]


def about_pilot(key):
    m = re.fullmatch(r"(?:set |change |put )?your (?:volume|voice)(?: volume)? (?:to|at) (\d{1,3})(?: ?%| percent)?",key)
    if m:
        return "self",("volume",max(30,min(160,int(m[1]))))
    m = re.fullmatch(_SELF[0][0],key)
    if m:
        name = "speed" if m["way"] in ("faster","slower") else "volume"
        return "self",(name,"+" if m["way"] in ("faster","louder") else "-")
    m = re.fullmatch(_SELF[1][0],key)
    if m:
        return "switch",("subtitles","on" in (m["on"],m["on2"]) or m["show"]=="show")
    m = re.fullmatch(_SELF[2][0],key)
    if m:
        return "switch",("wake",bool(m["only"]))
    if re.fullmatch(r"(?:stop|no more|don't|quit)(?: (?:making|giving me|give me|with the|the))?(?: any)? ?suggest(?:ing|ions?)?(?: (?:things|stuff|anything|something))?(?: to me)?|turn off (?:the |your )?suggestions|(?:turn|switch) (?:the |your )?suggestions off",key):
        return "initiative",("off",)
    if re.fullmatch(r"(?:make |give me )?(?:fewer|less) suggestions|suggest (?:things )?less(?: often)?",key):
        return "initiative",("calm",)
    if re.fullmatch(r"(?:make |give me )?more suggestions|suggest (?:things )?more(?: often)?|turn on (?:the |your )?suggestions|(?:turn|switch) (?:the |your )?suggestions on|(?:be|act) (?:more )?(?:proactive|on your own)",key):
        return "initiative",("lively",)


def do_initiative(level):
    prefs.put("initiative",level)
    return {"off":"Okay, I'll only speak up for alarms, reminders and warnings.","calm":"Okay, I'll only suggest something now and then.","lively":"Great, I'll speak up when I have an idea."}[level]


# The cat and the games ------------------------------------------------------------------

GAMES = {"snake":"Snake","star catcher":"Star Catcher","catch the stars":"Star Catcher","pairs":"Pairs","memory":"Pairs","matching pairs":"Pairs",
         "tic tac toe":"Tic-tac-toe","tic-tac-toe":"Tic-tac-toe","noughts and crosses":"Tic-tac-toe","2048":"2048","twenty forty eight":"2048","20 48":"2048","bricks":"Bricks","breakout":"Bricks","brick breaker":"Bricks",
         "four in a row":"Four in a Row","connect four":"Four in a Row","connect 4":"Four in a Row","4 in a row":"Four in a Row","mines":"Mines","minesweeper":"Mines","mine sweeper":"Mines","echo":"Echo","simon":"Echo","simon says":"Echo",
         "chess":"Chess","solitaire":"Solitaire","klondike":"Solitaire","patience":"Solitaire","cards":"Solitaire"}


def fullness():
    """How well fed the cat is, from 0 to 100. A meal lasts half a day."""
    fed = prefs.get("petfed")
    return 60 if not fed else max(0,min(100,round(100-(time.time()-fed)/432)))


def fun(key):
    who = r"(?:(?:the |my |our |your )?(?:cat|kitty|kitten|pet)|"+re.escape(prefs.get("petname").lower())+")"
    for action, pattern in (
            ("hide",r"(?:hide|remove|turn off|send away|put away|dismiss) W(?: away)?|(?:send|put) W away|go away,? W"),
            ("show",r"(?:show|bring back|bring out|turn on|get|call|i want|give me|where's|where is)(?: me)? (?:W|a (?:cat|pet|kitty))(?: back| out)?|bring W (?:back|out)"),
            ("feed",r"feed W|give W (?:some |a )?(?:food|snack|treat|fish|dinner|breakfast)|W is hungry"),
            ("stroke",r"(?:pet|stroke|cuddle|scratch|hug|pat) W|give W a (?:hug|pat|cuddle|stroke)|good (?:cat|kitty|W)"),
            ("ball",r"(?:throw|roll)(?: W)? (?:a |the )?ball(?: (?:for|to) W)?|play (?:ball |fetch )?with W"),
            ("chase",r"(?:(?:make|let|tell) )?(?:W,? )?(?:to )?(?:chase|catch|hunt) (?:my |the )?(?:mouse|cursor|pointer)"),
            ("come",r"(?:come here|here),? W|W,? come here|(?:call|bring) W (?:here|over|to me)|(?:tell|make) W (?:to )?come(?: here)?"),
            ("nap",r"(?:tell |let |make |put )?W,? (?:to )?(?:sleep|nap|take a nap|go to sleep|have a nap|to bed)"),
            ("wake",r"wake(?: up)? W(?: up)?|W,? (?:wake up|sit|stop|stay)"),
            ("status",r"how(?:'s| is) W(?: doing| feeling)?|is W hungry|what(?:'s| is) W doing")):
        if re.fullmatch(pattern.replace("W",who),key):
            return "pet",(action,)
    m = re.fullmatch(r"(?:call|name|rename) (?:the |my |our |your )?(?:cat|kitty|kitten|pet) (?:to )?([\w' -]{1,20})|(?:the |my )?(?:cat|pet)'s name (?:is|should be) ([\w' -]{1,20})",key)
    if m and not re.fullmatch(r"(?:here|over|back|to me|please)",m[1] or m[2]):
        return "pet",("name",(m[1] or m[2]).title())
    m = re.fullmatch(r"(?:let's |can we |i want to |i wanna )?(?:play|open|start) (?:a (?:game|round) of |some |the )?("+"|".join(GAMES)+r")(?: game)?(?: (?:with me|with you|against you))?",key)
    if m:
        return "game",(GAMES[m[1]],)
    if re.fullmatch(r"(?:open|show|show me|start) (?:the |your |pilot's |pilot )(?:mini |little )?games?(?: window)?|(?:open |show me |play )?(?:the |some |a )?mini ?-?games?",key):
        return "game",("",)


def do_pet(action, name=""):
    called = prefs.get("petname")
    if action=="name":
        try:
            prefs.put("petname",name)
        except ValueError:
            return "Pick a name with letters, please."
        return f"Hello, {name}!"
    if action=="status":
        if not prefs.get("pet"):
            return f"{called} is out. Say, show the cat."
        full = fullness()
        return f"{called} is "+("full and happy." if full>65 else "fine, and wouldn't mind a snack." if full>25 else "hungry. Say, feed the cat.")
    if action=="hide":
        prefs.put("pet",False)
        return f"Bye for now, {called}."
    prefs.put("pet",True)
    if action!="show":
        SHOW.put(("pet",action))
    return {"show":f"Here's {called}.","feed":f"Yum. {called} says thanks.","stroke":"Purr.","ball":"Fetch!","chase":"Better keep that mouse moving.","come":f"Come on, {called}!","nap":f"Sleep well, {called}.","wake":f"Good morning, {called}."}[action]


def do_game(name):
    SHOW.put(("game",name))
    return f"{name} it is. Have fun!" if name else "Here are my games."


def do_self(name, value):
    low, high = prefs.LIMITS[name]
    if isinstance(value,str):
        value = max(low,min(high,prefs.get(name)+(10 if name=="speed" else 25)*(1 if value=="+" else -1)))
    prefs.put(name,value)
    return "Like this?" if low<value<high else "That's as far as it goes."


def do_switch(name, on):
    SWITCHES.put((name,on))
    if name=="wake":
        return "Okay, I'll only answer when you say Pilot." if on else "Okay, I'll answer everything I hear."
    return "Subtitles are on." if on else "Subtitles are off."


def request(text):
    """(name, details) for one of these requests, or None."""
    t = re.sub(r"^(?:(?:please|can you|could you|would you|tell me)\s+)+|,? please$","",text.replace("’","'").strip().rstrip(".!?"),flags=re.I).strip()
    key = " ".join(t.lower().split())
    found = phone.request(t,key) or smarthome.connected() and smarthome.request(t,key) or sight.request(t,key) or reading.request(t,key) or sticky.request(t,key) or timely.request(t,key) or errands.request(t,key) or agenda.request(t,key) or planner.request(t,key) or around.request(t,key) or leisure.request(t,key) or podcasts.request(key) or radio.request(key) or calm.request(t,key) or youtube.request(text) or website.request(t,key) or player.request(key) or talents.request(t,key) or about_pilot(key) or fun(key) or tracker.request(t,key) or tidy.request(t,key) or desk.request(t,key) or kitchen.request(t,key) or handy.request(t,key) or clever.request(t,key) or basics.request(t,key) or press.request(t,key) or smarthome.request(t,key)
    if found:
        return found
    m = re.fullmatch(r"(?:read|show|list|what are|check)(?: me)?(?: my| the| all my)? notes(?: (?:about|on) (.+))?|what did i (?:note|write down)(?: about (.+))?",key)
    if m:
        return "notes_read",(m[1] or m[2] or "",)
    if re.fullmatch(r"(?:delete|remove|erase) (?:my |the )?(?:last|latest|newest) note",key):
        return "notes_drop",()
    found = calculation(key)
    if found:
        return "sum",(found,)
    found = conversion(key)
    if found:
        return found
    m = re.fullmatch(r"(?:what's the |what is the |what )?time (?:is it |is it now |is it right now |right now |now )?in ([^\d]{2,50})",key)
    if m:
        return "time_in",(m[1],)
    name = r"(?:my |the |our )?((?!the\b|my\b|our\b|me\b|to-?do\b|to do\b|do\b|task\b|reminder\b|play\b|voice\b|this\b|that\b|a\b)[a-z]+(?: [a-z]+)?) list"
    m = re.fullmatch(r"(?:add|put) (.{1,200}) (?:to|on|onto) "+name,key)
    if m:
        return "list_add",(_list(m[2]),m[1])
    m = re.fullmatch(r"(?:remove|take|cross|delete) (.{1,80}?) (?:from|off|off of) "+name,key)
    if m:
        return "list_remove",(_list(m[2]),m[1])
    m = re.fullmatch(r"(?:is there|are there|did i (?:already )?(?:add|put)|have i (?:already )?(?:added|put)|do i (?:already )?have|have i got|is|are)(?: any| an?| the)? (?!there\b|any\b)(.{2,40}?)(?: already)? (?:on|to|in) "+name,key)
    if m and not re.search(r"\bto-? ?do list$",key) and m[1] not in ("anything","something","anything left","something left","stuff","things","much"):
        return "list_has",(_list(m[2]),m[1])
    m = re.fullmatch(r"how (?:many (?:things|items|entries)(?: (?:do i have|are|are there|are left|is|have i got))?|long is|much is)(?: still| left)*(?: (?:on|in))? "+name,key)
    if m:
        return "list_count",(_list(m[1]),)
    m = re.fullmatch(r"(?:(?:what(?:'s| is| was)|tell me|read(?: me)?) )?the (?:last|latest|newest) (?:thing|item|entry)(?: (?:i (?:added|put)))? (?:on|to|in) "+name,key)
    if m:
        return "list_last",(_list(m[1]),)
    if key in ("what lists do i have","show my lists","what are my lists"):
        return "list_names",()
    m = re.fullmatch(r"start a new list(?: (.{2,30}))?",key)
    if m:
        return "list_new",(_list(m[1]) if m[1] else "",)
    m = re.fullmatch(r"remove (.{1,80}) from my list",key)
    if m:
        return "list_remove",("",m[1])
    m = re.fullmatch(r"(?:what's on|what is on|read|read me|read out|show|show me|check|what's in) "+name,key)
    if m:
        return "list_read",(_list(m[1]),)
    m = re.fullmatch(r"(?:clear|empty|delete|erase|remove|get rid of) "+name,key)
    if m:
        return "list_clear",(_list(m[1]),)
    m = re.fullmatch(r"(start|stop|check|end|reset|restart) (?:the |a |my )?stop ?watch",key)
    if m:
        return "stopwatch",({"end":"stop","reset":"start","restart":"start"}.get(m[1],m[1]),)
    if re.fullmatch(r"how long has the stopwatch been (?:running|going|on)|how long is the stopwatch(?: at)?|set (?:a|the) stopwatch",key):
        return "stopwatch",("start" if key.startswith("set") else "check",)
    m = re.fullmatch(r"(?:pick|choose|draw)(?: me)? (?:a |one )?(?:random )?(?:name|one|person|winner) (?:from|out of|of|between|among)[: ]+(.{3,200})",key)
    if m and len(clever._names(m[1]))>1:
        return "luck",("choice",*clever._names(m[1]))
    if key in ("what's the stopwatch at","how long has it been","what does the stopwatch say"):
        return "stopwatch",("check",)
    m = re.fullmatch(r"help me focus(?: for (.+))?()()|(?:start |begin |let's )?(?:a |do a )?(?:focus(?: (?:mode|time|session|timer))?|pomodoro)(?: (?:for|of) (.+))?|(?:start |begin )?(?:a )?(.+?) (?:focus|pomodoro)(?: (?:session|timer|time))?",key)
    if m:
        length = next(filter(None,m.groups()),"")
        seconds = everyday.take_duration(length)[0] if length else 1500
        return ("focus",(min(480,max(1,round(seconds/60))),)) if seconds else None
    if re.fullmatch(r"(?:flip|toss) a coin|heads or tails",key):
        return "luck",("coin",)
    m = re.fullmatch(r"(?:roll|throw) (?:a |the )?(?:(\w+) )?(?:dice|die)",key)
    if m:
        return "luck",("dice",max(1,min(10,number(m[1] or "1") or 1)))
    m = re.fullmatch(r"(?:pick|give me|choose|say) (?:a |any )?(?:random )?number(?: (?:between|from) (\d{1,9}) (?:and|to) (\d{1,9}))?",key)
    if m:
        return "luck",("number",int(m[1] or 1),int(m[2] or 100))
    m = re.fullmatch(r"(?:pick|choose|decide)(?: for me)?(?: between)?[:, ]+(.{1,60}?) (?:or|and) (.{1,60})",key)
    if m and (" between " in key or " or " in key):
        return "luck",("choice",m[1],m[2])
    return wordplay.request(t,key)


def run(what):
    name, details = what
    return (globals().get("do_"+name) or next(getattr(part,"do_"+name) for part in PARTS if hasattr(part,"do_"+name)))(*details)