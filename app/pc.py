"""Everyday control of the computer: windows by name, files, power, clipboard, battery, storage and games."""
import ctypes as c
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import urllib.request

import windows
from folders import known_folder

ROOT = Path(__file__).resolve().parent
QUIET = getattr(subprocess,"CREATE_NO_WINDOW",0)

# Requests without details. The language model may choose these too, so every phrasing works.
SIMPLE = {
    "battery status":"battery|charge|charged|plugged", "storage status":"storage|disk|space|drive", "computer usage":"cpu|ram|memory|slow|usage|busy|graphics|gpu",
    "computer specs":"specs?|specifications?|processor|graphics|what (?:computer|laptop|pc)", "list open apps":"apps?|programs?|windows|open|running",
    "read clipboard":"clipboard|copied", "list games":"games?|steam", "free memory":"memory|vram|graphics|gam(?:e|ing)|lag",
    "turn off screen":"screen|display|monitor", "sleep computer":"sleep|suspend", "restart computer":"restart|reboot", "shut down computer":"shut|turn off|turn .* off|power off|power .* off|switch off|switch .* off",
    "cancel shutdown":"cancel|stop|abort|don't", "empty recycle bin":"bin|trash|rubbish", "open recycle bin":"bin|trash", "start with windows":"start|startup|boot|log ?in|launch",
    "stop starting with windows":"start|startup|boot|log ?in|launch", "dance":"dance|dancing|moves", "spin":"spin|twirl", "jump":"jump|hop", "wave":"wave|say hi", "take a walk":"walk|run around",
    "come here":"come|here|closer", "go home":"home|corner|back",
}
RISKY = {"restart computer","shut down computer","empty recycle bin"}  # Unsaved work or files could be lost.
ASK = {"restart computer":"restart the computer","shut down computer":"shut down the computer","empty recycle bin":"empty the recycle bin for good"}
TRICKS = {"dance","spin","jump","wave","take a walk","come here","go home"}
ALSO = {
    "battery status":r"(?:how much|what's (?:my|the)|what is (?:my|the)|check (?:my|the)|show (?:my|the))?\s*battery(?: (?:level|percentage|status|life|do i have|is left|have i got))*(?: left)?|how's (?:my|the) battery|how long (?:will|does) (?:my |the )?(?:battery|laptop) last(?: on battery)?|am i (?:charging|plugged in)|is (?:it|my laptop|the laptop) (?:charging|plugged in)",
    "storage status":r"(?:how much|check (?:my|the)|what's my|show (?:my|the))?\s*(?:free )?(?:disk |storage |hard drive )?(?:space|storage)(?: (?:do i have|is left|have i got|is free))*(?: left)?|how full is (?:my|the) (?:disk|drive|storage|c drive)",
    "computer usage":r"(?:what's|what is|check|show|how's) (?:my |the )?(?:cpu|ram|memory|gpu|system|computer|pc)(?: usage)?|(?:cpu|ram|memory|gpu|system) usage|how much (?:ram|memory|cpu) (?:am i using|is (?:being )?used|is in use)|why is my (?:computer|pc|laptop) (?:so )?slow|how much (?:ram|memory) is (?:free|left)|what's using my (?:processor|cpu|graphics card|gpu)|what's (?:slowing down|using up) my (?:computer|pc|laptop|memory|ram)",
    "computer specs":r"(?:what are|tell me|show|list|what's) (?:my |the )?(?:(?:pc|computer|laptop|system)(?:'s)? )?(?:specs|specifications)|what (?:graphics card|gpu|processor|cpu|laptop|computer|pc) do i have|how much ram do i have|what(?:'s| is) my (?:graphics card|gpu|processor|cpu)|(?:pc|computer|laptop|system) specs",
    "list open apps":r"(?:what|which)(?:'s| is| are)?(?: (?:apps|programs|windows|applications))?(?: are| is)?(?: currently)? (?:open|running)(?: right now)?|(?:list|show)(?: me)?(?: my| the| all)?(?: open| running)? (?:apps|programs|windows)",
    "read clipboard":r"(?:what's|what is|read|show|tell me what's) (?:on |in )?(?:my |the )?clipboard|what did i (?:just )?copy|read what i copied",
    "list games":r"(?:what|which) (?:steam )?games (?:do i have|are installed|have i got)(?: installed)?|(?:list|show)(?: me)? my (?:steam )?games|(?:my )?game library",
    "free memory":r"(?:free|clear)(?: up)? (?:my |the |some )?(?:memory|vram|graphics memory|ram)|(?:turn on |start )?gam(?:e|ing) mode(?: on)?|i'm (?:going to|gonna|about to) (?:play|game).*",
    "turn off screen":r"(?:turn|switch|shut) (?:off |my |the )*(?:screen|display|monitor)s?(?: off)?|(?:screen|display|monitor) off",
    "sleep computer":r"(?:put )?(?:my |the |this )?(?:computer|pc|laptop)(?: to)? sleep|(?:sleep|suspend) (?:my |the |this )?(?:computer|pc|laptop)|put (?:my |the |this )?(?:computer|pc|laptop) to sleep",
    "restart computer":r"(?:restart|reboot)(?: (?:my |the |this )?(?:computer|pc|laptop|system|windows))?",
    "shut down computer":r"(?:shut ?down|power off|turn off|switch off)(?: (?:my |the |this )?(?:computer|pc|laptop|system))|shut (?:my |the |this )?(?:computer|pc|laptop) down|turn (?:my |the |this )?(?:computer|pc|laptop) off|shut ?down",
    "cancel shutdown":r"(?:cancel|stop|abort|don't) (?:the )?(?:shut ?down|restart|reboot|shutting down|restarting)",
    "empty recycle bin":r"(?:empty|clear|clean)(?: out)? (?:my |the )?(?:recycle bin|recycling bin|trash|bin|rubbish)",
    "open recycle bin":r"(?:open|show)(?: me)? (?:my |the )?(?:recycle bin|recycling bin|trash|bin)",
    "start with windows":r"(?:start|launch|open|run)(?: yourself)?(?: automatically)? (?:with windows|when (?:my |the )?(?:computer|pc|laptop|windows) starts|on (?:startup|boot)|at (?:startup|login))",
    "stop starting with windows":r"(?:don't|do not|stop) (?:start|starting|launch|launching|open|opening)(?: yourself)?(?: automatically)? (?:with windows|when (?:my |the )?(?:computer|pc|laptop|windows) starts|on (?:startup|boot)|at (?:startup|login))",
    "dance":r"(?:can you )?(?:dance|do a dance|show me (?:a dance|your (?:dance )?moves)|dance for me|let's dance)", "spin":r"(?:do a )?(?:spin|twirl)(?: around)?",
    "jump":r"jump(?: up)?|do a (?:jump|flip|backflip)", "wave":r"wave(?: at me| hello)?|say hi to (?:everyone|my friends?)",
    "take a walk":r"(?:take a|go for a) walk|walk around|run around", "come here":r"come (?:here|over here|to me|closer)", "go home":r"go (?:home|back to your corner|to your corner|back)(?: to your (?:corner|place))?",
}
_ALSO = {name:re.compile(pattern,re.I) for name,pattern in ALSO.items()}
_VERB = {"minimise":"minimize","maximise":"maximize","bring up":"show","switch to":"show","focus on":"show","focus":"show","unminimize":"show","bring back":"show","restore":"restore","unhide":"show"}
_FOLDER = r"(downloads|documents|pictures|desktop|music|videos)"
# Only these open by voice. Programs and scripts found in a folder never do.
READABLE = set(".pdf .doc .docx .odt .rtf .txt .md .csv .xls .xlsx .ods .ppt .pptx .odp .jpg .jpeg .png .gif .webp .bmp .heic .mp3 .wav .flac .m4a .ogg .mp4 .mkv .mov .avi .webm .zip .epub .psd .json .log".split())


