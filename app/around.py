"""Small jobs around Windows and the web: the volume of one app, keys pressed several times, directions and prices."""
from datetime import date
import json
import os
import random
import re
import subprocess
import sys
import time
from urllib.parse import quote

import everyday
import windows
from organizer import number

ONLINE = {"price","sky"}
COINS = {"bitcoin":"BTC","ethereum":"ETH","ether":"ETH","dogecoin":"DOGE","solana":"SOL","litecoin":"LTC","cardano":"ADA","ripple":"XRP"}
MONEY = {"dollars":"USD","euros":"EUR","pounds":"GBP","rupees":"INR"}
LOUD = {*windows._PROGRAMS,"spotify","discord","steam","vlc","zoom","teams","youtube","brave","opera","itunes","roblox","minecraft","obs"}
_TIMES = {"once":1,"twice":2,"thrice":3}


# One app's volume ----------------------------------------------------------------------

def _voices(name):
    """The volume controls of the apps whose program fits this name."""
    import comtypes
    try:
        comtypes.CoInitializeEx(0)
    except OSError:
        pass  # This thread is set up already.
    from pycaw.pycaw import AudioUtilities
    program = windows._PROGRAMS.get(name,name).replace(" ","")
    return [one.SimpleAudioVolume for one in AudioUtilities.GetAllSessions() if one.Process and program in one.Process.name().lower().replace(" ","")]


def do_app_volume(name, change):
    """"off", "on", "up", "down" or a percentage."""
    title = windows.label(name)
    try:
        found = _voices(name)
        if not found:
            return f"{title} isn't making any sound right now."
        for one in found:
            if change in ("off","on"):
                one.SetMute(change=="off",None)
                continue
            now = one.GetMasterVolume()
            level = max(0,min(1,now+.2 if change=="up" else now-.2 if change=="down" else change/100))
            one.SetMasterVolume(level,None)
    except Exception:  # Windows reports this in several ways.
        return f"Windows didn't let me change the volume of {title}."
    return {"off":f"{title} is muted.","on":f"{title} has its sound back."}.get(change) or f"{title} is at {level*100:.0f} percent."


# Windows -------------------------------------------------------------------------------

def do_close_all(keep="", sure=False):
    """Ask every window to close, after a yes in dialogue.py. Apps with unsaved work ask themselves."""
    if not sure:
        return "I ask before I close everything, so please tell me directly: close all windows."
    listing = windows.windows()
    kept = {x[0] for x in windows.match(keep,listing)[0]} if keep else set()
    if keep and not kept:
        return f"{windows.label(keep)} isn't open, so I left everything as it is."
    names = list(dict.fromkeys(x[1] for x in listing if x[0] not in kept and x[1] not in {y[1] for y in listing if y[0] in kept}))
    if not names:
        return "There's nothing to close."
    for name in names:
        windows.close(name,[x for x in listing if x[1]==name])
    left = {x[1] for x in windows.windows()} & set(names)
    return f"Closed {len(names)-len(left)} app{'s' if len(names)-len(left)!=1 else ''}."+(f" {', '.join(windows.label(n) for n in sorted(left))} may be waiting for you to save something." if left else "")


def do_other_screen():
    import pyautogui
    pyautogui.hotkey("win","shift","right")
    return "Moved it over."


def do_windows_version():
    build = sys.getwindowsversion().build
    return f"You have Windows {11 if build>=22000 else 10}, build {build}."


def do_control_panel():
    subprocess.Popen([os.path.join(os.environ["SystemRoot"],"System32","control.exe")])
    return "Here's the control panel."


def do_new_office(kind):
    program, name = {"word":("winword","Word"),"excel":("excel","Excel"),"powerpoint":("powerpnt","PowerPoint")}[kind]
    try:
        os.startfile(program,arguments="/n" if kind=="word" else "")
    except OSError:
        return f"I couldn't find {name} on this computer."
    return f"Opening {name}."


