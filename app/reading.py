"""Copying the exact text out of a window, a picture or a scan. PaddleOCR does the reading, as an add-on."""
from pathlib import Path
import re
import tempfile

import addons

PICTURES = (".png",".jpg",".jpeg",".bmp",".webp")
LANGUAGES = {"german":"german","french":"fr","spanish":"es","italian":"it","portuguese":"pt","hindi":"hi","chinese":"ch","japanese":"japan","korean":"korean","russian":"ru","arabic":"ar","tamil":"ta","telugu":"te"}
_VERB = r"(?P<verb>copy|grab|extract|get|scan|read|take|pull|give me|tell me|save)(?: me)?(?: out)?"
_TEXT = r"(?: (?:all )?(?:the |that |this |any |all )?(?:(?P<language>"+"|".join(LANGUAGES)+r") )?(?:text|words|writing|letters|numbers?|code))"
_FROM = r" (?:from|on|in|out of|off|of|inside|that's (?:on|in)) "


def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(_VERB+_TEXT+_FROM+r"(?P<where>.{4,80}?)(?: (?:to|into|on) (?:my |the )?clipboard)?",key) or \
        re.fullmatch(r"(?P<verb>what) (?:text|words)(?P<language>)(?: is| are|'s)?"+_FROM+r"(?P<where>.{4,80})",key)
    if not m:
        return None
    where, language = m["where"], LANGUAGES.get(m["language"] or "","en")
    aloud = m["verb"] in ("read","tell me","what")
    if aloud and not addons.installed("reader"):
        return None  # The picture model can read a little too.
    if re.fullmatch(r"(?:(?:my|the|this) )?(?:(?:whole|entire) )?(?:screen|monitor|display)",where):
        return "read_screen",("whole" in where or "entire" in where,language,aloud)
    if re.fullmatch(r"(?:the |this |that |my )(?:current |open )?(?:window|page|web ?page|website|picture|image|photo|video|app|error|message|dialog|pop-?up|document|pdf)",where):
        return "read_screen",(False,language,aloud)
    if re.search(r"\b(?:screenshot|picture|photo|image|scan|pdf|receipt|invoice|png|jpe?g|file)\b",where):
        return "read_file",(where,language,aloud)
    return None


def find(which):
    """(path, problem) for "my last screenshot", "the picture holiday" or "scan.pdf"."""
    import organizer
    m = re.fullmatch(r"(?:my |the )?(?:last|latest|newest|most recent) (screenshot|picture|photo|image|scan|pdf)(?: (?:on|in|from) (?:my |the )?(desktop|downloads|documents|pictures)(?: folder)?)?",which)
    m = m or re.fullmatch(r"(?:the |my )?(screenshot|picture|photo|image|scan|pdf) (?:on|in|from) (?:my |the )?(desktop|downloads|documents|pictures)(?: folder)?",which)
    if m:
        kind, place = m[1], m[2]
        folders = [organizer.known_folder(place.capitalize())] if place else [organizer.known_folder(f) for f in ("Pictures","Desktop","Downloads")]
        if kind=="screenshot":
            folders += [f/"Screenshots" for f in folders]
        ends = (".pdf",) if kind=="pdf" else PICTURES+(".pdf",) if kind=="scan" else PICTURES
        found = [p for folder in folders if folder.is_dir() for p in folder.iterdir() if p.suffix.lower() in ends and p.is_file() and (kind!="screenshot" or "screen" in str(p).lower())]
        return (max(found,key=lambda p:p.stat().st_mtime),"") if found else (None,f"I couldn't find a {kind} there.")
    import pc
    name = re.sub(r"^(?:my |the )?(?:(?:picture|photo|image|scan|pdf|file|screenshot)(?: file)?(?: called| named)? )?","",which).strip()
    hits = [p for p in pc.find(name) if p.suffix.lower() in (*PICTURES,".pdf")]
    return (hits[0],"") if hits else (None,f"I couldn't find a picture or scan called {name}.")


def _answer(path, language, aloud, copy=None):
    import pc
    text = addons.helper("reader","addon_reader.py").ask(120,file=str(path),language=language)["text"].strip()
    if not text:
        return "I can't find any text there."
    (copy or pc.copy)(text)
    short = " ".join(text.split())
    lines = text.count("\n")+1
    if aloud:
        return f"It says: {short[:600]}"+("… That's only the beginning. I've copied all of it, so you can paste it." if len(short)>600 else "")
    return f"I've copied {'one line' if lines==1 else f'{lines} lines'}. "+(f"It says: {short}" if len(short)<=120 else f"It starts with: {short[:100].rsplit(' ',1)[0]}…")


def do_read_file(which, language="en", aloud=True):
    if not addons.installed("reader"):
        return addons.missing("reader")
    path, problem = find(which)
    if not path:
        return problem
    try:
        return _answer(path,language,aloud)
    except addons.Trouble as trouble:
        return str(trouble)


def do_read_screen(whole=False, language="en", aloud=True, own=None):
    """The picture only exists as a file while it is being read."""
    if not addons.installed("reader"):
        return addons.missing("reader")
    import vision
    with tempfile.TemporaryDirectory(prefix="pilot-",ignore_cleanup_errors=True) as folder:
        path = Path(folder)/"window.png"
        vision.capture(vision.target(whole,own)).save(str(path))
        try:
            return _answer(path,language,aloud)
        except addons.Trouble as trouble:
            return str(trouble)