def simple(text):
    """The canonical name of a request without details, or None."""
    key = " ".join(re.sub(r"^(?:(?:hey|please|can you|could you|would you|will you)\s+)+|(?:,? please| for me| now)+$","",text.lower().replace("’","'").strip(" .!?")).split())
    if key in SIMPLE:
        return key
    return next((name for name,pattern in _ALSO.items() if pattern.fullmatch(key)),None)


def request(text):
    """(action, details...) for a spoken request with details, or None."""
    t = re.sub(r"^(?:(?:please|can you|could you|would you|will you|just)\s+)+|(?:,? please| for me| right now)+$","",text.replace("’","'").strip(" .!?"),flags=re.I)
    key = t.lower()
    m = re.fullmatch(r"(minimi[sz]e|maximi[sz]e|restore|hide|show|bring up|bring back|switch to|focus on|focus|unhide) (?:the |my )?(.{2,40}?)(?: (?:app|window|program))?",key)
    if m and m[2] not in ("window","this","it","this window","windows","that","desktop","everything","all","all windows","me") and not re.search(r"\b(?:mode|theme|tone|style|voice|news|tasks?|timers?|alarms?|reminders?|celsius|fahrenheit|list|me|how|what|headlines)\b",m[2]):
        verb = _VERB.get(m[1],m[1])
        if m[1] in ("minimize","minimise","maximize","maximise","switch to","bring up") or windows.match(m[2],windows.windows())[0]:  # "Show" and "hide" have many other meanings.
            return "window",verb,m[2]
    m = re.fullmatch(r"(?:snap|put|move|dock) (?:the |my )?(.{2,40}?)(?: (?:app|window))? (?:to|on|onto) (?:the )?(left|right)(?: (?:side|half))?(?: of (?:the|my) screen)?",key)
    if m and " on the " not in m[1] and m[1] not in ("window","this","it","this window","mouse","cursor","pointer","yourself"):
        return "window",m[2],m[1]
    m = re.fullmatch(r"is (.{2,40}) (?:open|running)(?: right now)?",key)
    if m:
        return "window","check",m[1]
    m = re.fullmatch(r"(?:what's|what is|what files are|list(?: the)? files|show(?: me)? the files|what do i have) in (?:my |the )?"+_FOLDER+r"(?: folder)?",key)
    if m:
        return "folder",m[1]
    m = re.fullmatch(r"open (?:the |my )?(?:latest|newest|last|most recent) (?:file|download|screenshot|picture|document|photo)(?: (?:that )?i (?:just )?(?:downloaded|took|saved))?(?: in (?:my |the )?"+_FOLDER+r"(?: folder)?)?",key)
    if m:
        return "latest",m[1] or ("pictures" if re.search("screenshot|picture|photo",key) else "documents" if "document" in key else "downloads")
    m = re.fullmatch(r"(?:open|find|find and open|show me) my ((?:[\w]+ )?(?:resume|cv|cover letter|homework|essay|thesis|contract|invoice|tax return|budget|report|assignment|timetable))",key)
    if m:
        return "file",m[1]
    m = re.fullmatch(r"(?:open|find and open) (?:the |my |a )?(?:(?:file|document|pdf|picture|photo|video|spreadsheet|presentation) (?:called |named )?(.{2,80})|(.{2,80}?) (?:file|document|pdf|picture|photo|video|spreadsheet|presentation))",key)
    if m:
        return "file",m[1] or m[2]
    m = re.fullmatch(r"(?:move|put) (?:the |my )?(?:file )?(?:called |named )?(.{2,80}?) (?:file )?(?:to|into|in) (?:my |the )?"+_FOLDER+r"(?: folder)?",key)
    if m:
        return "move",m[1],m[2]
    m = re.fullmatch(r"(?:set |change |put |turn )?(?:the |my )?(?:screen )?brightness (?:up |down )?(?:to |at )?(\d{1,3})(?: ?%| percent)?",key)
    if m:
        return "brightness",m[1]
    m = re.fullmatch(r"(?:turn |make |put )?(?:the |my )?(?:screen )?(?:brightness )?(up|down|brighter|dimmer|darker)(?: the brightness)?|(?:turn (up|down) the brightness)|(?:make (?:the |my )?screen (brighter|dimmer|darker))|(dim) (?:the |my )?screen",key)
    m = m or re.fullmatch(r"(increase|raise|lower|decrease|reduce) (?:the |my )?(?:screen )?brightness",key)
    if m and re.search("bright|dim|dark",key):
        return "brightness","+" if re.search("up|brighter|increase|raise",key) else "-"
    m = re.fullmatch(r"play (.{2,60}?)(?: on steam)?",key)
    if m and "open "+m[1] in _games():
        return "app","open "+m[1]
    m = re.fullmatch(r"(?:install|download) (?:the )?(\w+(?: \w+){0,3}?)(?: app)?(?: from the (?:microsoft |windows )?store)?",key)
    if m and not re.search(r"\b(?:it|this|that|driver|virus|update|updates)\b",m[1]):
        return "store",m[1]
    if re.fullmatch(r"(?:turn |switch )?(?:(?:on|off) )?(?:the )?do not disturb(?: (?:mode|on|off))*",key):
        return ("disturb",)