# Keys and wheels, several times --------------------------------------------------------

def do_press_times(key, times):
    import pyautogui
    pyautogui.press(key,presses=times,interval=.08)
    return "Done."


def do_scroll_times(direction, times):
    import pyautogui
    for _ in range(times):
        pyautogui.scroll(500 if direction=="up" else -500)
        time.sleep(.12)
    return "Done."


def do_coins(times):
    heads = sum(random.random()<.5 for _ in range(times))
    return f"{heads} heads and {times-heads} tails."


# Places and prices ---------------------------------------------------------------------

def do_traffic():
    os.startfile("https://www.google.com/maps/@?api=1&map_action=map&layer=traffic")
    return "Here's the traffic on a map."


def do_map(what, way=False):
    os.startfile("https://www.google.com/maps/"+("dir/?api=1&destination=" if way else "search/?api=1&query=")+quote(what))
    return f"Here's the way to {what}." if way else f"Here's a map with {what}."


def do_price(coin, money):
    import outside
    with outside.urlopen(f"https://api.coinbase.com/v2/prices/{COINS[coin]}-{MONEY[money]}/spot",timeout=10) as page:
        amount = float(json.loads(page.read(20_000))["data"]["amount"])
    return f"One {coin} is {amount:,.0f} {money}." if amount>=100 else f"One {coin} is {amount:,.2f} {money}."


def do_sky(what, city=""):
    """Wind, sunshine strength, or the weather for several days, at the user's own place or in another city."""
    home = everyday._config()
    if not city and "lat" not in home:
        return "Which city should I use? Say, set my city to, and then its name."
    try:
        place = everyday.find_city(city) if city else home
        if not place:
            return f"I couldn't find {city[:60]}."
        units = home.get("units") or ("fahrenheit" if (home if "lat" in home else place).get("us") else "celsius")
        data = everyday._fetch("api","forecast",latitude=place["lat"],longitude=place["lon"],timezone="auto",forecast_days=8,temperature_unit=units,wind_speed_unit="mph" if units=="fahrenheit" else "kmh",
                               current="wind_speed_10m,wind_gusts_10m",daily="weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,uv_index_max")
        daily, now = data["daily"], data["current"]
        if what=="wind":
            unit = "miles" if units=="fahrenheit" else "kilometers"
            speed, gust = round(now["wind_speed_10m"]), round(now["wind_gusts_10m"])
            strong = gust*(1.6 if unit=="miles" else 1)
            return f"{'Calm' if strong<15 else 'A bit windy' if strong<40 else 'Windy' if strong<65 else 'Very windy, so be careful outside'}. {speed} {unit} an hour now, with gusts up to {gust}."
        if what=="uv":
            top = round(daily["uv_index_max"][0])
            return f"The UV index goes up to {top} today. "+("No protection needed." if top<3 else "Sunscreen is a good idea." if top<8 else "That's strong. Use sunscreen and stay in the shade around noon.")
        said = []
        for i,day in enumerate(daily["time"]):
            name = date.fromisoformat(day).strftime("%A")
            if what=="week" and 0<i or what=="weekend" and name in ("Saturday","Sunday") and len(said)<2:
                chance = daily["precipitation_probability_max"][i]
                said.append(f"{name}, {everyday.CODES.get(daily['weather_code'][i],'changeable')}, {round(daily['temperature_2m_max'][i])} degrees"+(f", {chance} percent chance of rain" if (chance or 0)>=20 else ""))
        return (f"In {place['city']}: " if city else "")+". ".join(said)+"."
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        return "I couldn't get the forecast. Check your internet connection."


# Requests ------------------------------------------------------------------------------

_KEYS = {"enter":"enter","return":"enter","tab":"tab","escape":"esc","backspace":"backspace","delete":"delete","space":"space","up":"up","down":"down","left":"left","right":"right","page down":"pagedown","page up":"pageup"}
_NOT_APPS = re.compile(r"\b(?:system|desktop|output|audio|noise|whole|speaker|for|it|that|this|all|everything|sound|volume|speakers?|music|mic|microphone|me|yourself|myself|computer|pc|laptop|lights?|heat|heating|tv|video|notifications?|alarms?|timers?|you|brightness|page|screen|call)\b")


