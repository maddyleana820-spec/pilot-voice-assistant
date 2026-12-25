"""Small helpers for the desk: colors, windows on top, what was copied before, and how long each app was used."""
from collections import deque
from contextlib import closing
import ctypes
from datetime import date, timedelta
import logging
import re
import threading
import time

import organizer
import prefs

CLIPS = deque(maxlen=20)  # Copied texts, the newest first. Only in memory, so they are gone when Pilot closes.
SKIP = ("Progman","WorkerW","Shell_TrayWnd")  # The desktop and the taskbar.
NAMES = [("black",(0,0,0)),("white",(255,255,255)),("gray",(128,128,128)),("light gray",(205,205,205)),("dark gray",(64,64,64)),("red",(220,30,30)),("dark red",(120,10,10)),("pink",(255,150,190)),("hot pink",(255,60,150)),
         ("orange",(255,140,0)),("brown",(120,70,30)),("beige",(235,215,180)),("yellow",(250,225,40)),("gold",(210,165,30)),("olive",(120,120,20)),("lime green",(140,230,40)),("green",(30,160,50)),("dark green",(10,80,30)),
         ("mint green",(150,240,190)),("teal",(0,130,130)),("turquoise",(50,210,200)),("cyan",(0,230,250)),("light blue",(150,200,250)),("sky blue",(80,170,240)),("blue",(30,80,220)),("navy blue",(15,25,90)),
         ("purple",(130,40,170)),("violet",(150,100,240)),("lavender",(205,185,250)),("magenta",(230,30,220)),("dark blue gray",(30,42,64)),("cream",(255,250,225))]


def _user():
    user = ctypes.WinDLL("user32",use_last_error=True)
    for name in ("GetForegroundWindow","GetDC"):
        getattr(user,name).restype = ctypes.c_void_p
    return user


# Colors --------------------------------------------------------------------------


def color_name(red, green, blue):
    """The nearest everyday name. The eye notices green most and blue least."""
    def far(other):
        r = (red+other[0])/2
        return (2+r/256)*(red-other[0])**2+4*(green-other[1])**2+(2+(255-r)/256)*(blue-other[2])**2
    return min(NAMES,key=lambda n:far(n[1]))[0]


def do_color():
    """The color under the mouse. Its code goes on the clipboard."""
    import writer
    user, gdi = _user(), ctypes.WinDLL("gdi32")
    spot = (ctypes.c_long*2)()
    user.GetCursorPos(ctypes.byref(spot))
    screen = user.GetDC(None)
    try:
        value = gdi.GetPixel(ctypes.c_void_p(screen),spot[0],spot[1])
    finally:
        user.ReleaseDC(None,ctypes.c_void_p(screen))
    if value in (-1,0xffffffff):
        return "I can't see a color there."
    red, green, blue = value&255, value>>8&255, value>>16&255
    writer._clipboard(f"#{red:02X}{green:02X}{blue:02X}")
    return f"That's {color_name(red,green,blue)}. I copied its code for you."


# Windows -------------------------------------------------------------------------


def _window():
    import writer
    window, kind = writer._front()
    return window if window and kind not in SKIP else None


def do_pin(on=True):
    window = _window()
    if not window:
        return "Click on the window first, then ask again."
    done = _user().SetWindowPos(ctypes.c_void_p(window),ctypes.c_void_p(-1 if on else -2),0,0,0,0,0x13)  # Without moving, resizing or activating it.
    return ("This window stays on top now. Say, unpin this window, to change that back." if on else "Okay, it's a normal window again.") if done else "Windows doesn't let me change that one."


def do_glass(percent=70):
    """How solid the window in front is."""
    window = _window()
    if not window:
        return "Click on the window first, then ask again."
    user, handle = _user(), ctypes.c_void_p(window)
    user.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user.SetWindowLongPtrW.argtypes = ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t
    style = user.GetWindowLongPtrW(handle,-20)
    user.SetWindowLongPtrW(handle,-20,style|0x80000)
    done = user.SetLayeredWindowAttributes(handle,0,int(255*percent/100),2)
    return ("You can look through it now. Say, make this window solid, to change that back." if percent<100 else "Solid again.") if done else "Windows doesn't let me change that one."


# What was copied before ----------------------------------------------------------


def do_clips_read():
    if not prefs.get("clips"):
        return "I don't keep what you copy. Say, turn on clipboard history, and I'll remember the last twenty texts until I close."
    if not CLIPS:
        return "You haven't copied any text since I started."
    texts = [" ".join(c.split()) for c in list(CLIPS)[:5]]
    return "Newest first. "+" ".join(f"{i}: {t[:60]+'…' if len(t)>60 else t}." for i,t in enumerate(texts,1))


