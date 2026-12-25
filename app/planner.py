"""Changing what is already planned: more or less time on a timer, pausing it, moving reminders and ticking off tasks."""
from contextlib import closing
import os
import re
import shutil
import time

import briefing
import everyday
import organizer
import pc


def _db():
    con = everyday.db()
    con.execute("CREATE TABLE IF NOT EXISTS paused (id INTEGER PRIMARY KEY, label TEXT, left REAL)")
    return con


def _words(text):
    return {w for w in re.findall(r"\w+",text.lower()) if w not in ("the","my","a","an","to","at","for","reminder","task","about","of")}


def _best(rows, said):
    """The row (id, text, ...) that has all the words that were said, or the only one with some of them."""
    wanted = _words(said)
    full = [r for r in rows if wanted and wanted<=_words(r[1])]
    some = [r for r in rows if wanted & _words(r[1])]
    return full[0] if full else some[0] if len(some)==1 else None


# Timers --------------------------------------------------------------------------------

def _timer(label):
    rows = [(r[0],r[2],r[3]) for r in everyday._rows("timer")]
    return _best(rows,label) if label else rows[0] if rows else None


def do_timer_change(seconds, label=""):
    row = _timer(label)
    if not row:
        return "No such timer is running." if label else "No timer is running."
    left = row[2]+seconds-time.time()
    if left<=0:
        return "That's more than the time that's left."
    with closing(_db()) as con:
        con.execute("UPDATE timers SET due=due+? WHERE id=?",(seconds,row[0]))
    return f"{everyday.duration(left)[0].upper()+everyday.duration(left)[1:]} left now."


def do_timer_pause(label=""):
    row = _timer(label)
    if not row:
        return "No such timer is running." if label else "No timer is running."
    left = max(1,row[2]-time.time())
    with closing(_db()) as con:
        con.execute("DELETE FROM timers WHERE id=?",(row[0],))
        con.execute("INSERT INTO paused(label,left) VALUES (?,?)",(row[1],left))
    return f"Paused, with {everyday.duration(left)} left. Say, resume the timer."


def do_timer_resume(label=""):
    with closing(_db()) as con:
        rows = con.execute("SELECT id,label,left FROM paused ORDER BY id DESC").fetchall()
        row = _best(rows,label) if label else rows[0] if rows else None
        if not row:
            return "No timer is paused."
        con.execute("DELETE FROM paused WHERE id=?",(row[0],))
    everyday._add("timer",row[1],time.time()+row[2])
    return f"Going on, with {everyday.duration(row[2])} left."


# Tasks and reminders -------------------------------------------------------------------

def _tasks():
    with closing(organizer.db()) as con:
        return con.execute("SELECT id,title,due FROM tasks WHERE done=0 ORDER BY due IS NULL,due").fetchall()


def do_move_reminder(said, delay):
    row = _best(_tasks(),said)
    if not row:
        return f"I couldn't find a reminder about {said}."
    with closing(organizer.db()) as con:
        con.execute("UPDATE tasks SET due=?,announced=0 WHERE id=?",(time.time()+delay,row[0]))
    return f"Okay, I'll remind you {everyday._when(time.time()+delay)}: {row[1]}."


def do_later_reminder(said, seconds):
    row = _best(_tasks(),said)
    if not row or not row[2]:
        return f"I couldn't find a reminder about {said}."
    due = max(time.time(),row[2])+seconds
    if due<=time.time():
        return "That time has already passed."
    with closing(organizer.db()) as con:
        con.execute("UPDATE tasks SET due=?,announced=0 WHERE id=?",(due,row[0]))
    return f"Okay, I'll remind you {everyday._when(due)}: {row[1]}."


def do_tick(number_, title):
    organizer.complete_task(number_)
    left = len(_tasks())
    return f"Done: {title}. "+(f"{left} to go." if left else "That was the last one.")


def do_todo():
    return everyday.list_reminders()


def do_set_name(name):
    import learning
    learning.add_fact("my name is "+name)
    return f"Nice, I'll call you {name}."