def _times(words):
    return _TIMES.get(words) or number(words.removesuffix(" times"))


_DAYS = r"(?:for |on |over |at |during )?(?:the |this |next |coming )*(week(?:end)?|(?:next |coming )?(?:few|seven|five|7|5) days|coming days)"


def _outlook(key):
    """The weather in another city for several days: (which days, city) or None."""
    found = re.search(r"(?:^| )"+_DAYS+r"\b",key)
    if not found:
        return None
    rest = (key[:found.start()]+key[found.end():]).strip(" ,")
    if re.search(r" (?:is|was|were|are|like|than|because|so|very)\b",rest):
        return None  # Something is told about the weather.
    m = re.fullmatch(r"(?:(?:tell me|show me|give me|check|what's|what is|what will|how's|how is|how will|will|is) )?(?:the )?(?:weather|forecast|it)(?: forecast| report)?(?: going to)?(?: be| rain| snow| look)?(?: like| nice| sunny)? (?:in|for|at) (?!the |an? |my |me\b)([^\d]{2,60})",rest)
    return ("weekend" if found[1]=="weekend" else "week",m[1]) if m else None


def request(t, key):
    """(name, details) for one of these requests, or None."""
    if re.fullmatch(r"(?:how (?:windy|strong) is (?:it|the wind)|is it windy|how much wind is there|what's the wind(?: speed)?(?: like)?)(?: outside| today| right now| now)*",key):
        return "sky",("wind",)
    if re.fullmatch(r"(?:what's the |how high is the )?uv(?: index| level)?(?: today)?|do i need sunscreen(?: today)?|how strong is the sun(?: today)?",key):
        return "sky",("uv",)
    m = re.fullmatch(r"(?:(?:what's|what will|how's|how will|will|is) (?:the )?(?:weather|forecast|it)(?: be| rain| snow| look| going to be| going to rain)?(?: like| nice)?|(?:the )?(?:weather|forecast)) (?:for |on |over |at )?(?:the |this |next )?(week(?:end)?|next few days|coming days)",key)
    if m:
        return "sky",("weekend" if m[1]=="weekend" else "week",)
    if re.fullmatch(r"(?:how(?:'s| is)|what's|show(?: me)?|check|is there (?:any |a lot of |much )?)(?: the)?(?: live| current)? ?traffic(?: like| looking| report| map)?(?: (?:today|now|right now|outside|near me|around here|this morning|tonight))?|how bad is (?:the )?traffic(?: today| right now| now)?|traffic(?: report| map)?",key):
        return "traffic",()
    there = _outlook(key)
    if there:
        return "sky",there
    app = r"(?:the |my )?(?P<app>[a-z][\w ]{1,24}?)"
    m = re.fullmatch(r"(?P<how>mute|unmute|silence) "+app+r"(?: (?:only|app))?",key)
    if m and not _NOT_APPS.search(m["app"]):
        return "app_volume",(m["app"],"on" if m["how"]=="unmute" else "off")
    m = re.fullmatch(r"(?:set|put|turn) "+app+r"(?:'s)?(?: volume)? to (?P<level>\d{1,3})(?: ?%| percent)?",key) or re.fullmatch(r"(?:set|put) the volume (?:of|for|in) "+app+r" to (?P<level>\d{1,3})(?: ?%| percent)?",key)
    if m and not _NOT_APPS.search(m["app"]) and int(m["level"])<=100 and ("volume" in key or m["app"] in LOUD):
        return "app_volume",(m["app"],int(m["level"]))
    m = re.fullmatch(r"turn (?P<how>up|down) "+app+r"(?P<only> only)?",key) or re.fullmatch(r"turn "+app+r" (?P<how>up|down)(?P<only> only)?",key) or re.fullmatch(r"make "+app+r" (?P<how>louder|quieter)(?P<only> only)?",key)
    if m and not _NOT_APPS.search(m["app"]) and (m["only"] or m["app"] in LOUD):
        return "app_volume",(m["app"],{"louder":"up","quieter":"down"}.get(m["how"],m["how"]))
    m = re.fullmatch(r"(?:close|quit|exit) (?:all|everything|all (?:the |my )?(?:open )?(?:windows|apps|programs)|all of them)(?: (?:except|but)(?: for)? (?:the |my )?(.{2,30}))?",key)
    if m:
        return "close_all",(m[1] or "",)
    if re.fullmatch(r"(?:move|put|send|throw) (?:this|it|the window|this window|that)(?: over)? (?:to|on|onto) (?:the |my )?(?:other|second|next|external) (?:screen|monitor|display)",key):
        return "other_screen",()
    if re.fullmatch(r"(?:what|which) (?:version of windows|windows(?: version)?)(?: (?:do i have|is this|am i (?:on|using|running)))?|what's my windows version",key):
        return "windows_version",()
    if re.fullmatch(r"(?:open|show)(?: me)? (?:the )?control panel",key):
        return "control_panel",()
    m = re.fullmatch(r"(?:create|make|start|open)(?: me)? (?:an? )?(?:new |blank |empty )+(word|excel|powerpoint|spreadsheet|presentation)(?: (?:document|doc|file|sheet|spreadsheet|presentation|workbook))?",key)
    if m:
        return "new_office",({"spreadsheet":"excel","presentation":"powerpoint"}.get(m[1],m[1]),)
    m = re.fullmatch(r"(?:press|hit|push) (?:the )?("+"|".join(_KEYS)+r")(?: key| button)? (twice|thrice|\w+ times)",key)
    if m and 0<_times(m[2])<=50:
        return "press_times",(_KEYS[m[1]],_times(m[2]))
    m = re.fullmatch(r"scroll (up|down) (twice|thrice|\w+ times)",key)
    if m and 0<_times(m[2])<=30:
        return "scroll_times",(m[1],_times(m[2]))
    m = re.fullmatch(r"(?:flip|toss) (?:a coin (twice|thrice|\w+ times)|(\w+) coins)",key)
    if m and 0<_times(m[1] or m[2])<=1000:
        return "coins",(_times(m[1] or m[2]),)
    m = re.fullmatch(r"(?:(?:get|give|show)(?: me)? )?(?:the )?directions (?:to|for) (.{2,80})|how do i (?:get|drive|walk) to (.{2,80})|(?:show me the way|navigate|take me) to (.{2,80})",key)
    if m and not re.search(r"\b(?:level|settings?|top|bottom|page|website|sleep|bed|know)\b",m[1] or m[2] or m[3]):
        return "map",(m[1] or m[2] or m[3],True)
    m = re.fullmatch(r"(?:find|show|search for|look for|where is|where's|where are|are there)(?: me)?(?: an?| the| some| any)?(?: nearest| closest)? (.{2,60}?) (?:near me|nearby|near here|around here|close by|in my area)|(?:find|show|where is|where's)(?: me)? (?:the )?(?:nearest|closest) (.{2,60})|(?:show|find)(?: me)? (.{2,60}) on (?:the |a )?map",key)
    if m:
        return "map",(m[3] or (m[1] or m[2])+" near me",)
    m = re.fullmatch(r"(?:what's|what is|how much is|tell me|check)?(?: ?(?:the|one|a))? ?(?:current )?(?:price of (?:a |one )?)?("+"|".join(COINS)+r")(?: price| worth| cost| at)?(?: (?:right )?now| today)?(?: in ("+"|".join(MONEY)+r"))?",key)
    if m and re.search(r"price|worth|cost|how much| at\b",key):
        return "price",(m[1],m[2] or "dollars")