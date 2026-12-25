"""Tidying up files: sorting the downloads folder, finding what takes up space, duplicates, zipping, and window layouts."""
from contextlib import closing
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import time
import zipfile

import organizer
import pc
import windows
from folders import known_folder

KINDS = {"Pictures":".jpg .jpeg .png .gif .webp .bmp .heic .svg .tif .tiff .psd","Documents":".pdf .doc .docx .odt .rtf .txt .md .xls .xlsx .ods .csv .ppt .pptx .odp .epub",
         "Music":".mp3 .wav .flac .m4a .ogg .aac","Videos":".mp4 .mkv .mov .avi .webm .wmv","Archives":".zip .rar .7z .tar .gz .iso","Programs":".exe .msi .msix .appx .bat .ps1"}
KIND = {end:name for name,ends in KINDS.items() for end in ends.split()}
HALF = {".crdownload",".part",".partial",".tmp",".download"}  # Still being downloaded.
_FOLDER = r"(downloads|documents|pictures|desktop|music|videos)"


def _size(count):
    for unit, size in (("gigabyte",2**30),("megabyte",2**20),("kilobyte",2**10)):
        if count>=size:
            value = f"{count/size:.1f}".removesuffix(".0")
            return f"{value} {unit}"+("" if value=="1" else "s")
    return f"{count} bytes"


def _db():
    con = organizer.db()
    con.execute("CREATE TABLE IF NOT EXISTS moved (at REAL, old TEXT, new TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS layouts (name TEXT PRIMARY KEY, spots TEXT)")
    return con


# Files -----------------------------------------------------------------------------

def do_sort(folder="downloads"):
    """Put loose files into a folder for each kind. Nothing is deleted or replaced, and it can be taken back."""
    root, now, moved = known_folder(folder), time.time(), []
    for path in list(root.iterdir()):
        if not path.is_file() or path.name.startswith((".","~$")) or path.suffix.lower() in HALF|{".lnk",".ini",".url"} or now-path.stat().st_mtime<60:
            continue
        target = root/KIND.get(path.suffix.lower(),"Other")/path.name
        if target.exists():
            continue
        target.parent.mkdir(exist_ok=True)
        try:
            os.rename(path,target)
        except OSError:  # Open in another program.
            continue
        moved.append((now,str(path),str(target)))
    if not moved:
        return f"Your {folder} folder is already tidy."
    with closing(_db()) as con:
        con.executemany("INSERT INTO moved VALUES (?,?,?)",moved)
    groups = {}
    for _, _, new in moved:
        name = Path(new).parent.name
        groups[name] = groups.get(name,0)+1
    parts = [f"{n} to {name}" for name,n in sorted(groups.items(),key=lambda g:-g[1])]
    return f"Sorted {len(moved)} file{'s' if len(moved)>1 else ''}: {', '.join(parts)}. Say, undo the sorting, to put them back."


def do_unsort():
    with closing(_db()) as con:
        last = con.execute("SELECT MAX(at) FROM moved").fetchone()[0]
        rows = con.execute("SELECT old,new FROM moved WHERE at=?",(last,)).fetchall() if last else []
        if not rows:
            return "I haven't sorted anything."
        back = 0
        for old, new in rows:
            if Path(new).exists() and not Path(old).exists():
                try:
                    os.rename(new,old)
                    back += 1
                except OSError:
                    continue
        con.execute("DELETE FROM moved WHERE at=?",(last,))
    for folder in {Path(new).parent for _,new in rows}:
        try:
            folder.rmdir()  # Only works when it is empty.
        except OSError:
            pass
    return f"Put {back} file{'s' if back!=1 else ''} back."


def do_biggest(folder=""):
    found = []
    for path in pc._files((folder,) if folder else ("desktop","documents","downloads","pictures","videos","music"),6):
        try:
            found.append((path.stat().st_size,path))
        except OSError:
            continue
    if not found:
        return "I found no files there."
    top = sorted(found,key=lambda f:-f[0])[:4]
    return f"The biggest{' in '+folder if folder else ''}: "+", ".join(f"{p.name[:50]} with {_size(size)}" for size,p in top)+"."


def duplicates(folder="", limit=20_000):
    """Groups of files with the same content. Only files of equal size are read."""
    sizes = {}
    for n, path in enumerate(pc._files((folder,) if folder else ("downloads","documents","pictures","desktop"),4)):
        if n>limit:
            break
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size>10_000:
            sizes.setdefault(size,[]).append(path)
    groups, until = [], time.monotonic()+20
    for size, paths in sorted(sizes.items(),reverse=True):
        if len(paths)<2 or time.monotonic()>until:
            continue
        same = {}
        for path in paths:
            try:
                with path.open("rb") as file:
                    same.setdefault(hashlib.file_digest(file,"sha256").digest(),[]).append(path)
            except OSError:
                continue
        groups += [(size,g) for g in same.values() if len(g)>1]
    return groups


