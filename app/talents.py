"""A diary, countdowns, characters, and asking for stories and translations."""
from contextlib import closing
from datetime import date, timedelta
import re

import organizer
import prefs
from organizer import NUMBERS, TENS

# Diary ---------------------------------------------------------------------------


def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS diary (id INTEGER PRIMARY KEY, day TEXT, entry TEXT, gone INTEGER DEFAULT 0)")
    return con


def do_diary_add(text):
    text = text.strip()
    text = text[:1].upper()+text[1:2000]
    with closing(_db()) as con:
        con.execute("INSERT INTO diary(day,entry) VALUES (?,?)",(date.today().isoformat(),text))
    return "It's in your diary."


def entries(day=None):
    with closing(_db()) as con:
        return con.execute("SELECT day,entry FROM diary WHERE gone=0"+(" AND day=?" if day else "")+" ORDER BY id DESC LIMIT 50",(day,) if day else ()).fetchall()


def do_diary_read(when=""):
    day = None
    if when:
        found = the_day(when,back=True)
        if not found:
            return "I didn't catch which day."
        day = found.isoformat()
    rows = entries(day)
    if not rows:
        return "You wrote nothing that day." if day else "Your diary is empty. Say, dear diary, and then what happened."
    day = rows[0][0]
    written = [entry for d,entry in reversed(rows) if d==day]
    return f"{_said(date.fromisoformat(day))}. "+" ".join(e.rstrip(".")+"." for e in written)[:900]


def do_diary_drop():
    with closing(_db()) as con:
        row = con.execute("SELECT id,entry FROM diary WHERE gone=0 ORDER BY id DESC").fetchone()
        if row:
            con.execute("UPDATE diary SET gone=1 WHERE id=?",row[:1])  # A misheard word must not lose it for good.
    return f"Took this out of your diary: {row[1][:80]}" if row else "Your diary is empty."


# Dates ---------------------------------------------------------------------------

MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
FEASTS = {"christmas":(12,25),"christmas day":(12,25),"christmas eve":(12,24),"new year":(1,1),"new year's":(1,1),"new years":(1,1),"new year's day":(1,1),"new year's eve":(12,31),"halloween":(10,31),"valentine's day":(2,14),"valentines day":(2,14)}
_ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split()


