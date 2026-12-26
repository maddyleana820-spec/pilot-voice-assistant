"""Places, trips, food, films and shares on the right web page, favorite songs, and honest words about lamps.

Pages are only opened. Booking, ordering, paying and posting stay with the user.
"""
from contextlib import closing
from datetime import date
import logging
import os
import random
import re
import subprocess
from urllib.parse import quote

from organizer import number

FAVORITES = "favorite songs"


# Pages ---------------------------------------------------------------------------------

_PAGES = {
    "place":("https://www.google.com/maps/search/?api=1&query={}","Here's a map with {}."),
    "transit":("https://www.google.com/maps/dir/?api=1&travelmode=transit&destination={}","Here are the connections to {}. Tickets are up to you."),
    "stations":("https://www.google.com/maps/search/?api=1&query={}","Here are the stations near you."),
    "flights":("https://www.google.com/travel/flights?q=flights%20to%20{}","Here are flights to {}. Booking is up to you."),
    "any_flights":("https://www.google.com/travel/flights{}","Here's the flight search. Booking is up to you."),
    "taxi":("https://m.uber.com/{}","Here's Uber. Please check the ride and order it yourself."),
    "food":("https://www.google.com/maps/search/?api=1&query={}","Here's {}. Please order it yourself."),
    "films":("https://www.google.com/search?q=movie%20showtimes%20{}","Here's what's on in the cinema."),
    "events":("https://www.google.com/search?q=events%20{}","Here's what's going on."),
    "stock":("https://www.google.com/search?q={}%20stock%20price","Here are the {} shares."),
    "market":("https://www.google.com/finance/{}","Here's the stock market."),
    "tweet":("https://twitter.com/intent/tweet?text={}","It's written. Read it once more, then press Post yourself."),
    "trends":("https://trends.google.com/trending{}","Here's what people are looking for."),
}
_SOCIAL = {"facebook":"https://www.facebook.com/notifications","instagram":"https://www.instagram.com/","twitter":"https://x.com/notifications","x":"https://x.com/notifications",
           "reddit":"https://www.reddit.com/notifications","linkedin":"https://www.linkedin.com/notifications/","tiktok":"https://www.tiktok.com/","whatsapp":"https://web.whatsapp.com/","snapchat":"https://web.snapchat.com/","pinterest":"https://www.pinterest.com/"}


def _tidy(what):
    """Without the words around a name, such as "get to Boston today"."""
    return re.sub(r"(?: (?:right now|now|today|tonight|tomorrow|due|please|then|that .+|via .+|travell?ing .+))+$","",re.sub(r"^(?:go to|get to|any|the|some) ","",what.strip())).strip()


def do_web_page(kind, what=""):
    link, said = _PAGES[kind]
    os.startfile(link.format(quote(what)))
    return said.format(what.removesuffix(" near me"))


def do_social(site):
    os.startfile(_SOCIAL[site])
    return f"Here's {'X' if site in ('x','twitter') else site.capitalize()}."


_THINGS = {"light":"lamps","lamp":"lamps","bulb":"lamps","plug":"smart plugs","socket":"smart plugs","outlet":"smart plugs","wemo":"smart plugs","hue":"lamps","vacuum":"a vacuum cleaner","roomba":"a vacuum cleaner","hoover":"a vacuum cleaner",
           "coffee":"a coffee machine","heating":"the heating","heater":"the heating","thermostat":"the heating","air":"the air conditioning","ac":"the air conditioning","oven":"the kitchen","fan":"a fan","door":"your doors","garage":"your doors"}


def do_no_device(kind):
    extra = " I can change your screen's brightness, though." if _THINGS[kind]=="lamps" else " I can find a café near you, though." if kind=="coffee" else ""
    return f"I'm not connected to {_THINGS[kind]}, so I can't do that.{extra} If you use Home Assistant, you can connect it in my settings, under Smart home."


_ABOUT = {"name":"I'm Pilot, your assistant on this computer.",
          "maker":"I'm Pilot, a free open-source program that runs on your own computer. The language and voice models I use were made by others.",
          "rename":"My name stays Pilot, but I can sound different. Say, change your voice.",
          "call":"I can't make phone calls. I can open WhatsApp, where you can call. Say, open WhatsApp.",
          "emergency":"I can't make phone calls. Please call the emergency number on a phone right now, or ask someone near you to do it.",
          "draw":"I can't draw, but I can look for pictures. Say, show me pictures of cats."}