def do_duplicates(folder=""):
    groups = duplicates(folder)
    if not groups:
        return "I found no duplicate files."
    extra = sum(size*(len(g)-1) for size,g in groups)
    names = ", ".join(g[0].name[:40] for _,g in groups[:3])
    return f"{len(groups)} file{'s exist' if len(groups)>1 else ' exists'} more than once, which takes {_size(extra)}. The biggest: {names}. I leave deleting to you."


def do_zip(name):
    root = next((known_folder(f)/name for f in ("desktop","documents","downloads","pictures") if name and (known_folder(f)/name).is_dir()),None)
    if not root:
        root = next((p for f in ("desktop","documents","downloads","pictures","videos","music") for p in known_folder(f).iterdir() if p.is_dir() and p.name.casefold()==name.casefold()),None)
    path = root or next(iter(pc.find(name)),None)
    if not path:
        return f"I couldn't find {name}."
    target = path.with_name((path.name if path.is_dir() else path.stem)+".zip")
    if target.exists():
        return f"There's already a file called {target.name}, so I changed nothing."
    files = [p for p in path.rglob("*") if p.is_file()] if path.is_dir() else [path]
    if sum(p.stat().st_size for p in files)>5*2**30:
        return "That's more than five gigabytes. Please zip that one in File Explorer."
    half = target.with_name(target.name+".part")
    try:
        with zipfile.ZipFile(half,"w",zipfile.ZIP_DEFLATED) as out:
            for file in files:
                out.write(file,file.relative_to(path.parent))
        half.rename(target)
    except OSError:
        half.unlink(missing_ok=True)
        return "I couldn't read all of the files, so I made no zip."
    return f"Done. {target.name} is next to the original, {_size(target.stat().st_size)}."


# This computer ---------------------------------------------------------------------

def do_uptime():
    import psutil
    import everyday
    return f"The computer has been on for {everyday.duration(time.time()-psutil.boot_time())}."


def do_address():
    """The address inside the home network. Nothing is sent: connecting a UDP socket only picks a route."""
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1",9))
            address = probe.getsockname()[0]
        except OSError:
            return "You're not connected to a network."
    return f"Your address in this network is {address}."


def do_wifi():
    import subprocess
    try:
        text = subprocess.run(["netsh","wlan","show","interfaces"],capture_output=True,text=True,errors="replace",timeout=8,creationflags=pc.QUIET).stdout
    except (OSError,subprocess.SubprocessError):
        text = ""
    name, signal = re.search(r"^\s*SSID\s*: (.+)$",text,re.M), re.search(r"^\s*Signal\s*: (\d+)%",text,re.M)
    if not name:
        return "You're not on Wi-Fi right now, or Windows won't tell me its name."
    return f"You're on {name[1].strip()}"+(f", with {signal[1]} percent signal." if signal else ".")


# Window layouts --------------------------------------------------------------------

class _Place(c.Structure):
    _fields_ = [("length",c.c_uint),("flags",c.c_uint),("show",c.c_uint),("min",c.c_long*2),("max",c.c_long*2),("spot",c.c_long*4)]


def _user():
    user = pc._user()
    user.GetWindowPlacement.argtypes = user.SetWindowPlacement.argtypes = [c.c_void_p,c.c_void_p]
    return user


def layouts():
    with closing(_db()) as con:
        return {name:json.loads(spots) for name,spots in con.execute("SELECT name,spots FROM layouts ORDER BY name")}


def do_layout_save(name):
    user, spots = _user(), []
    for handle, program, _ in windows.windows():
        place = _Place(length=c.sizeof(_Place))
        if user.GetWindowPlacement(handle,c.byref(place)) and program!="applicationframehost":
            spots.append([program,place.show,list(place.spot)])
    if not spots:
        return "There are no open windows to remember."
    with closing(_db()) as con:
        con.execute("INSERT OR REPLACE INTO layouts VALUES (?,?)",(name,json.dumps(spots)))
    return f"I'll remember where these {len(spots)} windows are. Say, use my {name} layout, to get it back."


