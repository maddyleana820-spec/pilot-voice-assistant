"""Everyday helpers: distances, trips, loans, body mass, Morse code, QR codes, a metronome, workouts, quotes and new words."""
from collections import deque
import logging
import math
import random
import re
import threading
import time

import calm
import everyday
from organizer import number
import tracker
import wordplay

ONLINE = {"far"}
SAY = deque()  # Sentences for the robot to say at the next quiet moment. The robot puts its own list here.

# Places and trips --------------------------------------------------------------------


def distance(a, b):
    """Kilometers along the surface of the earth."""
    la, lb = math.radians(a["lat"]), math.radians(b["lat"])
    h = math.sin((lb-la)/2)**2+math.cos(la)*math.cos(lb)*math.sin(math.radians(b["lon"]-a["lon"])/2)**2
    return 2*6371*math.asin(math.sqrt(h))


def do_far(place, start=""):
    try:
        there = everyday.find_city(place)
        here = everyday.find_city(start) if start else everyday._config()
    except (OSError,ValueError,KeyError,TypeError):
        return wordplay.OFFLINE
    if not here or "lat" not in here:
        return f"I couldn't find {start[:60]}." if start else wordplay.NO_CITY
    if not there:
        return f"I couldn't find {place[:60]}."
    far = distance(here,there)
    return f"{there['city']} is about {round(far,-1) if far>200 else round(far):,.0f} kilometers from {here['city']} in a straight line, or {far*.6214:,.0f} miles."


def do_trip(far, speed):
    if not speed:
        return "Then you'd never arrive."
    return f"About {everyday.duration(max(60,round(far/speed*60)*60))} without a break."


# Money and body ----------------------------------------------------------------------

def do_loan(amount, rate, months):
    monthly = rate/1200
    pay = amount*monthly/(1-(1+monthly)**-months) if monthly else amount/months
    return f"You'd pay {pay:,.0f} a month. Over {everyday_months(months)} that's {pay*months:,.0f}, so {pay*months-amount:,.0f} in interest."


def do_saving(amount, months):
    return f"Put aside {amount/months:,.2f} a month, or {amount/(months*30.44):,.2f} a day.".replace(".00","")


def everyday_months(months):
    return f"{months//12} year{'s' if months!=12 else ''}" if months%12==0 else f"{months} months"


def do_bmi(kilos, meters):
    value = kilos/meters**2
    how = "below the usual range for adults" if value<18.5 else "in the usual range for adults" if value<25 else "a little above the usual range for adults" if value<30 else "above the usual range for adults"
    return f"Your body mass index is {value:.1f}, {how}. It doesn't tell muscle from fat, so see it as a rough guide."


# Morse code --------------------------------------------------------------------------

MORSE = dict(zip("abcdefghijklmnopqrstuvwxyz0123456789",".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.".split()))


def do_morse(text):
    letters = [c for c in text.lower() if c in MORSE][:12]
    if not letters:
        return "I can only do letters and numbers."
    play(tones(text.lower()[:40]))
    return "; ".join(" ".join("dot" if s=="." else "dash" for s in MORSE[c]) for c in letters)+"."


def tones(text, unit=.07):
    import numpy as np
    def sound(units, on):
        t = np.arange(int(units*unit*calm.RATE))/calm.RATE
        edge = np.clip(np.minimum(t,t[::-1])/.005,0,1)
        return np.sin(2*np.pi*620*t)*edge*(.4 if on else 0)
    parts = []
    for c in text:
        for sign in MORSE.get(c,""):
            parts += [sound(1 if sign=="." else 3,True),sound(1,False)]
        parts.append(sound(6 if c==" " else 2,False))
    return np.concatenate(parts).astype(np.float32)


def play(wave):
    """A short sound that doesn't hold up the answer."""
    def run():
        import sounddevice as sd
        try:
            sd.play(wave,calm.RATE,blocking=True)
        except (OSError,sd.PortAudioError) as error:
            logging.warning("A sound couldn't be played (%s)",type(error).__name__)
    threading.Thread(target=run,daemon=True).start()


# Metronome ---------------------------------------------------------------------------

