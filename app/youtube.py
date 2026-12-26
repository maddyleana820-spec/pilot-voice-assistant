"""YouTube by voice: search, play the best match straight away, pick another result and control the video."""
import json
import logging
import os
import re
import subprocess
import threading
import time
import zlib
from urllib.parse import urlencode
from urllib.request import Request

import sound
import windows
from outside import urlopen

BROWSERS = ("chrome","msedge","firefox","brave","opera")
MARK = '"videoRenderer":'
RECENT = 1800
ORDER = {"first":0,"1st":0,"top":0,"one":0,"1":0,"second":1,"2nd":1,"two":1,"2":1,"third":2,"3rd":2,"three":2,"3":2,"fourth":3,"4th":3,"four":3,"4":3,"fifth":4,"5th":4,"five":4,"5":4}
KEYS = {"full":("f",),"captions":("c",),"restart":("0",)}
_found, _place, _when = [], 0, 0.  # The latest results, which one is playing, and since when.
_mine = _address = ""  # The title and address of the page that was opened here last.


class Quiet(str):
    """An answer that is only shown, because the video itself is what should be heard."""


def allowed():
    """Whether looking things up is on. Without it only the page is opened. The assistant replaces this."""
    return True


def sounding():
    """Whether something is playing already. The assistant replaces this too."""
    return False


def opened():
    """YouTube was just opened, so "search for cats" now means there."""
    global _found, _when, _mine, _address
    _found, _when, _mine, _address = [], time.monotonic(), "YouTube", ""


def recent():
    return bool(_when) and time.monotonic()-_when<RECENT


