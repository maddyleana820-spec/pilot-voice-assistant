"""Internet radio from the free station list at radio-browser.info, played by Pilot itself."""
import ipaddress
import json
import logging
import re
import socket
import threading
from urllib.parse import quote, urlsplit
from urllib.request import Request

import numpy as np

import calm
import outside
import prefs

ONLINE = {"radio","radio_next"}
RATE = 48000
VOLUME = .5
KINDS = {"jazz":"jazz","rock":"rock","pop":"pop","classical":"classical","classical music":"classical","news":"news","sports":"sports","sport":"sports","talk":"talk","country":"country","country music":"country","blues":"blues","reggae":"reggae",
         "electronic":"electronic","techno":"techno","house":"house","hip hop":"hiphop","rap":"rap","metal":"metal","folk":"folk","latin":"latin","soul":"soul","lounge":"lounge","chill":"chillout","chillout":"chillout","ambient":"ambient",
         "oldies":"oldies","80s":"80s","eighties":"80s","90s":"90s","nineties":"90s","70s":"70s","christmas":"christmas","k-pop":"kpop","kpop":"kpop","indie":"indie","dance":"dance","piano":"piano","bollywood":"bollywood","lofi":"lofi","lo-fi":"lofi"}
_AGENT = {"User-Agent":"PilotVoiceAssistant/1.2"}
OPTIONS = {"protocol_whitelist":"http,https,tcp,tls,crypto,hls","user_agent":_AGENT["User-Agent"]}  # Only the network, so that a station can't make it read a file.
_found, _at = [], 0  # The stations of the last search, and which one plays.


def _public(address):
    """Whether a link leads to the open internet. The list is written by strangers, so it must not reach into the home network."""
    parts = urlsplit(address)
    if parts.scheme not in ("http","https") or not parts.hostname:
        return False
    try:
        return all(ipaddress.ip_address(info[4][0]).is_global for info in socket.getaddrinfo(parts.hostname,None))
    except (OSError,ValueError):
        return False


def search(what=""):
    """[(name, link)] of working stations, the most popular first."""
    where = f"bytag/{quote(KINDS[what],safe='')}" if what in KINDS else f"byname/{quote(what,safe='')}" if what else "topclick"
    for server in ("all","de1","fi1"):
        try:
            link = f"https://{server}.api.radio-browser.info/json/stations/{where}?limit=12&hidebroken=true&order=clickcount&reverse=true"
            with outside.urlopen(Request(link,headers=_AGENT),timeout=8) as page:
                stations = json.loads(page.read(2_000_000))
            break
        except (OSError,ValueError) as error:
            logging.warning("Radio list unavailable (%s)",type(error).__name__)
    else:
        raise OSError("no station list")
    found = {}
    for one in stations:
        name = " ".join(re.sub(r"[^\w\s&'.+-]"," ",str(one.get("name",""))).split())[:50].strip(" -.")
        if name and name.casefold() not in found and one.get("url_resolved"):
            found[name.casefold()] = (name,str(one["url_resolved"]))
    return list(found.values())


