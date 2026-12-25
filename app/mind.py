"""Pilot's own initiative: suggestions at the right moment, and plans for bigger wishes.

A suggestion only ever offers something Pilot can already do, and nothing happens before a yes.
A wish such as "get me ready for movie night" is planned by the language model from a short list of harmless steps.
"""
from collections import namedtuple
from contextlib import closing
import ctypes
from datetime import datetime, timedelta
import http.client
import json
import logging
import random
import re
import sqlite3
import threading
import time

import background
import commands
import everyday
import learning
import prefs
import recall
import windows

Idea = namedtuple("Idea","key sentence steps")
GAP = {"calm":3600,"lively":1200}  # Seconds between two suggestions.
STALE = 240  # A suggestion that couldn't be said in time is dropped.


# Habits ------------------------------------------------------------------------------

def _db():
    con = everyday.db()
    con.execute("CREATE TABLE IF NOT EXISTS habits (step TEXT, day TEXT, minute INTEGER)")
    return con


def record(steps, now=None):
    """Remember when apps are opened by voice, to notice habits. Kept for three weeks, on this PC."""
    now = now or datetime.now()
    kept = []
    for step in steps:
        kind, value = learning.resolve(step) or ("",None)
        if kind=="command" and value.startswith("open ") and not learning.uninstaller(value):
            kept.append(value)
    if kept:
        try:
            with closing(_db()) as con:
                con.execute("DELETE FROM habits WHERE day<?",((now-timedelta(days=21)).strftime("%Y-%m-%d"),))
                con.executemany("INSERT INTO habits VALUES (?,?,?)",[(step,now.strftime("%Y-%m-%d"),now.hour*60+now.minute) for step in kept])
        except sqlite3.Error as error:
            logging.warning("Habit not kept (%s)",type(error).__name__)


def forget():
    with closing(_db()) as con:
        con.execute("DELETE FROM habits")
    prefs.put("told",{})


def declined(key):
    """A no means not for two weeks."""
    prefs.put("told",{**prefs.get("told"),key:round(time.time()+14*86400)})


def habit(now):
    """Something done around this time on at least three other days, and not yet today."""
    minute, today = now.hour*60+now.minute, now.strftime("%Y-%m-%d")
    with closing(_db()) as con:
        rows = con.execute("SELECT step,COUNT(DISTINCT day) FROM habits WHERE day!=? AND ABS(minute-?)<=25 AND step NOT IN (SELECT step FROM habits WHERE day=?) GROUP BY step HAVING COUNT(DISTINCT day)>=3 ORDER BY 2 DESC",
                           (today,minute,today)).fetchall()
    for step, _ in rows:
        if learning.resolve(step) and not windows.match(step[5:],windows.windows())[0]:
            return step


# What Windows knows --------------------------------------------------------------------

def idle():
    """Seconds since the mouse or keyboard was used."""
    class Info(ctypes.Structure):
        _fields_ = [("size",ctypes.c_uint),("time",ctypes.c_uint)]
    info = Info(ctypes.sizeof(Info),0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return ((ctypes.windll.kernel32.GetTickCount()-info.time) & 0xffffffff)/1000


def undisturbed():
    """False during full-screen games, films and presentations."""
    state = ctypes.c_int()
    try:
        return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))!=0 or state.value in (5,7)
    except (OSError,AttributeError):
        return True


# Ideas -------------------------------------------------------------------------------

TIPS = [("dictation","By the way, I can type for you in any app. Say start dictation when you want that."),
        ("later","Did you know I can do things later? For example, in thirty minutes pause the music."),
        ("teach","You can teach me your own commands. For example, when I say movie time, open Netflix."),
        ("goal","You can give me a bigger job, such as, get me ready to study."),
        ("research","If you're curious about something, say look into it, and I'll read up on it while you do other things.")]
