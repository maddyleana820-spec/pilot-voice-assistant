import difflib
import random
import re
import time
from voice_menu import command
from commands import direct, named, plan, routine
from streaming import Reply
from extensions import aliases
import access
import agenda
import around
import chesstalk
import background
import briefing
import extras
import fixes
import learning
import mail
import mind
import pc
import outside
import papers
import planner
import calm
import podcasts
import prefs
import radio
import addons
import press
import sight
import smarthome
import recall
import reflex
import scribe
import skills
import talents
import temper
import vision
import voicegames
import windows
import wording
import writer
from feelings import CUE, fits
from everyday import request as everyday_request
from organizer import request as local_request

ADDRESS = re.compile(r"^(?:(?:hey|hi|hello|okay|ok|yo)[\s,.!-]+)?(?:pilot|pylot|pie lot)\b[\s,.!?:-]*", re.I)
# "Open calculator, Pilot." The comma avoids waking on "she wants to be a pilot".
ADDRESS_END = re.compile(r",\s*(?:pilot|pylot|pie lot)[\s.!?]*$", re.I)
# Other ways Whisper writes the name. These are real words too, so a request must follow.
NEARLY = re.compile(r"^(?:(?:hey|hi|hello|okay|ok|yo)[\s,.!-]+)?(?:pilots|pilot's|pilate|pilates|pirate|pylon|pillar|pillow|polite|palette|pallet|highlights?|highlight's|high ?lot|hi[- ]?lot|"
                    r"hi[- ]?let'?s?|h[iy]l[aei](?:t|sh|st)|by ?lot|buy a lot|pile it|pile up|pi lot|p[iy]l[aeo]t+e?|island|eyelet|bylaw|violent)\b[\s,.!?:-]*(?=\S)",re.I)
REQUEST = re.compile(r"(?:please |can you |could you |will you |would you |i want (?:you )?to )*(?:open|close|quit|exit|play|pause|resume|stop|set|turn|switch|what|what's|whats|who|who's|when|where|why|how|which|"
                     r"is|are|do|does|did|will|tell|show|remind|wake|add|search|find|google|mute|unmute|volume|go|start|launch|take|scroll|read|make|give|learn|minimi[sz]e|maximi[sz]e|"
                     r"summari[sz]e|explain|translate|write|type|copy|paste|save|press|click|lock|cancel|snooze|check|help|remember|forget|next|previous|any)\b",re.I)
YES = re.compile(r"\b(?:confirm\w*|conform|yes|yeah|yep|yup|sure|okay|ok|do it|go ahead|go for it|please do|of course|absolutely|definitely|correct|that's right|right)\b",re.I)
NO = re.compile(r"\b(?:no|nope|nah|cancel\w*|don't|do not|never ?mind|stop|not now|leave it|wait|forget it)\b",re.I)
FOLLOW_UP = prefs.DEFAULTS["followup"]  # seconds to continue a conversation without repeating the name
OFFLINE = "Looking things up online is turned off. You can turn it on in my settings."
DICTATION = 120  # Seconds of silence after which dictation ends by itself.
PAGES = {"today":"Today","routine":"Routines","routines":"Routines","practice":"Practice","voice practice":"Practice","voice":"Voice","voices":"Voice","sound":"Voice","microphone":"Listening","mic":"Listening","listening":"Listening","robot":"Robot","privacy":"Privacy","accessibility":"Accessibility","memory":"Memory","list":"Lists","lists":"Lists",
         "email":"Email","gmail":"Email","mail":"Email","pet":"Pet","cat":"Pet","game":"Pet","games":"Pet","tracker":"Tracker","habit":"Tracker","habits":"Tracker","email account":"Email","email accounts":"Email",
         "alert":"Alerts","alerts":"Alerts","notification":"Alerts","notifications":"Alerts",
         "smart home":"Smart home","home assistant":"Smart home","add-ons":"Add-ons","add-on":"Add-ons","add ons":"Add-ons","addons":"Add-ons","addon":"Add-ons","phone":"Phone","phone call":"Phone","phone calls":"Phone"}
SEND = re.compile(r"(?:(?:yes|yeah|yep|yup|sure|okay|ok|confirm|please|do it|go ahead|send it|send that|send the email|absolutely|definitely|now|that's right|correct)[ ,.!]*)+")
SUGGEST = re.compile(r"(?:(?:do you have |have you got |got |give me )?(?:any |some |a |an )?(?:suggestions?|ideas?|recommendations?)(?: for me)?|(?:please )?(?:suggest|recommend)(?: me)? (?:something|things|anything)(?: to do)?|"
                     r"what (?:do you suggest|should i do(?: now| next)?)|i'm (?:so |really |a bit )?bored|entertain me)")


def follow_up():
    return prefs.get("followup")


def clock_answer(key):
    key = re.sub(r"^(?:please |can you |could you )?(?:tell me )?","",key.replace("’","'"))
    if key in ("what time is it","what's the time","what is the time","the time","what time is it now"):
        return time.strftime("It's %H:%M.")
    if key in ("what's the date","what is the date","what day is it","what's today's date",
               "what is today's date","what's the date today","what day is it today","the date"):
        return time.strftime("It's %A, %B ")+str(time.localtime().tm_mday)+"."


UNFINISHED = re.compile(r"(?:\b(?:and|or|but|then|to|the|a|an|my|your|for|from|with|of|at|in|about|that|if|because|so|than|is|are|um|uh|remind me|set|tell me|search|open|play|close|put|add|call|send)|,|-|\.\.\.|…)\W*$",re.I)