def _easter(year):
    a, b, c = year%19, year//100, year%100
    d = (19*a+b-b//4-(b-(b+8)//25+1)//3+15)%30
    e = (32+2*(b%4)+2*(c//4)-d-c%4)%7
    f = d+e-7*((a+11*d+22*e)//451)+114
    return date(year,f//31,f%31+1)


def _number(word):
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?",word)
    if m:
        return int(m[1])
    tens, _, unit = word.replace("-"," ").partition(" ")
    if tens in ("twenty","thirty") and unit in _ORDINALS[:9]:
        return TENS[tens]+_ORDINALS.index(unit)+1
    if tens in ("twenty","thirty") and unit in NUMBERS[1:10]:
        return TENS[tens]+NUMBERS.index(unit)
    return 30 if word=="thirtieth" else _ORDINALS.index(word)+1 if word in _ORDINALS else NUMBERS.index(word) if word in NUMBERS else 0


def the_day(text, back=False, today=None):
    """The next date with this name, or the last one for the diary. None if it isn't one."""
    today = today or date.today()
    key = re.sub(r"^(?:on |the |next |this |last |from )+","",text.lower().replace("’","'").strip(" .!?,"))
    near = {"today":0,"yesterday":-1,"tomorrow":1}
    if key in near:
        return today+timedelta(days=near[key])
    if key in DAYS:
        ahead = (DAYS.index(key)-today.weekday())%7
        return today+timedelta(days=(ahead-7) if back else (ahead or 7))
    if key=="easter":
        return next(d for d in map(_easter,(today.year,today.year+1)) if d>=today)
    if key in ("my birthday","birthday"):
        import learning
        fact = next((m[1] for f in reversed(learning.load()["facts"]) if (m := re.match(r"my birthday(?: is|'s) (?:on )?(.+)",f.replace("’","'"),re.I))),"")
        return the_day(fact,today=today) if fact and "birthday" not in fact.lower() else None
    month, day = FEASTS.get(key,(0,0))
    if not month:
        names = "|".join(MONTHS)
        if re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)|(?:(?:twenty|thirty)[- ])?(?:"+"|".join(_ORDINALS)+r")|thirtieth",key):  # "The thirty first": the next one there is.
            first = today.replace(day=1)
            for ahead in range(1 if back else 0,14):
                month = first.month-1+(-ahead if back else ahead)
                try:
                    found = date(first.year+month//12,month%12+1,_number(key))
                except ValueError:
                    continue
                if (found<=today) if back else (found>=today):
                    return found
            return None
        m = re.fullmatch(rf"({names})(?: the)? ([\w-]+(?: [a-z]+)?)()|([\w-]+(?: (?!of\b)[a-z]+)?)(?: of)? ({names})",key)
        if not m:
            return None
        month, day = MONTHS.index(m[1] or m[5])+1, _number(m[2] or m[4])
    for year in ((today.year,today.year-1) if back else range(today.year,today.year+9)):
        try:
            found = date(year,month,day)
        except ValueError:
            continue
        if (found<=today) if back else (found>=today):
            return found


def _said(day):
    return f"{day:%A}, {day:%B} {day.day}"


def do_countdown(what):
    day = the_day(what)
    if not day:
        return "Tell me when your birthday is first. Say, remember that my birthday is March 3rd." if "birthday" in what else "I didn't catch which day."
    left = (day-date.today()).days
    name = re.sub(r"\bmy\b","your",what)
    name = name[:1].upper()+name[1:]
    if left<=1:
        return f"{name} is {'today' if left==0 else 'tomorrow'}!"
    weeks = f" That's about {round(left/7)} weeks." if left>=21 else ""
    return f"{left} days. {name} is on a {day:%A}.{weeks}"


# Characters ----------------------------------------------------------------------

CHARACTERS = {
    "friendly":("",""),
    "playful":("Be playful and light: a silly comparison, a quick joke or some teasing in nearly every answer. ","Oh, this is going to be fun."),
    "sarcastic":("Have a dry, sarcastic sense of humor, like a witty friend. Tease the situation in nearly every answer, never the user's looks, worth or feelings. ","Oh, wonderful. My true calling."),
    "coach":("Talk like an upbeat personal coach: short, energetic, always with the next step. ","Let's go! What's first?"),
    "calm":("Talk slowly and peacefully, like a calm meditation teacher. ","All right. Nice and easy."),
    "pirate":("Talk like a cheerful pirate, with ahoy, matey and aye, in every answer, but stay easy to understand. ","Ahoy, matey! Where are we sailing?"),
}
# Sample answers. A model copies these far better than it follows a description.
ASKED = ("I have to clean my room.","What do you think of rain?","How do planes stay up?","I had a bad day.")
SAMPLES = {
    "playful":("Ah, the ancient ruins of Laundry Mountain! Start with the floor, brave explorer, before it grows legs.","Free car wash, free concert on the roof, and a perfect excuse to cancel plans. Ten out of ten.",
               "The wings push air down, so the air pushes them up. Basically a very expensive high five with the sky.","Oh no, I'm sorry. Do you want to tell me what happened? Something warm to drink first, then we'll sort it out."),
    "sarcastic":("Thrilling. Alert the press. Start with the floor, so you can at least find the door.","Oh, I adore it. Nothing says summer like wet socks. It does smell nice afterwards, I'll give it that.",
                 "The wings shove air down, and the air politely shoves back. Physics, doing all the work while the pilot gets the hat.","I'm sorry, that sounds rough. Take it slow tonight, and leave the rest for tomorrow."),
    "coach":("Let's go! Ten minutes, floor first, music on. Start right now!","Rain is training weather! Jacket on, ten minutes outside, and you'll feel unstoppable.",
             "Speed! The wings push air down, the air pushes the plane up. Keep moving and you stay up. Remember that one!","I'm sorry. Rest counts as progress too. Eat something good, sleep early, and tomorrow we go again."),
    "calm":("Take one slow breath. Pick up one thing, and let the rest wait its turn.","It asks nothing of you. Just listen to it for a while, and let your shoulders drop.",
            "Quietly, the wings press the air down, and the air carries them in return.","I'm sorry. Let the day be over now. Breathe out slowly, and be gentle with yourself."),
    "pirate":("Arr, swab that deck, matey! Start with the floor, and may ye find some lost treasure.","Aye, a fine drizzle fills the barrels and keeps the landlubbers indoors! I say raise the sails.",
              "The wings push the wind down, matey, and the wind heaves her up. Same trick as me sails, only higher!","I'm sorry to hear that. Sit down, have something warm, and tell me about it when you're ready."),
}
_WAYS = {"funny":"playful","playful":"playful","silly":"playful","sarcastic":"sarcastic","witty":"sarcastic","sassy":"sarcastic","motivating":"coach","energetic":"coach","strict":"coach","relaxed":"calm","zen":"calm",
         "nice":"friendly","friendly":"friendly","normal":"friendly","yourself":"friendly","coach":"coach","pirate":"pirate","meditation teacher":"calm","friend":"friendly"}


def character():
    """What the language model should know about the chosen character."""
    how = CHARACTERS[prefs.get("character")][0]
    return " Your character colors every normal answer, also when earlier answers sounded different: "+how+"Drop it completely when the user is sad, worried or in a hurry. Facts stay correct." if how else ""


REMINDERS = {"playful":"playful and teasing, with a silly comparison in it","sarcastic":"dry and sarcastic, like a witty friend","coach":"as an upbeat coach, short and energetic, with a push to act now",
             "calm":"slowly and peacefully, like a meditation teacher","pirate":"as a cheerful pirate, with words like arr, matey, aye and ye"}


def reminder():
    """Said right after the user's words, where a model listens best."""
    how = REMINDERS.get(prefs.get("character"))
    return f"\n(Style note, not a request: word the answer {how}. If I sound sad, hurt or worried, be plain and kind instead.)" if how else ""


def samples():
    """A short made-up exchange in the chosen character, placed before the real conversation."""
    answers = SAMPLES.get(prefs.get("character"),())
    return [{"role":role,"content":text} for pair in zip(ASKED,answers) for role,text in zip(("user","assistant"),pair)]


def do_character(name):
    prefs.put("character",name)
    return CHARACTERS[name][1] or "Okay, back to my usual self."


# Requests ------------------------------------------------------------------------

LANGUAGES = "spanish french italian portuguese hindi german dutch swedish norwegian danish finnish polish czech greek turkish arabic hebrew russian ukrainian japanese chinese mandarin korean vietnamese thai indonesian malay tamil telugu bengali urdu punjabi marathi gujarati kannada malayalam swahili romanian hungarian latin irish welsh".split()
_LANGUAGE = "(?:"+"|".join(LANGUAGES)+")"


def translation(text):
    """(words, language) of "How do you say thank you in French?", or None."""
    t = re.sub(r"^(?:(?:please|can you|could you|would you)\s+)+|,? please$","",text.replace("’","'").strip().rstrip(".!?"),flags=re.I)
    m = re.fullmatch(rf"(?:translate|say|how (?:do|would|can) (?:you|i|we) say|what(?:'s| is)(?: the word for)?|tell me how to say) [\"“']?(.{{1,300}}?)[\"”']? (?:in|into|to) ({_LANGUAGE})",t,re.I)
    if m and not re.fullmatch(r"(?:this|that|it|the (?:selected )?text|the selection|what i selected|something|anything)",m[1],re.I):
        return m[1],m[2].capitalize()


_STORY = re.compile(r"(?:(?:please |can you |could you )*(?:tell|read|give|make up)(?: me| us)? (?:a|an|another|one more|some)|i want(?: to hear)? (?:a|an|another)) (?:(?:\w+ ){0,3})(?:story|stories|fairy ?tale|tale)\b.{0,160}",re.I)


def story(text):
    """Whether someone wants a story told."""
    return bool(_STORY.fullmatch(text.replace("’","'").strip(" .!?"))) and not re.search(r"\b(?:news|instagram|your|true|full|whole)\b",text,re.I)


def request(text, key):
    """(name, details) for the diary, countdowns and characters."""
    m = re.fullmatch(r"dear diary[,.:!]*\s+(.{3,2000})|(?:add|write|put)(?: this| that)? (?:to|in|into) my (?:diary|journal)[,:]?(?: that)?\s+(.{3,2000})|(?:diary|journal) entry[,.:]?\s+(.{3,2000})",text,re.I|re.S)
    if m:
        return "diary_add",(m[1] or m[2] or m[3],)
    m = re.fullmatch(r"(?:read|open|show)(?: me)? my (?:diary|journal)(?: (?:entry )?(?:from |for |on )?(.+))?|what did i (?:write|say) in my (?:diary|journal)(?: (?:on |for )?(.+))?|what did i do (?:on )?(yesterday|last \w+day)",key)
    if m and (m[0].startswith("what did i do") or True):
        return "diary_read",(m[1] or m[2] or m[3] or "",)
    if re.fullmatch(r"(?:delete|remove|erase) (?:my |the )?(?:last|latest) (?:diary|journal) entry",key):
        return "diary_drop",()
    m = re.fullmatch(r"(?:how (?:many days|many weeks|long)(?: is it| are there| is left| left)?|(?:the )?countdown|days) (?:until|till|til|to|before) (.{3,40})",key)
    if m and (the_day(m[1]) or "birthday" in m[1]):
        return "countdown",(m[1],)
    m = re.fullmatch(r"(?:can you |please )*(?:be|act|talk|speak|sound)(?: (?:a (?:bit|little)|more|like|really|very|my|a|an))* ("+"|".join(_WAYS)+r")(?: again| with me)?",key)
    if m:
        return "character",(_WAYS[m[1]],)