def do_my_name():
    name = briefing.name()
    return f"You're {name}." if name else "You haven't told me yet. Say, my name is, and then your name."


# Files ---------------------------------------------------------------------------------

def _one(name):
    hits = pc.find(name)
    if not hits:
        return None, f"I couldn't find a file called {name}."
    if len(hits)>1 and len(hits[0].stem)==len(hits[1].stem):
        return None, f"I found more than one: {', '.join(p.name for p in hits[:3])}. Tell me the full name."
    return hits[0], ""


def do_rename(name, new):
    """A new name in the same folder, with the same ending. Nothing is replaced."""
    path, problem = _one(name)
    if not path:
        return problem
    new = re.sub(r'[<>:"/\\|?*\x00-\x1f]',"",new).strip(" .")[:80]
    new = new[:-len(path.suffix)] if path.suffix and new.lower().endswith(path.suffix.lower()) else new
    target = path.with_name(new+path.suffix)
    if not new or target==path:
        return "I need a different name."
    if target.exists() and target.name.lower()!=path.name.lower():
        return f"There already is a file called {target.name} there."
    try:
        path.rename(target)
    except OSError:
        return "I couldn't rename it. It may be open in an app."
    return f"{path.name} is called {target.name} now."


def do_copy_file(name, folder):
    path, problem = _one(name)
    if not path:
        return problem
    target = pc.known_folder(folder)/path.name
    if target.exists():
        return f"There already is a file with that name in {folder}."
    try:
        shutil.copy2(path,target)
    except OSError:
        return "I couldn't copy it."
    return f"Copied {path.name} to {folder}."


# Switches only Windows itself may flip --------------------------------------------------

PAGES = {"bluetooth":("Bluetooth","bluetooth"),"wifi":("Wi-Fi","network-wifi"),"airplane mode":("airplane mode","network-airplanemode"),"flight mode":("airplane mode","network-airplanemode"),"hotspot":("the mobile hotspot","network-mobilehotspot"),
         "night light":("night light","nightlight"),"battery saver":("battery saver","batterysaver"),"location":("location","privacy-location"),"vpn":("VPN","network-vpn")}


def do_switch_page(name):
    title, page = PAGES[name]
    os.startfile("ms-settings:"+page)
    return f"Here's the switch for {title}. Windows leaves that one to you."


def do_page(page, said):
    os.startfile(page)
    return said


# Requests ------------------------------------------------------------------------------