def request(text):
    """("tube", (what, detail)) for something to do on YouTube, or None."""
    t = re.sub(r"^(?:(?:please|can you|could you|i want to|i'd like to|let's|now)\s+)+|,? please$","",text.strip().rstrip(".!?"),flags=re.I)
    t = " ".join(re.sub(r"\b(?:yt|you tube)\b","youtube",t,flags=re.I).split())
    key = t.lower()
    t = re.sub(r"^(?:open|go to|launch|start) (?:up )?youtube(?:,? and then|,? and|,? then|,| to)? (?=(?:search|look|find|play|watch|put on|show)\b)","youtube: ",t,flags=re.I)
    there = t.startswith("youtube: ")
    t = t.removeprefix("youtube: ")
    if windows.ALSO.search(t.lower()):  # Several requests. They are split first.
        return None
    if there or recent():
        m = re.fullmatch(r"(?:search|look|find)(?: (?:for|up))? (?!(?:for|up)$|(?:on |in )?youtube\b)(.{2,100}?)(?: on youtube)?",t,re.I)
        if m and (there or re.match(r"search\b",t,re.I)) and not re.search(r"\b(?:web|internet|online|google|bing|files?|computer|mail|email|notes)\b",m[1],re.I):
            return "tube",("search",m[1])
    m = re.fullmatch(r"(?:play|watch|put on) (?:me )?(.{2,100})",t,re.I) if there else None
    if m:
        return "tube",("play",m[1])
    m = (re.fullmatch(r"(?:search|look|check)(?: on| in)? youtube (?:for )?(.{2,100})",t,re.I) or
         re.fullmatch(r"(?:search|look|find)(?: (?:for|up))? (.{2,100}?) (?:on|in) youtube",t,re.I) or re.fullmatch(r"youtube (?:search )?(?:for )?(.{2,100})",t,re.I) or
         re.fullmatch(r"(?:show me|find(?: me)?|search for|look for)(?: some| a| any)? ((?:.{2,80} )?videos?(?: (?:about|of|on|with|for) .{2,80})?)(?: on youtube)?",t,re.I))
    if m and m[1].lower() not in ("video","videos","my videos","settings","app"):
        return "tube",("search",m[1])
    m = re.fullmatch(r"(?:watch|play me|play|put on|open) (.{2,100}?) (?:on|in|from) youtube",t,re.I)
    if m:
        return "tube",("play",m[1])
    m = re.fullmatch(r"(?:play|open|watch|start|click)(?: on)? (?:the )?(?:(first|second|third|fourth|fifth|top|1st|2nd|3rd|4th|5th)(?: (?:one|video|result|song))?|(?:video|number|result)(?: number)? (one|two|three|four|five|[1-5]))",key)
    if m and recent():
        return "tube",("pick",ORDER[m[1] or m[2]])
    if recent() and re.fullmatch(r"(?:(?:play|show|go to|skip to) )?(?:the )?next (?:video|one|result)|(?:play )?(?:another|a different) (?:one|video)|skip(?: (?:this|it|this video|to the next one))?|not (?:this|that) (?:one|video)|(?:that's |this is )?(?:the )?wrong (?:one|video)",key):
        return "tube",("next","")
    if recent() and re.fullmatch(r"(?:(?:play|show|go to) )?(?:the )?(?:previous|last) (?:video|one)|go back to the (?:last|previous|other) (?:one|video)",key):
        return "tube",("previous","")
    m = re.fullmatch(r"(?:watch) (?!(?:out|this|that|it|me|over|for|your|my|tv|the time)\b)(.{2,100})",t,re.I)
    if m:
        return "tube",("play",m[1])
    if re.fullmatch(r"(?:(?:go|make it|turn on|exit|leave|close|turn off) )?(?:the )?full ?screen(?: mode)?|make (?:it|the video|this) (?:full ?screen|bigger)|make the video smaller",key) and (recent() or window()):
        return "tube",("key","full")
    if re.fullmatch(r"(?:restart|replay|start over) (?:the |this )?video|start (?:the |this )?video (?:over|again)|play (?:it|that|the video) (?:again|from the (?:start|beginning))",key) and (recent() or window()):
        return "tube",("key","restart")
    if re.fullmatch(r"turn (?:on|off) (?:the )?(?:video(?:'s)? )?captions",key) and recent():
        return "tube",("key","captions")
    m = re.fullmatch(r"(?:(?P<fore>skip|fast ?forward|go forward|jump)(?: ahead| forward)?|(?P<back>rewind|go back|skip back|jump back))(?: by)?(?: (?P<n>\d{1,3}|ten|twenty|thirty|a|one|two|five) (?P<unit>seconds?|minutes?))?",key)
    if m and (m["n"] or re.search(r"ahead|forward|rewind",key)) and (recent() or window()):
        n = {"ten":10,"twenty":20,"thirty":30,"a":1,"one":1,"two":2,"five":5}.get(m["n"]) or int(m["n"] or 10)
        n *= 60 if (m["unit"] or "").startswith("minute") else 1
        return "tube",("jump",-n if m["back"] or " back" in key else n)


def parse(page):
    """[(id, title, channel, length)] in a results page, which may be cut off. Advertisements are not among them."""
    found, at = [], page.find(MARK)
    while at>=0 and len(found)<8:
        try:
            v, _ = json.JSONDecoder().raw_decode(page,at+len(MARK))
            title = "".join(r.get("text","") for r in v["title"]["runs"])
            short = "/shorts/" in json.dumps(v.get("navigationEndpoint",{}))  # These don't start by themselves.
            if re.fullmatch(r"[\w-]{11}",v["videoId"]) and title and not short:
                found.append((v["videoId"],title,"".join(r.get("text","") for r in v.get("ownerText",{}).get("runs",[])),v.get("lengthText",{}).get("simpleText","")))
        except (ValueError,KeyError,TypeError,AttributeError):
            pass  # Cut off, or something other than a video.
        at = page.find(MARK,at+len(MARK))
    return found


def look(what):
    """The best matches for some words. Reads only as much of the page as it needs."""
    r = Request("https://www.youtube.com/results?"+urlencode({"search_query":what}),headers={"User-Agent":"Mozilla/5.0","Accept-Language":"en","Accept-Encoding":"gzip"})
    end, page = time.monotonic()+9, b""
    with urlopen(r,timeout=6) as reply:
        unpack = zlib.decompressobj(31) if reply.headers.get("Content-Encoding")=="gzip" else None
        while time.monotonic()<end and len(page)<6_000_000 and page.count(MARK.encode())<7:
            part = reply.read1(65536)
            if not part:
                break
            page += unpack.decompress(part) if unpack else part
    return parse(page.decode("utf-8","replace"))