def do_clip(number):
    """Put an older copied text back on the clipboard."""
    import writer
    if not prefs.get("clips"):
        return do_clips_read()
    if not 1<=number<=len(CLIPS):
        return f"I only have {len(CLIPS)} copied text{'s' if len(CLIPS)!=1 else ''}." if CLIPS else "You haven't copied any text since I started."
    text = CLIPS[number-1]
    writer._clipboard(text)
    short = " ".join(text.split())
    return f"It's back on your clipboard: {short[:60]}{'…' if len(short)>60 else ''}"


def do_keep(what, on):
    """Turn clipboard history ("clips") or screen time ("apptime") on or off."""
    prefs.put(what,on)
    if what=="clips":
        CLIPS.clear()
        return "Okay, I'll remember the last twenty texts you copy, until I close. Nothing from password managers." if on else "Okay, I forgot what you copied and stopped keeping it."
    return "Okay, I'll count how long you use each app. It stays on this computer." if on else "Okay, I stopped counting. Say, delete my screen time, to erase what I have."


# Screen time ---------------------------------------------------------------------


def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS usage (day TEXT, app TEXT, seconds REAL, PRIMARY KEY(day,app))")
    return con


def count(app, seconds, day=None):
    with closing(_db()) as con:
        con.execute("INSERT INTO usage VALUES (?,?,?) ON CONFLICT(day,app) DO UPDATE SET seconds=seconds+excluded.seconds",((day or date.today()).isoformat(),app,seconds))


def used(days=1, today=None):
    """[(app, seconds)] of the last days, the most used first."""
    first = (today or date.today())-timedelta(days=days-1)
    with closing(_db()) as con:
        return con.execute("SELECT app,SUM(seconds) FROM usage WHERE day>=? GROUP BY app ORDER BY 2 DESC",(first.isoformat(),)).fetchall()


def _long(seconds):
    minutes = round(seconds/60)
    if minutes<1:
        return "less than a minute"
    hours, minutes = divmod(minutes,60)
    return " and ".join(f"{n} {unit}{'s' if n!=1 else ''}" for n,unit in ((hours,"hour"),(minutes,"minute")) if n)


def do_apptime(app="", days=1):
    if not prefs.get("apptime"):
        return "I don't count that yet. Say, turn on screen time, and I'll keep track on this computer."
    when = "today" if days==1 else "in the last seven days"
    rows = used(days)
    if app:
        rows = [r for r in rows if app.lower() in r[0].lower()]
        return f"{_long(sum(r[1] for r in rows))} in {rows[0][0]} {when}." if rows else f"I haven't seen {app} {when}."
    if not rows:
        return f"Nothing counted {when} yet."
    top = [f"{_long(n)} in {name}" for name,n in rows[:3]]
    return f"{_long(sum(n for _,n in rows))} {when}. ".capitalize()+(", ".join(top[:-1])+" and "+top[-1] if len(top)>1 else top[0])+"."


def do_apptime_drop():
    with closing(_db()) as con:
        con.execute("DELETE FROM usage")
    return "I erased your screen time."


class Watch(threading.Thread):
    """Looks at the clipboard and the app in front, but only while these are turned on."""
    STEP = 5  # Seconds between looks at the app in front.

    def __init__(self, stop):
        super().__init__(daemon=True)
        self.stopped = stop
        self.seen = None
        self.next = 0

    def run(self):
        while not self.stopped.wait(1):
            try:
                if prefs.get("clips"):
                    self.clip()
                else:
                    self.seen = None
                if time.monotonic()>=self.next:
                    self.next = time.monotonic()+self.STEP
                    import handy
                    import planner
                    waiting = planner.waiting()
                    if waiting or prefs.get("apptime"):
                        name = self.app()
                        if waiting and name:
                            handy.SAY.extend(planner.opened(name))
            except Exception as error:
                logging.info("Watching paused (%s)",type(error).__name__)
                self.stopped.wait(20)

    def clip(self):
        import win32clipboard as board
        import writer
        number = board.GetClipboardSequenceNumber()
        if number==self.seen:
            return
        first, self.seen = self.seen is None, number
        if first or time.monotonic()-writer.touched<2:  # Pilot itself borrows the clipboard for a moment.
            return
        # Password managers ask with these marks that nobody keeps a copy.
        if any(board.IsClipboardFormatAvailable(board.RegisterClipboardFormat(name)) for name in ("ExcludeClipboardContentFromMonitorProcessing","Clipboard Viewer Ignore")):
            return
        text = writer._clipboard()
        if text and text.strip() and len(text)<=20_000:
            if text in CLIPS:
                CLIPS.remove(text)
            CLIPS.appendleft(text)

    def app(self):
        import mind
        import psutil
        import windows
        window = _window()
        if not window or mind.idle()>120:
            return
        number = ctypes.c_ulong()
        _user().GetWindowThreadProcessId(ctypes.c_void_p(window),ctypes.byref(number))
        name = psutil.Process(number.value).name().removesuffix(".exe").removesuffix(".EXE")
        name = windows.label(name) or name
        if prefs.get("apptime"):
            count(name,self.STEP)
        return {"Msedge":"Microsoft Edge","Winword":"Microsoft Word","Powerpnt":"Microsoft PowerPoint","Code":"VS Code","Explorer":"File Explorer"}.get(name,name)


