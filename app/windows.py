"""Closing apps politely: the same as clicking X, so apps can still ask about unsaved work."""
import ctypes as c
from ctypes import wintypes as w
import difflib
import os
import re
import time

_SHELL = {"Progman","WorkerW","Shell_TrayWnd","Shell_SecondaryTrayWnd","Windows.UI.Core.CoreWindow","XamlExplorerHostIslandWindow"}
_PROGRAMS = {"chrome":"chrome","google chrome":"chrome","edge":"msedge","microsoft edge":"msedge","firefox":"firefox","word":"winword","excel":"excel",
             "powerpoint":"powerpnt","outlook":"olk|outlook","teams":"ms-teams|teams","vs code":"code","visual studio code":"code","file explorer":"explorer",
             "explorer":"explorer","files":"explorer","settings":"systemsettings","terminal":"windowsterminal","command prompt":"cmd|windowsterminal",
             "task manager":"taskmgr","paint":"mspaint","browser":"msedge|chrome|firefox|brave|opera","calculator":"calculatorapp|calc"}
_BROWSERS = {"chrome","msedge","firefox","brave","opera"}
_THIS = {"","it","this","that","window","this window","the window","app","the app","this app","current app","current window","application","the application","this application","program","the program"}


def windows():
    """(handle, program, title) of ordinary visible windows, front one first, without Pilot's own."""
    user, kernel, dwm = c.WinDLL("user32"), c.WinDLL("kernel32"), c.WinDLL("dwmapi")
    kind = c.WINFUNCTYPE(w.BOOL,c.c_void_p,c.c_void_p)
    for name in ("IsWindowVisible","GetWindowTextLengthW"):
        getattr(user,name).argtypes = [c.c_void_p]
    user.GetWindowTextW.argtypes = user.GetClassNameW.argtypes = [c.c_void_p,w.LPWSTR,c.c_int]
    user.GetWindowThreadProcessId.argtypes = [c.c_void_p,c.POINTER(w.DWORD)]
    user.GetWindowLongW.argtypes = [c.c_void_p,c.c_int]
    dwm.DwmGetWindowAttribute.argtypes = [c.c_void_p,w.DWORD,c.c_void_p,w.DWORD]
    kernel.OpenProcess.restype = c.c_void_p
    kernel.QueryFullProcessImageNameW.argtypes = [c.c_void_p,w.DWORD,w.LPWSTR,c.POINTER(w.DWORD)]
    kernel.CloseHandle.argtypes = [c.c_void_p]
    found = []

    def visit(handle, _):
        if not user.IsWindowVisible(handle) or not user.GetWindowTextLengthW(handle):
            return True
        hidden, pid = w.DWORD(), w.DWORD()
        dwm.DwmGetWindowAttribute(handle,14,c.byref(hidden),4)  # Cloaked: suspended or on another desktop.
        title, group, path, size = (c.create_unicode_buffer(300),c.create_unicode_buffer(200),c.create_unicode_buffer(600),w.DWORD(600))
        user.GetClassNameW(handle,group,200)
        user.GetWindowThreadProcessId(handle,c.byref(pid))
        if hidden.value or group.value in _SHELL or pid.value==os.getpid() or user.GetWindowLongW(handle,-20) & 0x80:
            return True
        user.GetWindowTextW(handle,title,300)
        process = kernel.OpenProcess(0x1000,False,pid.value)
        if process:
            kernel.QueryFullProcessImageNameW(process,0,path,c.byref(size))
            kernel.CloseHandle(process)
        found.append((handle,path.value.rsplit("\\",1)[-1].lower().removesuffix(".exe"),title.value))
        return True

    user.EnumWindows(kind(visit),None)
    return found


ALSO = re.compile(r"\b(?:and|then),? (?:then )?(?:set|turn|open|close|quit|pause|mute|lock|start|dim|add|remind|put|play|minimi[sz]e|maximi[sz]e|show|take|switch|tell|read|cancel)\b",re.I)  # A second request follows.


