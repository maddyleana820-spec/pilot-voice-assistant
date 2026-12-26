"""The Today, Media and Routines pages of the Settings window, and the welcome for someone who starts Pilot for the first time."""
from contextlib import closing
from datetime import date, datetime
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QMessageBox

import agenda
import briefing
import errands
import everyday
import extras
import learning
import podcasts
import prefs
import radio
import tracker

# (what to say, steps). Every step is something Pilot understands; test_home.py checks that.
READY = (("work time",("close youtube","be quiet for 2 hours","focus for 25 minutes")),
         ("movie time",("set volume to 60","turn on do not disturb","open netflix")),
         ("game time",("close chrome","turn on do not disturb","set volume to 70")),
         ("bedtime",("pause the music","set brightness to 20","play rain sounds for 30 minutes")),
         ("coffee break",("pause the music","set a timer for 10 minutes","tell me a fun fact")),
         ("start my day",("brief me","what's on my calendar","open gmail")))
TIMES = [("Only when I say it","")]+[(f"Every day at {h:02d}:{m:02d}",f"{h:02d}:{m:02d}") for h in range(5,24) for m in (0,30)]


def timed(phrase):
    """(id, "HH:MM") of the daily plan for this routine, or None."""
    with closing(everyday.db()) as con:
        row = con.execute("SELECT id,due FROM timers WHERE kind='action' AND label=? AND repeat='0123456'",(phrase,)).fetchone()
    return (row[0],time.strftime("%H:%M",time.localtime(row[1]))) if row else None


def plan(phrase, clock):
    """Do a routine every day at this time, or only when it is asked for."""
    with closing(everyday.db()) as con:
        con.execute("DELETE FROM timers WHERE kind='action' AND label=? AND repeat='0123456'",(phrase,))
    if clock:
        hour, minute = map(int,clock.split(":"))
        everyday._add("action",phrase,everyday.next_due("0123456",hour,minute,datetime.now()).timestamp(),"0123456")


def make(phrase, wanted):
    """Save a routine typed in Settings. Returns "" or what is wrong."""
    phrase = learning.key_of(phrase)
    if not 2<=len(phrase)<=40:
        return "Give it a short name, such as movie time."
    if learning.resolve(phrase) and phrase not in learning.load()["commands"]:
        return f"“{phrase}” already does something. Choose another name."
    steps, unknown = [], ""
    for part in [p.strip() for p in wanted.replace(";",",").split(",") if p.strip()]:
        found, _ = learning.split_steps(part)
        if not found:
            unknown = part
            break
        steps += found
    if unknown:
        return f"I don't know how to “{unknown}”. The Help page shows what I understand."
    if not 1<=len(steps)<=8:
        return "Write one to eight steps, with commas between them."
    learning.teach(phrase,steps)
    return ""


def on_air():
    """What Pilot plays now: a station, an episode or a chapter. Otherwise ""."""
    return radio.playing() or (podcasts._items[podcasts._at][0] if podcasts.playing() else "")