_ASKED = (("name",r"(?:what(?:'s| is| was)|tell me|say) your name(?: again)?|who are you|do you have a name"),
          ("maker",r"who (?:made|built|created|developed|programmed|designed|invented) you|who(?:'s| is) your (?:maker|creator|developer|boss|owner)"),
          ("rename",r"(?:change|set) your name(?: to .{1,20})?|(?:i(?:'ll| will| want to)|can i|let me) call you .{1,20}|your (?:new )?name is (?:now )?.{1,20}"),
          ("call",r"(?:(?:can you|could you|please) )?(?:call|phone|ring|dial) (?:my )?(?:mum|mom|mother|dad|father|sister|brother|wife|husband|boss|friend|grandma|grandpa|[\d +-]{3,16})(?: for me| please| now)?|make a (?:phone )?call"),
          ("emergency",r"(?:(?:can you|could you|please|quick|quickly) )?(?:call|phone|ring|dial|get)(?: me)? (?:the |an |a )?(?:police|ambulance|fire (?:brigade|department|service)|emergency(?: services)?|911|112|999|100|108)(?: please| now| for me| quickly)*|i need (?:an ambulance|the police)"),
          ("draw",r"(?:(?:can you|could you|please) )?(?:draw|paint|sketch)(?: me)? (?:a|an|some) [a-z ]{2,30}"))


def do_about(kind):
    return _ABOUT[kind]


# Favorite songs ------------------------------------------------------------------------

def _now_playing():
    import sound
    try:
        info = sound.media()
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        logging.warning("Song unavailable (%s)",type(error).__name__)
        return ""
    title, artist = (info.get("title") or "").strip()[:120], (info.get("artist") or "").strip()[:80]
    return title+(f" by {artist}" if title and artist and artist.casefold() not in title.casefold() else "")


def _favorites():
    import extras
    return [item for _,_,item in extras.items(FAVORITES)]


def do_favorite(action):
    """Keep what is playing now, list what was kept, or play one of them."""
    import extras
    if action=="add":
        song = _now_playing()
        if not song:
            return "I can't tell what's playing right now."
        if song.casefold() in {s.casefold() for s in _favorites()}:
            return f"{song} is already one of your favorites."
        with closing(extras._db()) as con, con:
            con.execute("INSERT INTO lists(name,item) VALUES (?,?)",(FAVORITES,song[:200]))
        return f"Good choice. I'll remember {song}."
    songs = _favorites()
    if not songs:
        return "You have no favorite songs yet. While one plays, say, I love this song."
    if action=="play":
        return extras.run(("play",(random.choice(songs),"youtube")))
    return f"You love {len(songs)} song{'s' if len(songs)!=1 else ''}: "+", ".join(songs[-8:])+(". Those are the newest." if len(songs)>8 else ".")


def do_next_song():
    import pyautogui
    pyautogui.press("nexttrack")
    return "Okay, next one."


# Dates ---------------------------------------------------------------------------------

_MONTHS = ("january","february","march","april","may","june","july","august","september","october","november","december")
_ORDINALS = {word:i for i,word in enumerate(("first","second","third","fourth","fifth","sixth","seventh","eighth","ninth","tenth","eleventh","twelfth","thirteenth","fourteenth","fifteenth","sixteenth","seventeenth","eighteenth","nineteenth","twentieth"),1)}


def _day(words):
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?",words)
    if m:
        return int(m[1])
    m = re.fullmatch(r"(twenty|thirty)[ -](\w+)",words)
    if m:
        return {"twenty":20,"thirty":30}[m[1]]+(_ORDINALS.get(m[2]) or number(m[2]) or 99)
    return 30 if words=="thirtieth" else _ORDINALS.get(words) or number(words)


def _year(words):
    if not words:
        return 0
    if re.fullmatch(r"\d{4}",words):
        return int(words)
    m = re.fullmatch(r"two thousand(?: (?:and )?(.+))?",words)
    if m:
        return 2000+(number(m[1]) if m[1] else 0)
    m = re.fullmatch(r"(eighteen|nineteen|twenty) (?:(?:oh|o) )?(.+)",words)
    return {"eighteen":1800,"nineteen":1900,"twenty":2000}[m[1]]+number(m[2]) if m and number(m[2]) else -1


def do_day_of_date(year, month, day):
    when = date(year,month,day)
    today = date.today()
    verb = "is" if when==today else "was" if when<today else "will be"
    return f"{_MONTHS[month-1].capitalize()} {day}, {year} {verb} a {when:%A}."