def run(what):
    """Do a request from request() or a simple command. Returns what to say."""
    if isinstance(what,str):
        return globals()["_"+what.replace(" ","_")]() if what not in TRICKS else ""
    return globals()["do_"+what[0]](*what[1:])


# Windows by name -------------------------------------------------------------------

def _user():
    user = c.WinDLL("user32")
    user.ShowWindow.argtypes = [c.c_void_p,c.c_int]
    user.SetForegroundWindow.argtypes = user.IsIconic.argtypes = [c.c_void_p]
    user.GetForegroundWindow.restype = c.c_void_p
    return user


def do_window(verb, name):
    hits, page = windows.match(name,windows.windows())
    label = windows.label(name)
    if verb=="check":
        return f"Yes, {label} is open." if hits else f"No, {label} isn't open."
    if not hits:
        if verb=="show":
            import learning
            app = learning.find_app(name)
            if app:
                import commands
                import pyautogui
                commands.execute(app,pyautogui)
                return f"Opening {windows.label(app[5:])}."
        return f"{label} isn't open."
    user = _user()
    handle = hits[0][0]
    if verb in ("minimize","hide"):
        for hit in hits:
            user.ShowWindow(hit[0],6)
        return f"{label} is out of the way."
    if verb=="maximize":
        user.ShowWindow(handle,3)
    elif verb=="restore" or user.IsIconic(handle):
        user.ShowWindow(handle,9)
    user.SetForegroundWindow(handle)
    if verb in ("left","right"):
        time.sleep(.2)
        if user.GetForegroundWindow()!=handle:
            return f"Click on {label} once, then ask me again."
        import pyautogui
        pyautogui.hotkey("win",verb)
        return f"{label} is on the {verb}."
    return f"Here's {label}."