# Requests ------------------------------------------------------------------------

_ORDER = {"second":2,"2nd":2,"third":3,"3rd":3,"fourth":4,"4th":4,"fifth":5,"5th":5}


def request(t, key):
    """(name, details) for one of these requests, or None."""
    if re.fullmatch(r"(?:what|which)(?:'s| is)? (?:colou?r is )?(?:this pixel|(?:the colou?r )?under (?:my|the) (?:mouse|pointer|cursor))|(?:pick|copy|get|grab) (?:this|the|that) colou?r(?: code)?(?: under (?:my|the) (?:mouse|pointer|cursor))?|colou?r picker",key):
        return "color",()
    if re.fullmatch(r"(?:keep|put|leave|pin) (?:this|the|that) window (?:always )?(?:on|at the) top(?: of everything)?|pin (?:this|the|that) window|always on top",key):
        return "pin",(True,)
    if re.fullmatch(r"unpin (?:this|the|that) window|(?:stop keeping|don't keep) (?:this|the|that) window on top|(?:this|the) window (?:shouldn't|should not) (?:stay|be) on top(?: anymore)?",key):
        return "pin",(False,)
    m = re.fullmatch(r"make (?:this|the|that) window (?:(?:a bit |a little |more )?(see[- ]through|transparent)|(solid|opaque|normal)(?: again)?)",key)
    if m:
        return "glass",(70 if m[1] else 100,)
    m = re.fullmatch(r"(?:turn|switch) (?:(on|off) )?(?:the |my )?(?:(clipboard) history|(screen time|app usage)(?: tracking)?)(?: (on|off))?|(start|stop) (?:counting|tracking) my (?:(clipboard)|(screen time|app usage))",key)
    if m and (m[1] or m[4] or m[5]):
        return "keep",("clips" if m[2] or m[6] else "apptime",(m[1] or m[4] or m[5]) in ("on","start"))
    if re.fullmatch(r"(?:what did i copy|what have i copied)(?: (?:before|earlier|today|so far|lately))+|(?:show|read)(?: me)? (?:my )?clipboard history|(?:my )?clipboard history",key):
        return "clips_read",()
    m = re.fullmatch(r"(?:copy|get|bring back|give me|put back|restore) (?:the )?(?:(?:text|thing|one) (?:i copied |from )?before(?: (?:that|this))?|(?:previous|last but one|(second|2nd|third|3rd|fourth|4th|fifth|5th)(?: last)?) (?:copied (?:text|thing)|copy|clip(?:board)?(?: (?:text|entry|item))?))",key)
    if m:
        return "clip",(_ORDER.get(m[1],2),)
    m = re.fullmatch(r"how (?:long|much time) (?:did i (?:use|spend (?:in|on|with))|have i (?:used|spent (?:in|on|with)|been (?:using|on|in))) (?:the )?(.{2,30}?)( today| this week)?",key)
    if m and m[1] not in ("it","this","that"):
        whole = re.fullmatch(r"(?:my |this )?(?:computer|laptop|pc|screen)",m[1])
        return "apptime",("" if whole else m[1],7 if "week" in (m[2] or "") else 1)
    m = re.fullmatch(r"(?:what's|what is|show(?: me)?|how much is|tell me) my screen ?time( this week)?(?: today)?|(?:which|what) apps? (?:do|did|have) i use(?:d)? (?:the )?most( this week)?(?: today)?",key)
    if m:
        return "apptime",("",7 if m[1] or m[2] else 1)
    if re.fullmatch(r"(?:delete|erase|clear|forget) my screen ?time",key):
        return "apptime_drop",()