def _weekday(key):
    """"What day of the week was February 4th 1972": (year, month, day) or None."""
    months = "|".join(_MONTHS)
    when = r"(?:(?P<month>"+months+r") (?:the )?(?P<day>[\w-]+(?: (?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|one|two|three|four|five|six|seven|eight|nine))?)|(?:the )?(?P<day2>[\w-]+(?: (?!of\b)[a-z]+)?)(?: of)? (?P<month2>"+months+r"))(?:,? (?:in )?(?P<year>\d{4}|two thousand.*|(?:eighteen|nineteen|twenty) .+))?"
    m = re.fullmatch(r"(?:what|which) (?:day|weekday)(?: of the week)? (?:is|was|will|does|did)(?: it)?(?: on)? "+when+r"(?: (?:be|fall on|fall|on))?",key) or re.fullmatch(when+r" (?:is|was|comes|falls|will be)(?: on)? (?:what|which) (?:day|weekday)(?: of the week)?",key)
    if not m:
        return None
    month, day, year = _MONTHS.index(m["month"] or m["month2"])+1, _day(m["day"] or m["day2"]), _year(m["year"])
    try:
        found = date(year or date.today().year,month,day)
    except ValueError:
        return None
    if not year and found<date.today() and not re.search(r"\b(?:was|did)\b",key):
        found = date(found.year+1,month,min(day,28) if month==2 else day)
    return found.year, found.month, found.day


# Requests ------------------------------------------------------------------------------

_PLACES = (r"(?:restaurants?|caf[eé]s?|coffee (?:shops?|places?)|bars?|pubs?|shops?|stores?|shopping (?:malls?|cent(?:er|re)s?)|malls?|supermarkets?|markets?|pharmac(?:y|ies)|drugstores?|hotels?|hostels?|cinemas?|movie theat(?:er|re)s?|theat(?:er|re)s?|(?:animal )?parks?|zoos?|gyms?|atms?|"
           r"banks?|(?:gas|petrol|charging|train|bus|police) stations?|hospitals?|doctors?|dentists?|museums?|galler(?:y|ies)|baker(?:y|ies)|librar(?:y|ies)|beach(?:es)?|playgrounds?|swimming pools?|barbers?|hairdressers?|post offices?|bookstores?|places? to (?:eat|visit|drink|shop|stay)|food)")
_KIND = r"(?P<what>(?:(?!(?:my|your|the|that|this|and|or|of|to|for|in|at|about|where|with|me|a|an|some|any) )[a-z'-]+ ){0,3}?"+_PLACES+")"
_SEEK = r"(?:(?:can|could|would) you )?(?:please )?(?:find|recommend|suggest|show|look for|search for|get|give me|tell me(?: about)?|i'm looking for|i am looking for|i need|i want|where(?:'s| is| are)|where can i (?:find|get)|is there|are there|any|what's|what is|what are|which is|do you know|help me find|locate)"
_WHERE = r"(?P<where>near me|near ?by|near here|around here|around me|close by|close to me|in my area|in town|in the city|around the city)"
_CITY = r"(?:in|near|around|at|close to) (?P<city>(?!my\b|the\b|this\b|that\b|a\b|local\b|general|history|minecraft|space\b|.* (?:is|was|are|were|than|has|had)\b)[a-z][a-z .'-]{2,40})"
_FOOD = r"(?:pizzas?|sushi|burgers?|curry|noodles|tacos?|sandwich(?:es)?|chinese|indian|thai|italian|mexican|chicken|kebabs?|pasta|salads?|food|lunch|dinner|breakfast|takeaways?|take ?outs?|dessert|ice cream)"
_DEVICE = r"(?:(?:smart |living room |bedroom |kitchen |bathroom |hall |hallway |office |desk |ceiling |house |room |robot |my |all |upstairs |downstairs |philips |right side |left side )*)"