def do_layout_use(name):
    saved = layouts()
    if name not in saved:
        return f"I don't know a layout called {name}."+(f" You have {', '.join(saved)}." if saved else " Arrange your windows, then say, save this layout as work.")
    user, waiting, missing = _user(), list(windows.windows()), []
    for program, show, spot in reversed(saved[name]):
        found = next((w for w in waiting if w[1]==program),None)
        if not found:
            missing.append(windows.label(program))
            continue
        waiting.remove(found)
        place = _Place(length=c.sizeof(_Place),show=show if show in (1,2,3) else 1)
        place.spot[:] = spot
        user.SetWindowPlacement(found[0],c.byref(place))
    missing = list(dict.fromkeys(missing))
    return f"Your {name} layout is back."+(f" Not open: {', '.join(missing[:4])}." if missing else "")


def do_layout_drop(name):
    with closing(_db()) as con:
        gone = con.execute("DELETE FROM layouts WHERE name=?",(name,)).rowcount
    return f"I forgot the layout {name}." if gone else f"I don't know a layout called {name}."


def do_layout_list():
    names = list(layouts())
    return f"Your layouts: {', '.join(names)}." if names else "You have no layouts yet. Arrange your windows, then say, save this layout as work."


# Requests --------------------------------------------------------------------------

def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(rf"(?:please )?(?:sort|tidy(?: up)?|organi[sz]e|clean up)(?: (?:out|up))? (?:my |the |all my )?{_FOLDER}?(?: folder| files)?(?: up| out)?",key)
    if m and (m[1] in ("downloads","desktop")):
        return "sort",(m[1],)
    if re.fullmatch(r"(?:undo|take back|reverse) (?:the |that )?(?:sorting|tidying|tidy up|organi[sz]ing)|put (?:the |my )?files back(?: where they were)?|unsort (?:my |the )?(?:downloads|desktop|files)",key):
        return "unsort",()
    m = re.fullmatch(rf"(?:what(?:'s| is| are)|find|show(?: me)?|list|which are) (?:my |the )?(?:biggest|largest) (?:files?|things?)(?: (?:on|in) (?:my |the |this )?(?:{_FOLDER}|computer|pc|laptop|disk)(?: folder)?)?|what(?:'s| is) (?:taking|using)(?: up)? (?:all )?(?:my |the |so much )?(?:disk |storage )?space",key)
    if m:
        return "biggest",(m[1] or "",)
    m = re.fullmatch(rf"(?:find|show(?: me)?|look for|do i have|are there|check for|search for) (?:any |my |the )?(?:duplicates?|double)(?: files| pictures| photos)?(?: in (?:my |the )?{_FOLDER}(?: folder)?)?",key)
    if m:
        return "duplicates",(m[1] or "",)
    m = re.fullmatch(r"(?:zip|compress)(?: up)? (?:the |my )?(?:(?:file|folder) (?:called |named )?)?(.{2,60}?)(?: (?:folder|file))?",key)
    if m and m[1] not in ("it","this","that","file","folder"):
        return "zip",(m[1],)
    if re.fullmatch(r"how long (?:has|have) (?:my |the |this )?(?:computer|pc|laptop) been (?:on|running|up)|(?:what's |what is )?(?:my |the )?(?:computer |system |pc )?uptime",key):
        return "uptime",()
    if re.fullmatch(r"(?:what's|what is|tell me|show me) my (?:local )?ip(?: address)?|my ip address",key):
        return "address",()
    if re.fullmatch(r"(?:what|which) (?:wi-?fi|wireless|network)(?: network)? am i (?:on|connected to|using)|(?:what's|what is) my wi-?fi(?: called| name| network)?|how(?:'s| is| good is| strong is) (?:my |the )?wi-?fi(?: signal)?",key):
        return "wifi",()
    m = re.fullmatch(r"(?:save|remember|keep) (?:this |my |the |these )?(?:window |current )?(?:layout|windows|window positions|arrangement)(?: (?:as|called) (?:my )?(.{2,30}?)(?: layout)?)?",key)
    if m:
        return "layout_save",(m[1] or "usual",)
    m = re.fullmatch(r"(?:use|restore|load|bring back|switch to|apply|open|set up) (?:my |the )?(?:(.{2,30}?) )?(?:window )?(?:layout|arrangement)",key)
    if m and m[1]!="window":
        return "layout_use",(m[1] or "usual",)
    m = re.fullmatch(r"(?:delete|forget|remove) (?:my |the )?(.{2,30}?) (?:window )?layout",key)
    if m:
        return "layout_drop",(m[1],)
    if re.fullmatch(r"(?:what|which) layouts do i have|(?:list|show)(?: me)? my layouts",key):
        return "layout_list",()