def _list_open_apps():
    names = {"msedge":"Edge","chrome":"Chrome","explorer":"File Explorer","winword":"Word","powerpnt":"PowerPoint","olk":"Outlook","code":"VS Code","applicationframehost":"","windowsterminal":"Terminal"}
    found = list(dict.fromkeys(filter(None,(names.get(p,windows.label(p)) if p!="applicationframehost" else t for _,p,t in windows.windows()))))
    if not found:
        return "Nothing is open right now."
    shown = found[:8]
    return "You have "+(", ".join(shown[:-1])+" and "+shown[-1] if len(shown)>1 else shown[0])+(f", and {len(found)-8} more" if len(found)>8 else "")+" open."


# Files -----------------------------------------------------------------------------

def _files(folders=("desktop","documents","downloads","pictures","videos","music"), depth=4):
    seen = 0
    for name in folders:
        queue = [(known_folder(name),0)]
        while queue:
            folder, level = queue.pop(0)
            try:
                entries = list(os.scandir(folder))
            except OSError:
                continue
            for entry in entries:
                seen += 1
                if seen>40000:
                    return
                try:
                    if entry.name.startswith((".","~$")):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if level<depth and entry.name.lower() not in ("node_modules",".venv","venv","__pycache__"):
                            queue.append((entry.path,level+1))
                    elif entry.is_file(follow_symlinks=False):
                        yield Path(entry.path)
                except OSError:
                    continue


