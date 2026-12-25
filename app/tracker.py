"""Things worth keeping count of: water, habits, spending, birthdays, flashcards and short texts to paste.

Everything stays in the local database. Nothing here goes online.
"""
from contextlib import closing
from datetime import date, datetime, timedelta
import json
import random
import re

import organizer
import prefs
import talents
from organizer import number

_N = r"(\d{1,4}|a|an|another|one more|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"


def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS counted (id INTEGER PRIMARY KEY, what TEXT, day TEXT, amount REAL)")
    con.execute("CREATE TABLE IF NOT EXISTS kept (id INTEGER PRIMARY KEY, name TEXT UNIQUE)")
    con.execute("CREATE TABLE IF NOT EXISTS spent (id INTEGER PRIMARY KEY, day TEXT, amount REAL, money TEXT, what TEXT, gone INTEGER DEFAULT 0)")
    con.execute("CREATE TABLE IF NOT EXISTS birthdays (name TEXT PRIMARY KEY, month INTEGER, day INTEGER)")
    con.execute("CREATE TABLE IF NOT EXISTS cards (id INTEGER PRIMARY KEY, front TEXT, back TEXT, box INTEGER DEFAULT 0, due TEXT DEFAULT '')")
    con.execute("CREATE TABLE IF NOT EXISTS places (name TEXT PRIMARY KEY, place TEXT, day TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS snippets (name TEXT PRIMARY KEY, text TEXT)")
    return con


def _rows(sql, *values):
    with closing(_db()) as con:
        return con.execute(sql,values).fetchall()


def _change(sql, *values):
    with closing(_db()) as con:
        return con.execute(sql,values).rowcount


def _joined(words):
    return words[0] if len(words)==1 else ", ".join(words[:-1])+" and "+words[-1]


def _plural(count, word):
    return f"{count:g} {word}"+("" if count==1 else "es" if word.endswith("s") else "s")


def _amount(word):
    return 1 if word in ("a","an","another","one more") else number(word)


# Water -----------------------------------------------------------------------------

def water(day=None):
    """Glasses of water on a day, today if none is given."""
    return _rows("SELECT COALESCE(SUM(amount),0) FROM counted WHERE what='water' AND day=?",(day or date.today()).isoformat())[0][0]


def do_water_add(glasses):
    glasses = max(1,min(20,glasses))
    _change("INSERT INTO counted(what,day,amount) VALUES ('water',?,?)",date.today().isoformat(),glasses)
    had, goal = water(), prefs.get("water")
    if had>=goal>had-glasses:
        return f"That's {_plural(had,'glass')}. You reached your goal for today!"
    return f"That's {_plural(had,'glass')} today."+(f" {goal-had:g} to go." if had<goal else "")


def do_water_read():
    had, goal = water(), prefs.get("water")
    if not had:
        return "No water yet today. Say, I drank a glass of water."
    return f"{_plural(had,'glass')} of water today, "+("which is your goal. Well done." if had>=goal else f"out of {goal}.")


def do_water_goal(glasses):
    try:
        prefs.put("water",glasses)
    except ValueError:
        return "Pick a goal between 1 and 20 glasses."
    return f"Okay, {_plural(glasses,'glass')} a day."


def do_water_undo():
    row = _rows("SELECT id FROM counted WHERE what='water' AND day=? ORDER BY id DESC LIMIT 1",date.today().isoformat())
    if not row:
        return "There's no water to take back today."
    _change("DELETE FROM counted WHERE id=?",row[0][0])
    return f"Took it back. {_plural(water(),'glass')} today."


# Habits ----------------------------------------------------------------------------

def habits():
    return [name for name, in _rows("SELECT name FROM kept ORDER BY id")]


def _habit(name):
    """The habit someone means: its name, or the only one with a word in common."""
    known, words = habits(), set(name.split())
    return name if name in known else next(iter([h for h in known if words & set(h.split())-{"my","the","a","for","to"}] if len([h for h in known if words & set(h.split())-{"my","the","a","for","to"}])==1 else []),None)