def beat(speed, count=4):
    """One bar, the first beat higher, which the calm player repeats without a seam."""
    import numpy as np
    n = round(60/speed*calm.RATE)
    out = np.zeros(n*count,np.float32)
    t = np.arange(int(.04*calm.RATE))/calm.RATE
    for i in range(count):
        out[i*n:i*n+len(t)] = np.sin(2*np.pi*(1500 if i==0 else 1000)*t)*np.exp(-t*110)*.9
    return out


def do_beat(speed, count=4):
    speed, count = max(30,min(240,speed)), max(1,min(12,count))
    calm.start(calm.Player(f"metronome {speed}",wave=beat(speed,count)))
    return f"{speed} beats per minute. Say, stop the metronome, when you're done."


# QR codes ----------------------------------------------------------------------------

def do_qr(what=""):
    """Shown in a window and made here. Nothing is sent anywhere."""
    import extras
    import writer
    text = what or writer._clipboard().strip()
    if not text:
        return "Copy a link or some text first, then ask again."
    if len(text)>1500:
        return "That's too long for a QR code. Copy something shorter."
    extras.SHOW.put(("qr",text))
    return "Here's the QR code. Point your phone's camera at it."


# Workouts ----------------------------------------------------------------------------

MOVES = {"full":("jumping jacks","squats","push-ups","high knees","lunges","a plank","sit-ups","step-ups on something sturdy","triceps dips on a chair","mountain climbers","side planks","running on the spot"),
         "stretch":("slowly rolling your shoulders","turning your head from side to side","reaching up high","touching your toes, as far as is comfortable","stretching your chest with your hands behind your back","leaning to each side","circling your wrists","pulling each knee to your chest"),
         "desk":("rolling your shoulders back","stretching your neck to each side","squeezing your shoulder blades together","stretching your wrists","standing up and sitting down","twisting gently to each side")}


class Workout(threading.Thread):
    """Calls out one exercise after another."""
    def __init__(self, kind, minutes):
        super().__init__(daemon=True)
        self.kind, self.over = kind, threading.Event()
        self.work, self.rest = (30,10) if kind=="full" else (25,5)
        self.count = max(3,round(minutes*60/(self.work+self.rest)))

    def run(self):
        moves = MOVES[self.kind]
        if self.over.wait(6):
            return
        for i in range(self.count):
            name = moves[i%len(moves)]
            SAY.append(f"{'First' if i==0 else 'Last one' if i==self.count-1 else 'Next'}, {name}. {self.work} seconds. Go!")
            if self.over.wait(self.work+3):
                return
            if i<self.count-1:
                SAY.append("And rest.")
                if self.over.wait(self.rest):
                    return
        SAY.append("Done! Well done. Have some water.")
        self.over.set()


_workout = None


def do_workout(kind="full", minutes=7):
    global _workout
    do_workout_stop()
    _workout = Workout(kind,max(2,min(45,minutes)))
    _workout.start()
    what = {"full":"workout","stretch":"stretching break","desk":"desk stretch"}[kind]
    return f"A {minutes} minute {what} with {_workout.count} exercises. Go at your own pace, and stop if anything hurts. Get ready."


def do_workout_stop():
    global _workout
    was, _workout = _workout, None
    if was and not was.over.is_set():
        was.over.set()
        return "Okay, I stopped the workout."
    return "No workout is running."


# Quotes, words and talk --------------------------------------------------------------

QUOTES = ("A journey of a thousand miles begins with a single step. That's from Lao Tzu.","Well begun is half done. An old Greek saying.","Fall seven times, stand up eight. A Japanese proverb.","The best time to plant a tree was twenty years ago. The second best time is now. A proverb.",
          "He who has a why to live can bear almost any how. Friedrich Nietzsche wrote that.","No act of kindness, no matter how small, is ever wasted. From Aesop's fables.","Little by little, one travels far. A Spanish proverb.","It does not matter how slowly you go, as long as you do not stop. That's an old saying linked to Confucius.",
          "What we know is a drop, what we don't know is an ocean. A saying linked to Isaac Newton.","If you want to go fast, go alone. If you want to go far, go together. A proverb.","Fortune favors the bold. A Latin proverb.","Smooth seas do not make skillful sailors. A proverb.",
          "The obstacle is the way. That's the idea of Marcus Aurelius in a few words.","We suffer more often in imagination than in reality. Seneca wrote that.","Drop by drop is the water pot filled. That's from the Buddha.","Be the change you wish to see. That sums up an idea of Gandhi's.",
          "Many hands make light work. A proverb.","After rain comes sunshine. A proverb.","Where there is love there is life. Gandhi said that.","A smooth word costs nothing. A proverb.")