def find(name):
    """Files whose names contain every spoken word, best match first."""
    words = [w for w in re.findall(r"\w+",name.lower()) if w not in ("the","my","a","file","called","named","dot")]
    hits = [p for p in _files() if words and all(w in p.name.lower() for w in words)]
    return sorted(hits,key=lambda p:(len(p.stem),-p.stat().st_mtime))


def _open(path):
    if path.suffix.lower() not in READABLE:
        return f"{path.name} could be a program, so please open that one yourself."
    os.startfile(str(path))
    return f"Opening {path.stem}."


def do_file(name):
    hits = find(name)
    return _open(hits[0]) if hits else f"I couldn't find a file called {name}."


def do_latest(folder):
    files = [p for p in _files((folder,),1 if folder=="pictures" else 0) if p.suffix.lower() in READABLE]
    return _open(max(files,key=lambda p:p.stat().st_mtime)) if files else f"There's nothing I can open in {folder}."


def do_folder(folder):
    entries = [p for p in known_folder(folder).iterdir() if not p.name.startswith((".","desktop.ini"))]
    if not entries:
        return f"Your {folder} folder is empty."
    entries.sort(key=lambda p:p.stat().st_mtime,reverse=True)
    return f"There {'is one item' if len(entries)==1 else f'are {len(entries)} items'} in {folder}. The newest: "+", ".join(p.stem[:50] for p in entries[:4])+"."


def do_move(name, folder):
    hits = find(name)
    if not hits:
        return f"I couldn't find a file called {name}."
    hits = [p for p in hits if p.parent!=known_folder(folder)] or hits
    if len(hits)>1 and len(hits[0].stem)==len(hits[1].stem):
        return f"I found more than one: {', '.join(p.name for p in hits[:3])}. Tell me the full name."
    target = known_folder(folder)/hits[0].name
    if target==hits[0]:
        return f"{hits[0].name} is already in {folder}."
    if target.exists():
        return f"There's already a file with that name in {folder}, so I left it where it is."
    shutil.move(str(hits[0]),str(target))
    return f"Moved {hits[0].name} from {hits[0].parent.name} to {folder}."


# Status ----------------------------------------------------------------------------

def _battery_status():
    import psutil
    battery = psutil.sensors_battery()
    if not battery:
        return "This computer doesn't have a battery."
    text = f"{battery.percent:.0f} percent"
    if battery.power_plugged:
        return text+(" and fully charged." if battery.percent>=99 else " and plugged in.")
    if battery.secsleft and 0<battery.secsleft<86400:
        hours, minutes = battery.secsleft//3600, battery.secsleft%3600//60
        text += f", about {f'{hours} hours and ' if hours>1 else 'an hour and ' if hours else ''}{minutes} minutes left"
    return text+(". You should plug in soon." if battery.percent<20 else ".")


def _storage_status():
    import psutil
    parts = []
    for disk in psutil.disk_partitions():
        if "fixed" in disk.opts:
            try:
                usage = shutil.disk_usage(disk.mountpoint)
            except OSError:
                continue
            parts.append(f"{usage.free//2**30} of {usage.total//2**30} gigabytes free on drive {disk.device[0]}")
    return "You have "+", and ".join(parts)+"." if parts else "I couldn't check that."


def _gpu():
    try:
        line = subprocess.run(["nvidia-smi","--query-gpu=name,utilization.gpu,memory.used,memory.total","--format=csv,noheader,nounits"],
                              capture_output=True,text=True,timeout=5,creationflags=QUIET).stdout.splitlines()[0]
        return [part.strip() for part in line.split(",")]
    except (OSError,IndexError,subprocess.SubprocessError):
        return None


def _computer_usage():
    import psutil
    running = list(psutil.process_iter(["name","memory_info"]))
    total = psutil.cpu_percent(interval=.5)
    use = {}
    for process in running:
        try:
            if process.pid and process.info["memory_info"]:
                name = (process.info["name"] or "").removesuffix(".exe")
                use[name] = use.get(name,0)+process.info["memory_info"].rss
        except psutil.Error:
            pass
    heavy = [{"llama-server":"my language model","msedge":"Edge"}.get(n.lower(),windows.label(n)) for n in sorted(use,key=use.get,reverse=True) if n.lower() not in ("memory compression","memcompression","system","registry","svchost")][:3]
    gpu = _gpu()
    return (f"The processor is at {total:.0f} percent and memory at {psutil.virtual_memory().percent:.0f} percent."
            +(f" The graphics card is at {gpu[1]} percent." if gpu else "")+(f" The most memory goes to {', '.join(heavy[:-1])} and {heavy[-1]}." if len(heavy)==3 else ""))


