"""Pressing buttons, links and boxes by the name written on them, in the window in front."""
from _ctypes import COMError
import re
import time

# Money, messages and things that can't be undone. These need a yes.
CAREFUL = re.compile(r"\b(?:pay|buy|purchase|order|checkout|check out|subscribe|donate|transfer|withdraw|deposit|trade|sell|bid|send|post|publish|tweet|submit|confirm|delete|remove|erase|discard|uninstall|"
                     r"format|reset|wipe|accept|agree|allow|authori[sz]e|approve|grant|sign out|log out|deactivate|unsubscribe|don't save|install|run|yes)\b",re.I)
_KINDS = {50000:"button",50002:"box",50003:"list",50004:"field",50005:"link",50007:"item",50011:"menu",50013:"choice",50019:"tab",50024:"item",50031:"button"}
_NAME, _KIND, _RECT, _ENABLED, _OFFSCREEN = 30005, 30003, 30001, 30010, 30022


def _automation():
    import comtypes
    import comtypes.client
    try:
        comtypes.CoInitializeEx(0)
    except OSError:
        pass  # This thread is set up already.
    core = comtypes.client.GetModule("UIAutomationCore.dll")
    return core, comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}",interface=core.IUIAutomation)


def _look(window):
    """(name, kind, middle, element) of everything that can be pressed, in reading order."""
    core, uia = _automation()
    wanted = None
    for kind in _KINDS:
        one = uia.CreatePropertyCondition(_KIND,kind)
        wanted = uia.CreateOrCondition(wanted,one) if wanted else one
    wanted = uia.CreateAndCondition(wanted,uia.CreateAndCondition(uia.CreatePropertyCondition(_ENABLED,True),uia.CreatePropertyCondition(_OFFSCREEN,False)))
    keep = uia.CreateCacheRequest()
    for part in (_NAME,_KIND,_RECT):
        keep.AddProperty(part)
    found = uia.ElementFromHandle(window).FindAllBuildCache(4,wanted,keep)
    things = []
    for i in range(min(found.Length,1500)):
        element = found.GetElement(i)
        name, box = " ".join((element.CachedName or "").split()), element.CachedBoundingRectangle
        if name and len(name)<=160 and box.right>box.left and box.bottom>box.top:
            things.append((name,_KINDS[element.CachedControlType],((box.left+box.right)//2,(box.top+box.bottom)//2),element))
    return sorted(things,key=lambda t:(t[2][1]//12,t[2][0]))


def things():
    import ctypes
    window = ctypes.windll.user32.GetForegroundWindow()
    if not window:
        return []
    found = _look(window)
    if len(found)<12:  # A browser only prepares its page when somebody asks for it.
        time.sleep(.7)
        found = _look(window)
    return found


def _plain(text):
    return " ".join(re.findall(r"\w+",text.lower().replace("&","and").replace("'","")))


def pick(name, listing, which=1, kind=""):
    """What was meant: the exact name first, then its beginning, then all of its words."""
    wanted = _plain(name)
    if not wanted:
        return None
    fitting = [t for t in listing if not kind or t[1]==kind] or listing
    for test in (lambda n:n==wanted,lambda n:n.startswith(wanted+" "),lambda n:f" {wanted} " in f" {n} ",lambda n:set(wanted.split())<=set(n.split())):
        hits = [t for t in fitting if test(_plain(t[0]))]
        if hits:
            return hits[which-1] if len(hits)>=which else None
    return None


def _do(thing):
    core, _ = _automation()
    element = thing[3]
    if thing[1]=="field":
        element.SetFocus()
        return "Go ahead. Say type, and then the words."
    for number, kind, action in ((10000,core.IUIAutomationInvokePattern,"Invoke"),(10010,core.IUIAutomationSelectionItemPattern,"Select"),
                                 (10015,core.IUIAutomationTogglePattern,"Toggle"),(10005,core.IUIAutomationExpandCollapsePattern,"Expand")):
        pattern = element.GetCurrentPattern(number)
        if pattern:
            getattr(pattern.QueryInterface(kind),action)()
            return f"Pressed {thing[0][:60]}."
    import pyautogui
    pyautogui.click(*thing[2])
    return f"Clicked {thing[0][:60]}."


def do_press_name(name, which=1, kind="", sure=False):
    try:
        thing = pick(name,things(),which,kind)
        if not thing:
            return f"I don't see {name} in this window."
        if not sure and CAREFUL.search(thing[0]):
            return f"That one says {thing[0][:60]}. If you want it, say, click on {thing[0][:60]}."
        return _do(thing)
    except (COMError,OSError,ValueError):  # The window may have changed meanwhile.
        return "That window didn't let me press it."


def do_press_list():
    try:
        names = list(dict.fromkeys(t[0][:40] for t in things() if t[1]!="item"))
    except (COMError,OSError):
        names = []
    return f"You can say click on: {', '.join(names[:10])}."+(f" There are {len(names)-10} more." if len(names)>10 else "") if names else "I don't see anything to press in this window."


_WHICH = {"first":1,"second":2,"third":3,"fourth":4,"fifth":5}


def request(t, key):
    """(name, details) for one of these requests, or None."""
    if re.fullmatch(r"(?:what|which)(?: things| buttons| links)? can i (?:click|press)(?: on)?(?: here| in this window)?|(?:list|show|read)(?: me)? (?:the |all )?(?:buttons|links)|what buttons are (?:there|here)",key):
        return "press_list",()
    m = (re.fullmatch(r"(?:click|tap|press) (?:on )?(?:the |my )?(?:(?P<which>first|second|third|fourth|fifth) )?(?P<name>.{1,80}?) (?P<kind>button|link|tab|box|checkbox|field|menu)",key) or
         re.fullmatch(r"(?:click|tap) (?:on )?(?:the |my )?(?:(?P<which>first|second|third|fourth|fifth) )?(?P<name>.{2,80})",key) or re.fullmatch(r"(?:tick|untick|check|uncheck) (?:the )?(?P<name>.{2,60}) (?P<kind>box|checkbox)",key))
    if not m or m["name"] in ("here","there","it","this","that","on it","right","left","twice","again","mouse","the mouse","video","result","one","enter","escape","space") or re.search(r"\b(?:video|result|one|times)$",m["name"]):
        return None
    parts = m.groupdict()
    return "press_name",(m["name"],_WHICH.get(parts.get("which") or "",1),{"checkbox":"box"}.get(parts.get("kind") or "",parts.get("kind") or ""))