WORDS = (("serendipity","finding something good without looking for it"),("petrichor","the smell of rain on dry ground"),("ephemeral","lasting only a short time"),("resilient","able to recover quickly from trouble"),("eloquent","speaking clearly and beautifully"),("meticulous","very careful about every detail"),
         ("ubiquitous","found everywhere"),("candid","honest and open"),("tenacious","not letting go or giving up"),("nostalgia","a warm longing for the past"),("pragmatic","choosing what works over what is perfect"),("ambiguous","having more than one possible meaning"),("zeal","great energy for something you believe in"),
         ("lucid","clear and easy to understand"),("gregarious","fond of company"),("frugal","careful with money and never wasteful"),("ineffable","too great to put into words"),("juxtapose","to put side by side, so that the difference shows"),("quixotic","full of ideals, but not very practical"),("sonder","realizing that every stranger has a life as full as your own"),
         ("alacrity","cheerful readiness"),("benevolent","kind and wanting to help"),("conundrum","a tricky problem"),("diligent","hard-working and careful"),("euphoria","a feeling of great happiness"),("fortuitous","happening by lucky chance"),("halcyon","calm and happy, as in halcyon days"),("impeccable","without any fault"),
         ("laconic","using very few words"),("mellifluous","sweet and smooth to hear"),("novice","someone new to something"))
TALK = ("If you could have dinner with anyone from history, who would it be?","What's the best thing you've eaten this month?","Which skill would you learn if you had a free year?","What's a small thing that always makes your day better?","Where would you go if you could leave tomorrow?","Which film could you watch again and again?","What did you want to be when you were ten?",
        "What's the kindest thing a stranger has done for you?","Would you rather be able to fly or to be invisible?","What's a place from your childhood you still think about?","Which song always lifts your mood?","What's something you changed your mind about?")
TWISTERS = ("She sells seashells by the seashore.","How much wood would a woodchuck chuck, if a woodchuck could chuck wood?","Peter Piper picked a peck of pickled peppers.","Red lorry, yellow lorry, red lorry, yellow lorry.","Six sticky skeletons slept silently.","Fuzzy Wuzzy was a bear. Fuzzy Wuzzy had no hair.","Toy boat, toy boat, toy boat.")
RATHER = ("fight one horse-sized duck or a hundred duck-sized horses","live without music or without films","always be ten minutes late or always twenty minutes early","speak every language or play every instrument","have a rewind button or a pause button for your life","live by the sea or in the mountains","read minds or see the future","never have to sleep or never have to eat")
_before = {}


def _pick(name, options):
    """Something other than last time."""
    choice = random.choice([o for o in options if o!=_before.get(name)])
    _before[name] = choice
    return choice


def do_quote():
    return _pick("quote",QUOTES)


def do_word():
    word, means = WORDS[time.localtime().tm_yday%len(WORDS)]
    return f"Today's word is {word}. It means {means}."


def do_talk(what):
    return f"Would you rather {_pick(what,RATHER)}?" if what=="rather" else _pick(what,TWISTERS if what=="twister" else TALK)


# Focus -------------------------------------------------------------------------------

def focused(minutes):
    """Kept with the other things the user counts."""
    tracker._change("INSERT INTO counted(what,day,amount) VALUES('focus',?,?)",time.strftime("%Y-%m-%d"),minutes)


def do_focused(days=1):
    from datetime import date, timedelta
    rows = tracker._rows("SELECT day,SUM(amount) FROM counted WHERE what='focus' AND day>=? GROUP BY day",(date.today()-timedelta(days=days-1)).isoformat())
    when = "today" if days==1 else "in the last seven days"
    total = sum(amount for _,amount in rows)
    if not total:
        return f"You haven't started a focus session {when}. Say, focus for 25 minutes."
    return f"{everyday.duration(total*60).capitalize()} of focus {when}"+(f", on {len(rows)} {'day' if len(rows)==1 else 'different days'}." if days>1 else ".")


# Requests ----------------------------------------------------------------------------

def _num(text):
    return float(text.replace(",","")) if re.match(r"\d",text) else float(number(text) or 0)