def streak(name, today=None):
    """Days in a row up to today. A habit not done yet today doesn't end it."""
    today = today or date.today()
    days = {d for d, in _rows("SELECT DISTINCT day FROM counted WHERE what=?","habit:"+name)}
    day = today if today.isoformat() in days else today-timedelta(days=1)
    length = 0
    while day.isoformat() in days:
        length, day = length+1, day-timedelta(days=1)
    return length


def week(name, today=None):
    """Whether it was done on each of the last seven days, today last."""
    today = today or date.today()
    days = {d for d, in _rows("SELECT DISTINCT day FROM counted WHERE what=?","habit:"+name)}
    return [(today-timedelta(days=6-i)).isoformat() in days for i in range(7)]


def do_habit_add(name):
    if len(habits())>=20:
        return "That's twenty habits already. Remove one first."
    return f"Okay, I'll keep track of {name}. Tell me, I did {name}, whenever you've done it." if _change("INSERT OR IGNORE INTO kept(name) VALUES (?)",name) else f"I already keep track of {name}."


def do_habit_done(name):
    found = _habit(name)
    if not found:
        return f"{name.capitalize()} isn't one of your habits yet. Say, track {name} as a habit."
    today = date.today().isoformat()
    if _rows("SELECT 1 FROM counted WHERE what=? AND day=?","habit:"+found,today):
        return f"You already did {found} today. {_plural(streak(found),'day')} in a row."
    _change("INSERT INTO counted(what,day,amount) VALUES (?,?,1)","habit:"+found,today)
    days = streak(found)
    return f"Nice, {found} is done."+(f" {days} days in a row!" if days>1 else "")


def do_habit_read(name=""):
    known = habits()
    if not known:
        return "You have no habits yet. Say, track reading as a habit."
    if name:
        found = _habit(name)
        if not found:
            return f"{name.capitalize()} isn't one of your habits."
        days = streak(found)
        return f"{_plural(days,'day')} in a row for {found}." if days else f"No streak for {found} right now. Today is a good day to start."
    today = date.today().isoformat()
    done = {what[6:] for what, in _rows("SELECT DISTINCT what FROM counted WHERE day=? AND what LIKE 'habit:%'",today)}
    left = [h for h in known if h not in done]
    return (f"Done today: {_joined([h for h in known if h in done])}. " if done else "")+(f"Still to do: {_joined(left)}." if left else "That's everything!")


def do_habit_drop(name):
    found = _habit(name)
    if not found:
        return f"{name.capitalize()} isn't one of your habits."
    _change("DELETE FROM kept WHERE name=?",found)
    return f"I stopped keeping track of {found}."


# Spending --------------------------------------------------------------------------

_MONEY = r"(?:rupees?|rs|dollars?|bucks|euros?|pounds?|quid|yen|francs?|dirhams?|cents?)"
_WORD = "(?:"+"|".join((*organizer.NUMBERS[1:],*organizer.TENS))+")"
_SIGNS = {"₹":"rupees","$":"dollars","€":"euros","£":"pounds"}
_SAME = {"rs":"rupees","buck":"dollars","bucks":"dollars","quid":"pounds"}


def _period(words):
    """(first day, last day, how to say it)"""
    today = date.today()
    if "yesterday" in words:
        return today-timedelta(days=1), today-timedelta(days=1), "yesterday"
    if "last month" in words:
        end = today.replace(day=1)-timedelta(days=1)
        return end.replace(day=1), end, "last month"
    if "month" in words:
        return today.replace(day=1), today, "this month"
    if "last week" in words:
        start = today-timedelta(days=today.weekday()+7)
        return start, start+timedelta(days=6), "last week"
    if "week" in words:
        return today-timedelta(days=today.weekday()), today, "this week"
    if "year" in words:
        return today.replace(month=1,day=1), today, "this year"
    return today, today, "today"


def _sums(rows):
    totals = {}
    for amount, money in rows:
        totals[money] = totals.get(money,0)+amount
    return _joined([f"{total:,.2f}".removesuffix(".00")+(" "+money if money else "") for money,total in sorted(totals.items(),key=lambda t:-t[1])])