# For "any ideas?" when nothing special is going on.
BORED = [("game","How about a round of Snake?",["play snake"]),("stars","Want to catch some stars? It's a little game of mine.",["play star catcher"]),
         ("music","Some music, maybe? I could put on lofi beats.",["play lofi beats"]),("ball","The cat looks bored too. Should I throw the ball?",["throw the ball for the cat"]),
         ("pairs","Up for a memory game?",["play pairs"]),("walk","You could stretch your legs. Should I tell you when ten minutes are over?",["set a walk timer for 10 minutes"])]
_LIKES = re.compile(r"i (?:really )?(?:love|like|enjoy|follow|play) ((?:[\w'-]+ ){0,3}[\w'-]+)",re.I)


class Mind(threading.Thread):
    """Thinks in the background, so that listening never has to wait."""
    def __init__(self, live):
        super().__init__(daemon=True)
        self.live = live
        self.started = self.last = time.monotonic()
        self.busy_since = time.monotonic()
        self.ready = None
        self.mail_seen = None
        self.mail_check = 0
        self.tried = {}  # When something that needs the internet was checked last.

    def run(self):
        while not self.live.stop.wait(20):
            try:
                self.think()
                if self.live.dialogue.learn and self.live.state in ("wait","listen","mute") and not background.BUSY.is_set():
                    recall.quietly()
            except Exception as error:
                logging.warning("Thinking failed (%s)",type(error).__name__)

    def think(self):
        away = idle()
        if away>300:
            self.busy_since = time.monotonic()
        self.look_for_mail()
        level = prefs.get("initiative")
        now = time.monotonic()
        if level=="off" or self.ready or now-self.started<300 or now-self.last<GAP[level] or away>90 or not self.fits():
            return
        found = self.idea(datetime.now(),level)
        if found:
            self.offer(found)

    def fits(self):
        """Whether speaking up now would be welcome."""
        live = self.live
        return live.state in ("wait","listen") and not live.muted.is_set() and not live.dialogue.pending and not live.dialogue.game_on() and not live.dialogue.dictation() and time.monotonic()-live.talked>60 and undisturbed()

    def offer(self, found, kind="idea"):
        self.ready = (kind,found,time.monotonic())

    def take(self):
        """The next thing to say, as (kind, idea), or None."""
        if not self.ready:
            return None
        kind, found, when = self.ready
        if time.monotonic()-when>STALE:
            self.ready = None
            return None
        if not self.fits():
            return None
        self.ready = None
        if kind=="idea":
            self.last = time.monotonic()
            told = {k:v for k,v in prefs.get("told").items() if v>time.time()-60*86400}
            prefs.put("told",{**told,found.key:round(time.time()),**({"anytip":round(time.time())} if found.key.startswith("tip ") else {})})
        return kind, found

    def asked(self):
        """The user wants an idea right now."""
        found = self.idea(datetime.now())
        if not found or found.key.startswith("tip "):
            key, sentence, steps = random.choice([b for b in BORED if b[0]!=getattr(self,"before","") and (b[0]!="ball" or prefs.get("pet"))])
            self.before, found = key, Idea("bored "+key,sentence,steps)
        self.last = time.monotonic()
        return found

    def fresh(self, key, hours=20):
        return time.time()-prefs.get("told").get(key,0)>hours*3600

    def idea(self, now, level="lively"):
        late = now.hour>=23 or now.hour<4
        for find in ((self.sleep,) if late else (self.usual,self.rest,self.room,self.rain,self.task,*((self.hungry,self.interest,self.tip) if level!="calm" else ()))):
            if late or now.hour>=7:
                if find.__name__ in ("rain","interest"):
                    if time.monotonic()-self.tried.get(find.__name__,-1e9)<7200:
                        continue
                    self.tried[find.__name__] = time.monotonic()
                try:
                    found = find(now)
                except (OSError,ValueError,LookupError,TypeError) as error:
                    logging.info("No idea there (%s)",type(error).__name__)
                    continue
                if found and self.fresh(found.key,24*45 if found.key.startswith("tip ") else 20) and all(map(learning.resolve,found.steps)) and not learning.risky(found.steps):
                    return found

    def usual(self, now):
        step = habit(now) if self.live.dialogue.learn else None
        return Idea("habit "+step,f"You usually open {windows.label(step[5:])} around now. Should I?",[step]) if step else None

    def rest(self, now):
        minutes = (time.monotonic()-self.busy_since)/60
        if minutes>=90:
            return Idea("break",f"You've been at it for {everyday.duration(minutes//30*1800)}. Want a five minute break? I'll tell you when it's over.",["set a break timer for 5 minutes"])

    def sleep(self, now):
        return Idea("sleep","It's getting late. Should I dim the screen for you?",["dim the screen"])

    def room(self, now):
        import psutil
        import shutil
        disk = shutil.disk_usage(str(learning.BASE))
        if disk.free<disk.total*.05:
            return Idea("disk",f"You only have {disk.free//2**30} gigabytes left on this drive. Should I open storage settings?",["open storage settings"] if learning.resolve("open storage settings") else [])
        if psutil.virtual_memory().percent>92:
            return Idea("memory","Your computer's memory is almost full, so things may get slow. Should I tell you what's using it?",["computer usage"])

    def rain(self, now):
        if now.hour<11 and self.live.dialogue.online and "lat" in everyday._config() and self.fresh("rain") and everyday.weather(ask="rain").startswith("Probably. "):
            return Idea("rain","It will probably rain today. Take an umbrella if you go out.",[])

    def task(self, now):
        if not 10<=now.hour<17:
            return None
        with closing(everyday.db()) as con:
            row = con.execute("SELECT title FROM tasks WHERE done=0 AND due IS NULL ORDER BY id LIMIT 1").fetchone()
        if row:
            return Idea("task",f"You still have {row[0]} on your task list. Should I remind you at six?",[f"remind me at 6 PM to {row[0]}"])

    def hungry(self, now):
        import extras
        if prefs.get("pet") and extras.fullness()<25:
            return Idea("pet",f"{prefs.get('petname')} keeps looking at the food bowl. Should I feed the cat?",["feed the cat"])

    def interest(self, now):
        """News about something the user said they like."""
        if not self.live.dialogue.online or not self.live.dialogue.learn or not self.fresh("likes"):
            return None
        import briefing
        import skills
        liked = [m[1] for m in map(_LIKES.fullmatch,learning.load()["facts"]) if m and not re.search(learning._SECRET.pattern+r"|\b(?:my|his|her|their|our|you|your|him|them|being|to)\b",m[1],re.I)]
        if liked:
            topic = liked[now.toordinal()%len(liked)]
            titles = briefing.headlines(skills.news(topic),1)
            if titles:
                return Idea("likes",f"Since you like {topic}, there's news. {titles[0]}. Should I look into it?",["look into "+topic])

    def tip(self, now):
        return next((Idea("tip "+name,text,[]) for name,text in TIPS if self.fresh("tip "+name,24*45)),None) if self.fresh("anytip") else None

    def look_for_mail(self):
        import mail
        if not prefs.get("mailalerts") or time.monotonic()<self.mail_check or not mail.connected():
            return
        self.mail_check = time.monotonic()+300
        try:
            self.mail_seen, found = mail.newest(self.mail_seen)
        except mail.Trouble:
            return
        if found and not self.ready:
            names = " and ".join(dict.fromkeys(m["name"] for m in found))
            self.offer(Idea("mail",f"New email from {names}. {found[0]['subject']}." if len(found)==1 else f"New emails from {names}.",found),"mail")


