"""Lamps, plugs, heating, locks and scenes through the user's own Home Assistant.

Pilot talks to it directly on the home network. The access token is encrypted for this Windows account.
Unlocking and opening doors always needs a yes first.
"""
import http.client
import json
import logging
import re
import threading
import time
from urllib.parse import urlsplit

import accounts

ADDRESS = "http://homeassistant.local:8123"
SETUP = "I can do that through Home Assistant, but it isn't connected yet. Open my settings, then Smart home."
_ON = r"(?:turn|switch|put) on|activate|start|run|enable"
_OFF = r"(?:turn|switch|put|shut) off|deactivate|stop|disable"
_KINDS = {"light":r"lights?|lamps?|bulbs?","switch":r"switch(?:es)?|plugs?|sockets?|outlets?","fan":r"fans?","climate":r"heating|heater|thermostat|radiators?|air ?con(?:ditioning|ditioner)?|ac","cover":r"blinds?|curtains?|shutters?|shades?|garage(?: door)?|gate",
          "lock":r"locks?|(?:front |back |side )?door","vacuum":r"vacuum(?: cleaner)?|robot vacuum|roomba|hoover","media_player":r"tv|television|speakers?","scene":r"scene|mode","script":r"script","input_boolean":r"mode"}
_ANY = "|".join(_KINDS[k] for k in ("light","switch","fan","climate","cover","lock","vacuum"))
_SKIP = set("the my our a an all every of in on at to for please is are it's lights light lamp lamps bulb bulbs switch plug socket outlet fan door lock scene mode script now room".split())
_NOT_HOME = re.compile(r"\b(?:screen|keyboard|night light|light mode|dark mode|traffic|flash ?light|back ?light|light theme|story|spotlight|bluetooth|wi-?fi|airplane|music|radio|timer|alarm|stopwatch|window|app|game|laptop|computer|pc|volume|subtitles?|captions?)\b")
_cache = {}
LOCK = threading.Lock()


class Trouble(Exception):
    """Something to tell the user as it is."""


def _saved():
    try:
        saved = json.loads(accounts.store("home-assistant") or "{}")
        return (saved["address"],saved["token"]) if saved else None
    except Exception as error:
        logging.warning("Smart home sign-in unreadable (%s)",type(error).__name__)
        return None


def connected():
    if "connected" not in _cache:
        _cache["connected"] = _saved() is not None
    return _cache["connected"]