def do_spend(amount, money, what, day="today"):
    when = date.today()-timedelta(days=day=="yesterday")
    if not 0<amount<1e9:
        return "I didn't catch the amount."
    _change("INSERT INTO spent(day,amount,money,what) VALUES (?,?,?,?)",when.isoformat(),amount,money,what[:80])
    first, last, said = _period("month")
    return f"Noted, {_sums([(amount,money)])}"+(f" for {what}" if what else "")+f". {_sums(_rows('SELECT amount,money FROM spent WHERE gone=0 AND day BETWEEN ? AND ?',first.isoformat(),last.isoformat()))} {said}."


def do_spent(words="", what=""):
    first, last, said = _period(words)
    rows = _rows("SELECT amount,money,what FROM spent WHERE gone=0 AND day BETWEEN ? AND ?",first.isoformat(),last.isoformat())
    if what:
        rows = [r for r in rows if set(what.lower().split()) & set(r[2].lower().split())]
    if not rows:
        return f"Nothing{' on '+what if what else ''} {said}, as far as I know."
    text = f"You spent {_sums([r[:2] for r in rows])}{' on '+what if what else ''} {said}."
    if not what and len({r[2] for r in rows if r[2]})>1:
        groups = {}
        for amount, money, item in rows:
            if item and money==rows[0][1]:
                groups[item] = groups.get(item,0)+amount
        top = max(groups,key=groups.get) if groups and len({r[1] for r in rows})==1 else ""  # Rupees and euros can't be compared.
        text += f" The most went to {top}." if top else ""
    return text


def month():
    """(id, day, amount, money, what) for this month, newest first."""
    return _rows("SELECT id,day,amount,money,what FROM spent WHERE gone=0 AND day>=? ORDER BY day DESC,id DESC",date.today().replace(day=1).isoformat())


def do_spend_undo():
    row = _rows("SELECT id,amount,money,what FROM spent WHERE gone=0 ORDER BY id DESC LIMIT 1")
    if not row:
        return "There are no expenses to remove."
    _change("UPDATE spent SET gone=1 WHERE id=?",row[0][0])  # A misheard word must not lose it for good.
    return f"Removed {_sums([row[0][1:3]])}"+(f" for {row[0][3]}." if row[0][3] else ".")


# Birthdays -------------------------------------------------------------------------

def _next(month, day, today=None):
    today = today or date.today()
    for year in range(today.year,today.year+9):
        try:
            found = date(year,month,day)
        except ValueError:  # The 29th of February.
            continue
        if found>=today:
            return found


def birthdays(today=None):
    """[(next date, name)], the nearest first."""
    return sorted((_next(m,d,today),name) for name,m,d in _rows("SELECT name,month,day FROM birthdays"))


def _in(day, today=None):
    left = (day-(today or date.today())).days
    return "today" if not left else "tomorrow" if left==1 else f"in {left} days"


def do_birthday_add(name, when):
    day = talents.the_day(when)
    if not day:
        return "I didn't catch the date. Say, Emma's birthday is March 3rd."
    _change("INSERT OR REPLACE INTO birthdays VALUES (?,?,?)",name,day.month,day.day)
    return f"Got it, {name}'s birthday is on {day:%B} {day.day}. That's {_in(day)}."


def do_birthday_read(name=""):
    known = birthdays()
    if name:
        found = next(((d,n) for d,n in known if n.casefold()==name.casefold()),None)
        return f"{found[1]}'s birthday is on {found[0]:%B} {found[0].day}, {_in(found[0])}." if found else f"I don't know {name}'s birthday yet. Tell me, {name}'s birthday is, and the date."
    if not known:
        return "I don't know any birthdays yet. Say, Emma's birthday is March 3rd."
    return "Next up: "+_joined([f"{n} {_in(d)}, on {d:%B} {d.day}" for d,n in known[:3]])+"."