def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = (re.fullmatch(r"(?:add|put) (?P<time>.+?) (?:more )?(?:to|on|onto) (?:the |my )?(?P<label>.{0,30}?) ?timer",key) or re.fullmatch(r"(?:extend|lengthen) (?:the |my )?(?P<label>.{0,30}?) ?timer by (?P<time>.+)",key) or
         re.fullmatch(r"(?P<minus>take|remove|subtract) (?P<time>.+?) (?:off|from|off of) (?:the |my )?(?P<label>.{0,30}?) ?timer",key) or re.fullmatch(r"(?P<minus>shorten) (?:the |my )?(?P<label>.{0,30}?) ?timer by (?P<time>.+)",key))
    if m:
        seconds, rest = everyday.take_duration(m["time"].replace("another ",""))
        if seconds and not rest.strip():
            return "timer_change",(-seconds if m.groupdict().get("minus") else seconds,m["label"])
    m = re.fullmatch(r"(pause|hold|freeze|resume|continue|unpause|restart) (?:the |my )?(.{0,30}?) ?timer",key)
    if m and m[1]!="restart":
        return "timer_pause" if m[1] in ("pause","hold","freeze") else "timer_resume",(m[2],)
    m = re.fullmatch(r"(?:move|change|push|shift|reschedule|postpone|delay) (?:the |my )?(.{2,60}?)(?: (?P<word>reminder|task))?(?: back)? (?P<how>to|by|until|till|for) (?P<when>.{2,40})",key)
    if m and (m["word"] or m[1].startswith("reminder")):
        said = re.sub(r"^reminder (?:to|about|for) ","",m[1])
        if m["how"] in ("by","for"):
            seconds, rest = everyday.take_duration(m["when"])
            return ("later_reminder",(said,seconds)) if seconds and not rest.strip() else None
        when = re.sub(r"^(\d)",r"at \1",m["when"])
        when = re.sub(r"^(tomorrow|today|tonight) (\d)",r"\1 at \2",when)
        found = organizer.request(f"remind me to x {when}") or everyday.request(f"remind me to x {when}")
        if found and found[0]=="add_task":
            return "move_reminder",(said,found[1]["delay_seconds"])
    m = re.fullmatch(r"(?:mark|check|tick|cross) (?:off )?(.{2,80}?)(?: (?:as )?(?:done|finished|complete|completed)| off(?: (?:my |the )?(?:to-?do |to do |task )?list)?| from (?:my |the )?(?:to-?do|to do|task) list)|(?:i'm done with|i finished|i've finished|i completed|i've done|i did) (.{2,80})",key)
    if m:
        said = m[1] or m[2]
        rows = _tasks()
        full = [r for r in rows if _words(said) and _words(said)<=_words(r[1])]
        if full and (m[1] or _words(said)==_words(full[0][1])):
            return "tick",(full[0][0],full[0][1])
    if re.fullmatch(r"(?:what's|what is|read|show|show me|read me|check|what do i have) (?:on |left on )?(?:my |the )?(?:to-?do|to do|task)s?(?: list)?|what do i (?:still )?(?:have|need) to do(?: today)?",key):
        return "todo",()
    if re.fullmatch(r"(?:what's|what is|do you know|do you remember|say) my name|who am i",key):
        return "my_name",()
    m = re.fullmatch(r"(?:set|change) my name to ([a-z][a-z' -]{1,30})",key)
    if m:
        return "set_name",(m[1].title(),)
    m = re.fullmatch(r"(?:rename|call) (?:the |my )?(?:file )(?:called |named )?(.{2,60}?) (?:to|as|into) (.{1,80})",t,re.I)
    if m:
        return "rename",(m[1],m[2])
    m = re.fullmatch(rf"copy (?:the |my )?file (?:called |named )?(.{{2,60}}?) (?:to|into|onto) (?:my |the )?{pc._FOLDER}(?: folder)?",key)
    if m:
        return "copy_file",(m[1],m[2])
    m = re.fullmatch(r"(?:turn|switch) (?:on|off) (?:the |my )?(bluetooth|wi-?fi|airplane mode|flight mode|(?:mobile )?hotspot|night light|battery saver|location|vpn)|(?:turn|switch) (?:the |my )?(bluetooth|wi-?fi|airplane mode|flight mode|(?:mobile )?hotspot|night light|battery saver|location|vpn) (?:on|off)|(?:enable|disable) (?:the |my )?(bluetooth|wi-?fi|airplane mode|flight mode|(?:mobile )?hotspot|night light|battery saver|location|vpn)",key)
    if m:
        return "switch_page",((m[1] or m[2] or m[3]).replace("wi-fi","wifi").replace("mobile ",""),)
    if re.fullmatch(r"(?:change|set|pick|choose) (?:my |the |a new )?(?:wallpaper|desktop background|background(?: picture)?)",key):
        return "page",("ms-settings:personalization-background","Here you can pick a new background.")
    if re.fullmatch(r"(?:check for|install|are there(?: any)?|look for) (?:the )?(?:windows |system )?updates?",key):
        return "page",("ms-settings:windowsupdate-action","Windows is checking for updates.")
    if re.fullmatch(r"update (?:all )?(?:my |the )?(?:apps|programs)",key):
        return "page",("ms-windows-store://downloadsandupdates","Here are your apps. Choose, get updates.")
    m = re.fullmatch(r"(?:connect|pair) (?:my |the |a )?(?:new )?(?:headphones|earbuds|headset|speaker|bluetooth .{2,30}|keyboard|mouse|controller)",key)
    if m:
        return "page",("ms-settings:bluetooth","Here are your Bluetooth devices.")