class Radio(threading.Thread):
    """Plays one station until it is stopped, softly while Pilot speaks."""
    def __init__(self, name, link):
        super().__init__(daemon=True)
        self.kind, self.link = "radio: "+name, link
        self.done, self.level = threading.Event(), 0.
        self.ready = threading.Event()  # Set with the first sound, or when it failed.
        self.heard = False
        self.patience = 1  # How often to try before the first sound.

    def pieces(self):
        """The sound as it arrives."""
        import av
        with av.open(self.link,timeout=(8,8),options=OPTIONS) as station:
            change = av.AudioResampler(format="flt",layout="stereo",rate=RATE)
            for frame in station.decode(audio=0):
                for part in change.resample(frame):
                    yield part.to_ndarray().reshape(-1,2)
                if self.done.is_set() and self.level<=.001:
                    return

    def run(self):
        import av
        import sounddevice as sd
        tries = 0
        try:
            outside.note(self.link,"playing the radio")
            with sd.OutputStream(samplerate=RATE,channels=2,dtype="float32",latency="high") as out:
                while not self.done.is_set() and tries<4:  # A short gap in the connection doesn't end it.
                    try:
                        for sound in self.pieces():
                            self.heard, tries = True, 0
                            self.ready.set()
                            goal = 0 if self.done.is_set() else VOLUME*(.2 if calm.speaking() else 1)
                            change = max(-.0002*len(sound),min(.0001*len(sound),goal-self.level))
                            out.write((sound*np.linspace(self.level,self.level+change,len(sound))[:,None]).astype(np.float32))
                            self.level += change
                    except (av.error.FFmpegError,OSError,ValueError) as error:
                        logging.warning("The station stopped (%s)",type(error).__name__)
                    tries += 1
                    if not self.heard and tries>=self.patience:
                        break
                    self.done.wait(1)
        except (OSError,sd.PortAudioError) as error:
            logging.warning("The radio stopped (%s)",type(error).__name__)
        finally:
            self.done.set()
            self.ready.set()


def playing():
    """The name of the station, or ""."""
    kind = calm.playing()
    return kind.removeprefix("radio: ") if kind.startswith("radio: ") else ""


def _tune(first):
    """Start the first station that works, beginning at a place in the list."""
    global _at
    for step in range(min(4,len(_found))):
        _at = (first+step)%len(_found)
        name, link = _found[_at]
        if not _public(link):
            continue
        one = Radio(name,link)
        calm.start(one)
        one.ready.wait(12)
        if one.heard:
            prefs.put("station",name)
            return f"Here's {name}."
        calm.stop()
    return "None of those stations is on the air right now."


def do_sleep_timer(seconds):
    """Stop what plays now after a while. Something started later is left alone."""
    import everyday
    import podcasts
    now = calm._player
    if not calm.playing():
        return "Nothing is playing."

    def end():
        if calm._player is now and calm.playing():
            podcasts.do_listen_pause() if podcasts.playing() else calm.stop()
    timer = threading.Timer(seconds,end)
    timer.daemon = True
    timer.start()
    return f"It will stop in {everyday.duration(seconds)}."


def do_radio(what="", seconds=0):
    said = _radio(what)
    if seconds and playing():
        do_sleep_timer(seconds)
    return said


def _radio(what):
    global _found
    what = what or prefs.get("station")
    try:
        found = search(what)
        if not found and what:
            found = search(re.sub(r" ?(?:radio|fm|am|station)\b","",what).strip()) if re.search(r"radio|fm|am|station",what) else []
    except OSError:
        return "I couldn't reach the station list. Check your internet connection."
    if not found and what.startswith("radio "):  # A song, then.
        import extras
        return extras.run(("play",(what,"youtube")))
    if not found:
        return f"I couldn't find a station called {what}. Try a kind of music, such as, play jazz radio."
    _found = found
    return _tune(0)


def do_radio_next(way=1):
    if not _found:
        return do_radio()
    return _tune(_at+way)


def do_radio_stop():
    if not playing():
        return "The radio is off."
    calm.stop()
    return "Radio off."


def do_radio_name():
    return f"This is {playing()}." if playing() else "The radio is off."


# Requests ------------------------------------------------------------------------------

_PLAY = r"(?:play|start|turn on|switch on|put on|listen to|i want to (?:listen to|hear)|tune (?:in to|into|in|to)|find|open)(?: me)?"