def do_birthday_drop(name):
    return f"I forgot {name}'s birthday." if _change("DELETE FROM birthdays WHERE name=? COLLATE NOCASE",name) else f"I don't know {name}'s birthday."


def coming():
    """(name, "March 3, in 12 days") for all birthdays, the next one first."""
    return [(name,f"{day:%B} {day.day}, {_in(day)}") for day,name in birthdays()]


def birthday_note(today=None):
    """For the briefing: who has a birthday today or in the next two days."""
    soon = [(d,n) for d,n in birthdays(today) if (d-(today or date.today())).days<=2]
    return f"{_joined([n+chr(39)+'s birthday is '+_in(d,today) for d,n in soon])}." if soon else ""


# Flashcards ------------------------------------------------------------------------

BOXES = (0,1,3,7,16,35)  # Days until a card comes back, after so many right answers in a row.


def cards():
    return _rows("SELECT id,front,back FROM cards ORDER BY id DESC LIMIT 200")


def do_card_add(front, back):
    if len(front)>200 or len(back)>200:
        return "That's too long for a flashcard."
    _change("INSERT INTO cards(front,back) VALUES (?,?)",front,back)
    return f"New flashcard: {front}. {back[:1].upper()+back[1:]}."


def do_card_count():
    total, due = (_rows("SELECT COUNT(*) FROM cards"+w,*v)[0][0] for w,v in (("",()),(" WHERE due<=?",(date.today().isoformat(),))))
    return f"You have {_plural(total,'flashcard')}, {due} to practice today. Say, test my flashcards." if total else "You have no flashcards yet. Say, make a flashcard, capital of France, answer Paris."


def do_card_drop():
    row = _rows("SELECT id,front FROM cards ORDER BY id DESC LIMIT 1")
    if not row:
        return "You have no flashcards."
    _change("DELETE FROM cards WHERE id=?",row[0][0])
    return f"Deleted the flashcard {row[0][1]}."


def _same(said, right):
    """Whether a spoken answer is right: all important words are there."""
    plain = lambda t:[str(number(w)) if number(w) and w not in ("a","an") else w for w in re.findall(r"[^\W_]+",t.lower()) if w not in ("the","a","an","it","is","it's","s","of","and","to")]
    want, got = plain(right), plain(said)
    return bool(want) and (set(want)<=set(got) or "".join(want)=="".join(got))


class Cards:
    """A round of flashcards, played like the other voice games."""
    def __init__(self, most=10):
        rows = _rows("SELECT id,front,back,box FROM cards WHERE due<=? ORDER BY box,id LIMIT 40",date.today().isoformat())
        rows = rows or _rows("SELECT id,front,back,box FROM cards ORDER BY due LIMIT 10")
        self.left = random.sample(rows,min(most,len(rows)))
        self.length, self.score = len(self.left), 0

    def start(self):
        return f"{_plural(self.length,'card')}. {self.left[0][1]}?" if self.left else do_card_count()

    def fits(self, key):
        import voicegames
        return bool(voicegames.GIVE_UP.fullmatch(key)) or _same(key,self.left[0][2])

    def stop(self):
        return f"Okay. You had {self.score} right."

    def answer(self, key):
        i, _, back, box = self.left.pop(0)
        right = _same(key,back)
        box = min(len(BOXES)-1,box+1) if right else 0
        _change("UPDATE cards SET box=?,due=? WHERE id=?",box,(date.today()+timedelta(days=BOXES[box])).isoformat(),i)
        self.score += right
        said = random.choice(("Right! ","Yes. ","Correct. ")) if right else f"It's {back}. "
        if self.left:
            return said+self.left[0][1]+"?", True
        return said+f"{self.score} out of {self.length}. "+("Perfect!" if self.score==self.length else "The missed ones come back soon."), False


# Texts to paste --------------------------------------------------------------------

_PRIVATE = re.compile(r"\b(?:passwords?|passcode|cvv)\b|(?:\d[ -]?){13,19}",re.I)  # Passwords and card numbers.


def snippets():
    return _rows("SELECT name,text FROM snippets ORDER BY name")