def finished(text):
    """True when nothing can follow, such as "close Spotify". False in the middle of a sentence. None when it isn't clear."""
    said = ADDRESS.sub("",text).strip()
    key = said.lower().strip(" .!?,")
    if text.rstrip().endswith("?") and not re.search(r"\b(?:and|or|but|the|a|an|my|your|if|because|than)\W*$",said,re.I):
        return True if clock_answer(key) else None  # "Where are you from?"
    if not key or said[-1:] in ",-" or text.rstrip().endswith(("...","…")) or UNFINISHED.search(said.rstrip(" .!?")) and not learning.resolve(said):
        return False
    if clock_answer(key):
        return True
    step = learning.resolve(said)
    if step and (step[0] in ("command","close") or step[0]=="tool" and step[1][0] in ("set_volume","get_volume","now_playing")):
        return True
    return None


HELP = ("I can open, close and arrange your apps, start your games, find files, play music, set timers and reminders, check the weather, the news and your computer, "
        "write down what you dictate, correct or rewrite text you select, translate, tell stories, keep your diary, do sums, keep lists, handle your Gmail, play games, and explain what's on your screen. Tell me a goal, such as, get me ready to study, and I'll plan it. I can also research something in the background while you do other things. If I don't know how to do something, I'll try to find out, or you can teach me.")


def small_talk(key):
    """Greetings and thanks, answered at once and not always the same way."""
    if re.fullmatch(r"(?:hi|hello|hey|hey there|hello there|hi there|are you (?:there|awake|listening)|you there)",key):
        return random.choice(("Hi! What's up?","Hey, I'm listening.","Hi there. What do you need?","Hey! Go ahead."))
    if re.fullmatch(r"good (?:morning|afternoon|evening)",key):
        return key.capitalize()+random.choice(("! What's first?","! Good to hear you.","! What are we doing?"))
    if re.fullmatch(r"(?:good night|goodnight)",key):
        return random.choice(("Good night. Sleep well.","Night! Rest up."))
    if re.fullmatch(r"(?:what (?:can|do) you do|what are you able to do|help|help me|how can you help(?: me)?)",key):
        return HELP


THANKS = re.compile(r"(?:(?:ok|okay|great|perfect|cool|nice|good|awesome|oh|alright|all right),? )*(?:thanks|thank you|thx|cheers)(?:,? (?:so much|a lot|a million|very much|again|pilot|buddy|man|for (?:that|this|the help|your help|helping(?: me)?|watching)))*")
# While other sound plays, only these work without the name. A video could say anything else.
PLAIN = re.compile(r"(?:please )?(?:stop|pause|resume|continue|play|next|skip|skip (?:this|it)|(?:stop|pause|resume|continue|play) (?:it|the (?:video|music|song))|next (?:video|song|track)|previous (?:video|song|track)|mute|unmute|louder|quieter|"
                   r"volume (?:up|down)|turn (?:it|the volume) (?:up|down)|set (?:the )?volume to \d{1,3}(?: ?%| percent)?|(?:exit |make it )?full ?screen)(?: please)?",re.I)

MY_VOICE = {"learn":r"(?:please )?(?:learn|remember|memori[sz]e|recogni[sz]e|save|get to know) my voice(?: again)?|(?:let me |i want to )?teach you my voice",
            "mine":r"(?:please )?(?:only |just )(?:listen|respond|react|answer|pay attention) to (?:me|my voice)(?: only)?|(?:please )?(?:listen|respond|answer) (?:only|just) to (?:me|my voice)|(?:please )?(?:ignore|don't listen to) (?:everyone|everybody|anyone|the) (?:else|others?|other (?:people|voices))|ignore other (?:people|voices)",
            "everyone":r"(?:please )?(?:listen|respond|answer) to (?:everyone|everybody|anyone|all of us|other people)(?: again| too)?",
            "forget":r"(?:please )?(?:forget|delete|erase|remove) (?:the recording of )?my voice(?: (?:sample|recording))?"}


# Python keeps 512 patterns ready and builds the others again every time. Pilot has more,
# and building them for each sentence took half a second.
re._MAXCACHE = max(getattr(re,"_MAXCACHE",0),8192)

# "Check the weather for me": the last two words mean nothing.
FOR_ME = re.compile(r"^(\s*(?:please |(?:can|could|would|will) you (?:please )?)*(?:open|launch|start|close|cancel|delete|stop|check|turn|show|play|find|look|get|take|lock|mute|pause|set|clear|remove|kill|search|put|end|shut|read)\b.{3,}?),? for me(?=(?: please| now)?[ .!?]*$)",re.I)


class Said:
    """One request on its way through the stages of Dialogue."""
    def __init__(self, text):
        self.text = text

    @property
    def key(self):
        return self.text.lower().strip(" .!?,")

    @property
    def plain(self):
        return self.key.replace("’","'")


