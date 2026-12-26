"""What Pilot learns from use: taught commands, facts about the user and looked-up topics.

Everything is kept in learned.json and Library on this PC. The language model itself never changes.
"""
from datetime import date
import difflib
import json
from pathlib import Path
import re
import threading
import time
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request

import commands
import everyday
import extras
import pc
import smarthome
import windows
from everyday import request as everyday_request
from organizer import number, request as local_request
from outside import urlopen

BASE = Path(__file__).resolve().parent
LOCK = threading.RLock()
EMPTY = {"facts":[],"commands":{},"apps":[],"sites":[],"topics":{},"heard":[]}
CANT = "I don't know how to do that yet. Tell me the steps and I'll remember, or say never mind."


def load():
    try:
        saved = json.loads((BASE/"learned.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):
        saved = {}
    return {k:saved[k] if isinstance(saved,dict) and isinstance(saved.get(k),type(v)) else type(v)() for k,v in EMPTY.items()}


def change(edit):
    """Apply one edit and save it without ever leaving a half-written file."""
    with LOCK:
        data = load()
        result = edit(data)
        tmp = BASE/"learned.tmp"
        tmp.write_text(json.dumps(data,indent=1,ensure_ascii=False),encoding="utf-8")
        tmp.replace(BASE/"learned.json")
        return result


def key_of(text):
    text = re.sub(r"[^\w\s']"," ",text.lower().replace("’","'"))
    return re.sub(r"^(?:please|can you|could you) | please$",""," ".join(text.split()))


# Steps -----------------------------------------------------------------------

_BAD_APP = re.compile(r"\b(?:uninstall|remove|setup|installer|readme|read me|help|manual|documentation|website|release notes|repair|reset)\b",re.I)
_SITE = re.compile(r"(?:(?:open|go to|visit|show me) )(?:the )?(?:website |site |page )?(?:https?://)?(?:www\.)?((?:[a-z0-9](?:[a-z0-9-]{0,40})\.)+[a-z]{2,12})/?",re.I)
_MODS = {"control":"ctrl","ctrl":"ctrl","alt":"alt","shift":"shift","windows":"win","win":"win"}
_KEYNAMES = {"escape":"esc","page up":"pageup","page down":"pagedown","dot":".","period":".","comma":",","slash":"/"}
_APPS = "youtube|google docs|google sheets|gmail|chrome|edge|teams|word|excel|powerpoint|outlook|spotify|discord|vlc"
_KEYS = re.compile(r"(?:press |hit )(?:the )?((?:(?:control|ctrl|alt|shift|windows|win)(?: key)?(?: ?\+ ?|[ -]| and ))+)?"
                   r"([a-z0-9]|[./,;'\[\]=+-]|f(?:[1-9]|1[0-2])|enter|tab|escape|delete|space|home|end|page up|page down|left|right|up|down|dot|period|comma|slash)"
                   r"(?: in ("+_APPS+r"))?",re.I)


def find_app(name):
    """The Start menu or built-in app that best fits a spoken name, as a command."""
    name = re.sub(r"^(?:the|my) | (?:app|application|program)$","",key_of(name))
    if not name:
        return None
    exact = commands.direct("open "+name)
    if exact:
        return exact
    choices = [c[5:] for c in [*commands.COMMANDS,*commands.SHORTCUTS] if c.startswith("open ") and not _BAD_APP.search(c)]
    words = set(name.split())
    inside = [c for c in choices if words <= set(key_of(c).split())]
    if inside:
        return "open "+min(inside,key=len)
    near = difflib.get_close_matches(name,choices,1,.82)
    return "open "+near[0] if near else None


def resolve(text):
    """Turn one spoken step into something Pilot can already do, or None."""
    text = re.sub(r"\s+dot\s+",".",text.strip().rstrip(".!?, "),flags=re.I)
    text = re.sub(r"^(?:(?:then|and|just|please|you should|you|i want you to|to)\s+)+","",text,flags=re.I)
    planned = everyday.later(text)
    if planned and planned[0] and later_steps(planned[0]):
        return "plan",planned
    import papers
    found = papers.request(text)
    if found:
        return "paper", found
    import mail
    found = mail.request(text)
    if found:
        return "mail", found
    closing = windows.request(text)
    if closing is not None:
        return "close",closing
    m = _SITE.fullmatch(text)
    if m:
        return "site", m[1].lower()
    try:
        cmd = commands.direct(text)
    except ValueError:
        return None
    if cmd:
        return "command", cmd
    m = _KEYS.fullmatch(text)
    if m:
        keys = [_MODS[k.lower()] for k in re.findall(r"control|ctrl|alt|shift|windows|win",m[1] or "",re.I)]
        last = m[2].lower()
        return ("appkeys" if m[3] else "keys"), [*dict.fromkeys(keys),_KEYNAMES.get(last,last)]+([m[3].lower()] if m[3] else [])
    m = re.fullmatch(r"open the (.+) settings page",text,re.I)
    if m:
        import skills
        page = skills.SETTINGS.get(m[1].lower())
        return ("settings","ms-settings:"+page[0]) if page else None
    found = everyday_request(text) or local_request(text)
    if found and found[0] != "say":
        return "tool", found
    found = pc.request(text)
    if found:
        return "pc", found
    import briefing
    if briefing.requested(key_of(text)):
        return "briefing", None
    found = extras.request(text)
    if found:
        return "extra", found
    found = extras.play(text)
    if found:
        return "extra", found
    import background
    found = background.request(text)
    if found:
        return "research", found
    m = re.fullmatch(r"(?:open|launch|start|run) (.{2,60})",text,re.I)
    app = find_app(m[1]) if m else None
    return ("command",app) if app else None


def later_steps(what):
    """The steps of something planned for later, which may be a taught phrase."""
    return taught(what) or split_steps(what)[0]


def split_steps(text):
    """Split "open X and set volume to 60" into steps. Returns (steps, first unknown step)."""
    text = text.strip().rstrip(".!?")
    if resolve(text):
        return [text], None
    again = re.fullmatch(r"(.{3,30}?) (twice|(\w+) times)",text,re.I)  # "Zoom in twice."
    if again:
        import commands
        once, times = commands.direct(again[1]), 2 if again[2].lower()=="twice" else number(again[3].lower())
        if once in commands.KEYS and once not in ("close window","lock computer","private window","record screen","take screenshot") and 1<=times<=6:
            return [again[1]]*times, None
    both = re.fullmatch(r"(open|close|launch|start) (.{2,40}?),? and (?!then\b|open\b|close\b)(.{2,40})",text,re.I)  # "Open Word and Excel."
    if both and all(resolve(f"{both[1]} {name}") for name in both.groups()[1:]) and not resolve(both[3]):
        return [f"{both[1]} {name}" for name in both.groups()[1:]], None
    steps, _unknown = [], None
    pieces = [p for p in re.split(r"\s*(?:,\s*(?:and\s+)?(?:then\s+)?|\s+and\s+then\s+|\s+and\s+|\s+then\s+|\.\s+)",text) if p and p.strip()]
    while pieces:
        # A step may itself contain "and", such as "add task buy milk and eggs".
        for n in range(len(pieces),0,-1):
            part = " and ".join(pieces[:n])
            if resolve(part):
                steps.append(part)
                pieces = pieces[n:]
                break
        else:
            return [], pieces[0]
    return (steps,None) if 0<len(steps)<=6 else ([],text)


_ENDS = re.compile(r"\b(?:cancel|clear|delete|remove|empty|erase|stop|end|get rid|drop|forget|take|off|cross|scrap|kill|done|finished|got|bought|grabbed|picked up|have enough|don't need|no longer|never ?mind|leave)\b",re.I)


_UNDO = re.compile(r"\b(?:cancel|delete|remove|erase|undo|stop|get rid|drop|forget|take (?:it |that )?back|no longer|wrong|mistake)\b",re.I)


def _counted(amount, said):
    """Whether the user really said this number. One may also be "a glass"."""
    words = re.findall(r"\d+(?:\.\d+)?|[a-z]+",said.replace(",",""))
    return amount==1 or any(float(w)==amount if w[0].isdigit() else amount in (number(w),number(w+" "+after)) for w,after in zip(words,[*words[1:],""]))


def _own_words(value, said):
    """Names, songs and list items must come from the user, never from the model's own examples."""
    name, details = value
    if name in ("list_add","list_remove"):
        named = [part for part in re.split(r",| and ",details[1]) if part.strip()]
    elif name=="tube":
        named = [details[1]] if details[0] in ("play","search") else []
    elif name=="play":
        named = [details[0]]
    elif name in ("habit_add","habit_done","habit_read","habit_drop","birthday_add","birthday_read","birthday_drop","card_add","snippet_add","snippet_paste","snippet_drop",
                  "layout_save","layout_use","layout_drop","zip","spell","meaning","recipe","cook_with","far","morse","qr","apptime","pack","their_time","event_add","event_drop","event_move","event_until","link_open","app_volume","map","close_all","rename","copy_file","press_name"):
        named = [d for d in details if isinstance(d,str) and d and (name,d)!=("layout_save","usual")]
    elif name=="teams":
        named = details[0]
    elif name=="solve":
        return bool(re.search(r"\d",said)) and "x" in details  # An equation can't be made up.
    elif name in ("alike","spent"):
        named = [d for d in details[1:] if d]
    elif name in ("trip","loan","saving","bmi","figures"):
        numbers = {float(x) for x in re.findall(r"\d+(?:\.\d+)?",said.replace(",",""))}
        return len(numbers)>=2  # These need figures the user gave.
    elif name in ("spend","water_add"):
        if not _counted(details[0],said):
            return False
        named = [details[2]] if name=="spend" and details[2] else []
    elif isinstance(details,dict):
        named = [details[k] for k in ("title","label","text","city","query") if details.get(k)]
    else:
        named = []
    return all(_terms(part) & _terms(said) for part in named)


def _own_mail(value, question, said):
    """The person and the message must be the user's. Only what they asked for may happen to an email."""
    verb, *details = value
    if verb in ("write","reply","change","draft","drop"):
        if not re.search(r"\b(?:e-?mail|mail|write|reply|respond|answer|send|tell|message|draft|back)\b",said):
            return False
        named = [d for d in details if d]
        return all(_terms(d) & _terms(said) for d in named)
    if verb=="act":
        return bool(re.search(r"\b(?:archive|delete|trash|bin|star|rid|remove|important|(?:un)?read|away)\b",question,re.I)) and all(_terms(d) & _terms(said) for d in details[1:])
    return all(_terms(d) & _terms(said) for d in details if isinstance(d,str))


def interpret(question, wanted, last=""):
    """Requests the language model rewrote, or [] if they go beyond what the user said."""
    steps, _ = split_steps(wanted.strip().rstrip(";."))
    said = question.lower()+" "+last.lower()  # "Make it 15" is about what was done just before.
    ends = _ENDS.search(question)
    for step in steps:
        kind, value = resolve(step)
        if kind=="command":
            if not commands.routine([value]) or value.startswith("open ") or value in ("turn off screen","sleep computer","lock computer"):
                if not grounded(said,[value]):
                    return []
        elif kind=="close":
            if value and not _terms(value) & _terms(said):
                return []
        elif kind=="pc":
            if isinstance(value,tuple) and value[0] in ("window","file","move","app","store") and not _terms(value[2 if value[0]=="window" else 1]) & _terms(said):
                return []
        elif kind in ("tool","extra"):
            if not _own_words(value,said):
                return []
            if value[0] in ("cancel_schedule","complete_task","list_clear","list_remove") and not ends:
                return []
            if value[0] in ("habit_drop","birthday_drop","snippet_drop","layout_drop","card_drop","spend_undo","water_undo","apptime_drop") and not _UNDO.search(question):
                return []
        elif kind=="plan":
            if not interpret(question,value[0],last):
                return []
        elif kind=="paper":
            if not _terms(value[1].replace("*","")) & _terms(said):
                return []
        elif kind=="mail":
            if not _own_mail(value,question,said):
                return []
        elif kind!="briefing":  # Key presses, websites and settings pages are never guessed.
            return []
    return steps


def describe(steps):
    names = []
    for step in steps:
        kind, value = resolve(step) or ("",step)
        names.append("go to "+value if kind=="site" else step if kind in ("keys","appkeys","settings") else value if kind=="command" else value[0]+" "+everyday.when(value) if kind=="plan" else step)
    return ", then ".join(names)


# The Run box, the power menu and permanent deletion. These are the only taught keys that ask each time.
_LOSES = re.compile(r"win (?:shift )?[rx]|(?:ctrl )?(?:shift )?delete|alt f4 enter")


def uninstaller(cmd):
    """Uninstallers and the few commands that can lose work. These always ask first."""
    return cmd in pc.RISKY or cmd.startswith("open ") and bool(re.search(r"\b(?:uninstall\w*|remove|repair|reset|setup)\b",cmd,re.I))


def known_site(site):
    return site in load()["sites"]


def trust_site(site):
    change(lambda d: site in d["sites"] or d["sites"].append(site))


def risky(steps):
    """Whether steps need a spoken confirmation each time."""
    trusted = load()["apps"]
    for step in steps:
        kind, value = resolve(step) or ("",None)
        if kind=="plan" and not risky(later_steps(value[0])):
            continue
        if kind=="extra" and value[0]=="home" and smarthome.risky(value[1]):
            return True  # Unlocking a door is asked about every time.
        if kind in ("site","tool","settings","pc","extra","briefing","mail","paper","research"):  # An email is always read out before it is sent.
            continue
        if kind in ("keys","appkeys") and not _LOSES.fullmatch(" ".join(value[:-1] if kind=="appkeys" else value)):
            continue
        if kind=="close" or kind=="command" and (value in trusted or not uninstaller(value)):
            continue
        return True
    return False


# Taught commands ---------------------------------------------------------------

_RESERVED = re.compile(r"(?:yes )?confirm|cancel|stop.*|never mind|nevermind|wait|hold on|go to sleep|goodbye|snooze.*|yes|no|okay|ok|pilot")


def problem(phrase):
    """Why a phrase can't be taught, or None."""
    key = key_of(phrase)
    if not 1<=len(key.split())<=10 or len(key)<3:
        return "Please choose a phrase of one to ten words."
    if _RESERVED.fullmatch(key):
        return "That phrase is already used to control me."
    if windows.request(phrase) is not None:
        return "I already do something when you say that. Please pick another phrase."
    import mail
    if mail.request(phrase):
        return "I already do something when you say that. Please pick another phrase."
    try:
        built_in = commands.direct(phrase) or everyday_request(phrase) or local_request(phrase) or pc.request(phrase) or extras.request(phrase)
    except ValueError:
        built_in = True
    return "I already do something when you say that. Please pick another phrase." if built_in else None


def teach(phrase, steps, confirmed=True):
    """Save a phrase. Only a spoken confirmation lets its apps open without asking again."""
    def edit(data):
        data["commands"].pop(key_of(phrase),None)
        data["commands"][key_of(phrase)] = steps
        for step in steps if confirmed else []:
            kind, value = resolve(step) or ("",None)
            if kind=="command":
                trust(value,data)
    change(edit)
    global _latest
    _latest = (key_of(phrase),time.monotonic())


_latest = ("",0)
_heard = ("",0)


def hear(said, steps, last=""):
    """Keep how the user words things. Follow-ups, emails and private numbers are left out."""
    global _heard
    kinds = [(resolve(s) or ("",))[0] for s in steps]
    if last and len(said.split())<4 or not 2<=len(said.split())<=20 or "mail" in kinds or _SECRET.search(said):
        return
    def edit(data):
        data["heard"] = [h for h in data["heard"] if key_of(h[0])!=key_of(said)][-149:]+[[said[:160],steps]]
    change(edit)
    _heard = (key_of(said),time.monotonic())


def wrong(key):
    """Drop what was just learned when the user says it was not what they meant."""
    global _heard
    said, when = _heard
    if not said or time.monotonic()-when>60 or not re.fullmatch(r"(?:no,? )?(?:that's|that is|that was|you got (?:it|that))? ?(?:wrong|not right|not it|not what i (?:meant|said|asked(?: for)?|wanted))|no,? not that|(?:no,? )?i didn't (?:mean|say|ask for) that",key.replace("’","'")):
        return False
    change(lambda d: d.update(heard=[h for h in d["heard"] if key_of(h[0])!=said]))
    _heard = ("",0)
    return True


def similar(text, most=4):
    """The user's own earlier requests that sound most like this one."""
    words = _terms(text)
    found = [(len(words & _terms(said))/max(1,len(words | _terms(said))),said,steps) for said,steps in (h for h in load()["heard"] if isinstance(h,list) and len(h)==2)]
    return [(said,steps) for score,said,steps in sorted(found,key=lambda f:f[0])[-most:] if score>=.3]


def trust(cmd, data=None):
    """After one confirmation, a Start menu app opens without asking again."""
    if cmd not in commands.SHORTCUTS:
        return
    if data is None:
        if cmd not in load()["apps"]:
            change(lambda d: d["apps"].append(cmd))
    elif cmd not in data["apps"]:
        data["apps"].append(cmd)


def taught(text):
    known = load()["commands"]
    key = key_of(text)
    if key not in known:
        near = difflib.get_close_matches(key,known,1,.9)
        if not near:
            return None
        key = near[0]
    return known[key]


def lesson(text):
    """Parse "When I say movie time, open Netflix": (phrase, steps, unknown step) or None."""
    m = re.match(r"(?:(?:when|whenever|if|every time) i say|learn that|teach yourself that) (.+)",text.strip(),re.I)
    if not m:
        return None
    rest = m[1].strip()
    quoted = re.match(r"[\"“'‘](.+?)[,.]?[\"”'’],? (.+)",rest)
    options = [quoted.groups()] if quoted else []
    options += [(rest[:c.start()],rest[c.end():]) for c in re.finditer(r",\s*",rest)]
    options += [(rest[:c.start()],rest[c.end():]) for c in re.finditer(r"\s+",rest)]
    for phrase, steps in options:
        steps = re.sub(r"^(?:i mean|it means|that means|means|i want you to|you should|you|then|please|to)\s+","",steps,flags=re.I)
        found, _ = split_steps(steps)
        if found:
            return phrase.strip(" ,."), found, None
    phrase, steps = options[0] if options else (rest,"")
    return phrase.strip(" ,."), [], split_steps(steps)[1] or steps


# Facts about the user ----------------------------------------------------------

_SECRET = re.compile(r"\b(?:passwords?|passcode|pin|card|cvv|bank|account number|social security|passport|login|secret)\b|\d{4,}",re.I)
_OPEN_ENDED = re.compile(r"\b(?:it|that|this|you|your|them|him|her|when|how|what|if|to)\b",re.I)
_OWN = re.compile(r"(?:my (?:name|(?:favou?rite|best) [\w ]{2,30}|birthday|job|(?:dog|cat|wife|husband|partner|son|daughter|boss|sister|brother)(?:'s name)?)(?: is|'s) .+|"
                  r"i(?:'m| am) (?:allergic to|from|vegetarian|vegan|left[- ]handed|learning|studying|a |an ).*|"
                  r"i (?:really )?(?:love|like|hate|dislike|prefer|enjoy|play|work (?:as|at|in|for)|live in|study) .+)",re.I)


def mirror(fact):
    """Say a fact back: "my dog is Rex" becomes "your dog is Rex"."""
    swap = {"i":"you","i'm":"you're","my":"your","me":"you","am":"are","mine":"yours","i've":"you've","myself":"yourself"}
    return re.sub(r"[A-Za-z']+",lambda m:swap.get(m[0].lower(),m[0]),fact)


def add_fact(fact):
    fact = fact.strip(" .!,")[:200]
    if not fact or _SECRET.search(fact):
        return "I won't store passwords, long numbers or bank details."
    topic = re.match(r"my [\w' ]+?(?= is\b|'s\b)|i live in\b|call me\b",fact,re.I)
    def edit(data):
        same = topic and topic[0].lower()
        data["facts"] = [f for f in data["facts"] if key_of(f)!=key_of(fact) and not (same and f.lower().startswith(same))][-59:]+[fact]
    change(edit)
    return "I'll remember that "+mirror(fact)+"."


def notice(text):
    """Quietly keep clear statements the user makes about themselves in conversation."""
    text = text.strip(" .!").replace("’","'")
    if len(text.split())<=14 and _OWN.fullmatch(text) and not _SECRET.search(text):
        rest = re.sub(r"^(?:my .+?(?: is|'s)|i(?:'m| am)|i (?:really )?\w+(?: (?:as|at|in|for)\b)?)\s*","",text,flags=re.I)
        if not _OPEN_ENDED.search(rest):
            return add_fact(text)


def about_user():
    facts = load()["facts"][-30:]
    return "What the user has told you about themselves: "+". ".join(facts)+"." if facts else ""


# Looking things up ---------------------------------------------------------------

_STOP = set("the and for who what when where why how was were is are did does do of in on to a an me about tell many much long tall old year".split())


def _wiki(path, **params):
    url = "https://en.wikipedia.org/w/"+path+"?"+urlencode(params)
    for pause in (.6,1.5,None):  # Wikipedia's servers now and then fail for a moment.
        try:
            with urlopen(Request(url,headers={"User-Agent":"PilotVoiceAssistant/1.0"}),timeout=6) as response:
                return json.loads(response.read(3_000_000))
        except HTTPError as error:
            wait = str(error.headers.get("Retry-After","")) if error.headers else ""
            if error.code==429 and wait.isdigit():  # Wait as long as we were asked to, or give up.
                pause = int(wait)+.5 if pause and int(wait)<=5 else None
            elif error.code<500:
                raise
            if pause is None:
                raise
            time.sleep(pause)


def _terms(text):
    return {w[:6] for w in re.findall(r"\w+",text.lower()) if w not in _STOP and len(w)>1}


def passages(article, question, limit=2600):
    """The introduction and the paragraphs that share most words with the question."""
    parts = [p.strip() for p in article.split("\n") if len(p.strip())>60]
    if not parts:
        return article[:limit]
    wanted = _terms(question)
    ranked = sorted(parts[1:],key=lambda p:-len(wanted & _terms(p[:900])))
    text = parts[0][:1000]
    for part in ranked[:4]:
        if len(text)<limit:
            text += "\n"+part[:min(800,limit-len(text))]
    return text


_DIGITS = dict(zip("one two three four five six seven eight nine ten".split(),"1 2 3 4 5 6 7 8 9 10".split()))


def _numbers(text):
    return {_DIGITS.get(w,w) for w in re.findall(r"\w+",text.lower()) if w.isdigit() or w in _DIGITS}


def best_title(topic, titles):
    """The closest title. Formula 2 must never answer a question about Formula 1."""
    year = re.compile(r"\b(?:1[0-9]|20)\d\d\b")
    allowed = set(year.findall(topic)) or {str(date.today().year)}
    titles = [t for t in titles if _terms(topic) & _terms(t) and set(year.findall(t))<=allowed]
    fits = [t for t in titles if _numbers(topic)<=_numbers(t)] or [t for t in titles if not _numbers(t) and not _numbers(topic)-{n for n in _numbers(topic) if len(n)==4}]
    return max(fits,key=lambda t:(len(_terms(topic) & _terms(t))/(1+len(_terms(t)|_terms(topic))),-titles.index(t))) if fits else None


_FACTUAL = re.compile(r"(?:and |so |tell me |do you know )*(?:who|when|where|how (?:tall|old|many people|much (?:does|do|is|are) (?!my|your|it\b|this|that))|"
                      r"what(?:'s| is| was| are| were)? (?:the )?(?:price|cost|score|population|capital|height|age|year|date|latest|newest|current|name of))\b",re.I)


def factual(question):
    """Questions about the world whose answers the model tends to make up."""
    return bool(_FACTUAL.match(question.strip())) and not re.search(r"\b(?:you|your|yourself)\b",question,re.I)


def is_question(text):
    return bool(re.match(r"(?:and |so )?(?:who|what|when|where|why|how|which|is|are|was|were|does|did|do|should)\b|what's|who's",text.strip().replace("’","'"),re.I))


def _slug(title):
    return "Learned-"+(re.sub(r"[^\w-]+","-",title).strip("-")[:60] or "topic")+".md"


class Unreachable(Exception):
    """The internet or the website is down, which is not the same as finding nothing."""


_MOVING = re.compile(r"\b(?:price|cost|score|worth|how much)\b",re.I)


def research(topic, question):
    """Read an encyclopedia article and, for anything current, dated news headlines."""
    if is_question(topic):  # "who wrote the novel Piranesi?" is searched as "novel Piranesi".
        topic = re.sub(r"^(?:who|what|when|where|which|how \w+)(?:'s)?\s+(?:\w+\s+)?(?:the )?","",topic.strip(" ?."),flags=re.I) or topic
    year = re.search(r"\b(?:1[0-9]|20)\d\d\b",question)
    if year and year[0] not in topic:
        topic = f"{year[0]} {topic}"
    import skills
    current = skills.timely(question)
    article = headlines = ""
    down = None
    if not (current and _MOVING.search(question)):  # An encyclopedia has outdated prices and scores.
        try:
            article = look_up(topic,question,fresh=current)
        except Unreachable as error:
            down = error
    if current:
        try:
            headlines = skills.news(topic if len(topic.split())>1 else question.strip(" ?."))
        except (OSError,ValueError):
            pass
    if down and not headlines:
        raise down
    return "\n".join(filter(None,(f"Today is {date.today():%d %B %Y}.\n"+article if article else "",headlines and "News headlines, newest first. Prefer these if the article is older:\n"+headlines))) or None


def look_up(topic, question, fresh=False):
    """Read about a topic, keep it in Library and return it. None if nothing was found."""
    topic = topic.strip(" .")[:80]
    known = None if fresh else load()["topics"].get(topic.lower())
    if known and Path(known).name==known and known.startswith("Learned-") and (BASE/"Library"/known).is_file():
        saved = (BASE/"Library"/known).read_text(encoding="utf-8")
        if _terms(question)-_terms(topic) <= _terms(saved):
            return saved
    try:
        hits = _wiki("rest.php/v1/search/page",q=topic,limit=8)["pages"] or _wiki("rest.php/v1/search/page",q=question,limit=8)["pages"]
        hits = [h for h in hits if "disambiguation" not in (h.get("description") or "")]
        title = best_title(topic,[h["title"] for h in hits])
        if not title:
            return None
        pages = _wiki("api.php",action="query",prop="extracts",explaintext=1,redirects=1,format="json",titles=title)["query"]["pages"]
        page = next(iter(pages.values()))
        title, text = page["title"], passages(page.get("extract") or "",question)
    except OSError as error:
        raise Unreachable from error
    except (ValueError,KeyError,StopIteration):
        return None
    if not text.strip():
        return None
    note = (f"{title}. Looked up {date.today().isoformat()} for the question: {question[:200]}\n{text}\n"
            f"Source: Wikipedia, CC BY-SA 4.0. https://en.wikipedia.org/wiki/{quote(title.replace(' ','_'))}\n")
    try:
        (BASE/"Library").mkdir(exist_ok=True)
        (BASE/"Library"/_slug(title)).write_text(note,encoding="utf-8")
        change(lambda d: d["topics"].update({topic.lower():_slug(title)}))
    except OSError:
        pass
    return note


def private(question, topic, notes):
    """Never send a question online when it is about the user or already in their own notes."""
    if re.search(r"\b(?:my|our|me|mine|i|i'm|we)\b",re.sub(r"^(?:can you |could you )?(?:please )?(?:tell|show|give) me ","",question.lower())):
        return True
    own = "\n".join(line for line in notes.split("\n") if not line.startswith("Learned-"))
    words = _terms(topic)
    return bool(words) and words <= _terms(own)


# Keeping the language model honest ------------------------------------------------

_DEMAND = re.compile(r"(?:(?:can|could|will|would) you |please )*(?:open|close|launch|run|delete|empty|install|uninstall|download|rename|print|email|text|send|buy|"
                     r"order|connect|disconnect|enable|disable|restart|reboot|shut down|turn (?:on|off)|switch (?:on|off)|book (?:me|a|an|the)|"
                     r"(?:set|change|move|copy|clean|update|charge) (?:my|the|this|up my))\b",re.I)
_WORDS = {"volume up":"loud|louder|volume|sound|turn.* up","volume down":"quiet|quieter|soft|softer|lower|volume|sound|turn.* down",
          "mute":"mute|unmute|silence|sound|volume","play pause":"play|pause|resume|unpause|(?:carry|keep|go) on|continue","next track":"next|skip","previous track":"previous|last|back",
          "scroll up":"scroll|page","scroll down":"scroll|page","new tab":"tab","close tab":"tab","next tab":"tab","previous tab":"tab","reopen tab":"tab",
          "switch windows":"switch|window|windows|app|apps","show desktop":"desktop","maximize window":"maximi[sz]e|full ?screen|bigger","minimize window":"minimi[sz]e|hide",
          "close window":"(?:close|shut|quit|exit)","snap left":"left","snap right":"right","zoom in":"zoom|bigger|larger","zoom out":"zoom|smaller",
          "refresh":"refresh|reload","go back":"back|previous","go forward":"forward","go to top":"top|start|beginning","go to bottom":"bottom|end","bookmark page":"bookmark|favou?rites?","print page":"print","private window":"private|incognito","record screen":"record|recording","full screen":"full ?screen","next result":"next|again","new line":"line|paragraph","delete last word":"delete|erase","clear browsing data":"history|cache|cookies|browsing","address bar":"address|url","find":"find|search",
          "copy":"copy","paste":"paste","undo":"undo","redo":"redo","select all":"select|everything","save":"save","press enter":"enter","press escape":"escape",
          "press tab":"press tab|tab key","backspace":"backspace","take screenshot":"screenshot|screen shot|(?:picture|photo|image|snap|shot|capture|grab)\\b.*\\b(?:screen|this)","task manager":"task manager","lock computer":"lock|secure",
          "click":"click","right click":"right.click","double click":"double.click","open browser":"browser|internet|web|edge","open file explorer":"explorer|files",
          **pc.SIMPLE,"open settings":"settings","open twitter":"twitter|x","open wifi settings":"(?:wi-?fi).*settings|settings.*(?:wi-?fi)"}


def grounded(text, actions):
    """Whether the user's own words ask for every action the model chose."""
    text = text.lower()
    if "mute" in actions and re.search(r"\b(?:mic|microphone|myself|me)\b|\bin (?:"+_APPS+r"|zoom)\b",text):
        return False  # Muting the speakers is not muting a microphone or a call.
    for action in actions:
        words = _WORDS.get(action)
        if not words:
            name = action.removeprefix("open ").replace("wifi","wi-?fi")
            words = re.escape(name).replace("wi\\-\\?fi","wi-?fi")
            if name.endswith(" settings"):
                part = re.escape(name.removesuffix(" settings"))
                words = f"{part}.*settings?|settings?.*{part}"
        if not re.search(r"\b(?:"+words+r")\b",text):
            return False
    return True


def demand(text):
    return bool(_DEMAND.match(text.strip()))


# Spoken requests about learning ----------------------------------------------------

def overview():
    data = load()
    parts = []
    if data["facts"]:
        parts.append("You told me "+", ".join(mirror(f) for f in data["facts"][-8:]))
    if data["commands"]:
        parts.append("You taught me "+", ".join(list(data["commands"])[-8:]))
    if data["topics"]:
        parts.append("I looked up "+", ".join(list(data["topics"])[-5:]))
    return ". ".join(parts)+"." if parts else "Nothing yet. Say, remember that, or, when I say movie time, open YouTube."


def forget(what):
    key = key_of(what)
    words = _terms(re.sub(r"\b(?:i|i'm|my|you|your|am|command|phrase)\b"," ",key))
    def edit(data):
        gone = [c for c in data["commands"] if c==key]
        for c in gone:
            del data["commands"][c]
        facts = [f for f in data["facts"] if words and words <= _terms(f)]
        data["facts"] = [f for f in data["facts"] if f not in facts]
        topics = [t for t in data["topics"] if words and words == _terms(t)]
        for name in {data["topics"].pop(t) for t in topics}:
            if Path(name).name==name and name.startswith("Learned-"):
                (BASE/"Library"/name).unlink(missing_ok=True)
        return len(gone)+len(facts)+len(topics)
    return "Forgotten." if change(edit) else "I don't have anything like that."


def forget_everything():
    import reflex
    reflex.forget()
    def edit(data):
        for name in set(data["topics"].values()):
            if Path(name).name==name and name.startswith("Learned-"):
                (BASE/"Library"/name).unlink(missing_ok=True)
        for k,v in EMPTY.items():
            data[k] = type(v)()
    change(edit)
    return "I've forgotten everything I learned. Your own notes and reminders are still here."


def manage(text):
    """Remember, list and forget: a spoken reply or None."""
    t = text.strip().rstrip(".!?").replace("’","'")
    key = key_of(t)
    if key in ("what have you learned","what do you know about me","what do you remember","what have i taught you","what did i teach you",
               "list my commands","what do you remember about me","what have you learned about me"):
        return overview()
    if _latest[0] and time.monotonic()-_latest[1]<120 and key in ("forget that","that's wrong","that is wrong","no that's wrong","that's not right","that's not what i meant","don't remember that","undo that","wrong"):
        forget(_latest[0])
        return "Sorry about that. I've forgotten it. Tell me what it should do instead: when I say, and then the steps."
    m = re.fullmatch(r"(?:please )?(?:remember|don't forget) (?:that )?((?:i|i'm|i've|my|we|our)\b.+)|(?:please )?remember that (.+)",t,re.I)
    if m:
        return add_fact(m[1] or m[2])
    m = re.fullmatch(r"(my name is (?!hard|easy|so|very|too|not|on|in|really|difficult|long|short|the|always|never|often|also)[\w' -]{2,40}|call me (?!and\b)[\w' -]{2,40})",t,re.I)
    if m and not re.search(r"\b(?:when|at|in|a|later|back)\b",t,re.I):
        import planner
        return planner.do_set_name(m[1][8:].strip().title()) if m[1].lower().startswith("call me") else add_fact(m[1])
    m = re.fullmatch(r"forget (?:that |about |what you (?:learned|know) about |the (?:command|phrase) |how to )(.+)",t,re.I)
    if m:
        return forget(m[1])
    # Answer here: the language model would say "sure" without forgetting anything.
    m = re.fullmatch(r"forget (?!(?:it|that|this|about it|our conversation)$)(.+)",t,re.I)
    if m:
        return forget(m[1])