def do_snippet_add(name, text):
    import learning
    import writer
    text = text or writer._clipboard()
    if not text.strip():
        return f"Copy the text first, then say, save my clipboard as {name}."
    if len(text)>5000:
        return "That's too long to keep as a quick text."
    if learning._SECRET.search(name) or _PRIVATE.search(text):
        return "That sounds private, like a password. A password manager is the safe place for it."
    _change("INSERT OR REPLACE INTO snippets VALUES (?,?)",name,text)
    return f"Saved. Say, paste my {name}, whenever you need it."


def do_snippet_paste(name):
    found = dict(snippets()).get(name)
    if found is None:
        return f"I have no text called {name}. Copy it, then say, save my clipboard as {name}."
    import pyautogui
    import writer
    if writer._front()[1] in writer._CONSOLES:  # A pasted line break would run it as a command.
        writer._clipboard(found)
        return "It's on your clipboard. I don't paste into command windows."
    before = writer._clipboard()
    writer._clipboard(found)
    pyautogui.hotkey("ctrl","v")
    import time
    time.sleep(.4)  # The other app needs a moment to read it.
    writer._clipboard(before)
    return "There you go."


def do_snippet_list():
    names = [n for n,_ in snippets()]
    return f"Your saved texts: {_joined(names)}." if names else "You have no saved texts yet. Copy one, then say, save my clipboard as my address."


def do_snippet_drop(name):
    return f"Deleted the text {name}." if _change("DELETE FROM snippets WHERE name=?",name) else f"I have no text called {name}."


# Requests --------------------------------------------------------------------------

_PRACTICE = re.compile(r"(?:quiz|test|practi[sc]e|drill|ask)(?: me)?(?: (?:on|with|about))? my flash ?cards|(?:let's |start |do |practi[sc]e |study |review )(?:my |the |some )?flash ?cards|flash ?cards")


def _spending(key):
    signs = "".join(_SIGNS)
    m = (re.fullmatch(rf"(?:i (?:just )?(?:spent|paid)|(?:add|log|note)(?: an?)? expense(?: of)?:?) (?:about )?([{signs}])? ?(\d[\d,]*(?:\.\d+)?|{_WORD}(?:[- ]{_WORD})?) ?({_MONEY})?(?: (?:on|for|at) (?:the |my |a |an |some )?(.{{1,80}}?))?( today| yesterday)?",key))
    if not m or not (m[1] or m[3] or key.startswith(("add","log","note")) or m[4] and m[2][0].isdigit()):
        return None
    amount = float(m[2].replace(",","")) if m[2][0].isdigit() else number(m[2])
    if not amount or re.search(r"\b(?:hours?|minutes?|days?|weeks?|years?)\b",m[4] or ""):
        return None
    money = _SIGNS.get(m[1]) or _SAME.get(m[3] or "",m[3] or "")
    return "spend",(float(amount),money+"s" if money and not money.endswith(("s","yen")) else money,m[4] or "",(m[5] or " today").strip())


