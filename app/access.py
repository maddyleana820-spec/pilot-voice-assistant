"""Choices that make Pilot easier to see, follow and understand."""
import re

import prefs

SIZES = (100,115,130,150)
HIGH = {"#0c1220":"#000000","#0a0f1b":"#000000","#131c2f":"#000000","#101727":"#000000","#1d2b45":"#000000","#151f33":"#000000","#141e33":"#1c1c1c",
        "#e3ecfc":"#ffffff","#f4f8ff":"#ffffff","#b9c6de":"#ffffff","#93a2bd":"#ffffff","#66748e":"#b8b8b8",
        "#22304b":"#ffffff","#1d2942":"#ffffff","#6681ad":"#ffffff","#2a3955":"#ffffff","#6a7ea3":"#ffffff","#334666":"#ffffff",
        "#77f8fa":"#ffff00","#51f5ff":"#ffff00","#1d3350":"#1a1a80","#233b56":"#1a1a80","#1c6b78":"#00424d","#1e717e":"#005c6b","#3aa9b8":"#ffffff"}


def color(name):
    return HIGH.get(name,name) if prefs.get("contrast") else name


def style(sheet):
    """A style sheet in the chosen text size and colors."""
    size = prefs.get("textsize")/100
    sheet = re.sub(r"([\d.]+)pt",lambda m:f"{round(float(m[1])*size,1):g}pt",sheet)
    return re.sub(r"#[0-9a-f]{6}\b",lambda m:color(m[0]),sheet)


def signature():
    return prefs.get("textsize"), prefs.get("contrast")


def reminder():
    """Said right after the user's words when they asked for simple language."""
    return "\n(Style note, not a request: use short, common words. One idea in each sentence. No figures of speech.)" if prefs.get("plain") else ""


_ON = r"(?:turn on |switch on |enable |use |start |activate )"
_OFF = r"(?:turn off |switch off |disable |stop |no |stop using |deactivate )"
_COLORS = r"(?:the )?high contrast(?: mode| colou?rs)?"
_WORDS = r"(?:simple|simpler|easy|easier|plain) (?:words|language|english)"


def request(key):
    """What to say after changing a choice by voice, or None when it is about something else."""
    key = re.sub(r"^(?:please |can you |could you )+","",key)
    if re.fullmatch(r"(?:make )?(?:your|the settings|the subtitles?|your subtitles?)(?:'s?)? (?:text|letters|font|words)?\s?(?:bigger|larger|smaller)|(?:bigger|larger|smaller) (?:text|letters|subtitles)",key):
        down = "smaller" in key
        now = prefs.get("textsize")
        new = max((s for s in SIZES if s<now),default=SIZES[0]) if down else min((s for s in SIZES if s>now),default=SIZES[-1])
        prefs.put("textsize",new)
        old = prefs.get("subtitle")
        prefs.put("subtitle",max(9,old-2) if down else min(18,old+3))
        return "My text is smaller now." if down else "My text is bigger now."
    for name, what, on, off in (("contrast",_COLORS,"High contrast is on.","High contrast is off."),("plain",_WORDS,"Okay. I will use simple words.","Okay, back to how I normally talk.")):
        if re.fullmatch(_ON+what+"|"+what+" on"+("|(?:speak|talk|explain things)(?: to me)? (?:in |with |using )"+what if name=="plain" else ""),key):
            prefs.put(name,True)
            return on
        if re.fullmatch(_OFF+what+"|"+what+" off",key):
            prefs.put(name,False)
            return off
    if re.fullmatch(r"(?:stop moving(?: around| so much)?|(?:keep|hold|stay|stand) still|less (?:movement|motion|animation)|(?:turn off|stop|disable) (?:the |your )?(?:animations?|movement))",key):
        prefs.put("still",True)
        return "Okay, I'll keep still."
    if re.fullmatch(r"(?:you can |you may )?move (?:around )?again|(?:turn on|enable) (?:the |your )?(?:animations?|movement)|(?:you can |you may )move(?: around)?",key):
        prefs.put("still",False)
        return "Good, I like to move."
    return None