# Bigger wishes -----------------------------------------------------------------------

GOAL = re.compile(r"(?:(?:please|can you|could you|help me)\s+)*(?:(?:get|make|set) (?:me|us|my (?:pc|laptop|computer|desk|screen)|the (?:pc|laptop|computer|screen)|everything|things) (?:all )?(?:ready|set|up|set up|prepared|cosy|cozy)\b|"
                  r"(?:prepare|set up) (?:me|my (?:pc|laptop|computer)|everything|things)? ?for\b|help me (?:study|relax|wind down|unwind|work|concentrate|sleep|get ready|prepare|get started|calm down)\b|"
                  r"i(?:'m| am) (?:about to|going to|starting to) (?:study|work|watch|game|play|relax|cook|exercise|work out|present|sleep)\b|it's (?:movie|game|study|work|party|bed)[ -]?time\b|"
                  r"surprise me\b|do something (?:nice|fun|useful)\b|what(?:ever)? do you think i need\b).*",re.I)
PLAN = """You plan small jobs on the user's Windows laptop. Return JSON {"do": [steps]} with one to five steps that together really help with their wish. Use only these forms, exactly:
open youtube | open spotify | open notepad | open calculator | open word | open an app from the list below
play lofi beats | play some jazz | set volume to 30 | dim the screen | turn up the brightness | set brightness to 40
focus for 45 minutes | set a tea timer for 5 minutes | in 45 minutes pause the music | remind me in 50 minutes to stretch
what's the weather today | brief me | list my tasks | look into easy dinner recipes | minimize chrome | feed the cat
Rules: choose steps that fit the wish. Never open more than two apps. Quiet for sleep, study and calls; no loud music at night. If the wish isn't about something the user does at this computer or beside it right now, return an empty list."""
SHOTS = [("Get me ready to study.",["focus for 45 minutes","play lofi beats","set volume to 25"]),("It's movie time.",["open youtube","dim the screen","set volume to 60"]),
         ("Help me wind down.",["play calm piano music","set volume to 20","dim the screen"]),("Get everything ready to paint the house.",[]),("Set up everything for my wedding.",[]),("Prepare for the invasion.",[])]