def _computer_specs():
    import psutil
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
        processor = re.sub(r"\((?:R|TM)\)|\s+w/.*|\s+with .*| CPU.*| Processor","",winreg.QueryValueEx(key,"ProcessorNameString")[0]).strip()
    gpu = _gpu()
    return (f"You have {'an' if processor[:1] in 'AEIOUi' else 'a'} {processor}, {round(psutil.virtual_memory().total/2**30)} gigabytes of memory"
            +(f" and {'an' if gpu[0][:1] in 'AEINO' else 'a'} {gpu[0]} with {round(int(gpu[3])/1024)} gigabytes" if gpu else "")+".")


def _read_clipboard():
    import win32clipboard as board
    board.OpenClipboard()
    try:
        text = board.GetClipboardData(board.CF_UNICODETEXT) if board.IsClipboardFormatAvailable(board.CF_UNICODETEXT) else ""
    finally:
        board.CloseClipboard()
    text = " ".join(text.split())
    if not text:
        return "There's no text on the clipboard."
    if re.fullmatch(r"\S*(?=\S*\d)(?=\S*[A-Za-z])\S{8,}",text) and not text.startswith(("http","www.")):
        return "That looks like a password or a code, so I won't read it aloud."
    return "It says: "+text[:400]+("… and more." if len(text)>400 else "")


def copy(text):
    import win32clipboard as board
    board.OpenClipboard()
    try:
        board.EmptyClipboard()
        board.SetClipboardText(text,board.CF_UNICODETEXT)
    finally:
        board.CloseClipboard()


# Power, screen and startup -----------------------------------------------------------

def _shutdown(*options):
    subprocess.run(["shutdown",*options],check=True,capture_output=True,timeout=10,creationflags=QUIET)


def _restart_computer():
    _shutdown("/r","/t","20")
    return "Restarting in twenty seconds. Say cancel shutdown to stop it."


def _shut_down_computer():
    _shutdown("/s","/t","20")
    return "Shutting down in twenty seconds. Say cancel shutdown to stop it."


def _cancel_shutdown():
    try:
        _shutdown("/a")
    except subprocess.CalledProcessError:
        return "Nothing was scheduled."
    return "Okay, staying on."


def _sleep_computer():
    import threading
    threading.Timer(3,lambda:c.WinDLL("powrprof").SetSuspendState(0,0,0)).start()
    return "Good night."


def _turn_off_screen():
    import threading
    user = c.WinDLL("user32")
    user.PostMessageW.argtypes = [c.c_void_p,c.c_uint,c.c_size_t,c.c_ssize_t]
    threading.Timer(2,lambda:user.PostMessageW(0xFFFF,0x0112,0xF170,2)).start()
    return "Screen off. Move the mouse to bring it back."


def do_brightness(value):
    script = ("$ErrorActionPreference='Stop'; $now=(Get-CimInstance -Namespace root/WMI WmiMonitorBrightness | Select-Object -First 1).CurrentBrightness; "
              +(f"$new={max(0,min(100,int(value)))}" if value.isdigit() else f"$new=[Math]::Max(5,[Math]::Min(100,$now{value}20))")
              +"; Get-CimInstance -Namespace root/WMI WmiMonitorBrightnessMethods | Select-Object -First 1 | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1;Brightness=[byte]$new} | Out-Null; $new")
    result = subprocess.run(["powershell","-NoProfile","-Command",script],capture_output=True,text=True,timeout=20,creationflags=QUIET)
    return f"Brightness is at {result.stdout.strip()} percent." if result.returncode==0 else "This screen doesn't let me change its brightness."