def request(key):
    """(name, details) for one of these requests, or None."""
    import everyday
    m = re.fullmatch(r"(?:(?:set|start) )?(?:a |the )?sleep timer (?:for|to|of) (.+)|(?:stop|turn off|pause|switch off)(?: (?:playing|it|this|that|the (?:radio|podcast|audio ?book|book|sound|sounds|rain|music)))? (?:in|after) (.+)",key)
    seconds = everyday.take_duration(m[1] or m[2])[0] if m and calm.playing() else 0
    if seconds:
        return "sleep_timer",(seconds,)
    m = re.fullmatch(r"(.*\b(?:radio|station|fm|radio \w+)) for (.+)",key)
    seconds = everyday.take_duration(m[2])[0] if m else 0
    if seconds:
        found = request(m[1])
        return ("radio",(*found[1],seconds)) if found and found[0]=="radio" else None
    if playing():
        if re.fullmatch(r"(?:stop|pause|turn (?:it|that) off|stop (?:it|playing|the music|that)|pause (?:it|the music)|enough|silence|quiet)",key):
            return "radio_stop",()
        if re.fullmatch(r"(?:next|skip|another|change|different|other|play another|play a different|the next)(?: (?:one|station|channel|radio station|song))?|change (?:the )?(?:station|channel)",key):
            return "radio_next",()
        if re.fullmatch(r"(?:previous|last|go back to the (?:last|previous))(?: (?:one|station|channel))",key):
            return "radio_next",(-1,)
        if re.fullmatch(r"what(?:'s| is) (?:this|playing|on)(?: (?:station|channel|radio station))?|(?:what|which) (?:radio )?(?:station|channel) is (?:this|it|on|playing)|what am i listening to",key):
            return "radio_name",()
    if re.fullmatch(r"(?:next|another|change the|find another|different) (?:radio )?station|play (?:another|a different|the next) (?:radio )?station",key):
        return "radio_next",()
    if re.fullmatch(r"(?:stop|turn off|switch off|pause|end|close) (?:the |my )?radio|(?:turn|switch) (?:the )?radio off|radio off|no more radio",key):
        return "radio_stop",()
    if re.fullmatch(_PLAY+r" (?:the |some |my |a )?(?:live |internet |online |web )?radio(?: station)?(?: please)?|radio(?: on| please)?|(?:turn|switch) (?:the )?radio on",key):
        return "radio",("",)
    kinds = "|".join(sorted(KINDS,key=len,reverse=True))
    m = re.fullmatch(_PLAY+r" (?:a |an |some |the )?(?:good |live )?("+kinds+r")(?: music)? (?:radio(?: station| channel)?|station|channel)(?: please)?|("+kinds+r") radio(?: please)?",key) or \
        re.fullmatch(_PLAY+r" (?:a |the )?radio (?:station |channel )?(?:with|for|that plays|playing) ("+kinds+")(?: music)?",key)
    if m:
        return "radio",(next(filter(None,m.groups())),)
    listen = _PLAY.replace("|find|open","")
    m = re.fullmatch(listen+r" (?:the )?(?:radio station |station |radio channel )(?:called |named )?(.{2,40})|"+listen+r" (?:the )?((?!.*\b(?:song|video|by|podcast|playlist)\b)[a-z0-9][a-z0-9 .'&-]{0,30}?(?: radio(?: ?\w{1,8})?| ?fm(?: ?\d+(?:\.\d)?)?| station))",key)
    if m and not re.fullmatch(r"(?:an? |my |the )?(?:police|train|bus|space|gas|power|weather|play) station|.*\bon the radio|.*\b(?:spotify|youtube)\b.*",m[1] or m[2]):
        return "radio",(m[1] or re.sub(r" station$","",m[2]),)
    m = re.fullmatch(r"(?:play|listen to|tune in to)(?: me)? (radio (?!station|channel|please|on\b|for\b|with\b|by\b|from\b|in\b|again).{1,30})",key)  # "Play Radio Paradise."
    if m:
        return ("play",(m[1],"youtube")) if re.fullmatch(r"radio ?(?:ga ?ga|head(?: .*)?|.* (?:by|song|video)\b.*)",m[1]) else ("radio",(m[1],))
    return None