def call(method, path, body=None, account=None):
    """One request to Home Assistant. It never follows a redirect, so the token can't end up anywhere else."""
    address, token = account or _saved() or (None,None)
    if not address:
        raise Trouble(SETUP)
    parts = urlsplit(address)
    link = (http.client.HTTPSConnection if parts.scheme=="https" else http.client.HTTPConnection)(parts.hostname,parts.port,timeout=8)
    try:
        link.request(method,path,json.dumps(body) if body is not None else None,{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with link.getresponse() as response:
            data = response.read(8_000_000)
            if response.status==401:
                raise Trouble("Home Assistant doesn't accept the token any more. Make a new one and connect again in my settings.")
            if response.status not in (200,201):
                raise Trouble("Home Assistant refused that.")
    except (OSError,http.client.HTTPException) as error:
        logging.warning("Home Assistant unreachable (%s)",type(error).__name__)
        raise Trouble("I can't reach Home Assistant. Check that it is running and on the same network.") from None
    finally:
        link.close()
    try:
        return json.loads(data)
    except ValueError:
        return data.decode("utf-8","replace")


def _private(host):
    """Whether this name or number belongs to the home network."""
    import ipaddress
    import socket
    try:
        return all(not ipaddress.ip_address(info[4][0].split("%")[0]).is_global for info in socket.getaddrinfo(host,None,type=socket.SOCK_STREAM))
    except (OSError,ValueError):
        return host.endswith(".local")


def connect(address, token):
    """Check the address and token, then keep them."""
    address, token = address.strip().rstrip("/") or ADDRESS, token.strip()
    if "://" not in address:
        address = "http://"+address
    parts = urlsplit(address)
    if parts.scheme not in ("http","https") or not parts.hostname or parts.username or not re.fullmatch(r"[\w.\-]{20,}",token):
        return "Please check the address and paste the whole token."
    if parts.scheme=="http" and not _private(parts.hostname):
        return "That address is on the internet, so it has to start with https. Otherwise others could read the token."
    address = f"{parts.scheme}://{parts.netloc}"
    try:
        found = call("GET","/api/config",account=(address,token))
        if not isinstance(found,dict) or "version" not in found:
            return "Something answered there, but it isn't Home Assistant."
        accounts.store("home-assistant",json.dumps({"address":address,"token":token}))
        _cache.clear()
        return f"Connected. I found {len(devices())} devices and scenes. Try, turn on the lights."
    except Trouble as trouble:
        return str(trouble)


def disconnect():
    import os
    from pathlib import Path
    (Path(os.environ["LOCALAPPDATA"])/"NovaPilot"/"home-assistant.bin").unlink(missing_ok=True)
    _cache.clear()


def devices():
    """[{id, kind, name, area, state, more}], asked again after twenty seconds."""
    with LOCK:
        if "devices" in _cache and time.monotonic()-_cache["when"]<20:
            return _cache["devices"]
        states = call("GET","/api/states")
        try:
            areas = dict(line.split("|",1) for line in str(call("POST","/api/template",{"template":"{% for s in states %}{{s.entity_id}}|{{area_name(s.entity_id) or ''}}\n{% endfor %}"})).splitlines() if "|" in line)
        except Trouble:
            areas = {}
        found = []
        for one in states:
            name, kind = str(one.get("attributes",{}).get("friendly_name") or one["entity_id"].split(".",1)[1].replace("_"," ")), one["entity_id"].split(".",1)[0]
            if kind in (*_KINDS,"sensor","binary_sensor","person"):
                found.append({"id":one["entity_id"],"kind":kind,"name":name,"area":areas.get(one["entity_id"],""),"state":str(one.get("state","")),"more":one.get("attributes",{})})
        _cache.update(devices=found,when=time.monotonic())
        return found


def _words(text):
    return {re.sub(r"(?<=\w{3})s$","",w) for w in re.findall(r"\w+",text.lower())}


def match(what, kinds):
    """The devices meant by "the bedroom light" or "all the lights in the kitchen"."""
    said = _words(what)-_words(" ".join(_SKIP))
    kinds = [k for k in kinds if re.search(r"\b(?:"+_KINDS.get(k,"$^")+r")\b",what)] or list(kinds)
    if "light" in kinds and "switch" not in kinds:
        kinds = [*kinds,"switch"]  # A lamp on a smart plug is a switch there.
    able = [d for d in devices() if d["kind"] in kinds and d["state"]!="unavailable"]
    if not said:
        real = [d for d in able if d["kind"]==kinds[0]]
        return real if re.search(r"\b(?:all|every|everything|lights|lamps|blinds|curtains|shutters|fans)\b",what) or len(real)==1 else []
    exact = [d for d in able if _words(d["name"])-_words(" ".join(_SKIP))==said]
    if exact:
        return exact[:1] if not re.search(r"\ball\b",what) else exact
    room = [d for d in able if d["area"] and _words(d["area"])-{"room"}<=said and (d["kind"]==kinds[0]) and said<=_words(d["area"]+" "+d["name"])]
    return room or [d for d in able if said<=_words(d["name"]+" "+d["area"])]


def _named(found):
    names = list(dict.fromkeys(d["name"] for d in found))
    return "the "+names[0].lower() if len(names)==1 else ", ".join(n.lower() for n in names[:-1])+" and "+names[-1].lower() if len(names)<4 else f"{len(names)} of them"


def request(t, key):
    """(name, details) for one of these requests, or None. Without a connection, only clear smart home words count."""
    if _NOT_HOME.search(key):
        return None
    key = re.sub(r"^(?:hey |now |and |i want you to |go ahead and )+|(?: right now| now| for me| again)$","",key)
    thing = r"(?P<what>.{2,60}?)"
    clear = re.search(r"\b(?:"+_ANY+r")\b",key)
    m = re.fullmatch(r"(?:(?P<on>"+_ON+")|(?P<off>"+_OFF+r")) "+thing,key) or re.fullmatch(r"(?:turn|switch|put) "+thing+r" (?:(?P<on>on)|(?P<off>off))",key)
    if m and (clear or connected() and re.search(r"\b(?:scene|mode|script|tv|speakers?)\b",key)):
        return "home",("on" if m["on"] else "off",m["what"])
    m = re.fullmatch(r"(?:dim|brighten|set|change|turn|put|lower|raise)(?: (?:up|down))? "+thing+r" (?:to|at) (?P<n>\d{1,3}) ?(?P<unit>%|percent|degrees?(?: celsius| fahrenheit)?|°c?)?",key)
    if m and int(m["n"])<=100 and (re.search(r"\b(?:lights?|lamps?|bulbs?)\b",key) and not (m["unit"] or "").startswith(("degree","°")) or re.search(r"\b(?:blinds?|curtains?|shutters?|shades?|fans?)\b",key) and m["unit"] in ("%","percent")):
        return "home",("level",m["what"],int(m["n"]))
    if m and (re.search(r"\b(?:"+_KINDS["climate"]+r")\b",key) or (m["unit"] or "").startswith(("degree","°"))):
        return "home",("warm",m["what"],int(m["n"]))
    m = re.fullmatch(r"(?P<how>dim|brighten) "+thing,key)
    if m and re.search(r"\b(?:lights?|lamps?|bulbs?)\b",key):
        return "home",("level",m["what"],25 if m["how"]=="dim" else 100)
    m = re.fullmatch(r"(?P<how>lock|unlock|open|close|shut|raise|lower) (?P<what>(?:(?:the|my|our|all) )*(?:[a-z]+ ){0,2}?(?:"+_KINDS["cover"]+"|"+_KINDS["lock"]+"))",key)
    if m:
        return "home",({"shut":"close","raise":"open","lower":"close"}.get(m["how"],m["how"]),m["what"])
    m = re.fullmatch(r"(?:is|are) (?P<what>(?:the|my|our|all|any)\b.{2,50}?) (?P<state>on|off|locked|unlocked|open|closed|shut|running)",key)
    if m and clear:
        return "home",("state",m["what"],m["state"])
    m = re.fullmatch(r"(?:what's|what is|how (?:warm|hot|cold|humid) is|tell me)(?: it)? (?:(?:the )?(?P<kind>temperature|humidity) )?(?:in |of |inside )?(?P<what>(?:the|my|our) (?:[a-z]+ ){0,2}?(?:room|kitchen|bedroom|bathroom|garage|office|house|basement|attic|hallway|garden|fridge|nursery))",key)
    if m and connected() and (m["kind"] or key.startswith("how")):
        return "home",("measure",m["what"],"humidity" if "humid" in key else "temperature")
    if connected() and re.fullmatch(r"(?:what|which) (?:lights|lamps|devices) are (?:still )?on",key):
        return "home",("left_on",)
    if connected() and re.fullmatch(r"(?:what|which) (?:smart home |smart )?(?:devices|things|lights) (?:do i have|can you control|do you know)|(?:list|show)(?: me)? (?:my |all )?(?:smart home |smart )?devices",key):
        return "home",("known",)
    return None


def risky(details):
    """What to ask before opening the home to someone, or None."""
    if details[0]=="unlock" or details[0]=="open" and re.search(r"\b(?:garage|gate|door)\b",details[1]):
        return f"Should I {details[0]} {re.sub(r'^(?:my|our)','your',details[1])}?"
    return None


def _do(service, found, **data):
    for kind in dict.fromkeys(d["kind"] for d in found):
        call("POST",f"/api/services/{kind}/{service[kind] if isinstance(service,dict) else service}",{"entity_id":[d["id"] for d in found if d["kind"]==kind],**data})
    _cache.pop("devices",None)


def do_home(action, what="", value=None):
    if not connected():
        return SETUP
    try:
        return _home(action,what,value)
    except Trouble as trouble:
        return str(trouble)


def _home(action, what, value):
    if action=="known":
        found = [d for d in devices() if d["kind"] in ("light","switch","fan","climate","cover","lock","vacuum","scene")]
        return "I can control "+", ".join(d["name"].lower() for d in found[:12])+(f" and {len(found)-12} more" if len(found)>12 else "")+"." if found else "Home Assistant has no devices I can control yet."
    if action=="left_on":
        found = [d for d in devices() if d["kind"] in ("light","switch","fan") and d["state"]=="on"]
        return f"{_named(found).capitalize()} {'is' if len(found)==1 else 'are'} on." if found else "Everything is off."
    if action=="measure":
        said = _words(what)-{"the","my","our","room"}
        found = [d for d in devices() if d["kind"]=="sensor" and d["more"].get("device_class")==value and said<=_words(d["name"]+" "+d["area"])]
        if not found:
            return f"I can't find a {value} sensor for {what}."
        return f"It's {found[0]['state']}{' percent' if value=='humidity' else ' degrees'} in {what}."
    kinds = {"on":("light","switch","fan","climate","vacuum","media_player","scene","script","input_boolean"),"off":("light","switch","fan","climate","vacuum","media_player","input_boolean"),"level":("light","cover","fan"),
             "warm":("climate",),"lock":("lock",),"unlock":("lock",),"open":("cover",),"close":("cover",),"state":("light","switch","fan","lock","cover","vacuum","climate","binary_sensor")}[action]
    found = match(what,kinds)
    if not found:
        return f"I can't find {what} in Home Assistant."
    if len(found)>1 and action in ("unlock","open") and not re.search(r"\ball\b",what):
        return f"Which one? I know {_named(found[:3])}."
    if action=="state":
        good = {"locked":("locked",),"unlocked":("unlocked",),"open":("open","on"),"closed":("closed","off"),"shut":("closed","off"),"off":("off",),"on":("on",),"running":("on","cleaning")}[value]
        yes = [d for d in found if d["state"] in good or value=="on" and d["kind"]=="climate" and d["state"]!="off"]
        if len(found)==1:
            return f"{'Yes' if yes else 'No'}, {_named(found)} is {value if yes else found[0]['state']}."
        return f"{_named(yes).capitalize()} {'is' if len(yes)==1 else 'are'} {value}." if yes else f"No, none of them is {value}."
    if action in ("on","off"):
        _do({**dict.fromkeys(kinds,"turn_"+action),"vacuum":"start" if action=="on" else "return_to_base"},found)
        return f"{_named(found).capitalize()} {'is' if len(found)==1 else 'are'} {action}."
    if action=="level":
        for kind, service, field in (("light","turn_on","brightness_pct"),("cover","set_cover_position","position"),("fan","set_percentage","percentage")):
            some = [d for d in found if d["kind"]==kind]
            if some:
                _do(service,some,**{field:value})
                return f"{_named(some).capitalize()} {'is' if len(some)==1 else 'are'} at {value} percent."
        return "That one can only be on or off."
    if action=="warm":
        low, high = found[0]["more"].get("min_temp",5), found[0]["more"].get("max_temp",35)
        if not low<=value<=high:
            return f"That one only goes from {low:g} to {high:g} degrees."
        _do("set_temperature",found,temperature=value)
        return f"{_named(found).capitalize()} is set to {value} degrees."
    _do({"lock":action,"cover":action+"_cover"},found)
    return {"lock":"Locked.","unlock":"Unlocked.","open":f"Opening {_named(found)}.","close":f"Closing {_named(found)}."}[action]