def _empty_recycle_bin():
    result = c.WinDLL("shell32").SHEmptyRecycleBinW(None,None,7)
    return "The recycle bin is empty." if result==0 else "It was already empty."


def _open_recycle_bin():
    subprocess.Popen(["explorer.exe","shell:RecycleBinFolder"])
    return "Here's the recycle bin."


def _startup_link():
    return Path(os.environ["APPDATA"])/"Microsoft/Windows/Start Menu/Programs/Startup/Pilot.lnk"


def _start_with_windows():
    import pythoncom
    from win32com.client import Dispatch
    pythoncom.CoInitialize()
    try:
        link = Dispatch("WScript.Shell").CreateShortcut(str(_startup_link()))
        link.TargetPath = str(ROOT/".venv/Scripts/pythonw.exe")
        link.Arguments = f'"{ROOT/"live.py"}"'
        link.WorkingDirectory = str(ROOT)
        link.IconLocation = str(ROOT/"pilot.ico")
        link.Save()
    finally:
        pythoncom.CoUninitialize()
    return "I'll be here whenever you turn on the computer."


def _stop_starting_with_windows():
    _startup_link().unlink(missing_ok=True)
    return "Okay, I'll only start when you open me."


def do_disturb():
    os.startfile("ms-settings:notifications")
    return "Windows doesn't let me flip that switch, so I opened the page. Do not disturb is at the top."


def do_store(name):
    from urllib.parse import quote
    os.startfile("ms-windows-store://search/?query="+quote(name))
    return f"Here's {name} in the Microsoft Store. Check that it's the right one, then press install."


# Games ------------------------------------------------------------------------------

_library = None


def _games():
    """Installed Steam games as Start commands: {"open portal 2": "steam://rungameid/620"}."""
    global _library
    if _library is None:
        _library = {}
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam") as key:
                steam = Path(winreg.QueryValueEx(key,"SteamPath")[0])
            text = (steam/"steamapps/libraryfolders.vdf").read_text(encoding="utf-8",errors="replace")
            for folder in {str(steam),*(p.replace("\\\\","\\") for p in re.findall(r'"path"\s+"([^"]+)"',text))}:
                for file in (Path(folder)/"steamapps").glob("appmanifest_*.acf"):
                    manifest = file.read_text(encoding="utf-8",errors="replace")
                    name, number = re.search(r'"name"\s+"([^"]+)"',manifest), re.search(r'"appid"\s+"(\d+)"',manifest)
                    if name and number and not re.search(r"redistributable|runtime|proton|dedicated server|soundtrack",name[1],re.I):
                        spoken = " ".join(re.sub(r"[^\w\s']"," ",re.sub("[™®©]","",name[1])).lower().split())
                        _library["open "+spoken] = "steam://rungameid/"+number[1]
        except OSError:
            pass
    return _library


def add_games():
    import commands
    for name, link in _games().items():
        if name not in commands.COMMANDS and name not in commands.ALIASES:
            commands.SHORTCUTS.setdefault(name,link)


def do_app(command):
    import commands
    import pyautogui
    commands.execute(command,pyautogui)
    return f"Starting {windows.label(command[5:])}. Have fun!"


def _list_games():
    games = [windows.label(name[5:]) for name in _games()]
    if not games:
        return "I couldn't find any Steam games on this computer."
    return f"You have {len(games)} Steam game{'s' if len(games)>1 else ''} installed: "+", ".join(games[:8])+(f", and {len(games)-8} more" if len(games)>8 else "")+". Say play and a name to start one."


def _free_memory():
    """Take the language model out of graphics memory. It comes back with the next question."""
    freed = False
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps",timeout=5) as response:
            loaded = json.loads(response.read())["models"]
        for model in loaded:
            data = json.dumps({"model":model["name"],"keep_alive":0}).encode()
            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate",data,{"Content-Type":"application/json"}),timeout=15).close()
            freed = True
    except (OSError,KeyError,ValueError) as error:
        logging.warning("Memory not freed (%s)",type(error).__name__)
    if not freed:
        return "My language model isn't using any graphics memory right now."
    return "Done, my language model is out of the graphics memory. Quick commands still work, and the next question will take a few seconds longer."
