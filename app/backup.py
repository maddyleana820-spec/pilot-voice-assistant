"""Everything Pilot knows about its user in one file, and back again, for example on a new computer.

Passwords are never part of it. A copy that is brought back is checked first, and what was there before is kept next to it."""
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
import zipfile

import folders
import organizer

FILES = ("settings.json","learned.json","fixes.json","weather.json","learn-from-chats.txt","look-up-online.txt","screen-questions.txt","wake-name.txt","captions.txt","subtitles.txt","robot-icon.txt","robot-position.json")
DATA = "tasks.sqlite3"
LARGEST = 50_000_000


class Trouble(Exception):
    """Something the user can be told."""


def save(folder=None):
    """Write the copy and return its path."""
    folder = Path(folder or folders.known_folder("documents"))
    path = folder/f"Pilot backup {datetime.now():%Y-%m-%d %H.%M}.zip"
    with tempfile.TemporaryDirectory() as spare, zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as pack:
        if organizer.DATABASE.exists():
            copy = Path(spare)/DATA
            with closing(sqlite3.connect(organizer.DATABASE)) as old, closing(sqlite3.connect(copy)) as new:
                old.backup(new)  # Correct even while Pilot is writing.
            pack.write(copy,DATA)
        for name in FILES:
            if (organizer.BASE/name).is_file():
                pack.write(organizer.BASE/name,name)
    return path


def _checked(name, data):
    if name.endswith(".json"):
        json.loads(data.decode("utf-8"))
    elif name==DATA:
        with tempfile.TemporaryDirectory() as spare:
            copy = Path(spare)/DATA
            copy.write_bytes(data)
            with closing(sqlite3.connect(copy)) as con:
                if con.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                    raise ValueError(name)
    elif len(data)>200:
        raise ValueError(name)
    return data


def load(path):
    """Bring a copy back. Returns how many parts were restored. Only names from the list above are taken."""
    try:
        with zipfile.ZipFile(path) as pack:
            inside = [i for i in pack.infolist() if i.filename in (*FILES,DATA)]
            if not inside or sum(i.file_size for i in inside)>LARGEST:
                raise Trouble("That isn't a copy made by Pilot.")
            found = {i.filename:_checked(i.filename,pack.read(i)) for i in inside}
    except (OSError,ValueError,KeyError,sqlite3.Error,zipfile.BadZipFile) as error:
        raise Trouble("That file is damaged, or it isn't a copy made by Pilot. Nothing was changed.") from error
    before = save(organizer.BASE)
    before.replace(before.with_name("before-restore.zip"))
    for name, data in found.items():
        if name==DATA:
            with tempfile.TemporaryDirectory() as spare:
                copy = Path(spare)/DATA
                copy.write_bytes(data)
                with closing(sqlite3.connect(copy)) as new, closing(sqlite3.connect(organizer.DATABASE)) as old:
                    new.backup(old)
        else:
            part = organizer.BASE/(name+".part")
            part.write_bytes(data)
            part.replace(organizer.BASE/name)
    return len(found)


def do_backup():
    try:
        path = save()
    except (OSError,sqlite3.Error):
        return "I couldn't write the copy to your Documents folder."
    return f"Everything I know is saved in Documents, as {path.stem}. Your passwords aren't in it."