class Dialogue:
    def __init__(self, wake=False):
        self.wake = wake
        self.look = True
        self.learn = True
        self.online = True
        self.teaching = None
        self.last = ("",0)
        self.complaint = fixes.Complaint()  # Open after "that's not what I said".
        self.repeatable = ""  # The last request, for "do that again".
        self.unheard = ("",0)  # The last request that was ignored because it had no name.
        self.ignored = False
        self.asked_again = False
        self.opened = ""
        self.awake_until = 0
        self.called = 0  # Until when a click, the hotkey or typing counts as saying the name.
        self.noisy = lambda: False  # Whether other sound is playing on this computer.
        self.history = []
        self.recent = []  # What was just done: (when, what was said, the answer, timers and reminders it added).
        self.style = prefs.get("tone")
        self.mood = "warm"
        self.dictating = 0  # Until when everything said is typed.
        self.confirm_by = 0
        self.pending = []
        self.private_request = None
        self.game = None
        self.game_until = 0
        self.letter = None  # An email that still needs its text, and until when to wait for it.

    @classmethod
    def warm(cls):
        """Build every pattern before the first request, on a sentence that means nothing."""
        d = cls()
        d.wake = False
        d.accept("zorb the quiet lantern")

    def compose(self, letter):
        self.letter = (letter,time.monotonic()+45)
        return "What should it say?"

    def writing(self):
        if self.letter and time.monotonic()>=self.letter[1]:
            self.letter = None
        return bool(self.letter)

    def game_on(self):
        if self.game and time.monotonic()>=self.game_until:
            self.game = None
        return bool(self.game)

    def awake(self, moment=None):
        """Whether speech that began at this moment can skip the name."""
        moment = time.monotonic() if moment is None else moment
        return not self.wake or self.dictation() or bool(self.pending) or self.lesson_open() or self.game_on() or self.writing() or moment < self.awake_until

    def dictation(self):
        return time.monotonic()<self.dictating

    def insisted(self, text):
        """Someone who asks the same thing twice is talking to Pilot, even without the name."""
        before, when = self.unheard
        now = time.monotonic()
        self.unheard = (text,now)
        same = difflib.SequenceMatcher(None,learning.key_of(before),learning.key_of(text)).ratio()
        return bool(before) and now-when<25 and same>=.72 and 2<=len(text.split())<=20 and bool(REQUEST.match(text))

    def lesson_open(self):
        if self.teaching and time.monotonic()>=self.teaching["until"]:
            self.teaching = None
        return bool(self.teaching)

    def start_lesson(self, phrase):
        """The next thing said explains what an unknown phrase should do."""
        self.teaching = {"phrase":phrase,"until":time.monotonic()+30,"tries":0}

    def continue_lesson(self, text):
        lesson = self.teaching
        key = learning.key_of(text)
        if re.fullmatch(r"(?:no )?(?:never ?mind|nothing|no|no thanks|forget it|skip|skip it|don't worry|leave it)",key):
            self.teaching = None
            return "say","Okay."
        if not lesson["phrase"]:
            wrong = learning.problem(text)
            if not wrong:
                lesson["phrase"] = text
            return "say",wrong or f"What should I do when you say {key}?"
        steps, unknown = learning.split_steps(text)
        if not steps:
            lesson["tries"] += 1
            if lesson["tries"]>=3:
                self.teaching = None
                return "say","Let's try that another time."
            return "say",f"I don't know how to {unknown or text}. I can open an app or website, press keys, or do anything I already know. Or say never mind."
        self.teaching = None
        return self.propose(lesson["phrase"],steps)

    def propose(self, phrase, steps):
        wrong = learning.problem(phrase)
        if wrong:
            return "say",wrong
        if not learning.risky(steps):
            learning.teach(phrase,steps)
            return "routine",(f"Got it. From now on, {learning.key_of(phrase)} means {learning.describe(steps)}.",steps)
        self.pending = ["learn a command"]
        self.private_request = ("learn",(phrase,steps))
        self.confirm_by = time.monotonic()+12
        return "say",f"When you say {learning.key_of(phrase)}, I'll {learning.describe(steps)}. Is that right?"

    def run_taught(self, steps):
        if not learning.risky(steps):
            return "routine",("",steps)
        self.pending = ["taught steps"]
        self.private_request = ("routine",("",steps))
        self.confirm_by = time.monotonic()+12
        return "say","That will "+learning.describe(steps)+". Should I go ahead?"

    def corrected(self, text):
        """"No, I meant open calculator" also teaches the phrase that was misheard."""
        m = re.fullmatch(r"(?:no,? |sorry,? |wrong,? )*(?:i meant|i said|i mean)(?: to say)?,? (.+)",text.strip().rstrip(".!?"),re.I)
        if not m:
            return None
        said, when = self.last
        steps, _ = learning.split_steps(m[1])
        close = difflib.SequenceMatcher(None,learning.key_of(said),learning.key_of(m[1])).ratio()
        if said and re.search(r"\bi said\b",text[:m.start(1)],re.I) and time.monotonic()-when<90 and fixes.learn(said,m[1]):
            return m[1]
        if steps and said and time.monotonic()-when<90 and close>=.55 and close<1 and not learning.problem(said):
            learning.teach(said,[m[1]],confirmed=False)
        return m[1]

    def extend(self):
        if self.teaching:
            self.teaching["until"] = time.monotonic()+30
        if self.letter:
            self.letter = (self.letter[0],time.monotonic()+30)
        if self.game:
            self.game_until = time.monotonic()+75
        # Restart the follow-up window after a reply, unless the chat was ended.
        if self.awake_until:
            self.awake_until = time.monotonic()+follow_up()

    def sleep(self):
        self.dictating = 0
        self.teaching = self.game = self.letter = None
        self.awake_until = 0
        self.private_request = None
        self.pending = []
        self.confirm_by = 0
        self.history.clear()
        self.recent.clear()

    def expire_confirmation(self):
        if self.pending and time.monotonic() >= self.confirm_by:
            self.pending.clear()
            self.private_request = None

    def dictate(self, text):
        self.ignored = False
        key = ADDRESS.sub("",text).lower().strip(" .!?,")
        if re.fullmatch(r"(?:stop|end|finish|quit|cancel)(?: (?:the )?(?:dictation|dictating|typing|writing))?|(?:i'm )?done(?: dictating)?|that's (?:all|it)",key):
            self.dictating = 0
            return "say","Okay, dictation is off."
        if key in ("go to sleep","stop listening"):
            self.sleep()
            return "mute",""
        self.dictating = time.monotonic()+DICTATION
        if key in ("new line","next line","new paragraph"):
            return "dictate","\n\n" if key=="new paragraph" else "\n"
        if key in ("scratch that","delete that","undo that"):
            return "dictate",None
        return "dictate",text

    def addressed(self, text, started):
        """The request without Pilot's name, or what to do when there is none."""
        self.mood = self.style if self.style != "auto" else "warm"
        self.expire_confirmation()
        text = text.strip()
        if not text.strip(" .!?,"):
            return "ignore", ""
        if self.dictation():
            return self.dictate(text)
        named = ADDRESS.match(text)
        if not named:
            near = NEARLY.match(text)
            named = near if near and REQUEST.match(text[near.end():]) else None
        self.ignored = False
        if named:
            text = text[named.end():]
        elif ADDRESS_END.search(text) and not text.lower().startswith("type "):
            named, text = True, ADDRESS_END.sub("",text)
        playing = not named and time.monotonic()>=self.called and self.noisy() and not PLAIN.fullmatch(text.strip(" .!?,"))
        if not named and (playing or not self.awake(started)) and not self.insisted(text):
            self.ignored = True
            return "ignore", ""
        self.awake_until = time.monotonic()+follow_up()
        text, rude = temper.without(text)
        if rude and temper.on():
            temper.add(temper.STEP[prefs.get("temper")])
        if temper.hot() and self.style=="auto":
            self.mood = "angry"
        # A habit from other assistants. "Google pizza" is still a search.
        text = re.sub(r"^\s*(?:(?:hey|hi|okay|ok)[\s,]+(?:google|siri|alexa|cortana)|alexa|siri|olly)\b[\s,.!]+(?=\w)(?!(?:is|was|has|can|does|and|or|by)\b)","",text,flags=re.I)
        # "Pilot, close Spotify" can sound like "Pilot closed Spotify".
        text = re.sub(r"^(?:thanks|thank you)[,.!]+ (?=\w)","",text,flags=re.I)
        text = re.sub(r"\b(?:yt|you tube)\b","YouTube",text,flags=re.I)
        text = FOR_ME.sub(r"\1",text)
        text = re.sub(r"^\s*(close|open|mute|pause|minimize|maximize|lock|skip|start|turn)e?d (?=\w)(?!out\b|into\b)",lambda m:m[1]+" ",text,flags=re.I)
        return Said(text)

    def accept(self, text, started=None):
        """What to do about something that was said: (kind, details)."""
        said = self.addressed(text,started)
        if not isinstance(said,Said):
            return said
        for stage in self.STAGES:
            found = stage(self,said)
            if found and found[0]=="ask":
                break
            if found:
                return self._better(said,found)
        return self._plainer(said) or ("ask",said.text)

    def _plainer(self, said):
        """Try the same request in other words before the language model gets it."""
        for other in wording.plainer(said.text):
            for stage in self.STAGES[4:]:
                found = stage(self,Said(other))
                if found and not (found[0]=="say" and found[1].startswith(("I don't know how to","I didn't catch"))) and found[0] not in ("ask","goal","story","search","skill"):
                    return self._better(said,found)
            self.teaching = None
        return None

    def _better(self, said, found):
        """A guess such as closing an app called "clock" gives way when the small model knows what was meant."""
        kind, what = found
        limit = .8
        if kind=="close":
            unsure = what and not windows.match(what,windows.windows())[0]
        elif kind=="pc":
            unsure = what[0]=="window" and len(what)>2 and what[2] and not windows.match(what[2],windows.windows())[0]
        elif kind=="say":
            unsure = what.startswith("I don't know how to")
        elif kind=="extra":
            unsure = what[0]=="app_volume" and what[1][0] not in around.LOUD or what[0]=="list_read" and not extras.items(what[1][0])
            if what[0]=="play":
                unsure, limit = not str(what[1][0]).startswith("radio "), .95  # "Radio Ga Ga" is a song.
        elif kind=="screen":
            unsure, limit = True, .9
        elif kind=="tool":
            unsure = what[0]=="find_files"
        else:
            unsure = False
        if not unsure:
            return found
        name, chance = reflex.guess(said.text)
        if name in ("chat","other") or chance<limit or name==said.key:
            return found
        self.teaching = None
        return next(filter(None,(stage(self,Said(name)) for stage in self.STAGES)),found)

    def _sleeping(self, said):
        """Going quiet or to sleep."""
        key = said.key
        found = not self.pending and calm.playing() and ((radio.playing() or re.search(r" (?:in|after|for|to|of) \w",key)) and radio.request(key) or podcasts.playing() and podcasts.request(key))
        if found:
            return "extra", found  # "Stop" and "next station" mean the radio, or a podcast.
        if key in ("go to sleep", "stop listening", "mute the microphone", "turn off the microphone", "mute my microphone", "mute yourself"):
            self.sleep()
            return "mute", ""
        if key == "goodbye":
            self.sleep()
            return "say", "Talk to you later."
        if re.fullmatch(r"(?:(?:please |just |oh )?(?:shut up|be quiet|quiet|hush|shush|silence|zip it|enough|that's enough|that is enough|stop it))(?: (?:please|now|pilot))?",said.plain):
            self.pending.clear()
            self.private_request = self.teaching = self.game = self.letter = None
            self.awake_until = 0  # Quiet until the name is said again.
            return "ignore", ""
        if THANKS.fullmatch(said.plain):
            return "ignore", ""  # Nothing needs to be said.
        if self.noisy() and not self.pending and re.fullmatch(r"(?:stop|pause)(?: (?:it|playing|the (?:video|music|song)))?",key):
            return "auto", ["play pause"]
        if key in ("stop", "stop talking", "hold on", "wait", "cancel"):
            self.pending.clear()
            self.private_request = None
            self.teaching = self.game = self.letter = None
            return "ignore", ""

    def _confirmation(self, said):
        """The answer to a yes-or-no question. Anything else drops the question and goes on as a new request."""
        text, key = said.text, said.key
        if self.pending:
            actions, self.pending = self.pending, []
            private, self.private_request = self.private_request,None
            answer = "no" if NO.search(key) else "yes" if YES.search(key) else ""
            if len(key.split())>6:
                answer = ""
            if private and private[0]=="email":
                # Only a plain yes sends it. "Yes, but make it shorter" is a change.
                plain = said.plain
                if SEND.fullmatch(plain) and (YES.search(plain) or "send" in plain):
                    self.asked_again = False
                    return "send",private[1]
                extra = re.fullmatch(r"(?:(?:yes|yeah|no|nope|okay|ok|wait|but|and)[, ]+)*(.{4,})",text.strip(" .!?"),re.I)[1] if len(plain)>=4 else ""
                if mail.request(extra):
                    text, key, answer = extra, extra.lower(), ""
                elif len(plain.split())>3 and not NO.search(extra) and re.match(r"(?:yes|yeah|no|nope|okay|ok|wait|but)\b",plain):
                    self.asked_again = False
                    return "mail",("change",extra)
                elif answer=="yes":
                    answer = ""
            if private and private[0]=="suggest":
                self.asked_again = True  # Not worth asking twice.
            if not answer and len(key.split())<=3 and not self.asked_again and not REQUEST.match(key) and not re.match(r"(?:use|try|preview)\b",key):
                self.asked_again = True  # A misheard yes or no. Ask once instead of giving up.
                self.pending, self.private_request = actions, private
                self.confirm_by = time.monotonic()+12
                return "say","Sorry, was that a yes or a no?"
            self.asked_again = False
            if answer=="yes":
                if private and private[0]=="extension":
                    return "extension",private[1]
                if private and private[0]=="learn":
                    learning.teach(*private[1])
                    return "routine",("Saved.",private[1][1])
                if private and private[0]=="suggest":
                    return "routine",("",private[1][1])
                if private and private[0]=="forget":
                    mind.forget()
                    recall.forget()
                    fixes.forget()
                    return "say",learning.forget_everything()
                if private and private[0] in ("routine","extra"):
                    return private
                if private and private[0]=="site":
                    learning.trust_site(private[1])
                    return "routine",("",["go to "+private[1]])
                for action in actions:
                    learning.trust(action)
                return ("tool",private) if private else ("run",actions)
            if answer=="no" and private and private[0]=="suggest":
                mind.declined(private[1][0])
                return "say", random.choice(("Okay, no problem.","All right."))
            if answer=="no":
                return "say", "Okay, I won't."
            # Anything else is a new request. The old one is dropped without a fuss.
        said.text = text

    def _nothing_open(self, said):
        key = said.key
        if key in ("confirm","yes confirm","yes, confirm"):
            return "say", "There’s nothing waiting for confirmation."
        if not key:
            return "say", "I'm here."

    def _email_text(self, said):
        """What an email that was just started should say."""
        text, key = said.text, said.key
        if self.writing():
            (verb, *details), self.letter = self.letter[0], None
            if re.fullmatch(r"(?:no|nothing|never ?mind|forget it|cancel(?: it| that)?|leave it)(?: thanks)?",key):
                return "say","Okay, no email."
            if not mail.request(text) and not learning.resolve(text) and not clock_answer(key):
                what = re.sub(r"^(?:just )?(?:(?:say|write|tell (?:him|her|them))(?: that)?|that)[, ]+","",text,flags=re.I).strip()
                return "mail",(verb,details[0],what) if verb=="write" else (verb,what,details[1])

    def _game_move(self, said):
        """A move in a game played by voice."""
        text, key = said.text, said.key
        chess = chesstalk.request(said.plain)
        if chess:
            return "extra",chess
        if self.game_on():
            plain = said.plain
            if re.fullmatch(r"(?:please )?(?:stop|end|quit|exit|leave)(?: (?:the |this )?(?:game|quiz|playing))|(?:i )?(?:quit|give up)|i'm done|(?:let's )?stop playing|no more",plain):
                game, self.game = self.game, None
                return "say", game.stop()
            if self.game.fits(plain) or len(plain.split())<=6 and not REQUEST.match(plain) and not clock_answer(key) and not learning.resolve(text):
                played = self.game.answer(plain)
                if played:
                    if not played[1]:
                        self.game = None
                    return "say", played[0]

    def _about_pilot(self, said):
        """Pilot's hearing, memory and temper, the time, and small talk."""
        text, key = said.text, said.key
        voice = next((what for what,pattern in MY_VOICE.items() if re.fullmatch(pattern,said.plain)),None)
        if voice:
            return "myvoice",voice
        earlier = recall.request(said.plain)
        if earlier:
            return "say",earlier
        felt = temper.respond(key)
        if felt:
            answer, mood = felt
            self.mood = mood if self.style=="auto" else self.style
            self.history += [dict(role="user",content=text[:450]),dict(role="assistant",content=re.sub(r"<[^>]*> ?","",answer))]
            return "say", answer
        answer = clock_answer(key) or (None if self.lesson_open() else small_talk(key))
        if answer:
            return "say", answer

    def _lesson_step(self, said):
        """What a new phrase should do."""
        text, key = said.text, said.key
        if self.lesson_open():
            new = not learning.split_steps(text)[0] and self.teaching["phrase"] and not re.match(r"(?:first|then|you |just |press|hit|click|open|go|use|type|by |never|nothing|no\b|skip|forget|don't|leave)",key)
            if not new and not re.match(r"(?:who|what|when|where|why|how|which|is|are|was|were|do|does|did|tell me|remember)\b",key):
                return self.continue_lesson(text)
            self.teaching = None  # A question or something else entirely is a new request, not a lesson.

    def _correction(self, said):
        # "No, I meant..." and "do that again" stand for another request.
        text, key = said.text, said.key
        if fixes.COMPLAINT.fullmatch(said.plain) and self.last[0] and time.monotonic()-self.last[1]<120:
            learning.wrong(key)
            return "say",self.complaint.open(self.last[0])
        meant = self.corrected(text)
        again = self.complaint.answer(meant or text)
        if again:
            return "say",again
        if meant:
            text, key = meant, meant.lower().strip(" .!?,")
        if re.fullmatch(r"do (?:that|it|this) (?:again|one more time|once more)|(?:do )?(?:the )?same(?: thing)? again|one more time|once more",key) and self.repeatable:
            text, key = self.repeatable, self.repeatable.lower().strip(" .!?,")
        self.last = (text,time.monotonic())
        self.repeatable = text
        said.text = text

    def _teaching(self, said):
        """Teaching a phrase, or forgetting everything."""
        text, key = said.text, said.key
        lesson = learning.lesson(text)
        if lesson:
            phrase, steps, unknown = lesson
            if not steps:
                self.start_lesson(phrase)
                return "say",f"I don't know how to {unknown or 'do that'}. What should I do when you say {learning.key_of(phrase)}?"
            return self.propose(phrase,steps)
        if re.fullmatch(r"(?:learn|let me teach you|i want to teach you|teach you)(?: (?:a|something|one))?(?: new)?(?: (?:command|thing|phrase|trick))?",key):
            self.start_lesson("")
            return "say","Okay. What phrase should I listen for?"
        if re.fullmatch(r"(?:please )?(?:forget|erase|delete) (?:everything|all)(?: (?:that )?(?:you've|you have|you) (?:learned|learnt|know|remember|saved))?(?: (?:about|from) me)?",key):
            self.pending = ["forget everything"]
            self.private_request = ("forget",None)
            self.confirm_by = time.monotonic()+12
            return "say","That erases everything I've learned from you, for good. Are you sure?"

    def _pilot_itself(self, said):
        """Dictation, settings, games, suggestions and repeating."""
        key = said.key
        if re.fullmatch(r"(?:start |begin |turn on )(?:dictation|dictating|typing what i say)|take dictation|write (?:down )?what i say|type what i say",key):
            self.dictating = time.monotonic()+DICTATION
            return "say","Click where I should write and start talking. Say stop dictation when you're done."
        page = re.fullmatch(r"(?:(?:please )?(?:open|show|show me|go to|change) )?(?:(?:your|the pilot|pilot|pilot's|my pilot|the) )?(?:(voices?|sound|microphone|mic|listening|robot|privacy|accessibility|memory|lists?|e-?mail|gmail|mail|pet|cat|games?|tracker|habits?|email accounts?|alerts?|notifications?|smart home|home assistant|add-? ?ons?) )?(?:settings|options|preferences)(?: (?:window|menu))?",key)
        if page and (not page[1] or re.search(r"\b(?:your|pilot|pilot's)\b",key) or page[1] not in ("sound","microphone","privacy","accessibility")):
            return "settings",PAGES.get(page[1],"General")
        notes = scribe.request(said.text)
        if notes:
            self.dictating = 0
            return "notes", notes
        answer = outside.request(said.plain) or access.request(said.plain)
        if answer:
            return "say",answer
        game = voicegames.request(said.plain)
        if game:
            self.game, self.game_until = game, time.monotonic()+90
            return "say", game.start()
        if re.fullmatch(r"(?:let's |can we |do you want to |i want to |wanna )?play (?:a game|something|games) with (?:me|you)|(?:let's|can we) play(?: a game| something)?",said.plain):
            return "say", "Sure! Say twenty questions, quiz me, hangman, riddles, word chain, true or false, or rock paper scissors. Or say, play chess, to open my games."
        if SUGGEST.fullmatch(said.plain):
            return "suggest", ""
        if re.fullmatch(r"(?:please )?(?:repeat that|say (?:that|it) again|what did you (?:just )?say|come again|pardon(?: me)?|repeat (?:it|what you said)|again,? please)",key):
            return "again",""
        if briefing.requested(said.plain):
            return "briefing",""

    def _looking_up(self, said):
        """Research, news and web searches."""
        text, key = said.text, said.key
        state = background.status(text)
        if state and (background.JOBS.running or background.JOBS.last or "doing" not in key):
            return "say",background.JOBS.stop() if state=="stop" else background.JOBS.report()
        work = background.request(text)
        if work:
            return "say",background.JOBS.start(*work) if self.online else OFFLINE
        if re.fullmatch(r"copy (?:that |your |the |this )?(?:last )?(?:answer|reply|response)(?: to (?:my |the )?clipboard)?|copy what you (?:just )?said",key):
            answer = next((h["content"] for h in reversed(self.history) if h["role"]=="assistant"),"")
            if answer:
                pc.copy(re.sub(r"^\(Untrusted[^)]*\) ","",answer))
            return "say","It's on your clipboard." if answer else "I haven't said anything to copy yet."
        topic = skills.news_request(text)
        if topic is not None:
            return ("news",(text,topic)) if self.online else ("say",OFFLINE)
        web = re.fullmatch(r"(?:search|google|look up)(?: (?:the )?(?:web|internet|online|google))?(?: for)? (.{2,150})",key)
        if web and re.match(r"google (?!(?:is|was|were|has|had|can|does|did|and|or|will|made|just)\b)|search (?:the )?(?:web|internet|online|google)",key):
            return "search",web[1]
        skill = re.fullmatch(r"(?:please )?(?:learn|find out|figure out|look up|teach yourself)(?: how)? to (.{3,100})",key)
        if skill:
            if not self.online:
                self.start_lesson(skill[1])
                return "say",f"Looking things up online is turned off, but you can teach me. What should I do when you say {skill[1]}?"
            return "skill",skill[1]

    def _memory(self, said):
        """Taught phrases and remembered facts."""
        text, key = said.text, said.key
        steps = learning.taught(text)
        if steps:
            return self.run_taught(steps)
        managed = learning.manage(text)
        if managed:
            return "say",managed
        if key in ("forget our conversation", "clear memory"):
            recall.drop()
            self.history.clear()
            self.recent.clear()
            return "say", "I've cleared this conversation."
        if learning.wrong(key):
            return "say","Sorry about that. What did you mean?"

    def _words(self, said):
        """Translations, stories, documents and emails."""
        text = said.text
        words = talents.translation(text)
        if words:
            return "translate",words
        if talents.story(text):
            return "story",text
        paper = papers.request(text)
        if paper:
            return "paper",paper
        letter = mail.request(text)
        if letter and not (letter[0]=="check" and not mail.connected() and mail.old_way()):
            if letter[0]=="who":
                return self.question(text,"Who should it go to, and what should it say?")
            if letter[0]=="write" and not letter[2] or letter[0]=="reply" and not letter[1]:
                return "say",self.compose(letter)
            return "mail",letter

    def _connections(self, said):
        """Tone of voice and connected accounts."""
        key = said.key
        tone = re.fullmatch(r"(?:use (?:a |an )?|switch to |set (?:your )?tone to )"
                            r"(warm|curious|gentle|excited|calm|neutral|angry|automatic) (?:tone|style|voice)", key)
        if tone or key in ("automatic tone","reset tone"):
            self.style = tone[1] if tone and tone[1] != "automatic" else "auto"
            self.mood = self.style if self.style != "auto" else "warm"
            return "say", "I'll match the conversation." if self.style=="auto" else "Sure. How does this sound?"
        if key.startswith("run connection "):
            name=key.removeprefix("run connection ")
            entry=aliases().get(name)
            if not entry:
                return "say","That connection isn't configured."
            self.pending=["connected tool"]
            self.private_request=("extension",entry)
            self.confirm_by=time.monotonic()+12
            return "say",f"Run {name} using {entry['tool']} with its configured arguments? Should I go ahead?"
        account = re.fullmatch(r"(?:(?:check|read|list|show) )?(?:my )?(gmail|google|outlook|microsoft)(?: (calendar|inbox|email|emails|messages|events|schedule))?(?: today)?",key)
        if account and (account[2] or key.startswith(("read ","check ","list ","show "))):
            provider = "google" if account[1] in ("gmail","google") else "microsoft"
            category = "calendar" if account[2] in ("calendar","events","schedule") else "inbox"
            self.pending = ["private account read"]
            self.private_request = ("brief",dict(provider=provider,category=category))
            self.confirm_by = time.monotonic()+12
            return "say", f"That's private, so I'm checking first. Should I read your {dict(google='Gmail' if category=='inbox' else 'Google',microsoft='Outlook')[provider]} {category} aloud?"

    def _everyday(self, said):
        """Plans, lists, reminders, timers and marked text."""
        text, key = said.text, said.key
        step = learning.resolve(text)
        if step and step[0]=="plan":
            return self.run_taught([text])
        marked = writer.request(text)
        if marked:
            return "marked",marked
        extra = extras.request(text)
        if extra and extra[0]=="delete_file":
            path, problem = planner._one(extra[1][0])
            if not path:
                return "say",problem
            self.pending = ["delete a file"]
            self.private_request = ("extra",("recycle",(str(path),)))
            self.confirm_by = time.monotonic()+12
            return "say",f"Should I move {path.name} from {path.parent.name} to the recycle bin?"
        if extra and extra[0]=="close_all":
            self.pending = ["close all windows"]
            self.private_request = ("extra",("close_all",(*extra[1],True)))
            self.confirm_by = time.monotonic()+12
            return "say",f"That closes every window{' except '+extra[1][0] if extra[1][0] else ''}. Should I go ahead?"
        if extra and extra[0]=="event_clear":
            found = agenda._matching(*extra[1])
            if len(found)<2:
                return "extra",("event_cancel",extra[1])
            self.pending = ["clear the calendar"]
            self.private_request = ("extra",("event_cancel",(*extra[1],True)))
            self.confirm_by = time.monotonic()+12
            return "say",f"That deletes {len(found)} events{' '+extra[1][1] if extra[1][1] else ''}. Are you sure?"
        if extra and extra[0]=="home" and smarthome.connected() and smarthome.risky(extra[1]):
            self.pending = ["open the home"]
            self.private_request = ("extra",extra)
            self.confirm_by = time.monotonic()+12
            return "say",smarthome.risky(extra[1])
        if extra and extra[0]=="look" and addons.installed("camera") and not prefs.get("camera"):
            self.pending = ["use the camera"]
            self.private_request = ("extra",("look",(*extra[1],True)))
            self.confirm_by = time.monotonic()+15
            return "say",sight.FIRST
        if extra and extra[0]=="read_screen" and not self.look:
            return "say","Screen questions are turned off. You can turn them on in my settings."
        if extra and extra[0]=="press_name" and press.CAREFUL.search(extra[1][0]):
            self.pending = ["press a button"]
            self.private_request = ("extra",("press_name",(*extra[1],True)))
            self.confirm_by = time.monotonic()+12
            return "say",f"Should I press {extra[1][0]}?"
        if extra:
            return ("extra",extra) if self.online or extra[0] not in extras.ONLINE else ("say",OFFLINE)
        local = everyday_request(text) or local_request(text)
        later = agenda.reminder(text) if not local or local[0]=="say" else None
        if later:
            return "tool",("add_task",{"title":later[0],"delay_seconds":later[1]})
        if local and local[0]=="say" and len(key.split())<=5:
            return self.question(text,local[1])
        if local and local[0]=="say":
            return "ask",text  # Said in an unusual way. The language model may still understand it.
        if re.fullmatch(r"remind me (?:about|of|to) .{2,100}",key) and not re.search(r"\b(?:in|at|tomorrow|tonight|every|when|on)\b",key):
            return self.question(text,"When should I remind you?")
        if re.fullmatch(r"remind me(?: (?:later|about (?:it|that|this)))?",key):
            return self.question(text,"Sure. What about, and when?")
        if local:
            return "tool",local
        if re.match(r"(?:(?:every|at|on|tomorrow|today)\b.* )?remind me (?:to|in|at|on|today|tomorrow|every|daily)\b",key):
            # The language model can't set reminders and might claim that it did.
            return "say","I didn't catch when. Try, remind me at 5 PM to call Emma, or, remind me in ten minutes to stretch."

    def _computer(self, said):
        """The screen, voices, windows, apps and files."""
        text, key = said.text, said.key
        if vision.request(text):
            if not self.look:
                return "say","Screen questions are turned off. You can turn them on in my settings."
            return "screen",text
        request = command(text)
        if request:
            return "voice", request
        several, _ = learning.split_steps(text) if re.search(r"\band\b|\bthen\b|,|\b(?:twice|times)$",key) else ([],None)
        if len(several)>1:
            return self.run_taught(several)
        closing = windows.request(text)
        if closing is not None:
            if not closing and key.split()[-1]=="it" and self.opened:
                closing = self.opened
            self.opened = ""
            return "close",closing
        cmd = direct(text)
        if cmd:
            if cmd.startswith("open "):
                self.opened = cmd[5:]
            return self.offer([cmd],spoken=True)
        if key.startswith("press ") and (learning.resolve(text) or ("",))[0]=="keys":
            return self.run_taught([text])
        control = pc.request(text)
        if control:
            return "pc",control
        song = extras.play(text)
        if song:
            return "extra",song
        if mind.GOAL.fullmatch(text.replace("’","'").strip(" .!?")):
            return "goal",text
        opening = re.fullmatch(r"(?:(?:can|could) you )?(?:please )?(?:open|launch|start|go to|visit) (?:up )?((?:(?!\band\b|\bthen\b).){2,60})",key)
        if opening:
            step = learning.resolve(text)
            if step and step[0]=="command":
                self.opened = step[1].removeprefix("open ")
                return self.offer([step[1]],spoken=True)
            if step:
                return self.run_taught([text]) if step[0]!="site" else self.propose_site(step[1])
            if key.startswith(("open ","launch ","can you open ","could you open ")) and not re.match(r"open (?:(?:your|my) (?:mind|heart|eyes|mouth)|(?:a |an )?questions?|ended|to|for|until|till)\b",key):
                self.start_lesson(text)
                return "say",f"I don't know how to {re.sub(r'^(?:can|could) you ','',key)} yet. What should I do when you say that? For example, go to its website. Or say never mind."

    # The order matters: the first one that knows what to do decides.
    STAGES = (_sleeping, _confirmation, _nothing_open, _email_text, _game_move, _about_pilot,
              _lesson_step, _correction, _teaching, _pilot_itself, _looking_up, _memory,
              _words, _connections, _everyday, _computer)

    def question(self, text, asked):
        """Ask for a missing detail. The answer alone, such as "at seven", completes the request."""
        self.recent = [*self.recent[-2:],(time.monotonic(),text,asked,set())]
        return "say",asked

    def propose_site(self, site):
        self.pending = [] if learning.known_site(site) else ["open a website"]
        if learning.known_site(site):
            return "routine",("",["go to "+site])
        self.private_request = ("site",site)
        self.confirm_by = time.monotonic()+12
        return "say",f"I haven't opened {site} before. Is that the right address?"

    def offer(self, actions, spoken=False):
        """Run what was asked. Only a guess, or an uninstaller, needs permission first."""
        trusted = learning.load()["apps"]
        if actions and all(routine([a]) or a in trusted or spoken and not learning.uninstaller(a) for a in actions):
            return "auto", actions
        self.private_request = None
        self.pending = actions
        self.confirm_by = time.monotonic()+12
        return "say", "Just to be safe, should I " + ", then ".join(map(named,actions)) + "?"

    async def ask(self, session, text, streaming=False):
        import asyncio
        info = ""
        if re.search(r"\b(cpu|memory usage|ram|disk space|battery|system status|time|date)\b", text, re.I):
            info = await tool(session, "system_status", {})
        notes = await tool(session, "search_notes", {"query":text})
        found = background.JOBS.recent()
        if found and (re.search(r"\b(?:more|that|this|it|they|them|else|those|one)\b",text,re.I) or learning._terms(background.JOBS.last[0]) & learning._terms(text)):
            notes = found
        if self.learn:
            learning.notice(text)
        done = " ".join(f'The user said "{said}" and the app answered "{result}"' for when,said,result,_ in self.recent if time.monotonic()-when<600)
        context = "\n".join(filter(None,(info,done and "What the app just did, oldest first: "+done,learning.about_user(),self.learn and recall.context(text),notes))) or "\n"
        if streaming:
            reply = Reply(text,self.history,context,self.style,notes="" if notes=="No matching passages." else notes,online=self.online)
            if self.recent and time.monotonic()-self.recent[-1][0]<180:
                reply.last = f'"{self.recent[-1][1]}", {"asked" if self.recent[-1][2].endswith("?") else "done"}: {self.recent[-1][2][:120]}'
            return "stream", reply
        actions, answer, _ = await asyncio.to_thread(plan, text, True, self.history, context)
        if actions:
            return self.offer(actions)
        tagged = re.match(r"^\[(warm|curious|gentle|excited|calm|neutral|angry)\]",answer)
        if tagged:
            if self.style == "auto":
                self.mood = tagged[1]
            answer = answer[tagged.end():]
        cue = CUE.match(answer.strip())
        answer = re.sub(r"<[^>]*>", "", answer)
        answer = answer.strip() or "Could you say that another way?"
        self.history += [dict(role="user", content=text[:450]),dict(role="assistant", content=answer[:500])]
        self.history = self.history[-16:]
        if cue and fits(cue[1],self.mood):
            answer = cue[0]+" "+answer
        return "say", answer


async def tool(session, name, args):
    import asyncio
    result = await asyncio.wait_for(session.call_tool(name, args), {"brief":40,"weather":25,"set_city":25,"now_playing":12}.get(name,8))
    if result.isError:
        raise RuntimeError("Local tool failed")
    return " ".join(part.text for part in result.content if part.type == "text")[:2100]