def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(rf"(?:i(?:'ve| have)? (?:just )?(?:drank|drunk|had)|(?:add|log|count)) {_N} (?:(?:big |small )?(?:glass(?:es)?|cups?|bottles?) of water|waters?)(?: today)?",key)
    if m and _amount(m[1]):
        return "water_add",(_amount(m[1]),)
    if re.fullmatch(r"(?:i (?:just )?drank (?:some )?water)",key):
        return "water_add",(1,)
    if re.fullmatch(r"how much water (?:did i drink|have i (?:drunk|drank|had)|did i have)(?: so far)?(?: today)?|how many glasses(?: of water)? (?:did i drink|have i had|did i have)(?: today)?|(?:check )?my water(?: count)?",key):
        return "water_read",()
    m = re.fullmatch(rf"(?:set |change |make )?my (?:daily )?water goal (?:to |is |at )?{_N}(?: glasses)?(?: (?:a|per) day)?",key)
    if m and _amount(m[1]):
        return "water_goal",(_amount(m[1]),)
    if re.fullmatch(r"(?:undo|remove|delete|take back) (?:the |my |that )?(?:last )?(?:glass(?: of water)?|water)",key):
        return "water_undo",()
    m = re.fullmatch(r"(?:track|add|start|keep track of|follow) (?:(?:a|the|my) (?:new )?habit(?: called| of| named)?:? (.{2,40})|(.{2,40}?) (?:as|to) (?:a |my )?(?:new |daily )?habits?)|new habit:? (.{2,40})",key)
    if m:
        return "habit_add",(re.sub(r"^my ","",m[1] or m[2] or m[3]),)
    m = re.fullmatch(r"(?:track|keep track of|note|remember) (?:whether|if) i (.{2,40}?)(?: or not)? (?:every ?day|each day|daily)",key)
    if m:
        return "habit_add",(m[1],)
    m = re.fullmatch(r"(?:(?:yes|yep|yeah|okay|ok),? )?i(?:'ve| have)? (?:just )?(.{2,40}?)(?: for)?(?: today)?,? (?:so |and |please )?(?:tick|check|mark|cross) (?:it|that) (?:off|done|as done)",key)
    if m and _habit(m[1]):
        return "habit_done",(_habit(m[1]),)
    m = re.fullmatch(r"(?:mark|check off|tick off) (?:my )?(.{2,40}?)(?: habit)?(?: as)?(?: done)?(?: for)?(?: today)?|i(?:'ve| have)? (?:did|done|finished|completed) (?:my )?(.{2,40}?)(?: habit)?(?: for)?(?: today)?",key)
    if m and ("habit" in key or _habit(m[1] or m[2])) and "task" not in key:
        return "habit_done",(m[1] or m[2],)
    if re.fullmatch(r"(?:how are|what are|show|list|read|check)(?: me)? (?:my |all my )?habits(?: (?:doing|going|today))?|(?:which|what) habits (?:are left|do i have(?: left)?)(?: today)?|how am i doing with my habits",key):
        return "habit_read",()
    m = re.fullmatch(r"(?:what's|what is|how long is|show) my (?:(.{2,40}?) )?streak(?: (?:for|with|in) (.{2,40}))?",key)
    if m:
        return "habit_read",(m[1] or m[2] or "",)
    m = re.fullmatch(r"(?:stop tracking|delete|remove|drop) (?:my |the )?(.{2,40}?) habit|stop tracking (?:my )?(.{2,40})",key)
    if m:
        return "habit_drop",(m[1] or m[2],)
    found = _spending(key)
    if found:
        return found
    m = re.fullmatch(r"how much (?:money )?(?:did i spend|have i spent)(?: on (?:the |my )?(.{2,40}?))?((?: so far)?(?: today| yesterday| (?:this|last) (?:week|month)| this year)?)(?: on (?:the |my )?(.{2,40}))?|(?:what are|show|read|list)(?: me)? my (?:expenses|spending)(?: (?:for |from )?((?:today|yesterday|(?:this|last) (?:week|month)|this year)))?",key)
    if m:
        return "spent",((m[2] or m[4] or ("month" if "how much" not in key else "today")).replace("so far","").strip() or "today",m[1] or m[3] or "")
    if re.fullmatch(r"(?:delete|remove|undo|cancel) (?:my |the |that )?(?:last |latest )?expense",key):
        return "spend_undo",()
    m = re.fullmatch(r"((?:my )?[^\W\d_][\w -]{0,30}?)'s birthday (?:is|'s|will be)(?: on)? (.{3,30})",t,re.I)
    if m and m[1].lower() not in ("today","tomorrow","who","when","what") and talents.the_day(m[2]):
        return "birthday_add",(re.sub(r"^my ","your ",m[1],flags=re.I),m[2].lower())
    m = re.fullmatch(r"when(?:'s| is) ((?:my )?[^\W\d_][\w -]{0,30}?)'s birthday|how (?:many days|long) (?:until|till|to) ((?:my )?[^\W\d_][\w -]{0,30}?)'s birthday",t,re.I)
    if m:
        return "birthday_read",(re.sub(r"^my ","your ",m[1] or m[2],flags=re.I),)
    if re.fullmatch(r"(?:whose|who's|when's the|what's the|which) (?:next )?birthday(?: is)?(?: (?:next|coming up|soon))?|(?:any |what |list |show )?(?:my |the |all )?(?:upcoming )?birthdays(?: (?:coming up|soon|are coming up|this (?:week|month)))?",key):
        return "birthday_read",()
    m = re.fullmatch(r"(?:forget|delete|remove) ((?:my )?[^\W\d_][\w -]{0,30}?)'s birthday",t,re.I)
    if m:
        return "birthday_drop",(re.sub(r"^my ","your ",m[1],flags=re.I),)
    m = re.fullmatch(r"(?:make|add|create|new) (?:a |another )?(?:new )?flash ?cards?[,:.]? (?:(?:with|saying|for|that says|front|question)[,:]? )?(.{2,200}?)[,;:.?]*\s+(?:(?:the )?(?:answer|back)(?: is)?|equals|means)[,:]? (.{1,200})",t,re.I)
    if m:
        return "card_add",(m[1].strip(" ,"),m[2].strip())
    if re.fullmatch(r"how many flash ?cards (?:do i have|are (?:left|due))(?: left)?(?: today)?|(?:check|show) my flash ?cards",key) or _PRACTICE.fullmatch(key):
        return "card_count",()
    if re.fullmatch(r"(?:delete|remove) (?:my |the |that )?(?:last |latest )?flash ?card",key):
        return "card_drop",()
    m = re.fullmatch(r"(?:delete|remove|forget) (?:my |the )?(.{2,30}?) (?:text|snippet)",key)
    if m and m[1] in dict(snippets()):
        return "snippet_drop",(m[1],)
    m = re.fullmatch(r"(?:save|keep|remember) (?:my |the )?(?:clipboard|copied text|what i copied) as (?:my |the )?(.{2,30})",key)
    if m:
        return "snippet_add",(m[1],"")
    m = re.fullmatch(r"(?:paste|insert|type|write|fill in) my (.{2,30})",key)
    if m and m[1] in dict(snippets()):
        return "snippet_paste",(m[1],)
    m = re.fullmatch(r"(?:paste|insert) (?:my |the )?(?:saved )?(?:text|snippet) (?:called |named )?(.{2,30})",key)
    if m:
        return "snippet_paste",(re.sub(r"^my ","",m[1]),)
    if re.fullmatch(r"what(?:'s| are| is) (?:in )?my (?:saved texts|snippets)|(?:what|which) (?:texts|snippets) (?:do i have|have i saved|are saved)(?: saved)?|(?:list|show|read)(?: me)? my (?:saved texts|snippets)",key):
        return "snippet_list",()
    m = re.fullmatch(r"(?:delete|remove|forget) (?:my |the )?(?:saved )?(?:text|snippet) (?:called |named )?(.{2,30})",key)
    if m:
        return "snippet_drop",(re.sub(r"^my ","",m[1]),)


def game(key):
    """A round of flashcards, or None."""
    if _PRACTICE.fullmatch(key):
        cards = Cards()
        return cards if cards.left else None


def backup():
    """Write export() to the Documents folder."""
    from pathlib import Path
    folder = Path.home()/"Documents"
    folder = folder if folder.is_dir() else Path.home()
    path = folder/f"Pilot copy {date.today().isoformat()}.json"
    path.write_text(export(),encoding="utf-8")
    return f"Saved as {path.name} in {folder.name}."


def export():
    """Everything here as readable text, for the user's own backup."""
    import agenda
    with closing(agenda._db()), closing(_db()) as con:
        return json.dumps({"saved":datetime.now().isoformat(timespec="minutes"),**{{"kept":"habits"}.get(name,name):con.execute(f"SELECT * FROM {name}").fetchall() for name in ("counted","kept","spent","birthdays","cards","snippets","places","events","links")}},ensure_ascii=False,indent=1)