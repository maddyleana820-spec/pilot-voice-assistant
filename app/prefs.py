"""Choices from the Settings window, kept in settings.json on this PC."""
import json
from pathlib import Path
import re
import threading

FILE = Path(__file__).resolve().parent/"settings.json"
DEFAULTS = {"speed":100, "volume":100, "tone":"auto", "night":False, "mic":"", "speaker":"", "interrupt":"normal", "pause":"normal",
            "followup":30, "briefing":"", "briefed":"", "battery":True, "keep":30, "subtitle":11,
            "initiative":"lively", "told":{}, "mailalerts":True, "pet":True, "petname":"Pixel", "petlife":"lively", "petfed":0, "best":{},
            "character":"friendly", "expression":"natural", "feelings":True, "brain":"auto", "temper":"normal", "denoise":True, "livewords":True, "myvoice":False,
            "textsize":100, "contrast":False, "still":False, "plain":False, "guard":True, "water":8, "clips":False, "apptime":False, "countdown":True, "camera":False, "station":"", "listening":{}}
MEMORY = ("briefed","told","petname","petfed","best","station","listening")  # Not choices, so a reset leaves them alone.
LIMITS = {"speed":(70,130), "volume":(30,160), "followup":(10,300), "keep":(1,1440), "subtitle":(9,18), "textsize":(100,150), "water":(1,20)}
CHOICES = {"tone":("auto","warm","curious","gentle","excited","calm","neutral","angry"), "interrupt":("off","careful","normal","easy"), "pause":("quick","normal","patient"),
           "initiative":("off","calm","lively"), "petlife":("calm","lively"),
           "character":("friendly","playful","sarcastic","coach","calm","pirate"), "expression":("subtle","natural","strong"), "brain":("auto","gemma","qwen"), "temper":("off","normal","short")}
LOCK = threading.Lock()
_values = None


def valid(name, value):
    if type(value) is not type(DEFAULTS.get(name)):
        return False
    if name in LIMITS:
        return LIMITS[name][0]<=value<=LIMITS[name][1]
    if name in CHOICES:
        return value in CHOICES[name]
    if name=="petname":
        return bool(re.fullmatch(r"[^\W\d_][\w' -]{0,19}",value))
    return name!="briefing" or bool(re.fullmatch(r"(?:(?:[01]\d|2[0-3]):[0-5]\d)?",value))


def _load():
    global _values
    if _values is None:
        try:
            saved = json.loads(FILE.read_text(encoding="utf-8"))
        except (OSError,ValueError):
            saved = {}
        saved = saved if isinstance(saved,dict) else {}
        _values = {name:saved[name] if name in saved and valid(name,saved[name]) else default for name,default in DEFAULTS.items()}
    return _values


def get(name):
    return _load()[name]


def put(name, value):
    if not valid(name,value):
        raise ValueError(name)
    with LOCK:
        values = _load()
        values[name] = value
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(values,indent=1),encoding="utf-8")
        tmp.replace(FILE)


def reset():
    for name, value in DEFAULTS.items():
        if name not in MEMORY:
            put(name,value)


def keep():
    """How long the language model stays in graphics memory after the last question."""
    return f"{get('keep')}m"