class Home:
    """Part of settings_window.Settings."""

    def page_today(self):
        from settings_window import Page, Week, button, hint
        now, who = datetime.now(), briefing.name()
        part = "morning" if 4<=now.hour<12 else "afternoon" if 12<=now.hour<18 else "evening"
        page = Page(f"Good {part}{', '+who if who else ''}",f"{now:%A, %B} {now.day}")
        again = lambda job:(job(),self.rebuild(["Today"]))
        page.group()
        if "lat" in everyday._config():
            sky = hint("")
            page.row("Weather","",button("Look",lambda:self.work(sky,everyday.weather)))
            page.card.addWidget(sky)
            page.card.addSpacing(8)
            self.sky = sky
        else:
            page.row("Weather","Choose your city on the General page.",button("General",lambda:self.open("General")))
        page.row("Your day in one go","Weather, plans and headlines, read out",button("Brief me",lambda:self.live.ask("Brief me"),True))
        events = [(start,title,"All day" if whole else time.strftime("%H:%M",time.localtime(start))) for _,title,start,whole in agenda.day_events(now.date())]
        with closing(everyday.db()) as con:
            tasks = con.execute("SELECT id,title,due FROM tasks WHERE done=0 ORDER BY due IS NULL,due,id LIMIT 12").fetchall()
            timers = con.execute("SELECT id,kind,label,due FROM timers WHERE due BETWEEN ? AND ? ORDER BY due LIMIT 8",(time.time(),datetime.combine(now.date(),datetime.max.time()).timestamp())).fetchall()
        page.group("Calendar")
        for _, title, when in events:
            page.row(title,when)
        if not events:
            following = agenda.do_event_next()
            page.row("Nothing today","" if following.startswith("Nothing") else "Next: "+following)
        page.group("To do")
        for i, title, due in tasks:
            when = time.strftime("%A, %H:%M",time.localtime(due)) if due else ""
            page.row(title[:1].upper()+title[1:],when,button("Done",lambda i=i:again(lambda:tracker._change("UPDATE tasks SET done=1 WHERE id=?",i))))
        line = QHBoxLayout()
        line.setContentsMargins(0,10,0,10)
        line.setSpacing(10)
        self.todo = QLineEdit(placeholderText="Add something to do")
        self.todo.setAccessibleName("Something to do")
        self.todo.setMaxLength(200)
        add = lambda:self.todo.text().strip() and again(lambda:tracker._change("INSERT INTO tasks(title) VALUES (?)",self.todo.text().strip()))
        self.todo.returnPressed.connect(add)
        line.addWidget(self.todo,1)
        line.addWidget(button("Add",add))
        page.card.addLayout(line)
        if timers:
            page.group("Later today")
            for _, kind, label, due in timers:
                title = label if kind in everyday.PLANS else everyday._name(kind,label)
                page.row(title[:1].upper()+title[1:],time.strftime("%H:%M",time.localtime(due)))
        page.group("Water and habits")
        page.row("Water",f"{tracker.water():g} of {prefs.get('water')} glasses",button("One more",lambda:again(lambda:tracker.do_water_add(1))))
        for name in tracker.habits():
            page.row(name[:1].upper()+name[1:],"",Week(tracker.week(name)),button("Done today",lambda n=name:again(lambda:tracker.do_habit_done(n))))
        birthday = tracker.birthday_note(date.today())
        if birthday:
            page.group("Birthdays")
            page.row(birthday,"")
        return page

    def page_media(self):
        from settings_window import Page, button
        page = Page("Media","Radio, podcasts and books, without another app. You can also ask for them by voice.")
        ask = self.live.ask
        kept, now = prefs.get("listening"), on_air()
        self.shown = now
        page.group()
        if now:
            page.row(now,"Playing now",button("Next",lambda:ask("next station" if radio.playing() else "next episode")),button("Stop",lambda:ask("stop"),True))
        elif kept.get("name"):
            page.row("Continue "+str(kept["name"]),"From where you stopped",button("Continue",lambda:ask("continue my podcast"),True))
        else:
            page.row("Nothing is playing","")
        self.wanted = {}
        for name, about, before, example in (("Radio","Thousands of stations from a free list","play the station ","BBC Radio 4, or a town"),("Podcasts","The newest episode of any podcast","play the podcast ","Science Friday"),
                                              ("Audiobooks","Older books that are free for everyone, read by volunteers","play the audiobook ","Treasure Island")):
            page.group(name)
            box = QLineEdit(placeholderText=example)
            box.setAccessibleName(f"{name}: what to play")
            box.setMaxLength(60)
            go = lambda box=box,before=before:box.text().strip() and ask(before+box.text().strip())
            box.returnPressed.connect(go)
            self.wanted[name] = box
            page.row(about,"")
            line = QHBoxLayout()
            line.setContentsMargins(0,0,0,12)
            line.setSpacing(10)
            line.addWidget(box,1)
            line.addWidget(button("Play",go))
            page.card.addLayout(line)
            if name=="Radio":
                page.row("By kind","",*[button(kind.capitalize(),lambda kind=kind:ask(f"play {kind} radio")) for kind in ("jazz","classical","pop","news","lounge")])
        page.group("Calm sounds")
        page.row("Made on this computer","",*[button(kind.capitalize(),lambda kind=kind:ask(f"play {kind} sounds")) for kind in ("rain","ocean","forest","fire")])
        page.group("Songs you love")
        songs = [song for _,_,song in extras.items(errands.FAVORITES)]
        page.row(f"{len(songs)} song{'s' if len(songs)!=1 else ''}" if songs else "None yet",", ".join(songs[-4:]) if songs else "Say “I love this song” while it plays.",*([button("Play",lambda:ask("play my favorite songs"))] if songs else []))
        return page

    def media_tick(self):
        """Show a new station or episode, unless something is being typed."""
        if self.shown!=on_air() and not any(box.hasFocus() and box.text() for box in self.wanted.values()):
            self.rebuild(["Media"])

    def page_routines(self):
        from settings_window import Combo, Page, button, hint
        page = Page("Routines","Several things with one sentence. Say the name, or let Pilot do it every day at the same time.")
        known = learning.load()["commands"]
        page.group("Your routines")
        for phrase, steps in known.items():
            now = timed(phrase)
            times = TIMES if not now or now[1] in [t for _,t in TIMES] else [*TIMES,("Every day at "+now[1],now[1])]
            page.row(phrase[:1].upper()+phrase[1:],", then ".join(map(str,steps)),Combo(times,now[1] if now else "",lambda clock,p=phrase:plan(p,clock)),
                     button("Run",lambda p=phrase:self.live.ask(p)),button("Change",lambda p=phrase:self.edit_routine(p)),button("Remove",lambda p=phrase:self.drop_routine(p)))
        if not known:
            page.row("None yet","Make one below, add a ready one, or say “When I say movie time, open Netflix and set volume to 40”.")
        page.group("Make one")
        self.routine_name = QLineEdit(placeholderText="What you will say, such as study time")
        self.routine_name.setAccessibleName("Name of the routine")
        self.routine_name.setMaxLength(40)
        self.routine_steps = QLineEdit(placeholderText="open spotify, set volume to 30, focus for 25 minutes")
        self.routine_steps.setAccessibleName("Steps, with commas between them")
        self.routine_steps.setMaxLength(400)
        self.routine_steps.returnPressed.connect(self.save_routine)
        page.card.addSpacing(10)
        page.card.addWidget(self.routine_name)
        page.card.addSpacing(8)
        page.card.addWidget(self.routine_steps)
        line = QHBoxLayout()
        line.setContentsMargins(0,8,0,10)
        self.routine_said = hint("Put commas between the steps.")
        line.addWidget(self.routine_said,1)
        line.addWidget(button("Save",self.save_routine,True),0,Qt.AlignVCenter)
        page.card.addLayout(line)
        ready = [r for r in READY if r[0] not in known]
        if ready:
            page.group("Ready to use")
        for phrase, steps in ready:
            page.row(phrase[:1].upper()+phrase[1:],", then ".join(steps),button("Add",lambda p=phrase,x=steps:(make(p,",".join(x)),self.rebuild(["Routines"]))))
        return page

    def edit_routine(self, phrase):
        self.routine_name.setText(phrase)
        self.routine_steps.setText(", ".join(learning.load()["commands"].get(phrase,[])))
        self.routine_steps.setFocus()

    def save_routine(self):
        wrong = make(self.routine_name.text(),self.routine_steps.text())
        if wrong:
            self.routine_said.setText(wrong)
        else:
            self.rebuild(["Routines"])

    def drop_routine(self, phrase):
        plan(phrase,"")
        learning.change(lambda d:d["commands"].pop(phrase,None))
        self.rebuild(["Routines"])

    # A copy of everything -----------------------------------------------------------------

    def copy_rows(self, page):
        from settings_window import button, hint
        page.group("Moving to another computer")
        said = hint("Settings, lists, calendar, diary, routines and what Pilot learned. Passwords are never in it.")
        import backup
        page.row("Back up everything","One file in your Documents folder",button("Back up",lambda:self.work(said,backup.do_backup)))
        page.row("Bring a backup back","Replaces what is here now",button("Choose a file",lambda:self.restore(said)))
        page.card.addWidget(said)
        page.card.addSpacing(8)

    def restore(self, said):
        import backup
        import folders
        path, _ = QFileDialog.getOpenFileName(self,"Choose a Pilot backup",str(folders.known_folder("documents")),"Pilot backup (*.zip)")
        if not path or QMessageBox.question(self,"Pilot","Replace your settings, lists and memory with the ones in this file?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        try:
            count = backup.load(path)
        except backup.Trouble as trouble:
            said.setText(str(trouble))
            return
        except OSError:
            said.setText("That didn't work. Please try again.")
            return
        prefs._values = None
        said.setText(f"Done, {count} parts are back. Quit Pilot from the robot's menu and start it again.")


# The first start -------------------------------------------------------------------------

def is_new():
    """Whether nobody has used Pilot here yet."""
    return not prefs.FILE.exists() and not (learning.BASE/"learned.json").exists() and not everyday._config()


def welcome(robot):
    """A small window with the three things worth knowing at the start."""
    from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
    from settings_window import STYLE, button, hint
    import access
    window = QWidget(None,Qt.Window,objectName="settings")
    window.setAttribute(Qt.WA_StyledBackground)
    window.setWindowTitle("Welcome to Pilot")
    window.setWindowIcon(robot.default_icon)
    window.setStyleSheet(access.style(STYLE))
    window.setFixedWidth(520)
    box = QVBoxLayout(window)
    box.setContentsMargins(30,24,30,24)
    box.setSpacing(12)
    box.addWidget(QLabel("Hi, I'm Pilot",objectName="title"))
    box.addWidget(hint("I listen, talk and help on this computer. Both questions are optional, and the answers stay here."))
    name, city = QLineEdit(placeholderText="What should I call you?"), QLineEdit(placeholderText="Your city, for the weather")
    for field, label in ((name,"Your name"),(city,"Your city")):
        field.setAccessibleName(label)
        field.setMaxLength(60)
        box.addWidget(field)
    box.addWidget(QLabel("Try saying",objectName="group"))
    for example in ("What's the weather tomorrow?","Open YouTube and play lofi","Remind me at 5 PM to call Emma","Make a sticky note, buy milk"):
        box.addWidget(QLabel("“"+example+"”"))
    box.addWidget(hint("Click the robot to make me stop. Right-click it for settings, and look under Help for everything I can do."))
    def finish():
        prefs.put("speed",prefs.get("speed"))  # Creates the settings file, so this appears only once.
        if name.text().strip():
            learning.add_fact("my name is "+name.text().strip()[:30])
        if city.text().strip():
            import threading
            threading.Thread(target=everyday.set_city,args=(city.text().strip(),),daemon=True).start()
        window.close()
    line = QHBoxLayout()
    line.addStretch(1)
    start = button("Start",finish,True)
    line.addWidget(start)
    box.addLayout(line)
    city.returnPressed.connect(finish)
    window.finish, window.name, window.city = finish, name, city
    return window