def request(text):
    """The app named in a spoken request to close something, "" for the one in front, or None."""
    if ALSO.search(text):
        return None
    m = re.fullmatch(r"(?:please |can you |could you |would you |just )*(?:close|quit|exit|shut|kill|end)(?: down)?(?: (.{1,50}?))?(?: for me)?(?:,? please)?",
                     re.sub(r"\b(close|quit|exit)[,.\- ]+(?=\w)",r"\1 ",text.lower().replace("’","'").strip(" .!?")))
    if not m or re.fullmatch(r"(?:please |can you |could you |would you |just )*shut ?down[ .!?]*(?:please)?",text.lower().strip()):
        return None  # "Shut down" means the computer.
    name = re.sub(r"^(?:the|my|this|that) (?=\w)|(?<=\w) (?:app|application|window|windows|program)$","",(m[1] or "").strip()).strip()
    if re.match(r"(?:call(?! of)|friends?|enough|your|to)\b",name) or re.search(r"\b(?:tab|tabs|computer|pc|laptop|system|music|song|songs|sound|noise|eyes|door|lights?|everything|all)\b",name) or name=="up":
        return None
    return "" if name in _THIS or (m[1] or "") in _THIS else name


def match(name, listing):
    """Windows belonging to an app. The second value is true when it is only a page inside a browser."""
    programs = _PROGRAMS.get(name,re.escape(name.replace(" ",""))).split("|")
    hits = [x for x in listing if x[1] in programs or x[1].replace(" ","").replace("-","") in programs]
    if name in ("settings","calculator") and not hits:
        hits = [x for x in listing if x[2].lower()==name]
    if hits:
        return hits, False
    pattern = re.compile(r"\b"+re.escape(name)+r"\b",re.I)
    hits = [x for x in listing if x[1] not in _BROWSERS and pattern.search(re.split(r" [-–—|] ",x[2])[-1])]
    if hits:
        return hits, False
    return [x for x in listing if x[1] in _BROWSERS and pattern.search(x[2])][:1], True


def close(name="", listing=None):
    """Close an app by name, or the window in front. Returns what to say."""
    listing = windows() if listing is None else listing
    user = c.WinDLL("user32")
    user.PostMessageW.argtypes = [c.c_void_p,w.UINT,c.c_size_t,c.c_ssize_t]
    user.SetForegroundWindow.argtypes = [c.c_void_p]
    if not name:
        user.GetForegroundWindow.restype = c.c_void_p
        user.IsIconic.argtypes = [c.c_void_p]
        front = user.GetForegroundWindow()
        hits = [x for x in listing if x[0]==front] or [x for x in listing if not user.IsIconic(x[0])][:1]
        page = False
        if not hits:
            return "There's nothing open to close."
    else:
        hits, page = match(name,listing)
        if not hits:  # Slightly misheard, such as "botify". Only apps that are open are considered.
            known = {**{x[1]:x[1] for x in listing if x[1]!="applicationframehost"},**{spoken:spoken for spoken in _PROGRAMS if match(spoken,listing)[0]}}
            near = difflib.get_close_matches(name.replace(" ",""),known,1,.76)
            if near:
                name = near[0]
                hits, page = match(name,listing)
    if not hits:
        return f"{label(name)} isn't open."
    if page:
        import pyautogui
        user.SetForegroundWindow(hits[0][0])
        time.sleep(.25)
        user.GetForegroundWindow.restype = c.c_void_p
        if user.GetForegroundWindow()!=hits[0][0]:
            return f"I couldn't reach the {label(name)} tab. Click on it and ask me again."
        pyautogui.hotkey("ctrl","w")
        return f"Closed the {label(name)} tab."
    what = label(name) if name else "that window"
    if not all([user.PostMessageW(handle,0x0010,0,0) for handle, _, _ in hits]):  # WM_CLOSE
        return f"Windows won't let me close {what}. It's probably running as administrator."
    user.IsWindowVisible.argtypes = [c.c_void_p]
    for _ in range(15):
        time.sleep(.1)
        if not any(user.IsWindowVisible(handle) for handle, _, _ in hits):
            return f"Closed {what}." if name else "Closed it."
    return f"I asked {what} to close, but it's still open. It may be waiting for you to save something."


def label(name):
    return " ".join({"youtube":"YouTube","vs":"VS","vlc":"VLC"}.get(p,p.capitalize()) for p in name.split())