def _place(key):
    if re.search(r"\b(?:how (?:do|to|does)|recipe|game|song|movie about|video|build|draw|photo|picture)\b",key):
        return None
    m = re.fullmatch(r"(?:"+_SEEK+r" )?(?:me )?(?:(?:the|an?|some|any|good|nice) )*"+_KIND+r"(?: that (?:is|are) open)?(?: open)?(?: now| today| tonight| right now)? (?:"+_WHERE+"|"+_CITY+r")(?: please| that is open| open now| to (?:eat|visit|go to))?",key)
    if m:
        return m["what"]+(" near me" if m["where"] else " in "+m["city"].strip())
    m = re.fullmatch(r"(?:"+_SEEK+r") (?:me )?(?:(?:the|an?|some|any) )*(?:nearest |closest )?"+_KIND+"(?: please)?",key)
    if m and re.match(r"(?:.*\b(?:find|recommend|suggest|looking for|where|locate|nearest|closest)\b)",key) and not re.search(r"\b(?:my|your|app|store)\b",key):
        return m["what"]+" near me"
    if re.fullmatch(r"(?:i'm|i am) (?:starving|hungry)(?:,? (?:what's good to eat|where can i eat|find me something to eat))|where (?:can|should) (?:i|we) (?:eat|go (?:out )?(?:to eat|for dinner|for lunch))(?: tonight| today| around here| near here)?",key):
        return "restaurants near me"
    return None


def _trip(key):
    place = r"(?P<to>(?!me\b|my\b|the (?:list|calendar)\b)[a-z][a-z .'-]{2,40}?)"
    away = r"(?: (?:on|for|at|by|leaving|departing|today|tonight|tomorrow|next|this|around|please|from) ?.*)?"
    if re.fullmatch(r"(?:(?:can|could) you )?(?:please )?(?:call|order|book|get|find|i need|i want|need|i would like|i'd like)(?: me| us)? (?:an? |some )?(?:taxi|cab|uber|lyft|ola)(?: ride| cab)?(?: (?:for|to|from|now|please|right now|at|home) ?.*)?|(?:taxi|uber)(?: now| please)",key):
        return "web_page",("taxi",)
    m = re.fullmatch(r".*\b(?:flights?|(?:plane|flight|airplane|air) tickets?)\b(?:.*? to "+place+")?"+away,key)
    if m and re.match(r"(?:(?:can|could) you )?(?:please )?(?:book|find|get|show|search|look|i need|i want|buy|check|are there|is there|when|what|how much|cheap|flights?|any)\b",key) and not re.search(r"\b(?:number|status|alarm|rid|delayed|simulator|mode|remind|calendar|my flight)\b",key):
        return "web_page",("flights",_tidy(m["to"])) if m["to"] else ("any_flights",)
    m = re.fullmatch(r".*\b(?:trains?|bus(?:es)?|metro|subway|tram|ferry)\b(?: (?:tickets?|times?|schedules?|connections?|ride))?(?:.*? to "+place+")?"+away,key)
    if m and re.match(r"(?:(?:can|could|will) you )?(?:please )?(?:book|find|get|show|search|look|i need|i want|buy|check|are there|is there|when|what time|what's the next|which|how (?:long|do i get)|next|last|give me|tell me|trains?|bus)\b",key) and re.search(r"\b(?:tickets?|times?|schedules?|when|next|last|leaves?|arrives?|go(?:es)?|get to|is there|are there|find|book)\b",key) and not re.search(r"\b(?:remind|calendar|train (?:my|your|the|a)|invented|history|model|game|simulator|song|movie)\b",key):
        return "web_page",("transit",_tidy(m["to"])) if m["to"] else ("stations","train station near me")
    return None


