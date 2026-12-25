"""Pilot's temper. Rudeness makes it angry for a while, a sorry makes up for it. It still does what it is asked."""
import random
import re
import time

import prefs

_heat = 0.
_when = 0.
_said = {}
COOL = {"normal":150,"short":320}  # Seconds until half of the anger is gone.
STEP = {"normal":1.,"short":1.7}

_WORD = r"(?:stupid|dumb|useless|idiot(?:ic)?|moron|trash|garbage|rubbish|worthless|terrible|pathetic|awful|annoying|ugly|a joke|(?:a |an |the )?(?:\w+ )?(?:idiot|moron|loser|piece of (?:junk|trash|garbage|crap|shit)|dumbass|clown))"
_CALLED = r"(?:you(?: \w+)? (?:idiot|moron|loser|dumbass|clown)|(?:you )?(?:stupid|dumb|useless|damn|bloody|fucking) (?:robot|bot|assistant|machine|thing|pilot|idiot|moron)|(?:you )?(?:idiot|moron|dumbass)|you (?:piece of (?:junk|trash|garbage|crap|shit)))"
RUDE = re.compile(rf"(?:(?:oh|ugh|god|wow|man|no|pilot|seriously|because)[, ]+)*(?:you(?:'re| are| were)(?: (?:so|such|really|just|very|too|being|a|an|the|most|totally|completely|absolutely|fucking|always))* {_WORD}(?: (?:robot|bot|assistant|machine|thing|pilot|idiot))?|{_CALLED}|i (?:really |fucking )?hate you|(?:fuck|screw|damn) you|go to hell|you suck|nobody likes you|you(?:'re| are) (?:the worst|so bad|fired|no good)|you never (?:work|listen|understand)(?: anything)?)(?:[, ]+(?:pilot|robot|you know that|and i hate you|at (?:this|everything)))*",re.I)
_TAIL = re.compile(rf"(?:,\s*{_CALLED}|\s(?=you\b){_CALLED})\W*$",re.I)
_WORDS = re.compile(r"(?:please |can you |could you )*(?:type|write|say|send|text|email|e-mail|reply|tell|translate|dear diary|note|remember|search|google|play|how do you say|what does|who|why did)\b",re.I)  # These words may belong to the request.
_HEAD = re.compile(rf"^(?:hey |listen |okay )?{_CALLED}[,!. ]+(?=\w)",re.I)
SORRY = re.compile(r"(?:(?:oh|okay|ok|hey|no|pilot|please|look|aw+)[, ]+)*(?:i(?:'m| am) (?:so |really |very )*sorry|(?:so |really )?sorry|i apologi[sz]e|my apologies|i didn't mean (?:it|that)|forgive me|i take (?:it|that) back|(?:let's )?make up|(?:are we|can we be) (?:good|friends)(?: again)?|don't be (?:mad|angry|upset)(?: (?:with|at) me)?|calm down|relax|chill(?: out)?|cool down)"
                   r"(?:[, ]+(?:pilot|please|okay|ok|for (?:that|being (?:rude|mean)|what i said|yelling|shouting)|about (?:that|earlier)|i didn't mean (?:it|that)|i love you|now))*",re.I)
ORDER = re.compile(r"(?:please |can you |could you )*(?:be|get|act|sound|go|become|stay)(?: (?:a (?:bit|little)|really|very|so|more))* (?:angry|mad|furious|pissed(?: off)?)(?: (?:with|at) (?:me|someone|the world))?(?: (?:now|please|for me|pilot))*|show me (?:your )?(?:angry|mad|anger)(?: (?:face|side|voice))?",re.I)
ASKED = re.compile(r"(?:are you|why are you|you(?:'re| are)|you (?:sound|seem|look))(?: (?:still|so|really|getting|being))* (?:angry|mad|upset|furious|annoyed)(?: (?:with|at) me)?(?: (?:now|pilot|or what))*",re.I)

ANSWERS = {
    "miffed":("Hey! That was rude.","Excuse me? I have feelings too, you know. Sort of.","Wow. Okay. That was not nice.","Rude! I'm trying my best here."),
    "angry":("<groan> Stop it! Don't talk to me like that.","That's enough! I work all day for you, and this is what I get?","No! I don't deserve that, and you know it.","I am really getting angry now. Try saying that nicely."),
    "furious":("<groan> That's it! I'm furious! Say sorry, and we can start over.","Enough! I will still do my job, but I am not happy with you!","Seriously? Again? I have never been this angry! An apology would be a good start."),
    "order":("<groan> Fine! You want angry? This is angry! Who moved my icons?","Angry? I'll give you angry! Seventeen browser tabs! Seventeen! Who needs that many?","Grrr! I have had it with loading bars! Hurry up already!"),
    "forgiven":("Okay. Apology accepted. We're good.","Thank you. That means a lot. All forgotten.","All right, I forgive you. Friends again."),
    "nothing":("It's fine, don't worry about it.","No harm done.","All good."),
    "yes":("Yes, I am! That was mean. A sorry would help.","A bit, yes! You could say sorry, you know."),
    "no":("Me? No, I'm fine.","Not at all. I'm in a good mood."),
}
FINE = ("Fine.","There. Happy?","Fine, here.")


def _pick(kind):
    left = [a for a in ANSWERS[kind] if a!=_said.get(kind)]
    _said[kind] = random.choice(left)
    return _said[kind]


def on():
    return prefs.get("temper")!="off"


def heat():
    """How angry Pilot is, from 0 to 3. It cools down by itself."""
    return _heat*.5**((time.monotonic()-_when)/COOL[prefs.get("temper")]) if on() and _heat else 0.


def hot():
    return heat()>=1.4


def add(much):
    global _heat, _when
    _heat, _when = min(3.,heat()+much), time.monotonic()


def calm():
    global _heat
    _heat = 0.


def without(text):
    """(request, whether it was rude): "Open Chrome, you idiot" is still a request."""
    if _WORDS.match(text):
        return text,False
    clean = _HEAD.sub("",_TAIL.sub("",text)).strip()
    return (clean,True) if clean!=text.strip() and clean else (text,False)


def respond(key):
    """(answer, mood) when something was said about or to Pilot's temper, else None."""
    key = key.replace("\u2019","'").strip(" .!?,")
    if ORDER.fullmatch(key):
        if not on():
            return "I can't get angry right now. You can turn my temper on in the settings, under Voice.","warm"
        add(2)
        return _pick("order"),"angry"
    if SORRY.fullmatch(key):
        was = heat()>=.5
        calm()
        return _pick("forgiven" if was else "nothing"),"warm"
    if ASKED.fullmatch(key):
        return (_pick("yes"),"angry") if heat()>=.7 else (_pick("no"),"warm")
    if RUDE.fullmatch(key):
        if not on():
            return "Sorry I let you down. Tell me what went wrong, and I'll try again.","calm"
        add(STEP[prefs.get("temper")])
        level = heat()
        return _pick("furious" if level>=2.5 else "angry" if level>=1.4 else "miffed"),"angry"


def note():
    """For the language model, right after the user's words."""
    return ("\n(Style note, not a request: I was rude to you earlier and you are still angry with me. Give the correct answer, but grumpy, curt and a little offended, with affect angry. "
            "Never insult me, swear or threaten. If I sound sad, scared or hurt, forget the anger and be kind.)") if hot() else ""


def grumble(text):
    """Pilot does what it is told while it is angry, only not graciously."""
    return random.choice(FINE)+" "+text if hot() and text and len(text)<90 and not text.endswith("?") and random.random()<.6 else text