_BIG = r"[$€£₹]?(\d[\d,]*(?:\.\d+)?)(?: (thousand|lakhs?|lacs?|million|crores?))?(?: (?:rupees|dollars|euros|pounds))?"


def _much(digits, word):
    return _num(digits)*{"thousand":1e3,"lakh":1e5,"lac":1e5,"million":1e6,"crore":1e7}.get((word or "").rstrip("s"),1)


def _months(count, unit):
    return round(_num(count)*(12 if unit.startswith("year") else 1))


def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(r"how far (?:away )?is (?:it )?(?:from )?([a-z][a-z .,'-]{1,40}?) (?:from|to) ([a-z][a-z .,'-]{1,40})|(?:what's |what is )?(?:the )?distance (?:between|from) ([a-z][a-z .,'-]{1,40}?) (?:and|to) ([a-z][a-z .,'-]{1,40})",key)
    if m and not re.search(r"\b(?:sun|moon|earth|mars|star|planet|galaxy|jupiter|venus|saturn)\b",key):
        a, b = (m[1],m[2]) if m[1] else (m[3],m[4])
        return "far",(a,"" if re.fullmatch(r"(?:here|me|us|home|my (?:home|city|place))",b) else b)
    m = re.fullmatch(r"how far(?: away)? is (?!it\b|that\b|this\b|the\b|my\b|too\b|he\b|she\b|your\b|our\b|his\b|her\b|their\b|a\b|an\b|one\b)([a-z][a-z .,'-]{2,40}?)(?: from here| from me| away)?",key)
    if m and not re.search(r"\b(?:sun|moon|earth|mars|star|planet|jupiter|venus|saturn|space)\b",key):
        return "far",(m[1],"")
    m = re.fullmatch(r"how long (?:does it take|will it take|would it take|do i need|is the drive)?(?: to (?:drive|go|ride|cycle|walk|travel))? ?(?:does |for )?([\d,.]+|[a-z]+) ?(?:km|kilometers|kilometres|miles)(?: take)? (?:at|with|going) ([\d.]+|[a-z]+) ?(?:km|kilometers|kilometres|miles|kmh|mph|km/h)?(?: ?(?:per|an|/) ?(?:hour|h))?",key)
    if m and _num(m[1]) and _num(m[2]):
        return "trip",(_num(m[1]),_num(m[2]))
    m = re.fullmatch(rf"(?:(?:what(?:'s| is| would be)|how much (?:is|would be)) (?:the |my |an? )?)?(?:monthly (?:payment|installment|instalment)|emi|monthly rate)s? (?:for|on|of) (?:a )?(?:loan (?:of )?)?{_BIG}(?: loan)? at ([\d.]+) ?(?:%|percent)(?: interest)? (?:over|for|in) (\w+) (years?|months?)",key)
    if m and _months(m[4],m[5]) and _much(m[1],m[2]):
        return "loan",(_much(m[1],m[2]),float(m[3]),_months(m[4],m[5]))
    m = re.fullmatch(rf"how much (?:do i (?:need|have) to|should i|must i) (?:save|put aside)(?: (?:each|every|a|per) (?:month|day))? to (?:have|get|reach|save) {_BIG} (?:in|within|after) (\w+) (years?|months?)",key)
    if m and _months(m[3],m[4]):
        return "saving",(_much(m[1],m[2]),_months(m[3],m[4]))
    if re.search(r"\b(?:bmi|body mass index)\b",key):
        kilos, meters = re.search(r"([\d.]+) ?(?:kg|kilos?|kilograms?)\b",key), re.search(r"(?:([\d.]+) ?(?:cm|centimet(?:er|re)s?)|(\d(?:\.\d+)?) ?(?:m|met(?:er|re)s?)(?: (\d\d))?)\b",key)
        if kilos and meters:
            tall = float(meters[1])/100 if meters[1] else float(meters[2])+(int(meters[3])/100 if meters[3] else 0)
            if .8<tall<2.6 and 20<float(kilos[1])<400:
                return "bmi",(float(kilos[1]),tall)
    m = re.fullmatch(r"(?:what(?:'s| is)|say|spell|play|tap|write|how do you (?:say|write)) (.{1,40}?) in morse(?: code)?|morse code (?:for|of) (.{1,40})",key)
    if m:
        return "morse",(re.sub(r"^the word ","",m[1] or m[2]),)
    m = re.fullmatch(r"(?:start |play |turn on |give me |set )?(?:a |the )?(?:metronome|beat)(?: (?:at|to|with|of))? (\d{2,3})(?: (?:bpm|beats(?: per| a) minute))?(?: in (three|four|two|six) ?(?:four|quarter|time)?)?|(?:start|turn on) (?:a |the )?metronome",key)
    if m:
        return "beat",(int(m[1]) if m[1] else 100,int(number(m[2])) if m[2] else 4)
    if re.fullmatch(r"(?:stop|turn off|end|switch off) (?:the )?(?:metronome|beat)|(?:turn|switch) the metronome off",key):
        return "calm_stop",()
    m = re.fullmatch(r"(?:make|create|show|give|generate|turn)(?: me)? (?:a |an |the )?(?:qr|q r|cue are|q\.r\.) ?code(?: (?:for|from|of|with|out of) (.{2,300}))?|(?:turn|make|put) (?:this|that|it|the clipboard|what i copied|this link|the link) (?:into|in|to) (?:a |an )?(?:qr|q r) ?code",key)
    if m:
        what = m[1] or ""
        if re.fullmatch(r"(?:this|that|it|the|my|this link|the link|what i(?: just)? copied|(?:the|my) clipboard|the (?:copied )?(?:text|link)|this text)",what):
            what = ""
        return "qr",(t[-len(what):] if what else "",)
    m = re.fullmatch(r"(?:start|do|give me|let's do|begin|i want(?: to do)?|guide me through)? ?(?:a |an |my )?(?:(?:quick|short|little) )?(?:(\d{1,2}|[a-z]+) minutes? )?(?:(?:quick|short|little|full body|home) )?(workout|work ?out|exercise|training|stretching(?: break| session| exercise)?|stretch(?:ing)?(?: break| session)?|desk (?:stretch|exercise|workout)(?:es|s)?)(?: (?:session|routine))?(?: for (\d{1,2}|[a-z]+) minutes?)?",key)
    if m and re.match(r"start|do|give|let's|begin|i want|guide",key):
        length = m[1] or m[3]
        if not length or length.isdigit() or number(length):
            kind = "desk" if m[2].startswith("desk") else "stretch" if m[2].startswith("stretch") else "full"
            return "workout",(kind,int(_num(length)) if length else 7 if kind=="full" else 3)
    if re.fullmatch(r"(?:stop|end|cancel|quit|finish) (?:the |my )?(?:workout|work out|exercise|training|stretching|stretch)",key):
        return "workout_stop",()
    if re.fullmatch(r"(?:give|tell|read|say)(?: me)? (?:a |an |the |some |another )?(?:(?:nice|good|inspiring|inspirational|motivational|famous|wise) )*(?:quotes?|proverb|saying|words of wisdom|motivation)(?: of the day)?|(?:quote of the day|motivate me|inspire me|give me (?:some )?(?:courage|encouragement|motivation|inspiration)|i (?:need|could use) (?:some |a little )?(?:encouragement|courage|inspiration)|i need (?:some )?motivation)",key):
        return "quote",()
    if re.fullmatch(r"(?:(?:what's|what is|tell me|give me) )?(?:the |a |today's )?(?:word of the day|new word|word for today)|teach me a (?:new )?word",key):
        return "word",()
    if re.fullmatch(r"(?:give|tell)(?: me)? (?:a |another |some )?(?:conversation|ice ?breaker|small talk)(?: starters?| topics?| questions?)?|(?:give me |ask me )?something to talk about|what (?:should|can) we talk about",key):
        return "talk",("start",)
    if re.fullmatch(r"(?:(?:tell|give|say)(?: me)? )?(?:a |another )?tongue ?twister",key):
        return "talk",("twister",)
    if re.fullmatch(r"(?:let's )?(?:play |ask me |give me )?(?:a |another )?(?:would you )?rather(?: question)?",key):
        return "talk",("rather",)
    m = re.fullmatch(r"how (?:much|long) (?:did i|have i(?: been)?|was i) focus(?:ed|ing|sed)?( this week)?(?: today)?|(?:what's |show )?my focus (?:time|statistics|stats)( this week)?(?: today)?",key)
    if m:
        return "focused",(7 if m[1] or m[2] else 1,)