def request(t, key):
    """(name, details) for one of these requests, or None."""
    for kind, pattern in sorted(_ASKED,key=lambda one:one[0]!="emergency"):  # A number such as 112 is never just a call.
        if re.fullmatch(pattern,key):
            return "about",(kind,)
    m = re.fullmatch(r"(?:(?:can|could|would) you )?(?:please )?(?:(?:turn|switch) (?:on|off|up|down)|turn|switch|dim|brighten|change|set|make|start|stop|activate|deactivate|lower|raise|increase|reduce|put on|put off|run|close|open|lock|unlock|make sure) (?:the )?"+_DEVICE+r"(?P<thing>lights?|lamps?|bulbs?|plug|socket|outlet|wemo|hue|vacuum|roomba|hoover|coffee (?:machine|maker)|heating|heater|thermostat|air ?con(?:ditioning|ditioner)?|ac|oven|ceiling fan|garage door|front door)(?: (?:cleaner|socket|plug|lights?|lamps?))?(?: (?:on|off|up|down|(?:to|in|by|at|for|a|are|is|brighter|darker|dimmer|blue|red|green|pink|orange|purple|white|yellow|warm|warmer|cooler|please|now|cleaning|the|less|more)\b.*))?",key)
    if m and not re.search(r"\b(?:screen|keyboard|night light|light mode|dark mode|traffic|flash ?light|back ?light|light theme|story|spotlight)\b",key):
        return "no_device",(next((k for word in m["thing"].split() for k in _THINGS if word.startswith(k)),"light"),)
    if re.fullmatch(r"(?:(?:can|could) you )?(?:please )?(?:make|brew|get|fix|bring)(?: me)? (?:an? |some |my )?(?:cup of |strong |hot )*(?:coffee|espresso|cappuccino|latte)(?: please| now)?|i (?:want|need)(?: some| a)?(?: cup of)? coffee(?: now| please)?|(?:turn|switch) on the coffee",key):
        return "no_device",("coffee",)
    if re.fullmatch(r"(?:i (?:really )?(?:love|like|enjoy) this (?:song|track|one|tune)|(?:save|keep|remember|like|favou?rite|heart|add) (?:this|the|the current) (?:song|track|tune)(?: (?:to|in|as)(?: my| a)? favou?rites?(?: songs)?)?|(?:make|mark) (?:this|this song) (?:as )?(?:a |my )?favou?rite(?: song)?|this (?:song|one) is (?:great|awesome|amazing|my (?:new )?favou?rite))(?: a lot| so much| very much)?",key):
        return "favorite",("add",)
    if re.fullmatch(r"(?:what are|what're|list|show|show me|read|tell me) (?:my )?(?:favou?rite songs|liked songs|saved songs)|(?:which|what) songs (?:do i (?:love|like)|did i (?:like|save))",key):
        return "favorite",("list",)
    if re.fullmatch(r"play (?:one of |some of |a song from |something from )?(?:my )?(?:favou?rite(?: songs?| music)|favou?rites|liked songs|a song i (?:like|love)|something i (?:like|love))",key):
        return "favorite",("play",)
    if re.fullmatch(r"i (?:don't|do not|really don't) like this (?:song|track|one|music)|i hate this (?:song|track|music)|this (?:song|music) is (?:bad|awful|terrible|boring)|(?:don't|do not) play this (?:song )?(?:again|anymore)",key):
        return "next_song",()
    found = None if re.search(r"\d",key) else _weekday(key)  # Dates with digits are known to wordplay.py.
    if found:
        return "day_of_date",found
    m = re.fullmatch(r"(?:what's|what is|show(?: me)?|tell me|check|give me|how much is)?(?: ?the)? ?(?:current |latest |opening )?(?:stock|share)s? prices? (?:of|for) (?P<a>.{2,40})|(?:(?:what's|what is|show me|tell me|check|give me) (?:the )?)?(?:current )?(?:price of )?(?P<b>(?!the\b|my\b|a\b|what|show|tell|check|give|price)[\w&. ]{2,30}?)(?:'s)? (?:stocks?|shares?)(?: price)?(?: (?:today|now|right now))?|how(?:'s| is| are)(?: the)? (?P<c>[\w&. ]{2,30}?)(?:'s)? (?:stocks?|shares?)(?: price)?(?: doing)?(?: today| now)?",key)
    if m and not re.search(r"\b(?:photo|in stock|trends?|news|screen|market|buy|sell|chicken|how do|cooking|what are|broth)\b",key):
        return "web_page",("stock",_tidy(m["a"] or m["b"] or m["c"]))
    if re.fullmatch(r"(?:how(?:'s| is| are)|what's|show me|check)(?: the)? (?:stock ?markets?|stocks|dow(?: jones)?|nasdaq|s and p(?: 500)?)(?: (?:doing|up|down|like|today|now))*|is the (?:dow|market|stock market|nasdaq) (?:up|down)(?: or (?:up|down))?(?: today)?",key):
        return "web_page",("market",)
    if re.fullmatch(r"(?:(?:what|which) (?:movies|films) (?:are|is) (?:playing|showing|on|out|running)|(?:show me |what are the |give me )?(?:the )?(?:movie|film|cinema) (?:times|show ?times|listings)|what's (?:on|playing|showing) (?:at|in) the (?:cinema|cinemas|movies|movie theater|theaters?))(?: (?:tonight|today|now|right now|tomorrow|this weekend|near me|nearby|near by|in (?:the )?(?:cinemas?|theaters?)|in [a-z ]{3,30}))*",key):
        return "web_page",("films",re.search(r"\bin (?!the\b|cinema|theater)([a-z ]{3,30})$",key)[1] if re.search(r"\bin (?!the\b|cinema|theater)([a-z ]{3,30})$",key) else "near me")
    m = re.fullmatch(r"(?:"+_SEEK+r" )?(?:me )?(?:(?:the|an?|some|any|there|there any|happening|cultural|local|music|live|fun|free|cool|interesting) )*(?:events?|concerts?|festivals?|activities|things to do|fun|shows?)(?: (?:happening|going on|on|to go to))?(?: (?:today|tonight|tomorrow|this week|this weekend))?(?: (?:"+_WHERE+"|"+_CITY+r"))(?: (?:today|tonight|tomorrow|this week|this weekend))?",key)
    if m or re.fullmatch(r"(?:get |find |show me )?local events|what's (?:happening|going on) (?:near me|nearby|around here|in town|around town)(?: (?:today|tonight|tomorrow|this weekend))?",key):
        return "web_page",("events",f"in {m['city'].strip()}" if m and m["city"] else "near me")
    found = _trip(key)
    if found:
        return found
    m = re.fullmatch(r"(?:(?:can|could) you )?(?:please )?(?:order|get|start|place|i want to order|i'd like to order|i would like to order|i want|i'd like|i would like)(?: me| us)? (?:an? |some |a large |the )?(?:order for )?(?P<food>(?:[a-z]+ ){0,2}?"+_FOOD+r")(?: order)?(?P<rest> (?:to go|delivered|delivery|from|for|to eat|please|with|tonight|now)\b.*)?",key)
    if m and (re.search(r"\border\b|deliver|to go\b|take ?(?:away|out)",key)):
        source = re.search(r"\bfrom ([a-z][a-z' ]{2,30})$",m["rest"] or "")
        return "web_page",("food",(_tidy(source[1]) if source else re.sub(r"^(?:large|small|some) ","",m["food"])+" delivery")+" near me")
    m = re.fullmatch(r"(?:is there |are there |find |show me |any )?(?:an? |some )?(?P<food>[a-z]+ )?(?:takeaways?|take ?outs?|delivery|food delivery)(?: (?:from (?P<from>[a-z' ]{3,30})|near me|nearby|around here|places?))?|does (?P<who>[a-z' ]{3,30}?) (?:deliver|do (?:takeaway|take ?out|delivery)|have (?:takeaway|take ?out))",key)
    if m and not re.search(r"\b(?:this|that|special|baby|parcel|package|my)\b",key):
        return "web_page",("food",((m["from"] or m["who"] or (m["food"] or "food ").replace("any ","food ")+"delivery").strip())+" near me")
    m = re.fullmatch(r"(?:(?:check|open|show me|show|read|look at|any|do i have(?: any)?|what's new on|what's happening on|are there any|how many) )?(?:my |the |new |notifications (?:on |from |do i have on )|messages (?:on |from ))*("+"|".join(_SOCIAL)+r")(?: (?:notifications?|messages?|account|feed|page|updates))+|what's (?:new|happening|going on) (?:on|in) (?:my )?("+"|".join(_SOCIAL)+r")|(?:any|check|how many|do i have(?: any)?)(?: new| my)* (?:notifications|messages) (?:on|from|do i have on) ("+"|".join(_SOCIAL)+")",key)
    if m:
        return "social",(next(filter(None,m.groups())),)
    if re.fullmatch(r"(?:what's|what is|show me what's|tell me what's) trending(?: (?:today|now|right now|on (?:twitter|x|google|the internet)))*|(?:show me )?(?:the )?(?:latest |current )?trends",key):
        return "web_page",("trends",)
    m = re.fullmatch(r"(?:tweet(?: (?:that|saying))?|(?:post|write|send) (?:a tweet|on (?:twitter|x))(?: (?:that|saying))?)[:,]? (.{3,260})|(?:post|tweet) (.{3,260}) (?:on|to) (?:my )?(?:twitter|x)",t,re.I)
    # "Tweet a complaint to someone" has no text yet, so the language model asks or writes it.
    if m and (re.match(r"(?:tweet|(?:post|write|send) (?:a tweet|on (?:twitter|x))) (?:that|saying)\b|tweet:",t,re.I) or re.match(r"(?:@\w{2,}|i|i'm|i am|my|we|just|so|it's|happy|good|what a|today)\b",m[1] or m[2],re.I)):
        return "web_page",("tweet",(m[1] or m[2]).strip())
    where = _place(key)
    return ("web_page",("place",where)) if where else None

