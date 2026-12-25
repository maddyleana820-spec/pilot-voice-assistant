"""How something should be said: the mood of a sentence, and small sounds such as a laugh or a sigh."""
import re

MOODS = ("warm","curious","gentle","excited","calm","neutral","angry")
CUES = {"laugh":("excited","warm","curious"), "chuckle":("excited","warm","curious"), "gasp":("excited","curious"), "sigh":("gentle","calm"), "breath":("gentle","calm","warm"), "groan":("angry",)}
CUE = re.compile(r"<(laugh|chuckle|gasp|sigh|breath|groan)>")

_SAD = re.compile(r"\b(?:sorry (?:to hear|for your|about (?:your|that))|that (?:sounds hard|stings|hurts)|my condolences)\b",re.I)
_JOY = re.compile(r"\b(?:you win|you won|well done|congratulations|congrats|that's right|correct|high score|good job|amazing|hooray|woohoo|yay|all \d+ right|\d+ is right|have fun|fetch)\b|^(?:yum|watch this|whee|great)\b",re.I)
_CALM = re.compile(r"\b(?:sleep well|good night|rest up|couldn't|can't|didn't work|isn't|unavailable|i won't|cancelled|not quite|sorry)\b",re.I)


def feel(text):
    """The mood of a sentence Pilot wrote itself. Conversation brings its own."""
    if _SAD.search(text):
        return "gentle"
    if _JOY.search(text):
        return "excited"
    if _CALM.search(text):
        return "calm"
    return "curious" if text.rstrip().endswith("?") else "warm"


def fits(cue, mood):
    """A sigh at good news or a laugh at bad news is worse than no sound at all."""
    return mood in CUES.get(cue,())


def plain(text):
    return " ".join(re.sub(r"<[^>]*>"," ",text).split())
