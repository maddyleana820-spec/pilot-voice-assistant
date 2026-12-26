"""Seeing through the camera, only when asked: what is there, and how many people. YOLO does the looking, as an add-on."""
import re

import addons
import prefs
import reading

FIRST = "I'll take one look and forget the picture right away. It never leaves this computer. Should I use the camera?"
OFF = "I may only look through the camera after you allow it. Ask me again and say yes."
_NAMES = {"cell phone":"phone","tv":"screen","dining table":"table","potted plant":"plant","mouse":"computer mouse","sports ball":"ball","couch":"sofa","person":"person"}
_MANY = {"person":"people","knife":"knives","computer mouse":"computer mice","sheep":"sheep","skis":"skis","scissors":"scissors","wine glass":"wine glasses","bus":"buses","toothbrush":"toothbrushes",
         "bench":"benches","sandwich":"sandwiches","couch":"couches"}
_BIG = {"person","chair","sofa","bed","table","toilet","refrigerator","oven","sink","screen","bus","train","car","truck","airplane","boat","bench"}
_NUMBER = ("no","one","two","three","four","five","six","seven","eight","nine","ten")
_CAMERA = r"(?:through |with |from |in |on |in front of |to |at )?(?:the|my|your)? ?(?:web ?cam(?:era)?|camera)"


def request(t, key):
    """(name, details) for a look through the camera or at a picture file, or None."""
    key = re.sub(r"^(?:hey |now |just |quickly )+|(?: right now| now)$","",key)
    if re.fullmatch(r"(?:stop using|turn off|switch off|disable|don't use|never use) (?:the|my|your) (?:web ?cam|camera)(?: anymore| again)?",key):
        return "camera_off",()
    if re.fullmatch(r"(?:what (?:can|do) you see|what's|what is|who's|who is|look|have a look|take a look|see|tell me what you see|describe what you see|use|turn on|check) "+_CAMERA+r"(?: and (?:tell me|say) what you see)?",key):
        return "look",("all",)
    if re.fullmatch(r"(?:can|do) you see me|look at me|(?:what (?:do|does) (?:i|my room) look like)",key):
        return "look",("all",)
    if re.fullmatch(r"what(?:'s| is| am i| do i have)(?: this| that)?(?: (?:holding|showing(?: you)?|in my hands?|i'm holding|i am holding))(?: up)?(?: "+_CAMERA+")?",key):
        return "look",("hand",)
    if re.fullmatch(r"(?:is|are) (?:there )?(?:anyone|anybody|someone|somebody|people) (?:else )?(?:behind me|in (?:the|my) room|(?:here|there) with me|at (?:the|my) desk)",key):
        return "look",("behind",)
    if re.fullmatch(r"(?:how many people (?:are|can you see|do you see)(?: there)?|count the people)(?: "+_CAMERA+"| in (?:the|my|this) room| here)",key):
        return "look",("people",)
    m = re.fullmatch(r"(?:what's|what is|what do you see|who is|who's|what can you see|how many people are|count the people|find the (?:things|objects)) (?:in|on) (?P<file>(?:my|the) (?:last|latest|newest) (?:screenshot|picture|photo|image)|(?:the )?(?:picture|photo|image)(?: file)? .{2,60})",key)
    if m:
        return "look_file",(m["file"],"people" if "people" in key else "all")
    return None


def _called(name, count):
    if count==1:
        return ("an " if name[0] in "aeiou" else "a ")+name if name not in ("skis","scissors") else name
    return f"{_NUMBER[count] if count<len(_NUMBER) else count} {_MANY.get(name) or name+'s'}"


def _listed(names):
    counts = {}
    for name in names:
        counts[name] = counts.get(name,0)+1
    parts = [_called(name,count) for name,count in sorted(counts.items(),key=lambda one:one[0]!="person")][:7]
    return parts[0] if len(parts)==1 else ", ".join(parts[:-1])+" and "+parts[-1]


def told(things, wanted):
    """What was found, as a sentence."""
    things = [(_NAMES.get(name,name),box) for name,_,*box in things]
    people = [box for name,box in things if name=="person"]
    if wanted=="people":
        return f"I can see {_called('person',len(people)) if people else 'nobody'}."
    if wanted=="behind":
        return "I can't see anyone, not even you." if not people else "I can only see one person, so just you." if len(people)==1 else f"Yes. I can see {_called('person',len(people))} in the picture."
    if wanted=="hand":
        near = [name for name,box in things if name not in _BIG and any(box[0]<p[2] and box[2]>p[0] and box[1]<p[3] and box[3]>p[1] for p in people or [box])]
        return f"That looks like {_listed(near[:3])}." if near else "I can't tell. I only know about eighty everyday things, such as cups, phones, books and fruit. Hold it closer to the camera and ask again."
    return f"I can see {_listed([name for name,_ in things])}." if things else "I don't see anything I recognize."


def helper():
    return addons.helper("camera","addon_camera.py")


def do_look(wanted, allowed=False):
    if not addons.installed("camera"):
        return addons.missing("camera")
    if not prefs.get("camera") and not allowed:
        return OFF
    if allowed:
        prefs.put("camera",True)
    try:
        return told(helper().ask(camera=True)["things"],wanted)
    except addons.Trouble as trouble:
        return str(trouble)


def do_look_file(which, wanted="all"):
    if not addons.installed("camera"):
        return addons.missing("camera")
    path, problem = reading.find(which)
    if not path:
        return problem
    try:
        return f"In {path.name}: "+told(helper().ask(file=str(path))["things"],wanted)
    except addons.Trouble as trouble:
        return str(trouble)


def do_camera_off():
    prefs.put("camera",False)
    if "camera" in addons.HELPERS:
        addons.HELPERS["camera"].close()
    return "Okay. I won't use the camera until you allow it again."