def _plain(title):
    return re.sub(r"[\W_]+"," ",title.lower()).strip()


def window():
    """(handle, title) of the browser window that shows YouTube, or None."""
    try:
        return next(((h,title) for h,program,title in windows.windows() if program.lower() in BROWSERS and re.search(r"(?:^|[-)] )YouTube\b|^(?:www\.)?youtube\.com/",title)),None)
    except OSError:
        return None


def ours(title):
    """Whether a window shows the page that was opened here last, and not one of the user's own."""
    title = re.sub(r"^\(\d+\) ","",title)
    if _address and re.sub(r"^www\.","",title).startswith(_address):
        return True  # Still loading.
    return title.startswith("YouTube") if _mine=="YouTube" else bool(_mine) and _plain(title).startswith(_plain(_mine)[:40])


def focus():
    """Bring that window to the front. No key is pressed unless this worked."""
    shown = window()
    if not shown:
        return False
    import pc
    user, handle = pc._user(), shown[0]
    if user.GetForegroundWindow()!=handle:
        if user.IsIconic(handle):
            user.ShowWindow(handle,9)
        user.SetForegroundWindow(handle)
        time.sleep(.25)
    return user.GetForegroundWindow()==handle


def go(address, title):
    """Open a page instead of the one opened before, so that two videos never play at once."""
    global _mine, _address
    import pyautogui
    shown = window()
    if shown and ours(shown[1]) and focus():
        pyautogui.hotkey("ctrl","w")  # Only ever the tab that was opened here.
        time.sleep(.3)
    elif sounding():
        pyautogui.press("playpause")
    _mine, _address = title, address.removeprefix("https://www.").partition("&")[0]
    os.startfile(address)


def ensure(title, patience=20, settle=4):
    """Browsers sometimes keep a new video paused. Start it, but only when Windows says that nothing is playing."""
    end, seen = time.monotonic()+patience, None
    while time.monotonic()<end and _mine==title:
        shown = window()
        if shown and ours(shown[1]) and "youtube.com/" not in shown[1]:
            seen = seen or time.monotonic()
            try:
                if sound.media().get("status")=="Playing":
                    return True
            except (OSError,ValueError,subprocess.SubprocessError):
                return None  # Unknown, so better not touch it.
            if time.monotonic()-seen>settle and _mine==title and focus():
                import pyautogui
                pyautogui.press("k")
                return False
        time.sleep(.5)


def _play(place):
    global _place, _when
    _place, _when = place, time.monotonic()
    title = _found[place][1]
    go("https://www.youtube.com/watch?v="+_found[place][0],title)
    threading.Thread(target=ensure,args=(title,),daemon=True).start()
    return Quiet(f"Playing {title}")


def do_tube(what, detail=""):
    global _found, _place, _when
    if what in ("play","search"):
        try:
            found = look(detail) if allowed() else []
        except (OSError,zlib.error) as error:
            logging.warning("YouTube search failed (%s)",type(error).__name__)
            found = []
        _found, _place, _when = found, 0 if what=="play" else -1, time.monotonic()
        if what=="play" and found:
            return _play(0)
        go("https://www.youtube.com/results?"+urlencode({"search_query":detail}),detail)
        return Quiet(f"YouTube results for {detail}. Say, play the first one.") if found or what=="search" else "I couldn't pick a video, so here are the results."
    if what in ("pick","next","previous"):
        place = {"next":_place+1,"previous":_place-1}.get(what,detail)
        if not _found:
            return "Tell me what to look for first."
        if not 0<=place<len(_found):
            return "There are no more results. Tell me what to look for."
        return _play(place)
    if not focus():
        return "I can't see a YouTube video. Click on it once, then ask again."
    import pyautogui
    if what=="jump":
        pyautogui.press("l" if detail>0 else "j",presses=max(1,min(60,round(abs(detail)/10))),interval=.03)
    else:
        pyautogui.press(*KEYS[detail])
    return Quiet("Okay")