def alone(step, question=""):
    """Whether Pilot may choose this step itself. Nothing here can lose work, send anything or reach a stranger's site."""
    kind, value = learning.resolve(step) or ("",None)
    if kind=="command":
        return value.startswith("open ") and not learning.uninstaller(value) or value in ("volume up","volume down","play pause","show desktop")
    if kind=="tool":
        return value[0] in ("schedule","add_task","set_volume","weather","list_tasks","list_reminders","list_schedule","now_playing") and value[1].get("percent",0)<=70
    if kind=="extra":
        return value[0] in ("focus","play","stopwatch","list_read","pet") and value[1][:1]!=("hide",)
    if kind=="pc":
        return isinstance(value,tuple) and (value[0] in ("brightness","app") or value[0]=="window" and value[1]!="check")
    if kind=="plan":
        return all(alone(s,question) for s in learning.later_steps(value[0]))
    return kind in ("briefing","research")


def plan(wish, connect=lambda:http.client.HTTPConnection("127.0.0.1",11434,timeout=20)):
    """Harmless steps for a wish, or []."""
    apps = sorted({c[5:] for c in commands.SHORTCUTS if c.startswith("open ") and not learning.uninstaller(c) and not learning._BAD_APP.search(c)},key=len)[:60]
    messages = [{"role":"system","content":PLAN+"\nApps: "+", ".join(apps)}]
    for said, steps in SHOTS:
        messages += [{"role":"user","content":said},{"role":"assistant","content":json.dumps({"do":steps})}]
    payload = {"model":commands.model(),"stream":False,"think":False,"keep_alive":prefs.keep(),"options":{"temperature":.7 if "surprise" in wish.lower() else 0,"num_ctx":8192,"num_predict":200},
               "format":{"type":"object","properties":{"do":{"type":"array","items":{"type":"string","maxLength":120},"maxItems":5}},"required":["do"]},
               "messages":[*messages,{"role":"user","content":f"{wish} (It is {datetime.now():%A %H:%M}.)"}]}
    conn = connect()
    background.BUSY.set()
    try:
        conn.request("POST","/api/chat",json.dumps(payload),{"Content-Type":"application/json"})
        with conn.getresponse() as response:
            wanted = json.loads(json.loads(response.read(200_000))["message"]["content"])["do"]
    except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException):
        return []
    finally:
        background.BUSY.clear()
        conn.close()
    steps = [s for s in dict.fromkeys(w for w in wanted if isinstance(w,str)) if alone(s,wish)]
    apps = [s for s in steps if s.lower().startswith("open ")]
    return [s for s in steps if s not in apps[2:]][:5]
