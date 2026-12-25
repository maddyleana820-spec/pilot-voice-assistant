"""The spoken overview of the day: weather, reminders, battery and headlines."""
from contextlib import closing
from datetime import datetime
import logging
import re
import time

import agenda
import everyday
import learning
import tracker

ASKED = re.compile(r"(?:give me |start |read |play |do )?(?:my |the |a )?(?:daily |morning |evening )?briefing|brief me|catch me up|"
                   r"(?:start |run |do |begin )(?:my |the )(?:morning|daily) routine|good morning,? (?:what's new|brief me)|"
                   r"(?:what's|what does|how's|how does) my day(?: look(?:s|ing)?)?(?: like)?|what's (?:on|happening|up) today|what do i have (?:on )?today")


def requested(key):
    return bool(ASKED.fullmatch(key))


def name():
    """What the user asked to be called, from the facts they told Pilot."""
    for fact in reversed(learning.load()["facts"]):
        found = re.fullmatch(r"(?:my name is|my name's|call me) (.+)",fact,re.I)
        if found:
            return found[1].strip()
    return ""


def headlines(text, count=3):
    """Only the titles, without dates and newspaper names."""
    titles = [re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$","",line.partition(": ")[2]).strip(" .") for line in text.splitlines()]
    return [t for t in dict.fromkeys(titles) if t][:count]


def today(online=True, now=None):
    now = now or datetime.now()
    who = name()
    part = "morning" if 4<=now.hour<12 else "afternoon" if 12<=now.hour<18 else "evening"
    said = [f"Good {part}{', '+who if who else ''}. It's {now:%A, %B} {now.day}, {now:%H:%M}."]
    if "lat" in everyday._config():
        forecast = everyday.weather()
        if not forecast.startswith("I couldn't"):
            said.append(forecast)
    end = now.replace(hour=23,minute=59,second=59).timestamp()
    with closing(everyday.db()) as con:
        tasks = con.execute("SELECT title,due FROM tasks WHERE done=0 ORDER BY due IS NULL,due,id").fetchall()
        later = con.execute("SELECT kind,label,due FROM timers WHERE due BETWEEN ? AND ? AND kind!='timer' ORDER BY due",(now.timestamp(),end)).fetchall()
    events = agenda.day_events(now.date())
    whole = [title for _,title,_,whole in events if whole]
    if whole:
        said.append(f"On your calendar: {', '.join(whole[:3])}.")
    planned = [(start,title) for _,title,start,whole in events if not whole and start>=now.timestamp()]+[(due,title) for title,due in tasks if due and due<=end]+[(due,label or kind) for kind,label,due in later]
    if planned:
        said.append("Today: "+", ".join(f"{title} at {time.strftime('%H:%M',time.localtime(due))}" for due,title in sorted(planned)[:5])+".")
    loose = [title for title,due in tasks if not due]
    if loose:
        said.append(f"On your task list: {', '.join(loose[:3])}"+(f", and {len(loose)-3} more" if len(loose)>3 else "")+".")
    birthday = tracker.birthday_note(now.date())
    if birthday:
        said.append(birthday)
    if not planned and not loose and not birthday and not whole:
        said.append("Nothing is planned.")
    try:
        import psutil
        battery = psutil.sensors_battery()
        if battery and battery.percent<30 and not battery.power_plugged:
            said.append(f"Your battery is at {battery.percent:.0f} percent.")
    except (ImportError,OSError):
        pass
    if online:
        try:
            import skills
            titles = headlines(skills.news())
            if titles:
                said.append("In the news: "+". ".join(titles)+".")
        except (OSError,ValueError) as error:
            logging.warning("No headlines (%s)",type(error).__name__)
    return " ".join(said)